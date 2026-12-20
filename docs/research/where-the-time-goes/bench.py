"""Server-side timings of today's app, in process, on a throwaway copy of the dev store.

Prints route names and numbers only. Every request is split into: git subprocesses (by
subcommand), Jinja rendering, the printer (Chromium), and the rest (reading the store, the
handler, the framework).
"""

import shutil
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import jinja2
from starlette.testclient import TestClient

import jobs.git
from jobs.commits import GitCommitter
from jobs.models import NoModel
from jobs.printing import ChromiumPrinter
from jobs.store import Origin
from jobs.web import create_app

SOURCE = Path(sys.argv[1]).resolve()
WORK = Path(sys.argv[2]).resolve()
REPEAT = 15

store = WORK / "store"
bare = WORK / "origin.git"
for old in (store, bare):
    shutil.rmtree(old, ignore_errors=True)
shutil.copytree(SOURCE, store, symlinks=True)
subprocess.run(["git", "init", "--quiet", "--bare", str(bare)], check=True)

spent: dict[str, float] = defaultdict(float)

real_run = subprocess.run


def timed_run(arguments, *rest, **named):
    began = time.perf_counter()
    try:
        return real_run(arguments, *rest, **named)
    finally:
        took = time.perf_counter() - began
        words = [w for w in arguments[3:] if not w.startswith("-") and "=" not in w]
        spent[f"git {words[0] if words else '?'}"] += took


jobs.git.subprocess.run = timed_run  # type: ignore[attr-defined]

real_render = jinja2.Template.render


def timed_render(self, *rest, **named):
    began = time.perf_counter()
    try:
        return real_render(self, *rest, **named)
    finally:
        spent["render"] += time.perf_counter() - began


jinja2.Template.render = timed_render  # type: ignore[method-assign]


class TimedPrinter(ChromiumPrinter):
    def print(self, page: str) -> bytes:
        began = time.perf_counter()
        try:
            return super().print(page)
        finally:
            spent["chromium"] += time.perf_counter() - began


def app_with(origin: Origin | None):
    return create_app(
        data_dir=store,
        clock=lambda: datetime.now(UTC),
        network=None,  # type: ignore[arg-type]
        committer=GitCommitter(store, origin),
        model=NoModel(),
        printer=TimedPrinter(),
    )


from jobs.applications import list_applications, read_application
from jobs.printing import letter_page

folder = [a.folder for a in list_applications(store).applications]
sizes = {f: sum(1 for _ in (store / "applications" / f).iterdir()) for f in folder}
biggest = max(folder, key=lambda f: sizes[f])
source = sorted(p.stem for p in (store / "sources").iterdir())[0]
A = f"/applications/{biggest}"
print(f"store: {len(folder)} Applications, files in each {sorted(sizes.values())}, 1 Source used")

rows = []


def measure(label, client, method, path, repeat=REPEAT, vary=None, **named):
    totals, parts, status = [], defaultdict(list), None
    for at in range(repeat):
        spent.clear()
        if vary:
            named["data"] = vary(at)
        began = time.perf_counter()
        response = client.request(method, path, follow_redirects=False, **named)
        total = time.perf_counter() - began
        status = response.status_code
        totals.append(total)
        for name, took in spent.items():
            parts[name].append(took)
        size = len(response.content)
    med = statistics.median(totals) * 1000
    split = {
        name: statistics.median(took + [0.0] * (repeat - len(took))) * 1000
        for name, took in parts.items()
    }
    rest = med - sum(split.values())
    detail = ", ".join(f"{name} {ms:.0f}" for name, ms in sorted(split.items()) if ms >= 0.5)
    rows.append((label, status, med, max(totals) * 1000, rest, detail, size))
    print(
        f"{label:<44} {status}  median {med:7.1f} ms  max {max(totals) * 1000:7.1f}  rest {rest:6.1f}  [{detail}]  {size} B"
    )


statuses = ["waiting", "interview", "todo"]

for name, origin in (
    ("no data repository", None),
    ("local bare data repository", Origin(url=str(bare), token="")),
):
    print(f"\n== {name} ==")
    client = TestClient(create := app_with(origin))
    with client:
        if origin is None:
            measure("GET /health", client, "GET", "/health")
            measure("GET / (dashboard)", client, "GET", "/")
            measure("GET /applications/new", client, "GET", "/applications/new")
            measure("GET /applications/{folder}", client, "GET", A)
            measure("GET /applications/{folder}/delete", client, "GET", A + "/delete")
            measure("GET /proposals", client, "GET", "/proposals")
            measure("GET /proposals/left-out", client, "GET", "/proposals/left-out")
            measure("GET /documents", client, "GET", "/documents")
            measure("GET /sources", client, "GET", "/sources")
            measure("GET /sources/{name}", client, "GET", f"/sources/{source}")
            measure("GET /static/dashboard.css", client, "GET", "/static/dashboard.css")
            measure("GET /manifest.webmanifest", client, "GET", "/manifest.webmanifest")
            measure(
                "GET /applications/{folder}/letter.pdf", client, "GET", A + "/letter.pdf", repeat=5
            )
        measure(
            "POST /applications/{folder}/status",
            client,
            "POST",
            A + "/status",
            vary=lambda at: {"status": statuses[at % 3]},
        )
        measure(
            "POST /applications/{folder} (notes)",
            client,
            "POST",
            A,
            vary=lambda at: {"notes": f"measured {at}"},
        )
        measure(
            "POST /sources/{name}/enabled",
            client,
            "POST",
            f"/sources/{source}/enabled",
            vary=lambda at: {"enabled": "true" if at % 2 else "false"},
        )
        measure("POST /applications/{folder}/packet", client, "POST", A + "/packet", repeat=5)
        measure("  then GET the page it redirects to", client, "GET", A)

print("\n== Chromium alone: one Letter page printed ==")
page = letter_page(
    store,
    read_application(store, biggest),
    "Dear reader,\n\n" + "A paragraph of a letter. " * 40,
    datetime.now(UTC).date(),
)
took = []
for _ in range(5):
    began = time.perf_counter()
    ChromiumPrinter().print(page)
    took.append((time.perf_counter() - began) * 1000)
print(f"median {statistics.median(took):.0f} ms, max {max(took):.0f} ms")

print("\n== Where the rest goes: profile of 50 requests each ==")
import cProfile, pstats, io

client = TestClient(app_with(None))
for path in ("/", A):
    profile = cProfile.Profile()
    profile.enable()
    for _ in range(50):
        client.get(path)
    profile.disable()
    out = io.StringIO()
    stats = pstats.Stats(profile, stream=out).sort_stats("cumulative")
    stats.print_stats(r"jobs/src/jobs|yaml|markdown|jinja2/environment|subprocess", 22)
    print("GET", "/" if path == "/" else "/applications/{folder}")
    print(
        "\n".join(
            line.replace(str(store), "<store>")[:150] for line in out.getvalue().splitlines()[4:]
        )
    )
