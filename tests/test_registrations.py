"""A Registration from handing in the URL to its end, through the API: Register answers at
once, and the Sources page says how it went whenever the user comes to look.

Every page here is invented, as is every host.
"""

import json
import threading
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import httpx2
from starlette.testclient import TestClient

from conftest import (
    Answer,
    Pages,
    RememberedCommits,
    ScriptedModel,
    SettableClock,
    do,
    look,
    refused,
    run_next_registration,
)
from jobs.registrations import on_a_daemon_thread
from jobs.web import create_app
from test_sources import CAREERS, POSTING, SHELL, posting_page


def hand_in(dashboard: TestClient, url: str, label: str = "", rule: str = "") -> httpx2.Response:
    """Press Register and look at nothing yet: what it answers with does not count as seen."""
    return dashboard.post("/api/sources", json={"url": url, "label": label, "rule": rule})


def registrations_on(dashboard: TestClient) -> list[Answer]:
    """The Registrations the Sources page is given, with nobody looking at it."""
    found: list[Answer] = look(dashboard, "/api/sources")["registrations"]
    return found


def opened(dashboard: TestClient) -> list[Answer]:
    """The Registrations on the Sources page as the user opens it, which is having seen them."""
    shown = registrations_on(dashboard)
    seen = dashboard.post(
        "/api/registrations/seen", json={"identifiers": [each["identifier"] for each in shown]}
    )
    assert seen.status_code == 204
    return shown


def standing(registrations: list[Answer]) -> list[tuple[str, str, int | str | None]]:
    """How each stands: what it is called, its state, and, until it has ended, how many are ahead
    of it or for how long it has been under way."""
    return [
        (
            each["title"],
            each["state"],
            each["ahead"] if each["state"] == "waiting" else each["under_way_for"],
        )
        for each in registrations
    ]


def test_register_answers_at_once_with_the_sources_page(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    answered = hand_in(dashboard, POSTING.format(101), label="Hafenstadt")

    assert answered.status_code == 200
    assert answered.json() == look(dashboard, "/api/sources")
    assert standing(answered.json()["registrations"]) == [("Hafenstadt", "waiting", 0)]
    assert network.fetched == []
    assert model.asked == []
    assert not (data_dir / "sources").exists()


def test_a_registration_handed_in_is_listed_as_not_yet_finished(dashboard: TestClient) -> None:
    hand_in(dashboard, POSTING.format(101), label="Hafenstadt")
    hand_in(dashboard, POSTING.format(102))

    # Looking elsewhere, and looking twice, loses nothing.
    look(dashboard, "/api/applications")
    opened(dashboard)
    shown = opened(dashboard)

    assert standing(shown) == [
        ("Hafenstadt", "waiting", 0),
        (POSTING.format(102), "waiting", 1),
    ]
    assert [each["ended"] for each in shown] == [False, False]


def test_a_registration_that_has_run_ends_in_a_committed_source_and_says_so_once(
    dashboard: TestClient, data_dir: Path, network: Pages, committer: RememberedCommits
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    hand_in(dashboard, POSTING.format(101), label="Hafenstadt")

    run_next_registration(dashboard)

    path = data_dir / "sources" / "hafenstadt.yaml"
    assert [(commit.message, commit.paths) for commit in committer.commits] == [
        ("Register Source hafenstadt", [path])
    ]
    assert [each for each in data_dir.rglob("*") if each.is_file()] == [path]
    # Applications in between: it is the Sources page that counts as having shown it.
    look(dashboard, "/api/applications")
    [hafenstadt] = opened(dashboard)
    assert (hafenstadt["title"], hafenstadt["state"]) == ("Hafenstadt", "registered")
    assert hafenstadt["source"] == "hafenstadt"
    assert (hafenstadt["ended"], hafenstadt["said"]) == (True, None)
    assert hafenstadt["to_be_cleared"] is False
    assert opened(dashboard) == []
    assert [each["title"] for each in look(dashboard, "/api/sources")["sources"]] == ["Hafenstadt"]


def test_what_needs_neither_network_nor_model_is_refused_on_the_form_at_once(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    hand_in(dashboard, POSTING.format(101), label="Hafenstadt")
    run_next_registration(dashboard)
    opened(dashboard)
    network.fetched.clear()

    for url, label, status, reason in [
        ("file:///etc/passwd", "Harbour", 422, "has to be a web address"),
        ("https://例え.テスト/", "", 422, "needs a label"),
        (POSTING.format(102), "Hafenstadt", 409, "already a Source called hafenstadt"),
    ]:
        why = refused(dashboard, "/api/sources", status, url=url, label=label, rule="M8 only")

        assert reason in why
        assert opened(dashboard) == []
    assert network.fetched == []


def test_with_the_real_runner_a_registration_ends_in_a_source_by_itself(
    data_dir: Path,
    clock: SettableClock,
    network: Pages,
    committer: RememberedCommits,
    model: ScriptedModel,
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    ended = threading.Event()

    def runner(work: Callable[[], None]) -> None:
        """The real one, which also says when what it was handed is done."""

        def work_and_say_so() -> None:
            work()
            ended.set()

        on_a_daemon_thread(work_and_say_so)

    dashboard = TestClient(
        create_app(
            data_dir=data_dir,
            clock=clock,
            network=network,
            committer=committer,
            model=model,
            sleep=lambda seconds: None,
            runner=runner,
        )
    )

    hand_in(dashboard, POSTING.format(101), label="Hafenstadt")

    assert ended.wait(timeout=10.0)
    assert (data_dir / "sources" / "hafenstadt.yaml").exists()
    assert standing(opened(dashboard)) == [("Hafenstadt", "registered", None)]


BAKERY = "https://bakery.example/"
NO_WAY = "No way to extract Postings from https://bakery.example/ was found"


def refuse_the_bakery(dashboard: TestClient, network: Pages, model: ScriptedModel) -> None:
    """Hand in a URL that leads to no Posting, with a label and a filter rule, and explore it."""
    network.serve(BAKERY, "<html><body><a href='/bread'>Our bread</a></body></html>")
    model.answers.append(json.dumps({"nothing": "the page is about bread, not about positions"}))
    hand_in(dashboard, BAKERY, label="Bakery & Sons", rule='only "rye" positions')
    run_next_registration(dashboard)


def test_a_registration_refused_in_the_background_is_shown_with_its_reason(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    refuse_the_bakery(dashboard, network, model)
    # The model has no answer left, so it cannot be asked.
    network.serve(POSTING.format(101), "<html><body><a href='/about'>About</a></body></html>")
    hand_in(dashboard, POSTING.format(101), label="Hafenstadt")
    run_next_registration(dashboard)
    # No browser to read this one in, so there is no Posting to try the rule on.
    network.serve(CAREERS, SHELL)
    model.answers = [json.dumps({"browser": True})]
    hand_in(dashboard, CAREERS, label="Careers", rule="only nice teams")
    run_next_registration(dashboard)

    bakery, hafenstadt, careers = opened(dashboard)

    assert (bakery["title"], bakery["state"]) == ("Bakery & Sons", "refused")
    assert NO_WAY in bakery["said"]
    assert "the page is about bread" in bakery["said"]
    assert (hafenstadt["title"], hafenstadt["state"]) == ("Hafenstadt", "refused")
    assert "could not be asked" in hafenstadt["said"]
    assert (careers["title"], careers["state"]) == ("Careers", "refused")
    assert "no Posting could be read to try it on" in careers["said"]
    for each in (bakery, hafenstadt, careers):
        assert (each["source"], each["ended"], each["to_be_cleared"]) == (None, True, True)
    assert list(data_dir.iterdir()) == []


def test_a_refused_registration_stays_however_many_pages_are_visited(
    dashboard: TestClient, network: Pages, model: ScriptedModel
) -> None:
    refuse_the_bakery(dashboard, network, model)

    for _ in range(3):
        opened(dashboard)
        for area in ("applications", "proposals", "documents"):
            look(dashboard, f"/api/{area}")

    (bakery,) = opened(dashboard)
    assert NO_WAY in bakery["said"]


def clear(dashboard: TestClient, registration: Answer) -> Answer:
    return do(dashboard, f"/api/registrations/{registration['identifier']}/clear")


def test_a_source_that_could_not_be_committed_is_registered_and_says_so_until_cleared(
    dashboard: TestClient, network: Pages, committer: RememberedCommits
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    committer.commit_failure = "the index is locked"
    hand_in(dashboard, POSTING.format(101), label="Hafenstadt")

    run_next_registration(dashboard)

    # Not refused: the Source was written, and trying again would find its name taken.
    opened(dashboard)
    (hafenstadt,) = opened(dashboard)
    assert (hafenstadt["title"], hafenstadt["state"]) == ("Hafenstadt", "registered")
    assert hafenstadt["source"] == "hafenstadt"
    assert hafenstadt["to_be_cleared"] is True
    reason = "hafenstadt was written but could not be committed: the index is locked"
    assert reason in hafenstadt["said"]
    assert look(dashboard, "/api/sources/hafenstadt")["source"]["title"] == "Hafenstadt"

    cleared = clear(dashboard, hafenstadt)

    assert cleared["registrations"] == []
    assert opened(dashboard) == []


def test_clear_removes_that_one_registration_and_leaves_the_others(
    dashboard: TestClient, network: Pages, model: ScriptedModel
) -> None:
    refuse_the_bakery(dashboard, network, model)
    hand_in(dashboard, "https://unreachable.example/jobs", label="Unreachable")
    run_next_registration(dashboard)
    hand_in(dashboard, POSTING.format(102), label="Still waiting")
    bakery, *others = opened(dashboard)

    cleared = clear(dashboard, bakery)

    assert cleared == look(dashboard, "/api/sources")
    assert cleared["registrations"] == others
    assert standing(others) == [("Unreachable", "refused", None), ("Still waiting", "waiting", 0)]


def test_clearing_what_is_not_there_does_no_harm(
    dashboard: TestClient, network: Pages, model: ScriptedModel
) -> None:
    refuse_the_bakery(dashboard, network, model)
    hand_in(dashboard, "https://unreachable.example/jobs", label="Unreachable")
    run_next_registration(dashboard)
    bakery, unreachable = opened(dashboard)
    clear(dashboard, bakery)

    again = clear(dashboard, bakery)
    never_was = do(dashboard, "/api/registrations/4711/clear")

    assert again["registrations"] == never_was["registrations"] == [unreachable]
    assert standing(opened(dashboard)) == [("Unreachable", "refused", None)]


def test_one_that_has_not_ended_cannot_be_cleared(dashboard: TestClient) -> None:
    hand_in(dashboard, POSTING.format(101), label="Hafenstadt")
    [hafenstadt] = opened(dashboard)
    assert hafenstadt["to_be_cleared"] is False

    # Asked for all the same: there is no cancelling, and hiding the line would be a lie.
    clear(dashboard, hafenstadt)

    assert opened(dashboard) == [hafenstadt]


def test_a_refused_registration_holds_what_was_entered_so_that_it_can_be_tried_again(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    refuse_the_bakery(dashboard, network, model)
    network.fetched.clear()

    (bakery,) = opened(dashboard)

    assert bakery["state"] == "refused"
    assert bakery["url"] == BAKERY
    assert bakery["label"] == "Bakery & Sons"
    assert bakery["rule"] == 'only "rye" positions'
    # Nothing is registered until Register is pressed, and the refusal is still there.
    assert network.fetched == []
    assert list(data_dir.iterdir()) == []
    assert opened(dashboard) == [bakery]


HOSTS = {"Anker": "https://anker.example/", "Boje": "https://boje.example/"}


def test_three_registrations_are_explored_in_the_order_handed_in_and_never_two_at_once(
    dashboard: TestClient, network: Pages
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    looked: list[list[tuple[str, str, int | str | None]]] = []
    # From inside every fetch: which one is under way, and what the others are told.
    network.when_fetched = lambda url: looked.append(standing(opened(dashboard)))
    hand_in(dashboard, HOSTS["Anker"], label="Anker")
    hand_in(dashboard, POSTING.format(101), label="Hafenstadt")
    hand_in(dashboard, HOSTS["Boje"], label="Boje")

    for _ in range(3):
        run_next_registration(dashboard)

    assert [url for url in network.fetched if url in (*HOSTS.values(), POSTING.format(101))] == [
        HOSTS["Anker"],
        POSTING.format(101),
        HOSTS["Boje"],
    ]
    assert looked[0] == [
        ("Anker", "under way", "0 s"),
        ("Hafenstadt", "waiting", 1),
        ("Boje", "waiting", 2),
    ]
    assert all([state for _, state, _ in each].count("under way") == 1 for each in looked)
    # The refused one in front held nobody up, and the one behind was told it had moved up.
    assert [
        ("Anker", "refused", None),
        ("Hafenstadt", "under way", "0 s"),
        ("Boje", "waiting", 1),
    ] in looked
    assert ("Hafenstadt", "registered", None) in looked[-1]
    # That look was the user seeing it, so only the refused ones are left.
    assert standing(opened(dashboard)) == [("Anker", "refused", None), ("Boje", "refused", None)]


def test_the_one_under_way_shows_for_how_long(
    dashboard: TestClient, network: Pages, clock: SettableClock
) -> None:
    looked: list[list[tuple[str, str, int | str | None]]] = []

    def look_now_and_later(url: str) -> None:
        for passed in [timedelta(seconds=42), timedelta(seconds=83), timedelta(0)]:
            looked.append(standing(opened(dashboard)))
            clock.now += passed

    network.when_fetched = look_now_and_later
    hand_in(dashboard, HOSTS["Anker"], label="Anker")
    # Waiting is not running: only what passes once it has started counts.
    clock.now += timedelta(minutes=7)

    run_next_registration(dashboard)

    assert looked[:3] == [
        [("Anker", "under way", "0 s")],
        [("Anker", "under way", "42 s")],
        [("Anker", "under way", "2 min 5 s")],
    ]


def test_a_name_that_a_registration_not_yet_ended_claims_is_taken(
    dashboard: TestClient, network: Pages
) -> None:
    def refused_and_not_taken_on(url: str) -> None:
        why = refused(dashboard, "/api/sources", 409, url=url, label="anker", rule="M8 only")
        assert "A Registration that has not ended yet already claims the name anker" in why
        assert len(registrations_on(dashboard)) == 1

    hand_in(dashboard, HOSTS["Anker"], label="Anker")
    # While it waits: another URL under the same name, and Register pressed twice.
    refused_and_not_taken_on(HOSTS["Boje"])
    refused_and_not_taken_on(HOSTS["Anker"])
    # While it is under way.
    network.when_fetched = lambda url: refused_and_not_taken_on(HOSTS["Boje"])

    run_next_registration(dashboard)

    assert network.fetched == [HOSTS["Anker"]]
    network.when_fetched = None
    # It was refused, so nothing claims the name any more.
    hand_in(dashboard, HOSTS["Boje"], label="anker")
    assert standing(opened(dashboard)) == [("Anker", "refused", None), ("anker", "waiting", 0)]


def test_with_the_real_runner_several_handed_in_all_end_without_anything_else_asked_for(
    data_dir: Path,
    clock: SettableClock,
    network: Pages,
    committer: RememberedCommits,
    model: ScriptedModel,
) -> None:
    for number in (101, 102, 103):
        network.serve(
            POSTING.format(number),
            posting_page(str(number), "Doctoral researcher", f"F-26-{number}-M8"),
        )
    ended = threading.Semaphore(0)

    def runner(work: Callable[[], None]) -> None:
        def work_and_say_so() -> None:
            work()
            ended.release()

        on_a_daemon_thread(work_and_say_so)

    dashboard = TestClient(
        create_app(
            data_dir=data_dir,
            clock=clock,
            network=network,
            committer=committer,
            model=model,
            sleep=lambda seconds: None,
            runner=runner,
        )
    )

    # The first is held in its fetch. Were two explored at once, another would get to its own.
    held, let_go, another_started = threading.Event(), threading.Event(), threading.Event()

    def hold_the_first(url: str) -> None:
        if url == POSTING.format(101):
            held.set()
            let_go.wait(timeout=10.0)
        else:
            another_started.set()

    network.when_fetched = hold_the_first

    for number, label in [(101, "Anker"), (102, "Boje"), (103, "Hafenstadt")]:
        hand_in(dashboard, POSTING.format(number), label=label)

    assert held.wait(timeout=10.0)
    assert not another_started.wait(timeout=0.3)
    assert standing(opened(dashboard)) == [
        ("Anker", "under way", "0 s"),
        ("Boje", "waiting", 1),
        ("Hafenstadt", "waiting", 2),
    ]
    let_go.set()
    assert all(ended.acquire(timeout=10.0) for _ in range(3))
    assert [commit.message for commit in committer.commits] == [
        "Register Source anker",
        "Register Source boje",
        "Register Source hafenstadt",
    ]
    assert standing(opened(dashboard)) == [
        ("Anker", "registered", None),
        ("Boje", "registered", None),
        ("Hafenstadt", "registered", None),
    ]


def test_something_has_not_ended_only_while_one_is_waiting_or_under_way(
    dashboard: TestClient, network: Pages, model: ScriptedModel
) -> None:
    """What the Sources page goes by to ask for itself again."""

    def still_going() -> bool:
        return any(not each["ended"] for each in opened(dashboard))

    from_inside: list[bool] = []
    network.when_fetched = lambda url: from_inside.append(still_going())
    assert not still_going()

    hand_in(dashboard, HOSTS["Anker"], label="Anker")
    assert still_going()

    # Anker is explored, from inside which it is under way, and the bakery still waits.
    refuse_the_bakery(dashboard, network, model)
    assert from_inside == [True]
    assert still_going()
    run_next_registration(dashboard)

    # Two refused ones are left to read, and an idle page stays idle.
    assert len(opened(dashboard)) == 2
    assert not still_going()


def test_asking_for_the_sources_page_does_not_by_itself_count_as_seen(
    dashboard: TestClient, network: Pages
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    hand_in(dashboard, POSTING.format(101), label="Hafenstadt")
    hand_in(dashboard, HOSTS["Anker"], label="Anker")
    run_next_registration(dashboard)

    # Turn after turn with perhaps nobody looking, because the second is still waiting.
    for _ in range(3):
        assert standing(registrations_on(dashboard)) == [
            ("Hafenstadt", "registered", None),
            ("Anker", "waiting", 0),
        ]
        assert marker_on(dashboard) == TO_BE_KNOWN

    # The user comes to look: shown once more, and gone after that.
    assert standing(opened(dashboard))[0] == ("Hafenstadt", "registered", None)
    assert standing(opened(dashboard)) == [("Anker", "waiting", 0)]


# What the Sources tab is marked with: that there is something to know about a Registration, or
# something to read.
TO_BE_KNOWN = {"to_be_read": False}
TO_BE_READ = {"to_be_read": True}


def marker_on(dashboard: TestClient) -> Answer | None:
    """The marker the Sources tab carries on every page."""
    marker: Answer | None = look(dashboard, "/api/shell")["sources_marker"]
    return marker


def test_with_a_registration_waiting_or_under_way_the_sources_tab_is_marked(
    dashboard: TestClient, network: Pages
) -> None:
    under_way: list[Answer | None] = []
    network.when_fetched = lambda url: under_way.append(marker_on(dashboard))
    hand_in(dashboard, HOSTS["Anker"], label="Anker")

    assert marker_on(dashboard) == TO_BE_KNOWN
    # Seeing one that has not ended does not take the marker away.
    opened(dashboard)
    assert marker_on(dashboard) == TO_BE_KNOWN

    run_next_registration(dashboard)
    assert under_way == [TO_BE_KNOWN]


def test_one_registered_and_not_yet_seen_marks_the_tab_until_the_sources_page_is_shown(
    dashboard: TestClient, network: Pages
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    hand_in(dashboard, POSTING.format(101), label="Hafenstadt")
    run_next_registration(dashboard)

    for area in ("applications", "proposals", "documents"):
        look(dashboard, f"/api/{area}")
        assert marker_on(dashboard) == TO_BE_KNOWN

    # The page that shows it to the user is the one that says so: the tab has nothing to add.
    assert standing(opened(dashboard)) == [("Hafenstadt", "registered", None)]
    assert marker_on(dashboard) is None


def test_a_refusal_not_cleared_marks_the_tab_as_something_to_read_whatever_else_is_going_on(
    dashboard: TestClient, network: Pages, model: ScriptedModel
) -> None:
    refuse_the_bakery(dashboard, network, model)
    under_way: list[Answer | None] = []
    network.when_fetched = lambda url: under_way.append(marker_on(dashboard))

    assert marker_on(dashboard) == TO_BE_READ
    opened(dashboard)
    assert marker_on(dashboard) == TO_BE_READ

    hand_in(dashboard, HOSTS["Anker"], label="Anker")
    assert marker_on(dashboard) == TO_BE_READ
    run_next_registration(dashboard)
    assert under_way == [TO_BE_READ]


def test_a_source_that_could_not_be_committed_marks_the_tab_until_the_last_is_cleared(
    dashboard: TestClient, network: Pages, model: ScriptedModel, committer: RememberedCommits
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    committer.commit_failure = "the index is locked"
    hand_in(dashboard, POSTING.format(101), label="Hafenstadt")
    run_next_registration(dashboard)
    assert marker_on(dashboard) == TO_BE_READ
    refuse_the_bakery(dashboard, network, model)

    # Seeing it is not clearing it: there is still something to read.
    hafenstadt, bakery = opened(dashboard)
    assert marker_on(dashboard) == TO_BE_READ
    clear(dashboard, bakery)
    assert marker_on(dashboard) == TO_BE_READ

    clear(dashboard, hafenstadt)

    assert marker_on(dashboard) is None


def test_with_no_registrations_the_sources_tab_is_not_marked(dashboard: TestClient) -> None:
    assert registrations_on(dashboard) == []
    assert marker_on(dashboard) is None
