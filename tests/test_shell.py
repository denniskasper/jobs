"""What is around every page, in the real browser: the pages themselves, what is to be known
wherever one is, and which version is running."""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect
from starlette.testclient import TestClient

from conftest import (
    FRONTEND,
    Pages,
    RememberedCommits,
    ScriptedModel,
    SettableClock,
    WriteApplication,
    opened_in,
)
from jobs import __version__
from jobs.web import create_app
from test_proposals import write_posting
from test_registrations import hand_in, refuse_the_bakery

PAGES = ("/", "/applications/new", "/proposals", "/proposals/left-out", "/documents", "/sources")

LICENCE = Path(__file__).resolve().parent.parent / "LICENSE"


def owner() -> str:
    """Who holds the copyright, read from the licence so that no test has to name them."""
    holder = re.search(r"^Copyright \(c\) \d{4}(?:-\d{4})? (.+)$", LICENCE.read_text(), re.M)
    assert holder is not None, "the licence names no copyright holder"
    return holder.group(1).strip()


@pytest.mark.parametrize("address", PAGES)
def test_every_page_carries_the_date_and_the_version_and_names_no_owner(
    page: Page, address: str
) -> None:
    page.goto(address)

    expect(page.get_by_role("contentinfo")).to_have_text(f"v{__version__}")
    expect(page.get_by_role("banner")).to_contain_text("2026-09-18")
    expect(page.get_by_role("main").get_by_role("heading", level=1)).to_be_visible()
    said = page.locator("body").inner_text().lower()
    assert owner().lower() not in said
    assert "copyright" not in said and "©" not in said


def test_the_page_one_is_on_is_marked_among_the_pages(
    page: Page, write_application: WriteApplication
) -> None:
    write_application("anker/2026-09-02-naval-architect", "company: Anker\nrole: Naval Architect\n"
                      "date: 2026-09-02\nstatus: todo\n")  # fmt: skip
    current = page.get_by_role("navigation", name="Pages").locator("[aria-current=page]")

    page.goto("/")
    expect(current).to_have_text("Applications")
    page.get_by_role("link", name="Anker").click()
    expect(page.get_by_role("heading", name="Naval Architect")).to_be_visible()
    expect(current).to_have_text("Applications")
    page.get_by_role("link", name="Documents", exact=True).click()
    expect(current).to_have_text("Documents")
    expect(page).to_have_title("Documents · Job search")


def test_every_page_is_as_wide_as_the_others(
    browser: Browser, dashboard: TestClient, write_application: WriteApplication
) -> None:
    write_application("anker/2026-09-02-naval-architect", "company: Anker\nrole: Naval Architect\n"
                      "date: 2026-09-02\nstatus: todo\n")  # fmt: skip
    # Wider than any page grows, so that what a page allows itself shows.
    with opened_in(browser, dashboard.app, 1920, 900) as window:
        frames = set()
        for address in (*PAGES, "/applications/anker/2026-09-02-naval-architect"):
            window.goto(address)
            expect(window.get_by_role("main").get_by_role("heading", level=1)).to_be_visible()
            box = window.get_by_role("banner").bounding_box()
            assert box is not None
            frames.add((box["x"], box["width"]))
        # Nor does the bar a long page scrolls by push it aside: its room is kept on every page.
        gutter = window.evaluate("getComputedStyle(document.documentElement).scrollbarGutter")

    assert len(frames) == 1
    assert gutter == "stable"


def test_new_proposals_are_counted_on_their_tab_until_the_list_was_shown(
    page: Page, data_dir: Path
) -> None:
    write_posting(data_dir, "doctoral-researcher")
    write_posting(data_dir, "laboratory-engineer")
    tab = page.get_by_role("navigation", name="Pages").get_by_role("link", name="Proposals")

    page.goto("/")
    expect(tab).to_contain_text("2 new Proposals")
    # Only passing over the link is not looking at the list.
    tab.hover()
    page.wait_for_load_state("networkidle")
    page.reload()
    expect(tab).to_contain_text("2 new Proposals")

    tab.click()
    expect(tab).to_have_text("Proposals")


def test_the_sources_tab_says_that_a_registration_waits_and_that_one_is_to_be_read(
    page: Page, dashboard: TestClient, network: Pages, model: ScriptedModel
) -> None:
    tab = page.get_by_role("navigation", name="Pages").get_by_role("link", name="Sources")
    page.goto("/documents")
    expect(tab).to_have_text("Sources")

    hand_in(dashboard, "https://anker.example/")
    page.reload()
    expect(tab).to_contain_text("A Registration is waiting or under way")

    refuse_the_bakery(dashboard, network, model)
    page.reload()
    expect(tab).to_contain_text("A Registration has ended with something to read")


def test_commits_that_were_not_pushed_are_reported_on_every_page(
    page: Page, committer: RememberedCommits
) -> None:
    committer.push_failure = "the remote is away"

    page.goto("/documents")

    expect(page.get_by_role("alert")).to_contain_text("Not pushed.")
    expect(page.get_by_role("alert")).to_contain_text("the remote is away")


def test_an_address_with_nothing_at_it_says_so(page: Page) -> None:
    page.goto("/no/such/page")

    expect(page.get_by_role("heading", name="No such page")).to_be_visible()


BANNER = "Development server. Not the real job search."


def test_the_deployed_service_shows_no_banner(page: Page) -> None:
    page.goto("/")

    expect(page.get_by_role("contentinfo")).to_have_text(f"v{__version__}")
    expect(page.get_by_text(BANNER)).to_have_count(0)


def test_a_dev_server_says_so_on_every_page(
    browser: Browser,
    data_dir: Path,
    clock: SettableClock,
    network: Pages,
    committer: RememberedCommits,
    model: ScriptedModel,
) -> None:
    app = create_app(
        data_dir=data_dir,
        clock=clock,
        network=network,
        committer=committer,
        model=model,
        sleep=lambda seconds: None,
        development=True,
        frontend=FRONTEND,
    )
    with opened_in(browser, app, 1280, 900) as page:
        for address in PAGES:
            page.goto(address)
            expect(page.get_by_text(BANNER)).to_be_visible()


def test_no_page_asks_another_host_for_anything(page: Page) -> None:
    asked: list[str] = []
    page.on("request", lambda request: asked.append(request.url))
    page.goto("/")
    page.wait_for_load_state("networkidle")

    origin = page.evaluate("location.origin")
    assert asked
    assert [url for url in asked if not url.startswith(origin)] == []
