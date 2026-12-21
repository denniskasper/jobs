"""How the built pages are served beside the API, and what is refused of a request before it
reaches either."""

from pathlib import Path

import pytest
from starlette.testclient import TestClient

from conftest import Pages, RememberedCommits, ScriptedModel, SettableClock, refused
from jobs.web import create_app

DOCUMENT = "<!doctype html><title>The one document</title>"


@pytest.fixture
def built(tmp_path: Path) -> Path:
    """What a build leaves behind, as far as serving it goes."""
    directory = tmp_path / "dist"
    (directory / "assets").mkdir(parents=True)
    (directory / "static").mkdir()
    (directory / "index.html").write_text(DOCUMENT, encoding="utf-8")
    (directory / "assets" / "index-1a2b3c4d.js").write_text("run()", encoding="utf-8")
    (directory / "static" / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    return directory


@pytest.fixture
def service(
    data_dir: Path,
    clock: SettableClock,
    network: Pages,
    committer: RememberedCommits,
    model: ScriptedModel,
    built: Path,
) -> TestClient:
    return TestClient(
        create_app(
            data_dir=data_dir,
            clock=clock,
            network=network,
            committer=committer,
            model=model,
            sleep=lambda seconds: None,
            frontend=built,
        )
    )


@pytest.mark.parametrize(
    "address",
    ["/", "/proposals/left-out", "/applications/anker/2026-09-02-naval-architect", "/no/such/page"],
)
def test_every_page_is_the_one_document_which_is_asked_for_again(
    service: TestClient, address: str
) -> None:
    served = service.get(address)

    assert served.status_code == 200
    assert served.text == DOCUMENT
    assert served.headers["cache-control"] == "no-cache"


def test_what_is_named_after_its_content_is_kept_for_good(service: TestClient) -> None:
    served = service.get("/assets/index-1a2b3c4d.js")

    assert served.text == "run()"
    assert "immutable" in served.headers["cache-control"]


@pytest.mark.parametrize("address", ["/assets/index-gone.js", "/static/gone.png", "/api/gone"])
def test_what_is_no_page_and_not_there_says_so(service: TestClient, address: str) -> None:
    assert service.get(address).status_code == 404


def test_the_icon_is_where_browsers_look_for_it_by_themselves(service: TestClient) -> None:
    assert service.get("/favicon.ico").text == "<svg/>"


def test_nothing_outside_the_build_is_served(service: TestClient, built: Path) -> None:
    (built.parent / "secret.txt").write_text("a secret", encoding="utf-8")

    assert "a secret" not in service.get("/%2e%2e/secret.txt").text


@pytest.mark.parametrize("sender", ["cross-site", "same-site"])
def test_a_change_another_sites_page_asks_for_is_refused(
    dashboard: TestClient, committer: RememberedCommits, sender: str
) -> None:
    asked = dashboard.post(
        "/api/applications",
        json={"company": "Anker", "role": "Naval Architect"},
        headers={"Sec-Fetch-Site": sender},
    )

    assert asked.status_code == 403
    assert asked.json()["detail"] == "Asked for by another site."
    assert committer.commits == []


def test_a_change_the_apps_own_page_asks_for_is_made(dashboard: TestClient) -> None:
    asked = dashboard.post(
        "/api/applications",
        json={"company": "Anker", "role": "Naval Architect"},
        headers={"Sec-Fetch-Site": "same-origin"},
    )

    assert asked.status_code == 200


def test_a_link_on_another_site_still_leads_here(service: TestClient) -> None:
    assert service.get("/", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200


def test_a_request_that_is_not_understood_is_refused_in_a_sentence(dashboard: TestClient) -> None:
    why = refused(dashboard, "/api/proposals", postings="not a list")

    assert isinstance(why, str)
    assert "postings" in why
