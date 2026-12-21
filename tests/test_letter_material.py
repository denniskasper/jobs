"""What a Letter is written from: the Brief, the resume and the example Letters the applicant
placed in the data directory, and the Notes where an Application holds no Posting.

Every Application, Posting, Brief, resume, example and answer here is invented.
"""

from pathlib import Path

from starlette.testclient import TestClient

from conftest import (
    RememberedCommits,
    ScriptedModel,
    WriteApplication,
    fetch_next_answer,
    look,
    refused,
)
from test_letter_revision import (
    ANSWER,
    BARE,
    FOLDER,
    PAGE,
    RECORD,
    ask_for_a_first_version,
    conversation_path,
    difference_on,
    write_brief,
)

RESUME = "# Erika Musterfrau\n\n- 2019 to 2024: test engineer at Beispielwerft, Hafenstadt\n"

# What the page says of either that is not there.
NO_RESUME = (
    "There is no resume.md in the data directory, so the model is asked without your resume."
)
NO_EXAMPLES = (
    "There are no example Letters as Markdown in examples/ in the data directory, so the model is "
    "asked without any of yours to write like."
)


def write_resume(data_dir: Path, text: str = RESUME) -> None:
    """Place the resume in the data directory, as the applicant does: by hand."""
    (data_dir / "resume.md").write_text(text, encoding="utf-8")


def write_posting(data_dir: Path) -> None:
    (data_dir / "applications" / FOLDER / "posting.yaml").write_text(
        "company: TUHH\nrole: Research Engineer\n"
        "description: You build test rigs for towing tanks.\n",
        encoding="utf-8",
    )


def test_with_a_resume_in_the_data_directory_the_prompt_carries_it(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_posting(data_dir)
    write_brief(data_dir)
    write_resume(data_dir)
    model.answers.append(ANSWER)
    ask_for_a_first_version(dashboard)

    fetch_next_answer(dashboard)

    (prompt,) = model.asked
    assert "2019 to 2024: test engineer at Beispielwerft, Hafenstadt" in prompt


def write_example(data_dir: Path, name: str, body: str) -> None:
    """Place the body of a Letter the applicant picked as an example, as they do: by hand."""
    (data_dir / "examples").mkdir(exist_ok=True)
    (data_dir / "examples" / name).write_text(body, encoding="utf-8")


def test_with_example_letters_in_the_data_directory_the_prompt_carries_each_of_them(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_posting(data_dir)
    write_brief(data_dir)
    write_example(data_dir, "beispielwerft.md", "Dear Mr. Mustermann,\n\nI weld what I draw.\n")
    write_example(data_dir, "hafenamt.md", "Dear Ms. Beispiel,\n\nI count ships for a living.\n")
    model.answers.append(ANSWER)
    ask_for_a_first_version(dashboard)

    fetch_next_answer(dashboard)

    (prompt,) = model.asked
    assert "I weld what I draw." in prompt
    assert "I count ships for a living." in prompt


def test_without_a_resume_the_page_names_it_as_missing_and_asking_works(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_posting(data_dir)
    write_brief(data_dir)
    write_example(data_dir, "beispielwerft.md", "Dear Mr. Mustermann,\n\nI weld what I draw.\n")
    model.answers.append(ANSWER)

    opened = look(dashboard, PAGE)
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)

    assert opened["letter"]["missing"] == [NO_RESUME]
    assert difference_on(look(dashboard, PAGE)) is not None


def test_with_no_examples_the_page_names_them_as_missing_and_asking_works(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_posting(data_dir)
    write_brief(data_dir)
    write_resume(data_dir)
    # A folder with nothing picked into it holds no examples either.
    (data_dir / "examples").mkdir()
    model.answers.append(ANSWER)

    opened = look(dashboard, PAGE)
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)

    assert opened["letter"]["missing"] == [NO_EXAMPLES]
    assert difference_on(look(dashboard, PAGE)) is not None


def test_with_a_resume_and_examples_the_page_names_nothing_as_missing(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    write_resume(data_dir)
    write_example(data_dir, "beispielwerft.md", "Dear Mr. Mustermann,\n\nI weld what I draw.\n")

    opened = look(dashboard, PAGE)

    assert opened["letter"]["missing"] == []


def test_without_a_posting_and_without_notes_a_first_revision_is_refused_and_the_page_says_why(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    committer: RememberedCommits,
) -> None:
    write_application(FOLDER, BARE)
    write_brief(data_dir)
    model.answers.append(ANSWER)

    why = refused(dashboard, f"{PAGE}/letter/ask")

    assert "holds no Posting" in why
    assert "Notes" in why
    fetch_next_answer(dashboard)
    assert model.asked == []
    assert not conversation_path(data_dir).exists()
    assert committer.commits == []
    # Nothing was asked, so it can be once the Notes are written.
    assert look(dashboard, PAGE)["letter"]["first_version_can_be_asked_for"]


def test_without_a_posting_and_with_notes_a_first_revision_can_be_asked_for(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, BARE + "notes: They build towing tanks, and I want to test them.\n")
    write_brief(data_dir)
    model.answers.append(ANSWER)

    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)

    (prompt,) = model.asked
    assert "They build towing tanks, and I want to test them." in prompt
    assert difference_on(look(dashboard, PAGE)) is not None


def test_with_a_posting_and_without_notes_a_first_revision_can_be_asked_for(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, BARE)
    write_posting(data_dir)
    write_brief(data_dir)
    model.answers.append(ANSWER)

    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)

    assert difference_on(look(dashboard, PAGE)) is not None


def said_about_the_language(prompt: str) -> str:
    """The paragraph of a prompt that says which language to write in."""
    (said,) = [each for each in prompt.split("\n\n") if "language" in each]
    return said


def test_with_a_posting_the_prompt_asks_for_its_language_unless_the_applicant_says_otherwise(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, BARE)
    write_posting(data_dir)
    write_brief(data_dir)
    model.answers.append(ANSWER)
    ask_for_a_first_version(dashboard)

    fetch_next_answer(dashboard)

    said = said_about_the_language(model.asked[0])
    assert "Posting" in said
    assert "Notes" in said
    assert "Conversation" in said
    assert "Brief" not in said


def test_without_a_posting_the_prompt_asks_for_the_language_the_brief_names(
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

    said = said_about_the_language(model.asked[0])
    assert "Brief" in said
    assert "Posting" not in said


def test_a_resume_that_cannot_be_read_is_named_and_stops_nothing(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    (data_dir / "resume.md").write_bytes(b"\xff\xfe not text")
    write_example(data_dir, "unreadable.md", "")
    (data_dir / "examples" / "unreadable.md").write_bytes(b"\xff\xfe not text")
    write_example(data_dir, "beispielwerft.md", "Dear Mr. Mustermann,\n\nI weld what I draw.\n")
    model.answers.append(ANSWER)

    opened = look(dashboard, PAGE)
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)

    resume, example = opened["letter"]["missing"]
    assert "resume.md could not be read" in resume
    assert "unreadable.md could not be read" in example
    assert "I weld what I draw." in model.asked[0]
    assert difference_on(look(dashboard, PAGE)) is not None


def test_a_posting_that_cannot_be_read_refuses_a_first_revision_and_says_what_to_fix(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    (data_dir / "applications" / FOLDER / "posting.yaml").write_text(
        "company: [unclosed\n", encoding="utf-8"
    )

    why = refused(dashboard, f"{PAGE}/letter/ask")

    assert "fix the Posting" in why
    assert not conversation_path(data_dir).exists()
