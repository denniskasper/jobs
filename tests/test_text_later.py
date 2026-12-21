"""A Posting brought in by hand without its text, given it later, once.

Every title, link, company and Posting here is invented.
"""

from pathlib import Path

import pytest
from starlette.testclient import TestClient

from conftest import (
    Answer,
    Pages,
    RememberedCommits,
    ScriptedModel,
    do,
    fetch_next_answer,
    look,
    refused,
)
from test_bringing_in import FOLDER, LINK, TEXT, create, opened, posting_in

PAGE = f"/api/applications/{FOLDER}"


def brought_in_without_text(dashboard: TestClient) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK)


def give(dashboard: TestClient, text: str) -> Answer:
    return do(dashboard, f"{PAGE}/posting/text", text=text)


@pytest.mark.parametrize("status", ["todo", "waiting", "interview", "closed"])
def test_an_application_whose_posting_has_no_text_takes_one_at_every_status(
    dashboard: TestClient, status: str
) -> None:
    brought_in_without_text(dashboard)
    do(dashboard, f"{PAGE}/status", status=status)

    page = look(dashboard, PAGE)
    assert page["status"] == status
    assert page["takes_text"] is True


def test_a_posting_with_a_text_takes_none(dashboard: TestClient) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK, text=TEXT)

    assert look(dashboard, PAGE)["takes_text"] is False


def test_an_application_holding_no_posting_takes_no_text(dashboard: TestClient) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")

    assert look(dashboard, PAGE)["takes_text"] is False


def test_saving_writes_the_text_into_the_posting_in_one_commit_and_no_other_is_taken(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    brought_in_without_text(dashboard)
    before = posting_in(data_dir)

    page = give(dashboard, TEXT.replace("\n", "\r\n") + "\r\n")

    assert posting_in(data_dir) == {**before, "description": TEXT}
    assert len(committer.commits) == 2
    assert committer.commits[-1].paths == [data_dir / "applications" / FOLDER / "posting.yaml"]
    assert page["takes_text"] is False
    assert page["posting"]["description"] == TEXT
    assert look(dashboard, PAGE) == page


def test_the_text_is_given_once(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    brought_in_without_text(dashboard)
    give(dashboard, TEXT)

    why = refused(dashboard, f"{PAGE}/posting/text", text="Something else entirely.")

    assert why == (
        "Only a Posting brought in by hand without its text can be given one, and only once."
    )
    assert posting_in(data_dir)["description"] == TEXT
    assert len(committer.commits) == 2


def test_an_empty_text_is_refused_and_saves_nothing(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    brought_in_without_text(dashboard)

    why = refused(dashboard, f"{PAGE}/posting/text", text="  \r\n ")

    assert why == "The text is empty: paste the Posting's text first."
    assert "description" not in posting_in(data_dir)
    assert len(committer.commits) == 1
    assert look(dashboard, PAGE)["takes_text"] is True


def test_markup_in_the_saved_text_is_kept_as_text(dashboard: TestClient) -> None:
    brought_in_without_text(dashboard)
    text = "<script>alert('run')</script>\n<b>Second</b> line"

    page = give(dashboard, text)

    assert page["posting"]["description"] == text


@pytest.mark.parametrize(
    "again",
    [
        {"link": f"{LINK}#apply", "text": TEXT},
        {"text": f"{TEXT}\n{LINK}?utm_source=share"},
    ],
)
def test_the_same_link_created_again_with_a_text_brings_that_text_along_and_saves_nothing(
    dashboard: TestClient,
    data_dir: Path,
    committer: RememberedCommits,
    again: dict[str, str],
) -> None:
    brought_in_without_text(dashboard)

    led = create(dashboard, company="Nordwind AG", role="Lead", **again)

    assert led == {"folder": FOLDER, "created": False, "text": TEXT}
    assert look(dashboard, PAGE)["takes_text"] is True
    assert "description" not in posting_in(data_dir)
    assert len(committer.commits) == 1
    assert [path.name for path in (data_dir / "applications").glob("*/*")] == [FOLDER.split("/")[1]]


def test_the_same_link_opened_again_with_a_text_brings_that_text_along_and_saves_nothing(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    brought_in_without_text(dashboard)

    led = opened(dashboard, title="Simulation Engineer at Nordwind Robotics", link=LINK, text=TEXT)

    assert led["holder"] == {"folder": FOLDER, "text": TEXT}
    assert "description" not in posting_in(data_dir)
    assert len(committer.commits) == 1


def test_the_same_link_opened_again_without_a_text_leads_to_its_application_with_none(
    dashboard: TestClient,
) -> None:
    brought_in_without_text(dashboard)

    assert opened(dashboard, link=LINK)["holder"] == {"folder": FOLDER, "text": ""}


@pytest.mark.parametrize("by", ["opening", "creating"])
def test_the_same_link_again_when_the_posting_has_a_text_changes_nothing(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits, by: str
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK, text=TEXT)
    other = "A text that came along later."
    entered = {"company": "Nordwind AG", "role": "Lead", "link": LINK, "text": other}

    if by == "opening":
        assert opened(dashboard, **entered)["holder"] == {"folder": FOLDER, "text": ""}
    else:
        led = create(dashboard, **entered)
        assert led == {"folder": FOLDER, "created": False, "text": ""}

    page = look(dashboard, PAGE)
    assert page["takes_text"] is False
    assert page["posting"]["description"] == TEXT
    assert posting_in(data_dir)["description"] == TEXT
    assert len(committer.commits) == 1


def test_a_letter_is_asked_for_while_the_posting_has_no_text_and_one_is_still_taken(
    dashboard: TestClient, data_dir: Path, model: ScriptedModel
) -> None:
    (data_dir / "brief.md").write_text("I write plainly.", encoding="utf-8")
    brought_in_without_text(dashboard)
    model.answers.append("A first version.\n\n<letter>\nDear Sir or Madam,\n</letter>\n")

    do(dashboard, f"{PAGE}/letter/ask")
    fetch_next_answer(dashboard)

    assert len(model.asked) == 1
    page = look(dashboard, PAGE)
    assert page["letter"]["first_version"] == ["Dear Sir or Madam,"]
    assert page["takes_text"] is True


def test_nothing_is_fetched_while_the_text_is_given(dashboard: TestClient, network: Pages) -> None:
    brought_in_without_text(dashboard)
    opened(dashboard, link=LINK, text=TEXT)
    create(dashboard, company="Nordwind AG", role="Lead", link=LINK, text=TEXT)
    give(dashboard, TEXT)

    assert network.fetched == []
    assert network.rendered == []
