"""An answer about a Letter that never came, a sitting that outlives the service, and what tells
a page whether an answer is still to come.

Every Application, Brief and answer here is invented.
"""

from pathlib import Path

import pytest
import yaml
from starlette.applications import Starlette
from starlette.testclient import TestClient

from conftest import (
    Answer,
    Pages,
    RememberedCommits,
    ScriptedModel,
    SettableClock,
    WriteApplication,
    do,
    fetch_next_answer,
    look,
    refused,
)
from jobs.web import create_app
from test_letter_revision import (
    ANSWER,
    ANSWERED,
    ASKED,
    BODY,
    FIRST,
    FOLDER,
    PAGE,
    RECORD,
    accept,
    ask_for_a_first_version,
    conversation_path,
    difference_on,
    letter_path,
    said_on,
    write_brief,
)
from test_registrations import marker_on

OTHER_FOLDER = "anker/2026-09-02-naval-architect"
OTHER_BARE = "company: Anker\nrole: Naval Architect\ndate: 2026-09-02\nstatus: todo\n"
OTHER_RECORD = OTHER_BARE + "notes: I want to draw hulls.\n"
OTHER_PAGE = f"/api/applications/{OTHER_FOLDER}"


def send_again(dashboard: TestClient) -> Answer:
    """Send the message that got no answer once more, and give back the page as it stands
    then."""
    assert look(dashboard, PAGE)["letter"]["unanswered"]
    return do(dashboard, f"{PAGE}/letter/again")


def kept(data_dir: Path) -> list[dict[str, str]]:
    """The messages the Conversation file holds."""
    messages: list[dict[str, str]] = yaml.safe_load(
        conversation_path(data_dir).read_text(encoding="utf-8")
    )["messages"]
    return messages


def test_a_model_that_is_unavailable_leaves_the_message_unanswered_with_the_reason(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    ask_for_a_first_version(dashboard)

    fetch_next_answer(dashboard)

    page = look(dashboard, PAGE)
    assert said_on(page) == [ASKED]
    assert page["letter"]["unanswered"]
    assert page["letter"]["reason"] == "no model is available"


def test_an_answer_that_cannot_be_read_leaves_the_message_unanswered_with_the_reason(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    model.answers.append(f"Here it is.\n\n<letter>\n{BODY}\n")
    ask_for_a_first_version(dashboard)

    fetch_next_answer(dashboard)

    page = look(dashboard, PAGE)
    assert page["letter"]["unanswered"]
    assert page["letter"]["reason"] == (
        "the answer does not hold one body between its two marker lines"
    )


def test_the_reason_for_a_failure_is_not_in_the_conversation_file(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    ask_for_a_first_version(dashboard)
    asked = conversation_path(data_dir).read_text(encoding="utf-8")

    fetch_next_answer(dashboard)

    # Nothing is recorded about the attempt: the file is as it was when the message went in.
    assert conversation_path(data_dir).read_text(encoding="utf-8") == asked
    assert "no model is available" not in asked


def test_sending_again_asks_with_the_same_message_and_its_answer_makes_it_answered(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    committer: RememberedCommits,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)

    sent = send_again(dashboard)

    # Taken on like the first time: under way, the reason gone, and no model asked in the request.
    assert sent["letter"]["under_way"]
    assert not sent["letter"]["unanswered"]
    assert sent["letter"]["reason"] is None
    assert len(model.asked) == 1

    model.answers.append(ANSWER)
    fetch_next_answer(dashboard)

    assert model.asked[1] == model.asked[0]
    page = look(dashboard, PAGE)
    assert said_on(page) == [ASKED, ANSWERED]
    assert not page["letter"]["unanswered"]
    assert difference_on(page) == FIRST
    # The message once, as it was, and its answer after it.
    assert [each["from"] for each in kept(data_dir)] == ["applicant", "model"]
    # Committed with its answer, and not before.
    assert [each.paths for each in committer.commits] == [[conversation_path(data_dir)]]


def test_an_answer_is_under_way_until_it_has_come(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)

    asked = ask_for_a_first_version(dashboard)

    assert asked["letter"]["under_way"]

    model.answers.append(ANSWER)
    fetch_next_answer(dashboard)

    assert not look(dashboard, PAGE)["letter"]["under_way"]


def test_a_message_that_was_answered_or_is_under_way_cannot_be_sent_again(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)

    nothing_asked = refused(dashboard, f"{PAGE}/letter/again")
    ask_for_a_first_version(dashboard)
    under_way = refused(dashboard, f"{PAGE}/letter/again")
    model.answers.append(ANSWER)
    fetch_next_answer(dashboard)
    answered = refused(dashboard, f"{PAGE}/letter/again")
    fetch_next_answer(dashboard)

    assert "no message without an answer" in nothing_asked
    assert "already under way" in under_way
    assert "no message without an answer" in answered
    assert len(model.asked) == 1
    assert [each["from"] for each in kept(data_dir)] == ["applicant", "model"]


def test_sending_again_in_a_folder_that_names_no_application_is_not_found(
    dashboard: TestClient,
) -> None:
    refused(dashboard, "/api/applications/tuhh/2026-09-01-gone/letter/again", 404)


@pytest.fixture
def new_app(
    data_dir: Path,
    clock: SettableClock,
    network: Pages,
    committer: RememberedCommits,
    model: ScriptedModel,
) -> Starlette:
    """The service started again on the same data directory: nothing it kept in memory is left."""
    return create_app(
        data_dir=data_dir,
        clock=clock,
        network=network,
        committer=committer,
        model=model,
        sleep=lambda seconds: None,
    )


def test_a_message_under_way_when_the_service_restarts_is_unanswered_without_a_reason(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    new_app: Starlette,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    ask_for_a_first_version(dashboard)
    restarted = TestClient(new_app)

    page = look(restarted, PAGE)

    assert said_on(page) == [ASKED]
    assert not page["letter"]["under_way"]
    assert page["letter"]["unanswered"]
    assert page["letter"]["reason"] is None
    # Nothing fetches what the service that is gone had taken on.
    fetch_next_answer(restarted)
    assert model.asked == []

    model.answers.append(ANSWER)
    send_again(restarted)
    fetch_next_answer(restarted)

    assert said_on(look(restarted, PAGE)) == [ASKED, ANSWERED]


def test_a_reason_does_not_outlive_the_service(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    new_app: Starlette,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)
    assert look(dashboard, PAGE)["letter"]["reason"] == "no model is available"

    page = look(TestClient(new_app), PAGE)

    assert page["letter"]["unanswered"]
    assert page["letter"]["reason"] is None


def test_a_waiting_revision_shows_with_its_difference_after_a_restart_and_can_be_accepted(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    new_app: Starlette,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    model.answers.append(ANSWER)
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)
    before = look(dashboard, PAGE)
    restarted = TestClient(new_app)

    page = look(restarted, PAGE)

    assert said_on(page) == [ASKED, ANSWERED]
    assert not page["letter"]["unanswered"]
    assert difference_on(page) == difference_on(before) == FIRST
    assert not letter_path(data_dir).exists()

    accept(restarted)

    assert letter_path(data_dir).read_text(encoding="utf-8") == BODY + "\n"


def test_two_messages_for_two_letters_are_answered_in_the_order_sent_one_at_a_time(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_application(OTHER_FOLDER, OTHER_BARE + "notes: Mention the Kiel yard.\n")
    write_brief(data_dir)
    # The one whose folder sorts last is asked first, so the order is the order asked.
    do(dashboard, f"{OTHER_PAGE}/letter/ask")
    do(dashboard, f"{PAGE}/letter/ask")
    model.answers += ["For Anker.\n\n<letter>\nAhoy.\n</letter>\n", ANSWER]

    fetch_next_answer(dashboard)

    assert len(model.asked) == 1
    assert "Mention the Kiel yard." in model.asked[0]
    assert said_on(look(dashboard, OTHER_PAGE)) == [ASKED, ("model", "For Anker.")]
    assert look(dashboard, PAGE)["letter"]["under_way"]

    fetch_next_answer(dashboard)

    assert len(model.asked) == 2
    assert "Mention the Kiel yard." not in model.asked[1]
    assert said_on(look(dashboard, PAGE)) == [ASKED, ANSWERED]


def test_a_message_sent_again_takes_its_turn_behind_what_was_asked_before_it(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_application(OTHER_FOLDER, OTHER_RECORD)
    write_brief(data_dir)
    do(dashboard, f"{PAGE}/letter/ask")
    fetch_next_answer(dashboard)
    do(dashboard, f"{OTHER_PAGE}/letter/ask")
    send_again(dashboard)
    model.answers += ["For Anker.\n\n<letter>\nAhoy.\n</letter>\n", ANSWER]

    fetch_next_answer(dashboard)

    assert said_on(look(dashboard, OTHER_PAGE)) == [ASKED, ("model", "For Anker.")]
    assert look(dashboard, PAGE)["letter"]["under_way"]


def test_the_tabs_show_nothing_about_answers(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    before = look(dashboard, "/api/shell")
    ask_for_a_first_version(dashboard)

    # One under way, and then one that never came.
    for _ in range(2):
        assert marker_on(dashboard) is None
        assert look(dashboard, "/api/shell") == before
        fetch_next_answer(dashboard)


def test_an_answer_that_waits_behind_another_letters_is_under_way_and_that_one_no_longer(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_application(OTHER_FOLDER, OTHER_RECORD)
    write_brief(data_dir)
    # A page asks for its own state again for as long as this says so.
    assert not look(dashboard, PAGE)["letter"]["under_way"]

    # Waiting behind another Letter's, and then under way.
    do(dashboard, f"{OTHER_PAGE}/letter/ask")
    assert ask_for_a_first_version(dashboard)["letter"]["under_way"]
    fetch_next_answer(dashboard)
    assert look(dashboard, PAGE)["letter"]["under_way"]
    # The other Letter's page has nothing left to wait for: its answer never came.
    assert not look(dashboard, OTHER_PAGE)["letter"]["under_way"]

    model.answers.append(ANSWER)
    fetch_next_answer(dashboard)

    assert not look(dashboard, PAGE)["letter"]["under_way"]
