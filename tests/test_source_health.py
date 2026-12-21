"""Source health: what the polls of a Source say about whether it still works, through the
API.

Every page here is invented, as is every host.
"""

from pathlib import Path

import pytest
from starlette.testclient import TestClient

from conftest import (
    Answer,
    Pages,
    RememberedCommits,
    ScriptedModel,
    SettableClock,
    do,
    look,
)
from jobs.fetching import Response
from jobs.web import create_app
from test_polling import (
    LISTING,
    OPENING,
    POSTING,
    kept,
    listing_of,
    page_of,
    record,
    serve_two_openings,
    serve_two_postings,
    write_selectors_source,
    write_source,
)

EMPTY = "<html><body><h1>Open positions</h1><p>None at the moment.</p></body></html>"


def health_of(dashboard: TestClient, name: str) -> Answer:
    """What a Source's page says about its health, which the Sources page has to say as well."""
    health: Answer = look(dashboard, f"/api/sources/{name}")["health"]
    [listed] = [each for each in look(dashboard, "/api/sources")["sources"] if each["name"] == name]
    assert listed["health"] == health
    return health


HEALTHY = {"condition": "healthy", "reason": None}


def test_a_source_that_finds_nothing_on_consecutive_polls_is_flagged_unhealthy(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    write_source(data_dir, "hafenstadt", hops=False)
    network.serve(LISTING, EMPTY)

    for _ in range(3):
        do(dashboard, "/api/sources/hafenstadt/poll")

    assert health_of(dashboard, "hafenstadt") == {
        "condition": "unhealthy",
        "reason": "no Posting on 3 consecutive polls",
    }


def test_how_many_empty_polls_flag_a_source_is_set_in_its_config(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    write_source(data_dir, "hafenstadt", hops=False)
    (data_dir / "sources" / "hafenstadt.yaml").write_text(
        f"url: {LISTING}\nconfig:\n  strategy: structured-record\n  unhealthy_after: 2\n",
        encoding="utf-8",
    )
    network.serve(LISTING, EMPTY)

    do(dashboard, "/api/sources/hafenstadt/poll")
    once = health_of(dashboard, "hafenstadt")
    do(dashboard, "/api/sources/hafenstadt/poll")
    twice = health_of(dashboard, "hafenstadt")

    assert once["condition"] == "quiet"
    assert twice["condition"] == "unhealthy"


def test_a_quiet_source_is_told_apart_from_an_unhealthy_one(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    write_source(data_dir, "hafenstadt", hops=False)
    network.serve(LISTING, EMPTY)

    do(dashboard, "/api/sources/hafenstadt/poll")

    assert health_of(dashboard, "hafenstadt") == {
        "condition": "quiet",
        "reason": "no Posting on the last poll, flagged unhealthy after 3",
    }


def test_a_source_that_fails_to_fetch_is_flagged_at_once_and_the_error_is_shown(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    write_source(data_dir, "hafenstadt")
    network.serve(LISTING, 503)

    do(dashboard, "/api/sources/hafenstadt/poll")

    assert health_of(dashboard, "hafenstadt") == {
        "condition": "unhealthy",
        "reason": f"{LISTING} could not be fetched: the host answered 503 Service Unavailable",
    }
    assert look(dashboard, "/api/sources/hafenstadt")["poll"]["errors"] == [
        {"url": LISTING, "reason": "the host answered 503 Service Unavailable"}
    ]


MOVED = "<html><body><h1>We have moved</h1></body></html>"


def test_a_selectors_source_with_a_page_that_yields_no_role_is_flagged_at_once(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    write_selectors_source(data_dir, "example")
    serve_two_openings(network)
    network.serve(OPENING.format(2), MOVED)

    do(dashboard, "/api/sources/example/poll")

    assert health_of(dashboard, "example") == {
        "condition": "unhealthy",
        "reason": f"{OPENING.format(2)} could not be read: "
        "the page has no role: the selector 'h1.opening' found none",
    }
    assert [posting["role"] for posting in kept(data_dir, "example")] == ["Doctoral researcher"]


def test_a_selectors_source_that_is_read_again_is_no_longer_flagged(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    write_selectors_source(data_dir, "example")
    serve_two_openings(network)
    network.serve(OPENING.format(2), MOVED)
    do(dashboard, "/api/sources/example/poll")
    serve_two_openings(network)

    do(dashboard, "/api/sources/example/poll")

    assert health_of(dashboard, "example") == HEALTHY


def test_a_malformed_structured_record_on_one_page_does_not_flag_its_source(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    write_source(data_dir, "hafenstadt")
    network.serve(LISTING, listing_of(1, 2))
    network.serve(POSTING.format(1), page_of(record("Doctoral researcher", "HIT-1")))
    network.serve(POSTING.format(2), page_of(record("Laboratory engineer", validThrough="soon")))

    do(dashboard, "/api/sources/hafenstadt/poll")

    [error] = look(dashboard, "/api/sources/hafenstadt")["poll"]["errors"]
    assert "not a date" in error["reason"]
    assert health_of(dashboard, "hafenstadt") == HEALTHY


def test_a_rate_limit_can_be_told_from_a_page_that_is_gone(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    write_source(data_dir, "limited")
    write_source(data_dir, "moved", "https://moved.example/jobs")
    network.serve(LISTING, 429)
    network.serve("https://moved.example/jobs", 404)

    do(dashboard, "/api/poll")

    assert "rate limit" in health_of(dashboard, "limited")["reason"]
    assert "no longer there" in health_of(dashboard, "moved")["reason"]


def test_a_source_that_recovers_on_its_own_is_no_longer_flagged(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    write_source(data_dir, "hafenstadt")
    network.serve(LISTING, 503)
    do(dashboard, "/api/sources/hafenstadt/poll")
    serve_two_postings(network)

    do(dashboard, "/api/sources/hafenstadt/poll")

    assert health_of(dashboard, "hafenstadt") == HEALTHY


def test_health_survives_a_restart(
    dashboard: TestClient,
    data_dir: Path,
    network: Pages,
    clock: SettableClock,
    committer: RememberedCommits,
    model: ScriptedModel,
) -> None:
    write_source(data_dir, "hafenstadt", hops=False)
    network.serve(LISTING, EMPTY)
    for _ in range(2):
        do(dashboard, "/api/sources/hafenstadt/poll")

    restarted = TestClient(
        create_app(
            data_dir=data_dir,
            clock=clock,
            network=network,
            committer=committer,
            model=model,
            sleep=lambda seconds: None,
        )
    )
    before = health_of(restarted, "hafenstadt")
    do(restarted, "/api/sources/hafenstadt/poll")

    assert before["condition"] == "quiet"
    assert health_of(restarted, "hafenstadt")["condition"] == "unhealthy"


def test_every_source_shows_when_it_was_last_polled_and_what_it_found(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    write_source(data_dir, "hafenstadt")
    write_source(data_dir, "empty", "https://empty.example/jobs", hops=False)
    write_source(data_dir, "waiting", "https://waiting.example/jobs", extra="enabled: false\n")
    serve_two_postings(network)
    network.serve("https://empty.example/jobs", EMPTY)

    do(dashboard, "/api/poll")

    listed = look(dashboard, "/api/sources")["sources"]
    polls = {each["name"]: each["poll"] for each in listed}
    assert set(polls) == {"hafenstadt", "empty", "waiting"}
    assert polls["hafenstadt"]["polled"] == polls["empty"]["polled"] == "2026-09-18T09:30:00Z"
    assert (polls["hafenstadt"]["postings"], polls["empty"]["postings"]) == (2, 0)
    assert polls["waiting"] is None
    assert [each["name"] for each in listed if each["health"] is None] == ["waiting"]


def test_a_poll_that_fails_outright_is_flagged_at_once(
    dashboard: TestClient, data_dir: Path, network: Pages, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_source(data_dir, "hafenstadt", hops=False)

    def fall_over(url: str) -> Response:
        raise RuntimeError("something nobody foresaw")

    monkeypatch.setattr(network, "fetch", fall_over)

    do(dashboard, "/api/sources/hafenstadt/poll")

    health = health_of(dashboard, "hafenstadt")
    assert health["condition"] == "unhealthy"
    assert "something nobody foresaw" in health["reason"]


def test_a_poll_recorded_before_polls_were_counted_still_says_it_was_empty(
    dashboard: TestClient, data_dir: Path
) -> None:
    write_source(data_dir, "hafenstadt")
    (data_dir / "polls").mkdir()
    (data_dir / "polls" / "hafenstadt.yaml").write_text(
        "polled: 2026-09-17 09:30:00+00:00\npostings: 0\nrejected: 0\nnew: 0\nchanged: 0\n"
        "errors: []\n",
        encoding="utf-8",
    )

    assert health_of(dashboard, "hafenstadt")["condition"] == "quiet"
