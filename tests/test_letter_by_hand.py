"""A Letter edited by hand: its body changed on the Application's page, written and committed at
once, noted in the Conversation, and the end of a Revision that waited.

Every Application, Brief, body and answer here is invented.
"""

from pathlib import Path

import pytest
from starlette.testclient import TestClient

from conftest import (
    Answer,
    RememberedCommits,
    ScriptedModel,
    WriteApplication,
    do,
    fetch_next_answer,
    look,
    refused,
)
from test_letter_revision import (
    ANSWER,
    ANSWERED,
    ASKED,
    BODY,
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

BY_HAND = "**Application as Research Engineer**\n\nDear Dr. Musterfrau,\n\nI measure.\n\nRegards"

# What a hand edit leaves in the Conversation.
NOTE = {
    "author": "applicant",
    "text": "The Letter was edited by hand.",
    "html": None,
    "revision": None,
    "note": True,
}
EDITED = ("applicant", "The Letter was edited by hand.")


def save_by_hand(dashboard: TestClient, body: str) -> Answer:
    """Save a body written by hand, and give back the page as it stands then."""
    # Its lines ended the way a form ends them, which is not how the Letter keeps them.
    return do(dashboard, f"{PAGE}/letter/edit", body=body.replace("\n", "\r\n"))


def test_a_letter_written_by_hand_alone_is_shown_and_is_one_commit(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    committer: RememberedCommits,
) -> None:
    write_application(FOLDER, RECORD)
    assert look(dashboard, PAGE)["letter"]["letter"] == ""

    saved = save_by_hand(dashboard, BY_HAND)

    assert letter_path(data_dir).read_text(encoding="utf-8") == BY_HAND + "\n"
    assert [sorted(commit.paths) for commit in committer.commits] == [
        [conversation_path(data_dir), letter_path(data_dir)]
    ]
    assert saved["letter"]["letter"] == BY_HAND
    # The user wrote it, so they have seen it: no difference, and nothing to accept.
    assert difference_on(saved) is None
    assert not saved["letter"]["revision_waits"]
    assert saved["letter"]["messages"] == [NOTE]
    # Nothing was asked of a model, and nothing is waiting for one.
    assert not saved["letter"]["unanswered"]
    assert not saved["letter"]["under_way"]
    fetch_next_answer(dashboard)
    assert model.asked == []


def test_a_revision_that_waits_is_not_the_letter_there_is_to_edit(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    model.answers.append(ANSWER)
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)
    assert look(dashboard, PAGE)["letter"]["letter"] == ""

    accepted = accept(dashboard)

    assert accepted["letter"]["letter"] == BODY


def test_saving_a_body_that_is_unchanged_writes_and_commits_nothing(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    committer: RememberedCommits,
) -> None:
    write_application(FOLDER, RECORD)
    save_by_hand(dashboard, "")
    assert not letter_path(data_dir).exists()
    assert not conversation_path(data_dir).exists()
    save_by_hand(dashboard, BY_HAND)
    kept = conversation_path(data_dir).read_text(encoding="utf-8")

    # The same words, with the empty lines a text box leaves around them.
    saved = save_by_hand(dashboard, f"\n{BY_HAND}\n\n")

    assert len(committer.commits) == 1
    assert letter_path(data_dir).read_text(encoding="utf-8") == BY_HAND + "\n"
    assert conversation_path(data_dir).read_text(encoding="utf-8") == kept
    assert saved["letter"]["messages"] == [NOTE]


def test_a_hand_edit_drops_a_waiting_revision_from_the_page_and_the_conversation_file(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    committer: RememberedCommits,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    model.answers.append(ANSWER)
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)
    assert difference_on(look(dashboard, PAGE)) is not None

    saved = save_by_hand(dashboard, BY_HAND)

    assert difference_on(saved) is None
    assert not saved["letter"]["revision_waits"]
    assert "towing tanks are where" not in str(saved)
    assert saved["letter"]["letter"] == BY_HAND
    kept = conversation_path(data_dir).read_text(encoding="utf-8")
    assert "towing tanks are where" not in kept
    assert "waiting" not in kept
    # What the model said about it stays, and so does what became of it.
    assert "Here is a first version." in kept
    assert [each["revision"] for each in saved["letter"]["messages"]] == [None, "dropped", None]
    assert [sorted(commit.paths) for commit in committer.commits[1:]] == [
        [conversation_path(data_dir), letter_path(data_dir)]
    ]
    # There is nothing left to accept.
    why = refused(dashboard, f"{PAGE}/letter/accept")
    assert why == "No Revision is waiting to be accepted."
    assert letter_path(data_dir).read_text(encoding="utf-8") == BY_HAND + "\n"


def test_the_next_prompt_carries_the_note_and_the_edited_letter(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    ask_for_a_first_version(dashboard)

    # Edited while the request waits for its turn: it is still the one to be answered.
    saved = save_by_hand(dashboard, BY_HAND)
    assert saved["letter"]["under_way"]
    model.answers.append(ANSWER)
    fetch_next_answer(dashboard)

    (prompt,) = model.asked
    assert "The Letter was edited by hand." in prompt
    assert "I measure." in prompt
    assert said_on(look(dashboard, PAGE)) == [ASKED, EDITED, ANSWERED]


def test_a_letter_emptied_by_hand_can_have_a_first_version_asked_for(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    written = save_by_hand(dashboard, BY_HAND)
    assert not written["letter"]["first_version_can_be_asked_for"]

    emptied = save_by_hand(dashboard, "")

    assert emptied["letter"]["letter"] == ""
    assert emptied["letter"]["first_version_can_be_asked_for"]
    asked = ask_for_a_first_version(dashboard)
    # The notes are still there, under what was asked after them.
    assert said_on(asked) == [EDITED, EDITED, ASKED]
    assert asked["letter"]["under_way"]


def test_a_hand_edit_that_could_not_be_committed_says_so_and_is_written(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    committer: RememberedCommits,
) -> None:
    write_application(FOLDER, RECORD)
    committer.commit_failure = "the disk is full"

    why = refused(dashboard, f"{PAGE}/letter/edit", 500, body=BY_HAND)

    assert "could not be committed: the disk is full" in why
    assert look(dashboard, PAGE)["letter"]["letter"] == BY_HAND
    assert letter_path(data_dir).read_text(encoding="utf-8") == BY_HAND + "\n"


def test_a_hand_edit_beside_a_conversation_that_cannot_be_read_is_refused(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    conversation_path(data_dir).write_text("messages: 7\n", encoding="utf-8")

    why = refused(dashboard, f"{PAGE}/letter/edit", body=BY_HAND)

    assert why.startswith(f"Nothing was written, fix the Letter of {FOLDER} by hand first: ")
    assert not letter_path(data_dir).exists()
    assert conversation_path(data_dir).read_text(encoding="utf-8") == "messages: 7\n"


def test_editing_by_hand_in_a_folder_that_names_no_application_is_not_found(
    dashboard: TestClient,
) -> None:
    refused(dashboard, f"{PAGE}/letter/edit", 404, body=BY_HAND)


def test_a_revision_made_while_the_letter_was_edited_by_hand_does_not_wait(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    ask_for_a_first_version(dashboard)

    def answer_while_the_letter_is_edited(prompt: str) -> str:
        save_by_hand(dashboard, BY_HAND)
        return ANSWER

    monkeypatch.setattr(model, "ask", answer_while_the_letter_is_edited)
    fetch_next_answer(dashboard)

    # The model wrote against a Letter that is no longer the one that stands.
    page = look(dashboard, PAGE)
    assert difference_on(page) is None
    assert not page["letter"]["revision_waits"]
    assert said_on(page)[-1] == ANSWERED
    assert page["letter"]["messages"][-1]["revision"] == "dropped"
    assert "towing tanks are where" not in conversation_path(data_dir).read_text(encoding="utf-8")
    assert letter_path(data_dir).read_text(encoding="utf-8") == BY_HAND + "\n"
