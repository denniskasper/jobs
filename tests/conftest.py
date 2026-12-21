"""Seam A: the running application, driven through its API.

Every test gets a temporary data directory, a fixed clock, a network that refuses to be used and
a committer that only remembers what it was asked to commit, so the suite passes offline and never
writes outside its own directory.
"""

import functools
import socket
import subprocess
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
import uvicorn
from fastapi import FastAPI
from playwright.sync_api import Browser, Page, sync_playwright
from starlette.testclient import TestClient
from starlette.types import ASGIApp

from jobs.commits import CommitFailed
from jobs.fetching import Chromium, NetworkUnavailable, NoBrowser, Ready, Response
from jobs.models import ModelUnavailable
from jobs.web import create_app
from jobs.web.frontend import is_built

NOW = datetime(2026, 9, 18, 9, 30, tzinfo=UTC)

# The pages as `npm run build` left them, or None where they were not built.
BUILT = Path(__file__).parent.parent / "frontend" / "dist"
FRONTEND = BUILT if is_built(BUILT) else None

WriteApplication = Callable[[str, str], Path]


def git(repository: Path, *arguments: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repository), *arguments], check=True, capture_output=True, text=True
    )
    return done.stdout


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    root = tmp_path / "data"
    root.mkdir()
    return root


class SettableClock:
    """Stands still at NOW until a test moves it."""

    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> SettableClock:
    return SettableClock()


@dataclass(frozen=True)
class Commit:
    message: str
    paths: list[Path]


@dataclass
class RememberedCommits:
    """A Committer that keeps what it was handed instead of running git, and that has committed
    and pushed everything unless a test says otherwise."""

    commits: list[Commit] = field(default_factory=list)
    commit_failure: str | None = None
    push_failure: str | None = None

    def commit(self, message: str, paths: Sequence[Path]) -> None:
        if self.commit_failure:
            raise CommitFailed(self.commit_failure)
        self.commits.append(Commit(message=message, paths=list(paths)))

    def not_pushed(self) -> str | None:
        return self.push_failure


@pytest.fixture
def committer() -> RememberedCommits:
    return RememberedCommits()


@dataclass
class Pages:
    """A Network that serves the pages a test put in it, and is offline for everything else. It
    has a browser only for the pages a test said what a browser makes of."""

    pages: dict[str, bytes | int] = field(default_factory=dict)
    fetched: list[str] = field(default_factory=list)
    shown: dict[str, bytes] = field(default_factory=dict)
    rendered: list[str] = field(default_factory=list)
    # Called with the URL in the middle of every fetch, for a test to look around from there.
    when_fetched: Callable[[str], None] | None = None

    def serve(self, url: str, page: str | int) -> None:
        """A page's markup, or the status the host answers with instead of one."""
        self.pages[url] = page if isinstance(page, int) else page.encode()

    def show(self, url: str, page: str) -> None:
        """The markup a browser ends up with once the page's script has run."""
        self.shown[url] = page.encode()

    def render(self, url: str, ready: Ready) -> Response:
        self.rendered.append(url)
        if url not in self.shown:
            raise NoBrowser(f"no browser is available to render {url}")
        return Response(url=url, status=200, body=self.shown[url])

    def fetch(self, url: str) -> Response:
        self.fetched.append(url)
        if self.when_fetched:
            self.when_fetched(url)
        if url not in self.pages:
            raise NetworkUnavailable(f"no network is available to fetch {url}")
        page = self.pages[url]
        if isinstance(page, int):
            return Response(url=url, status=page, body=b"")
        return Response(url=url, status=200, body=page)


@pytest.fixture
def network() -> Pages:
    return Pages()


@dataclass
class ScriptedModel:
    """A Model that gives the answers a test lined up, in order, and keeps what it was asked.
    With no answer left it is unavailable, so a test that expects no question fails loudly."""

    name: str = "scripted-model"
    answers: list[str] = field(default_factory=list)
    asked: list[str] = field(default_factory=list)

    def ask(self, prompt: str) -> str:
        self.asked.append(prompt)
        if not self.answers:
            raise ModelUnavailable("no model is available")
        return self.answers.pop(0)


@pytest.fixture
def model() -> ScriptedModel:
    return ScriptedModel()


def pdf_of(*pages: str) -> bytes:
    """A PDF with one A4 page per text, each page carrying its text in a single line, which a PDF
    library reads back."""
    font = 3
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%s] /Count %d >>"
        % (b" ".join(b"%d 0 R" % (4 + 2 * at) for at in range(len(pages))), len(pages)),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for at, text in enumerate(pages):
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = b"BT /F1 12 Tf 72 770 Td (%s) Tj ET" % escaped.encode("latin-1")
        objects += [
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 %d 0 R >> >> /Contents %d 0 R >>" % (font, 5 + 2 * at),
            b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        ]
    out = bytearray(b"%PDF-1.7\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    table = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        table,
    )
    return bytes(out)


# What the printer of the fixtures gives back for every page: a PDF of one page, whose text tells
# it from anything else.
PDF = pdf_of("Printed by the fixtures")


@dataclass
class RememberedPages:
    """A Printer that keeps the pages it was handed instead of starting a browser, and gives back
    the same bytes for each."""

    printed: list[str] = field(default_factory=list)

    def print(self, page: str) -> bytes:
        self.printed.append(page)
        return PDF


@pytest.fixture
def printer() -> RememberedPages:
    return RememberedPages()


@pytest.fixture
def dashboard(
    data_dir: Path,
    clock: SettableClock,
    network: Pages,
    committer: RememberedCommits,
    model: ScriptedModel,
    printer: RememberedPages,
) -> TestClient:
    return TestClient(
        create_app(
            data_dir=data_dir,
            clock=clock,
            network=network,
            committer=committer,
            model=model,
            printer=printer,
            sleep=lambda seconds: None,
            frontend=FRONTEND,
        )
    )


@pytest.fixture
def without_a_printer(
    data_dir: Path,
    clock: SettableClock,
    network: Pages,
    committer: RememberedCommits,
    model: ScriptedModel,
) -> TestClient:
    """The service as it is on a machine with no browser to print with."""
    return TestClient(
        create_app(
            data_dir=data_dir,
            clock=clock,
            network=network,
            committer=committer,
            model=model,
            sleep=lambda seconds: None,
            frontend=FRONTEND,
        )
    )


@functools.cache
def no_chromium() -> str | None:
    """Why the real browser cannot be used on this machine, or None when it can."""
    try:
        Chromium(patience=0).render("http://127.0.0.1:1/", lambda response: True)
    except NoBrowser as none:
        return str(none)
    except NetworkUnavailable:
        # Nothing listens there, which only a browser that started could find out.
        return None
    return None


@pytest.fixture
def browser() -> Iterator[Browser]:
    """The real browser, for what only the pages do. Skips where Chromium cannot start or the
    pages are not built."""
    if FRONTEND is None:
        pytest.skip("the pages are not built: npm run build, in frontend/")
    if reason := no_chromium():
        pytest.skip(reason)
    with sync_playwright() as playwright:
        opened = playwright.chromium.launch()
        try:
            yield opened
        finally:
            opened.close()


@contextmanager
def served(app: ASGIApp) -> Iterator[str]:
    """Where the app is served, for as long as it is, for a browser to reach."""
    listening = socket.socket()
    listening.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=lambda: server.run(sockets=[listening]), daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{listening.getsockname()[1]}"
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)


@contextmanager
def opened_in(browser: Browser, app: ASGIApp, width: int, height: int) -> Iterator[Page]:
    """A browser window with nothing in it yet, in which an address is one of the app's."""
    with served(app) as origin:
        context = browser.new_context(base_url=origin, viewport={"width": width, "height": height})
        context.set_default_timeout(5_000)
        try:
            yield context.new_page()
        finally:
            context.close()


@pytest.fixture
def page(browser: Browser, dashboard: TestClient) -> Iterator[Page]:
    """The app on a desk, driven the way the user does. What `dashboard` changes behind its back,
    it finds out the way it does in life."""
    with opened_in(browser, dashboard.app, 1280, 900) as window:
        yield window


def hold_the_clock(page: Page) -> None:
    """Stops the clock of a page that has loaded, so that a turn passes only when the test says so,
    however long the test itself takes. `page.clock.resume()` lets it go on."""
    page.clock.pause_at(page.evaluate("Date.now()") / 1000 + 1)


def requests_for(page: Page, address: str) -> list[str]:
    """Every request the page makes for an address from now on, as they are made."""
    asked: list[str] = []
    page.on(
        "request",
        lambda request: asked.append(request.url) if request.url.endswith(address) else None,
    )
    return asked


def run_next_registration(dashboard: TestClient) -> None:
    """Explore the Registration that has waited longest, which nothing does by itself here: the
    fixtures pass no runner, so a test looks at the pages before and after at its own choosing."""
    cast(FastAPI, dashboard.app).state.registrations.run_next()


def fetch_next_answer(dashboard: TestClient) -> None:
    """Fetch the answer that has been asked for longest, which nothing does by itself here: with
    no runner an answer about a Letter waits, as a Registration does."""
    cast(FastAPI, dashboard.app).state.letters.answer_next()


# What the API answers with for one page: the JSON of one of the models in `jobs.web.answers`.
type Answer = dict[str, Any]


def look(dashboard: TestClient, address: str) -> Answer:
    """What a page is given, which has to be there."""
    response = dashboard.get(address)
    assert response.status_code == 200, response.text
    found: Answer = response.json()
    return found


def do(dashboard: TestClient, address: str, /, **body: Any) -> Answer:
    """Ask for a change that has to be carried out, and give back the page as it stands then."""
    response = dashboard.post(address, json=body)
    assert response.status_code == 200, response.text
    done: Answer = response.json()
    return done


def refused(dashboard: TestClient, address: str, /, status: int = 422, **body: Any) -> str:
    """Ask for a change that has to be refused with `status`, and give back why."""
    response = dashboard.post(address, json=body)
    assert response.status_code == status, response.text
    why: str = response.json()["detail"]
    return why


def hand_in_and_explore(
    dashboard: TestClient, url: str, label: str = "", rule: str = ""
) -> Answer | str:
    """Hand in the Register form and explore the Registration. Gives back the Registration as it
    ended, or why it was refused at once."""
    handed_in = dashboard.post("/api/sources", json={"url": url, "label": label, "rule": rule})
    if handed_in.status_code != 200:
        refusal: str = handed_in.json()["detail"]
        return refusal
    run_next_registration(dashboard)
    ended: Answer = look(dashboard, "/api/sources")["registrations"][-1]
    return ended


def register(dashboard: TestClient, url: str, label: str = "", rule: str = "") -> Answer:
    """Register a Source the way the user does, and give back the Source's page. It has to end in
    a Source. No other test hands in the Register form to get a Source, so how a Registration
    comes to its end can change without any scenario changing."""
    ended = hand_in_and_explore(dashboard, url, label, rule)
    assert isinstance(ended, dict), ended
    assert ended["state"] == "registered", ended["said"]
    do_seen = dashboard.post("/api/registrations/seen", json={"identifiers": [ended["identifier"]]})
    assert do_seen.status_code == 204
    return look(dashboard, f"/api/sources/{ended['source']}")


def refused_registration(dashboard: TestClient, url: str, label: str = "", rule: str = "") -> str:
    """Try to register a Source, which has to be refused, at once or once explored, and give back
    why."""
    ended = hand_in_and_explore(dashboard, url, label, rule)
    if isinstance(ended, str):
        return ended
    assert ended["state"] == "refused", ended
    why: str = ended["said"]
    return why


@pytest.fixture
def write_application(data_dir: Path) -> WriteApplication:
    """Place an Application record on disk the way a human would: by writing the file."""

    def write(folder: str, record: str) -> Path:
        path = data_dir / "applications" / folder / "application.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(record, encoding="utf-8")
        return path

    return write
