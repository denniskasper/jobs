"""A first Revision of a Letter: asked for from the Application's page, fetched in the
background, shown as a difference, and written to the Letter when accepted.

Every Application, Posting, Brief, Notes and answer here is invented.
"""

from pathlib import Path
from typing import Any

import yaml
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

FOLDER = "tuhh/2026-09-01-research-engineer"
# An Application with nothing written down about it, and the one most tests ask about: it holds
# no Posting, and a first version is asked for only where there are Notes then.
BARE = "company: TUHH\nrole: Research Engineer\ndate: 2026-09-01\nstatus: todo\n"
RECORD = BARE + "notes: I want to work on test rigs.\n"
PAGE = f"/api/applications/{FOLDER}"

BRIEF = "I write plainly and in the first person. I never claim to have led a team."

BODY = (
    "**Application as Research Engineer**\n\n"
    "Dear Dr. Musterfrau,\n\n"
    "towing tanks are where I learned to measure before I believe.\n\n"
    "Kind regards"
)
# The paragraphs of that body, set as they will read in the Letter.
FIRST = [
    "<strong>Application as Research Engineer</strong>",
    "Dear Dr. Musterfrau,",
    "towing tanks are where I learned to measure before I believe.",
    "Kind regards",
]
ANSWER = f"Here is a first version. I left out the salary.\n\n<letter>\n{BODY}\n</letter>\n"

# What asking for a first version and that answer put into the Conversation.
ASKED = ("applicant", "A first version was asked for.")
ANSWERED = ("model", "Here is a first version. I left out the salary.")


def write_brief(data_dir: Path, text: str = BRIEF) -> None:
    """Place the Brief in the data directory, as the applicant does: by hand."""
    (data_dir / "brief.md").write_text(text, encoding="utf-8")


def ask_for_a_first_version(dashboard: TestClient) -> Answer:
    """Ask for a first version where the page offers it, and give back the page as it stands
    then."""
    assert look(dashboard, PAGE)["letter"]["first_version_can_be_asked_for"]
    return do(dashboard, f"{PAGE}/letter/ask")


def accept(dashboard: TestClient) -> Answer:
    """Accept the Revision the page shows, and give back the page as it stands then."""
    assert difference_on(look(dashboard, PAGE)) is not None
    return do(dashboard, f"{PAGE}/letter/accept")


def difference_on(page: Answer) -> list[Any] | None:
    """What a page shows of the Revision that waits, paragraph for paragraph: a first version as
    it will read, and any other as the spans that were added, were removed and stayed. None when
    nothing waits."""
    letter = page["letter"]
    shown: list[Any] | None = (
        letter["first_version"] if letter["difference"] is None else letter["difference"]
    )
    assert letter["revision_waits"] is (shown is not None)
    return shown


def spans(*paragraph: tuple[str, str]) -> list[dict[str, str]]:
    """A paragraph of a difference: what became of each run of words, and the words."""
    return [{"change": change, "text": text} for change, text in paragraph]


def said_on(page: Answer) -> list[tuple[str, str]]:
    """The Conversation a page shows, in order: who each message is from, and its words."""
    return [(each["author"], each["text"]) for each in page["letter"]["messages"]]


def letter_path(data_dir: Path) -> Path:
    return data_dir / "applications" / FOLDER / "letter.md"


def conversation_path(data_dir: Path) -> Path:
    return data_dir / "applications" / FOLDER / "conversation.yaml"


def test_without_a_brief_asking_is_refused_and_the_page_says_what_to_write(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)

    why = refused(dashboard, f"{PAGE}/letter/ask")

    assert "There is no Brief" in why
    assert "brief.md" in why
    fetch_next_answer(dashboard)
    assert model.asked == []
    assert not conversation_path(data_dir).exists()
    # Nothing was asked, so it can be once the Brief is written.
    assert look(dashboard, PAGE)["letter"]["first_version_can_be_asked_for"]


def test_a_brief_with_nothing_in_it_is_no_brief(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir, " \n")

    why = refused(dashboard, f"{PAGE}/letter/ask")

    assert "There is no Brief" in why


def test_asking_shows_the_request_as_under_way_and_asks_the_model_nothing_yet(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    committer: RememberedCommits,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    model.answers.append(ANSWER)

    asked = ask_for_a_first_version(dashboard)

    assert model.asked == []
    assert asked["letter"]["under_way"]
    assert said_on(asked) == [ASKED]
    assert not asked["letter"]["first_version_can_be_asked_for"]
    assert not letter_path(data_dir).exists()
    assert committer.commits == []


def test_a_first_version_cannot_be_asked_for_twice(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    model.answers += [ANSWER, ANSWER]
    ask_for_a_first_version(dashboard)

    why = refused(dashboard, f"{PAGE}/letter/ask")

    assert "already been asked for" in why
    fetch_next_answer(dashboard)
    fetch_next_answer(dashboard)
    assert len(model.asked) == 1


def test_the_prompt_carries_the_brief_the_notes_and_the_posting(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, BARE + "notes: Mention the towing tank in Hafenstadt.\n")
    (data_dir / "applications" / FOLDER / "posting.yaml").write_text(
        "company: TUHH\nrole: Research Engineer\nlocation: Hafenstadt\n"
        "description: You build test rigs for towing tanks.\n",
        encoding="utf-8",
    )
    write_brief(data_dir)
    model.answers.append(ANSWER)
    ask_for_a_first_version(dashboard)

    fetch_next_answer(dashboard)

    (prompt,) = model.asked
    assert BRIEF in prompt
    assert "Mention the towing tank in Hafenstadt." in prompt
    assert "You build test rigs for towing tanks." in prompt
    assert "Research Engineer" in prompt


def test_the_prompt_holds_the_letter_to_one_page(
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

    (prompt,) = model.asked
    assert "fits on one A4 page" in prompt
    assert "250 words" in prompt


def test_the_prompt_has_the_applicant_called_du_and_the_employer_not(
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

    (prompt,) = model.asked
    assert "calls the applicant du, never Sie" in prompt
    assert "the Letter addresses the employer as formally" in prompt


def test_the_prompt_carries_neither_the_employers_address_nor_a_date(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    clock: SettableClock,
) -> None:
    write_application(
        FOLDER, BARE + "address: |-\n  Am Beispielkai 7\n  21073 Hafenstadt\nnotes: Be brief.\n"
    )
    (data_dir / "applications" / FOLDER / "posting.yaml").write_text(
        "company: TUHH\nrole: Research Engineer\ndeadline: 2026-10-15\nposted: 2026-08-20\n"
        "description: You build test rigs.\n",
        encoding="utf-8",
    )
    write_brief(data_dir)
    model.answers.append(ANSWER)
    ask_for_a_first_version(dashboard)

    fetch_next_answer(dashboard)

    (prompt,) = model.asked
    assert "Beispielkai" not in prompt
    assert "21073" not in prompt
    assert str(clock.now.year) not in prompt


def test_an_answer_shows_its_message_and_its_body_as_a_difference_against_nothing(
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

    page = look(dashboard, PAGE)
    assert said_on(page) == [ASKED, ANSWERED]
    assert not page["letter"]["under_way"]
    assert difference_on(page) == FIRST
    # The delimiters are the code's, and never the reader's.
    assert "<letter>" not in dashboard.get(PAGE).text
    assert not letter_path(data_dir).exists()
    assert [commit.paths for commit in committer.commits] == [[conversation_path(data_dir)]]
    assert BODY in yaml.safe_load(conversation_path(data_dir).read_text(encoding="utf-8")).values()


def test_a_first_version_reads_as_the_letter_it_would_make_with_nothing_marked(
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

    page = look(dashboard, PAGE)

    # Everything in it is new, so marking it says nothing: it is set as it will read.
    assert page["letter"]["difference"] is None
    assert page["letter"]["first_version"] == FIRST
    # And it is no Letter until it is accepted.
    assert page["letter"]["revision_waits"]
    assert page["letter"]["letter"] == ""


def test_a_models_message_reads_as_the_markdown_it_was_written_in(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    model.answers.append(
        "What I did:\n\n- **The hook**: test rigs.\n- <b>No markup</b> runs.\n\n"
        f"<letter>\n{BODY}\n</letter>\n"
    )
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)

    asked, answered = look(dashboard, PAGE)["letter"]["messages"]

    assert answered["html"] == (
        "<p>What I did:</p>\n<ul>\n<li><strong>The hook</strong>: test rigs.</li>\n"
        "<li>&lt;b&gt;No markup&lt;/b&gt; runs.</li>\n</ul>\n"
    )
    # What the applicant wrote is no Markdown.
    assert asked["html"] is None


def test_accepting_writes_the_letter_and_commits_it_with_the_conversation(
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

    accepted = accept(dashboard)

    assert letter_path(data_dir).read_text(encoding="utf-8") == BODY + "\n"
    assert [sorted(commit.paths) for commit in committer.commits[1:]] == [
        [conversation_path(data_dir), letter_path(data_dir)]
    ]
    # The Conversation keeps what became of the Revision, and no longer its text.
    kept = conversation_path(data_dir).read_text(encoding="utf-8")
    assert "towing tanks are where" not in kept
    assert "accepted" in kept
    assert "Here is a first version." in kept
    assert difference_on(accepted) is None
    assert accepted["letter"]["letter"] == BODY
    assert accepted["letter"]["messages"][-1]["revision"] == "accepted"
    assert not accepted["letter"]["first_version_can_be_asked_for"]


def test_accepting_when_no_revision_waits_is_refused_and_writes_nothing(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    committer: RememberedCommits,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)

    why = refused(dashboard, f"{PAGE}/letter/accept")

    assert "No Revision is waiting" in why
    assert not letter_path(data_dir).exists()
    assert committer.commits == []


def test_an_accepted_letter_that_could_not_be_committed_says_so_and_is_written(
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
    committer.commit_failure = "the disk is full"

    why = refused(dashboard, f"{PAGE}/letter/accept", 500)

    assert "could not be committed: the disk is full" in why
    assert letter_path(data_dir).read_text(encoding="utf-8") == BODY + "\n"


def test_a_difference_is_at_word_level_within_the_paragraphs_of_the_letter_as_it_stands(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    letter_path(data_dir).write_text(
        "Dear Dr. Musterfrau,\n\nI build test rigs for towing tanks.\n\nI like boats.\n\n"
        "Kind regards\n",
        encoding="utf-8",
    )
    conversation_path(data_dir).write_text(
        "messages:\n"
        "- from: applicant\n  text: Say more about the rigs.\n"
        "- from: model\n  text: Done.\n  revision: waiting\n"
        "waiting: |-\n"
        "  Dear Dr. Musterfrau,\n\n"
        "  I build and calibrate test rigs for wave tanks.\n\n"
        "  Kind regards\n\n"
        "  P.S. I sail.\n",
        encoding="utf-8",
    )

    page = look(dashboard, PAGE)

    assert difference_on(page) == [
        spans(("same", "Dear Dr. Musterfrau,")),
        spans(
            ("same", "I build "),
            ("added", "and calibrate "),
            ("same", "test rigs for "),
            ("removed", "towing "),
            ("added", "wave "),
            ("same", "tanks."),
        ),
        spans(("removed", "I like boats.")),
        spans(("same", "Kind regards")),
        spans(("added", "P.S. I sail.")),
    ]


def test_a_model_that_cannot_be_asked_leaves_the_request_without_an_answer(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    committer: RememberedCommits,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    ask_for_a_first_version(dashboard)

    fetch_next_answer(dashboard)

    page = look(dashboard, PAGE)
    assert not page["letter"]["under_way"]
    assert page["letter"]["unanswered"]
    assert difference_on(page) is None
    assert not letter_path(data_dir).exists()
    assert committer.commits == []


def test_an_answer_whose_body_cannot_be_told_from_its_message_proposes_nothing(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    committer: RememberedCommits,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    model.answers.append(f"Here it is.\n\n<letter>\n{BODY}\n")
    ask_for_a_first_version(dashboard)

    fetch_next_answer(dashboard)

    page = look(dashboard, PAGE)
    assert difference_on(page) is None
    assert said_on(page) == [ASKED]
    assert committer.commits == []


def test_a_conversation_that_cannot_be_read_says_why_and_the_page_still_opens(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    conversation_path(data_dir).write_text("messages: [unclosed\n", encoding="utf-8")

    page = look(dashboard, PAGE)
    why = refused(dashboard, f"{PAGE}/letter/ask")

    assert "not valid YAML" in page["letter"]["problem"]
    assert not page["letter"]["first_version_can_be_asked_for"]
    assert "not valid YAML" in why
    assert conversation_path(data_dir).read_text(encoding="utf-8") == "messages: [unclosed\n"


def test_asking_about_a_folder_that_names_no_application_is_not_found(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)

    for action in ("ask", "accept"):
        refused(dashboard, f"/api/applications/tuhh/2026-09-01-gone/letter/{action}", 404)
    assert not (data_dir / "applications" / "tuhh" / "2026-09-01-gone").exists()


def test_with_a_runner_the_answer_is_fetched_without_being_asked_for(
    data_dir: Path,
    clock: SettableClock,
    network: Pages,
    committer: RememberedCommits,
    model: ScriptedModel,
    write_application: WriteApplication,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    model.answers.append(ANSWER)
    dashboard = TestClient(
        create_app(
            data_dir=data_dir,
            clock=clock,
            network=network,
            committer=committer,
            model=model,
            sleep=lambda seconds: None,
            # Handed the work, this one does it on the spot.
            runner=lambda work: work(),
        )
    )

    asked = ask_for_a_first_version(dashboard)

    assert len(model.asked) == 1
    assert difference_on(asked) is not None
