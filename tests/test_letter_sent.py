"""A Letter that was sent: once its Application is no longer `todo` it can be read and not
changed, by no request, until the Application is set back.

Every Application, Brief, body and answer here is invented.
"""

from pathlib import Path

import pytest
from starlette.testclient import TestClient

from conftest import (
    PDF,
    Answer,
    RememberedCommits,
    ScriptedModel,
    WriteApplication,
    do,
    fetch_next_answer,
    look,
    refused,
)
from jobs.applications import Status
from test_letter_answers import send_again
from test_letter_revision import (
    ANSWER,
    BODY,
    FOLDER,
    PAGE,
    RECORD,
    accept,
    ask_for_a_first_version,
    conversation_path,
    difference_on,
    letter_path,
    write_brief,
)
from test_letter_steering import REVISED, SHORTER, a_first_revision_waits, say

# Every Status an Application has left `todo` for.
LEFT = [each.value for each in Status if each is not Status.TODO]

# Everything that would change a Letter or ask a model about it, as a stranger to the page would
# send it.
REQUESTS: dict[str, dict[str, str]] = {
    "ask": {},
    "say": {"message": "Make it shorter."},
    "again": {},
    "accept": {},
    "reject": {},
    "edit": {"body": "Something else entirely."},
}


def set_status(dashboard: TestClient, status: str) -> None:
    do(dashboard, f"{PAGE}/status", status=status)


def read_only(status: str) -> str:
    """Why a Letter is no longer changed once its Application is in `status`."""
    return (
        f"This Application is {Status(status).label}, so its Letter can be read and no longer "
        "changed. Set it back to To do to revise the Letter."
    )


def outcomes_in(page: Answer) -> list[str | None]:
    """What became of the Revision each message carried, message for message."""
    return [message["revision"] for message in page["letter"]["messages"]]


def everything_in(data_dir: Path) -> dict[Path, bytes]:
    """Every file in the data directory with what it holds."""
    return {path: path.read_bytes() for path in sorted(data_dir.rglob("*")) if path.is_file()}


def a_letter_was_accepted(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication, model: ScriptedModel
) -> None:
    a_first_revision_waits(dashboard, data_dir, write_application, model)
    accept(dashboard)


@pytest.mark.parametrize("status", LEFT)
def test_a_letter_that_was_sent_is_shown_with_its_conversation_and_nothing_to_change_it(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    status: str,
) -> None:
    a_letter_was_accepted(dashboard, data_dir, write_application, model)

    set_status(dashboard, status)

    page = look(dashboard, PAGE)
    assert page["letter"]["letter"] == BODY
    assert dashboard.get(f"{PAGE}/letter.pdf").content == PDF
    answer = page["letter"]["messages"][-1]
    assert answer["text"] == "Here is a first version. I left out the salary."
    assert answer["revision"] == "accepted"
    assert page["letter"]["read_only"] == read_only(status)
    assert not page["letter"]["first_version_can_be_asked_for"]
    assert not page["letter"]["revision_waits"]
    assert not page["letter"]["unanswered"]


@pytest.mark.parametrize("status", LEFT)
def test_without_a_letter_a_first_version_cannot_be_asked_for_once_the_status_changed(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication, status: str
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    before = look(dashboard, PAGE)
    assert before["letter"]["first_version_can_be_asked_for"]
    assert before["letter"]["read_only"] is None

    set_status(dashboard, status)

    page = look(dashboard, PAGE)
    assert page["letter"]["letter"] == ""
    assert not page["letter"]["first_version_can_be_asked_for"]
    assert page["letter"]["read_only"] == read_only(status)


@pytest.mark.parametrize("request_name", REQUESTS)
def test_every_request_to_change_a_sent_letter_is_refused_and_says_why(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    committer: RememberedCommits,
    request_name: str,
) -> None:
    # Each request in the one state in which it is carried out while `todo`, so that the Status
    # alone is what refuses it.
    if request_name == "ask":
        write_application(FOLDER, RECORD)
        write_brief(data_dir)
    elif request_name == "again":
        write_application(FOLDER, RECORD)
        write_brief(data_dir)
        ask_for_a_first_version(dashboard)
        fetch_next_answer(dashboard)
        assert look(dashboard, PAGE)["letter"]["unanswered"]
    else:
        a_first_revision_waits(dashboard, data_dir, write_application, model)
    set_status(dashboard, "closed")
    before, commits, asked = everything_in(data_dir), len(committer.commits), len(model.asked)
    model.answers.append(REVISED)

    why = refused(dashboard, f"{PAGE}/letter/{request_name}", 422, **REQUESTS[request_name])

    # What was not done, and then why.
    assert why.startswith("Nothing was ")
    assert why.endswith(f". {read_only('closed')}")
    assert look(dashboard, PAGE)["letter"]["read_only"] == read_only("closed")
    fetch_next_answer(dashboard)
    assert len(model.asked) == asked
    assert everything_in(data_dir) == before
    assert len(committer.commits) == commits


def test_a_revision_waiting_when_the_status_changed_is_shown_and_cannot_be_decided(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    a_first_revision_waits(dashboard, data_dir, write_application, model)
    waiting = difference_on(look(dashboard, PAGE))
    assert waiting is not None

    set_status(dashboard, "waiting")

    page = look(dashboard, PAGE)
    assert difference_on(page) == waiting
    assert outcomes_in(page) == [None, "waiting"]
    # Both together are what says that it stays undecided.
    assert page["letter"]["revision_waits"]
    assert page["letter"]["read_only"] == read_only("waiting")
    # Its preview is a way to read it, and changes nothing.
    assert dashboard.get(f"{PAGE}/letter/revision.pdf").content == PDF
    assert not letter_path(data_dir).exists()


def test_notes_and_the_address_of_a_sent_letter_can_still_be_saved(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    a_letter_was_accepted(dashboard, data_dir, write_application, model)
    set_status(dashboard, "interview")

    saved = dashboard.post(
        PAGE, json={"notes": "They called on Monday.", "address": "Am Beispielkai 7"}
    )

    assert saved.status_code == 200
    assert saved.json()["notes"] == "They called on Monday."
    assert saved.json()["address"] == "Am Beispielkai 7"


def test_back_at_todo_the_letter_can_be_revised_as_before(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    a_letter_was_accepted(dashboard, data_dir, write_application, model)
    set_status(dashboard, "waiting")

    set_status(dashboard, "todo")

    model.answers.append(REVISED)
    say(dashboard, "Make it shorter.")
    fetch_next_answer(dashboard)
    page = look(dashboard, PAGE)
    assert difference_on(page) is not None
    assert page["letter"]["read_only"] is None
    accept(dashboard)
    assert letter_path(data_dir).read_text(encoding="utf-8") == SHORTER + "\n"


def test_a_revision_that_waited_through_a_change_of_status_can_be_decided_back_at_todo(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    a_first_revision_waits(dashboard, data_dir, write_application, model)
    set_status(dashboard, "waiting")

    set_status(dashboard, "todo")

    accept(dashboard)
    assert letter_path(data_dir).read_text(encoding="utf-8") == BODY + "\n"


def test_an_answer_asked_for_before_the_status_changed_is_not_fetched(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    ask_for_a_first_version(dashboard)
    set_status(dashboard, "waiting")
    model.answers.append(ANSWER)
    before = conversation_path(data_dir).read_bytes()

    fetch_next_answer(dashboard)

    assert model.asked == []
    assert conversation_path(data_dir).read_bytes() == before
    page = look(dashboard, PAGE)
    assert page["letter"]["unanswered"]
    assert page["letter"]["reason"] == (
        "the Application was Waiting when its turn came, so no model was asked"
    )
    assert page["letter"]["read_only"] == read_only("waiting")
    # The message is still there to be sent again once the Letter can be revised.
    set_status(dashboard, "todo")
    send_again(dashboard)
    fetch_next_answer(dashboard)
    assert difference_on(look(dashboard, PAGE)) is not None


def test_an_answer_that_comes_after_the_status_changed_is_not_kept(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    committer: RememberedCommits,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    a_first_revision_waits(dashboard, data_dir, write_application, model)
    waiting = difference_on(look(dashboard, PAGE))
    say(dashboard, "Make it shorter.")
    model.answers.append(REVISED)
    ask = model.ask

    def sent_meanwhile(prompt: str) -> str:
        set_status(dashboard, "waiting")
        return ask(prompt)

    monkeypatch.setattr(model, "ask", sent_meanwhile)
    before, commits = conversation_path(data_dir).read_bytes(), len(committer.commits)

    fetch_next_answer(dashboard)

    assert conversation_path(data_dir).read_bytes() == before
    # The change of Status is the one commit since.
    assert [each.message for each in committer.commits[commits:]] == [
        f"Change Status of {FOLDER} from todo to waiting"
    ]
    page = look(dashboard, PAGE)
    # The Revision that waited is the one that still does.
    assert difference_on(page) == waiting
    assert page["letter"]["reason"] == (
        "the Application was Waiting when the answer came, which was not kept"
    )


def test_an_empty_message_about_a_sent_letter_is_refused_for_the_status(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    a_letter_was_accepted(dashboard, data_dir, write_application, model)
    set_status(dashboard, "waiting")

    why = refused(dashboard, f"{PAGE}/letter/say", message=" ")

    assert why == f"Nothing was asked. {read_only('waiting')}"
