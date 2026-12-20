"""How the page times grow with the store: the copy's Applications and Postings multiplied."""

import shutil, statistics, sys, time
from datetime import UTC, datetime
from pathlib import Path
import yaml
from starlette.testclient import TestClient
from jobs.applications import list_applications
from jobs.commits import GitCommitter
from jobs.models import NoModel
from jobs.web import create_app

SOURCE, WORK = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()


def build(apps: int, postings: int) -> Path:
    store = WORK / f"scaled-{apps}-{postings}"
    shutil.rmtree(store, ignore_errors=True)
    shutil.copytree(SOURCE, store, symlinks=True)
    found = [a.folder for a in list_applications(store).applications]
    root = store / "applications"
    for at in range(apps - len(found)):
        model = root / found[at % len(found)]
        shutil.copytree(model, root / f"invented-{at:04d}" / model.name)
    for source in (store / "postings").iterdir():
        kept = sorted(source.glob("*.yaml"))
        for at in range(postings - len(kept)):
            shutil.copy(kept[at % len(kept)], source / f"invented-{at:04d}.yaml")
    return store


def median(client, path, repeat=7):
    took = []
    for _ in range(repeat):
        began = time.perf_counter()
        r = client.get(path)
        took.append((time.perf_counter() - began) * 1000)
    return statistics.median(took), r.status_code


real = yaml.safe_load
print(
    f"{'Applications':>12} {'Postings':>9} {'loader':>8} | {'GET /':>8} {'GET /documents':>15} {'GET /proposals':>15} {'GET /sources':>13} {'GET /applications/{folder}':>27}"
)
for apps, postings in ((3, 1), (30, 100), (100, 500)):
    store = build(apps, postings)
    folder = max(
        (
            a.folder
            for a in list_applications(store).applications
            if not a.folder.startswith("invented")
        ),
        key=lambda f: sum(1 for _ in (store / "applications" / f).iterdir()),
    )
    for name, loader in (
        ("python", real),
        ("libyaml", lambda text: yaml.load(text, Loader=yaml.CSafeLoader)),
    ):
        yaml.safe_load = loader
        client = TestClient(
            create_app(
                data_dir=store,
                clock=lambda: datetime.now(UTC),
                network=None,
                committer=GitCommitter(store, None),
                model=NoModel(),
            )
        )
        cells = [
            median(client, p)
            for p in ("/", "/documents", "/proposals", "/sources", f"/applications/{folder}")
        ]
        print(
            f"{apps:>12} {postings:>9} {name:>8} | "
            + " ".join(
                f"{ms:>{w}.0f}" + ("" if code == 200 else f"({code})")
                for (ms, code), w in zip(cells, (8, 15, 15, 13, 27))
            )
        )
    yaml.safe_load = real
    shutil.rmtree(store)
