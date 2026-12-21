"""Deleting an Application that should never have existed, from its own page.

Every title, link, company and Posting here is invented.
"""

from pathlib import Path

from starlette.testclient import TestClient

from conftest import (
    NOW,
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
from test_bringing_in import FOLDER, LINK, TEXT, create
from test_documents import RESUME, add_document
from test_letter_revision import ANSWER, RECORD, ask_for_a_first_version, difference_on, write_brief
from test_letter_revision import FOLDER as LETTER_FOLDER
from test_letter_revision import PAGE as LETTER_PAGE
from test_polling import LISTING, POSTING, listing_of, page_of, record, write_source
from test_proposals import DAY, left_out, on_disk, roles, show

PAGE = f"/api/applications/{FOLDER}"
OTHER = "nordwind-robotics/2026-09-18-test-engineer"
DELETED = {"company": "Nordwind Robotics", "role": "Simulation Engineer"}
WAS_SENT = (
    "Simulation Engineer at Nordwind Robotics was sent, so it cannot be deleted: "
    "set it to closed instead."
)


def confirmation(dashboard: TestClient, folder: str = FOLDER) -> Answer:
    """What the page that asks before a Deletion is given."""
    return look(dashboard, f"/api/applications/{folder}/delete")


def confirm(dashboard: TestClient, folder: str = FOLDER) -> Answer:
    """Ask what goes, confirm it, and give back what was deleted."""
    confirmation(dashboard, folder)
    return do(dashboard, f"/api/applications/{folder}/delete")


def not_asked(dashboard: TestClient, folder: str = FOLDER) -> str:
    """Open the page that asks before a Deletion that is refused already, and give back why."""
    response = dashboard.get(f"/api/applications/{folder}/delete")
    assert response.status_code == 422, response.text
    why: str = response.json()["detail"]
    return why


def test_the_confirmation_lists_what_goes_and_deletes_nothing(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK, text=TEXT)
    (data_dir / "applications" / FOLDER / "letter.md").write_text(
        "Dear Nordwind,\n\nI build models.\n", encoding="utf-8"
    )
    do(dashboard, PAGE, notes="Met them at a fair.")
    commits = len(committer.commits)

    assert confirmation(dashboard) == {
        "folder": FOLDER,
        "company": "Nordwind Robotics",
        "role": "Simulation Engineer",
        "goes": ["The Posting", "The Letter", "The notes"],
    }
    assert (data_dir / "applications" / FOLDER).is_dir()
    assert len(committer.commits) == commits


def test_the_confirmation_names_the_conversation_and_leaves_out_what_is_not_there(
    dashboard: TestClient, data_dir: Path
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")
    (data_dir / "applications" / FOLDER / "conversation.yaml").write_text(
        "messages:\n- from: applicant\n  text: Shorter, please.\n", encoding="utf-8"
    )

    assert confirmation(dashboard)["goes"] == ["The Conversation"]


def test_confirming_removes_the_folder_in_one_commit_and_the_empty_company_folder(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK, text=TEXT)
    commits = len(committer.commits)

    assert confirm(dashboard) == DELETED

    assert not (data_dir / "applications" / "nordwind-robotics").exists()
    assert len(committer.commits) == commits + 1
    commit = committer.commits[-1]
    assert "Simulation Engineer" in commit.message and "Nordwind Robotics" in commit.message
    assert commit.paths == [data_dir / "applications" / FOLDER]


def test_the_company_folder_stays_while_it_holds_another_application(
    dashboard: TestClient, data_dir: Path
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")
    create(dashboard, company="Nordwind Robotics", role="Test Engineer")

    confirm(dashboard)

    assert not (data_dir / "applications" / FOLDER).exists()
    assert (data_dir / "applications" / OTHER).is_dir()


def test_the_dashboard_then_names_what_was_deleted_and_no_longer_lists_or_counts_it(
    dashboard: TestClient,
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")
    create(dashboard, company="Helios Antriebe", role="Test Engineer")

    assert confirm(dashboard) == DELETED

    page = look(dashboard, "/api/applications")
    assert [each["role"] for each in page["applications"]] == ["Test Engineer"]
    assert page["timeline"]["headline"] == "One role still needs an application."


def test_shared_documents_are_untouched(dashboard: TestClient, data_dir: Path) -> None:
    add_document(dashboard, "resume.pdf", RESUME)
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")
    store = sorted((data_dir / "documents").rglob("*"))

    confirm(dashboard)

    assert sorted((data_dir / "documents").rglob("*")) == store
    assert all(path.read_bytes() == RESUME for path in (data_dir / "documents" / "store").iterdir())


def test_a_deletion_that_could_not_be_committed_says_so(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")
    confirmation(dashboard)
    committer.commit_failure = "the disk is full"

    why = refused(dashboard, f"{PAGE}/delete", status=500)

    assert why == (
        f"{FOLDER} was deleted but the deletion could not be committed: the disk is full. "
        "Commit its removal by hand in the data repository."
    )
    assert not (data_dir / "applications" / FOLDER).exists()


def test_deleting_an_application_that_is_already_gone_says_it_is_gone(
    dashboard: TestClient, committer: RememberedCommits
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")
    confirm(dashboard)
    commits = len(committer.commits)

    why = refused(dashboard, f"{PAGE}/delete", status=404)

    assert why == f"{FOLDER} is gone already: nothing was deleted."
    assert len(committer.commits) == commits


def test_the_same_link_brought_in_again_creates_a_new_application(
    dashboard: TestClient, data_dir: Path
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK)
    confirm(dashboard)

    created = create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK)

    assert created == {"folder": FOLDER, "created": True, "text": ""}
    assert (data_dir / "applications" / FOLDER / "posting.yaml").is_file()


def mark(dashboard: TestClient, *statuses: str) -> None:
    for status in statuses:
        do(dashboard, f"{PAGE}/status", status=status)


def test_a_waiting_or_interview_application_can_only_be_closed(dashboard: TestClient) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")

    for status in ("waiting", "interview"):
        mark(dashboard, status)

        assert look(dashboard, PAGE)["sent"] is True
        assert not_asked(dashboard) == WAS_SENT


def test_one_sent_once_can_only_be_closed_whatever_it_is_now(dashboard: TestClient) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")

    for status in ("todo", "closed"):
        mark(dashboard, "waiting", status)

        assert look(dashboard, PAGE)["sent"] is True
        assert not_asked(dashboard) == WAS_SENT


def test_deleting_a_sent_application_anyway_is_refused_and_changes_nothing(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")
    confirmation(dashboard)
    mark(dashboard, "interview", "todo")
    record = (data_dir / "applications" / FOLDER / "application.yaml").read_text()
    commits = len(committer.commits)

    assert refused(dashboard, f"{PAGE}/delete") == WAS_SENT
    assert not_asked(dashboard) == WAS_SENT

    assert (data_dir / "applications" / FOLDER / "application.yaml").read_text() == record
    assert len(committer.commits) == commits


def test_a_closed_application_never_sent_can_be_deleted(
    dashboard: TestClient, data_dir: Path
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")
    mark(dashboard, "closed")
    assert look(dashboard, PAGE)["sent"] is False

    assert confirm(dashboard) == DELETED

    assert not (data_dir / "applications" / FOLDER).exists()


UNDER_WAY = (
    "An answer about its Letter is under way, so it cannot be deleted yet: try again once the "
    "answer is in."
)


def ask_about_the_letter(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(LETTER_FOLDER, RECORD)
    write_brief(data_dir)
    ask_for_a_first_version(dashboard)


def test_while_an_answer_is_under_way_the_page_says_so_and_no_deletion_is_asked_about(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    ask_about_the_letter(dashboard, data_dir, write_application)

    page = look(dashboard, LETTER_PAGE)
    assert page["letter"]["under_way"] is True
    assert page["sent"] is False
    assert not_asked(dashboard, LETTER_FOLDER) == UNDER_WAY


def test_deleting_while_an_answer_is_under_way_is_refused_and_changes_nothing(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    committer: RememberedCommits,
) -> None:
    write_application(LETTER_FOLDER, RECORD)
    confirmation(dashboard, LETTER_FOLDER)
    write_brief(data_dir)
    ask_for_a_first_version(dashboard)
    commits = len(committer.commits)

    assert refused(dashboard, f"{LETTER_PAGE}/delete") == UNDER_WAY
    assert not_asked(dashboard, LETTER_FOLDER) == UNDER_WAY

    assert (data_dir / "applications" / LETTER_FOLDER / "conversation.yaml").is_file()
    assert len(committer.commits) == commits


def test_once_the_answer_is_in_the_application_can_be_deleted(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    ask_about_the_letter(dashboard, data_dir, write_application)
    fetch_next_answer(dashboard)

    confirm(dashboard, LETTER_FOLDER)

    assert not (data_dir / "applications" / LETTER_FOLDER).exists()


def test_a_revision_waiting_for_a_decision_goes_with_the_application(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    model.answers.append(ANSWER)
    ask_about_the_letter(dashboard, data_dir, write_application)
    fetch_next_answer(dashboard)
    assert difference_on(look(dashboard, LETTER_PAGE)) is not None

    confirm(dashboard, LETTER_FOLDER)

    assert not (data_dir / "applications" / LETTER_FOLDER).exists()


PURSUED = "hafenstadt-institute-of-technology/2026-09-18-doctoral-researcher"


def pursue(dashboard: TestClient, data_dir: Path, network: Pages) -> Path:
    """Poll a Source that keeps one Posting and tick it at the Pursue Gate. Gives back the kept
    Posting."""
    write_source(data_dir, "hafenstadt")
    network.serve(LISTING, listing_of(101))
    network.serve(POSTING.format(101), page_of(record("Doctoral researcher", "101")))
    do(dashboard, "/api/sources/hafenstadt/poll")
    [path] = (data_dir / "postings" / "hafenstadt").glob("*.yaml")
    show(dashboard)
    do(dashboard, "/api/proposals", postings=[f"hafenstadt/{path.stem}"])
    assert (data_dir / "applications" / PURSUED).is_dir()
    return path


def test_deleting_a_pursued_application_dismisses_its_posting_in_the_same_commit(
    dashboard: TestClient,
    data_dir: Path,
    network: Pages,
    clock: SettableClock,
    committer: RememberedCommits,
) -> None:
    kept = pursue(dashboard, data_dir, network)
    clock.now = NOW + DAY

    confirm(dashboard, PURSUED)

    assert on_disk(kept)["dismissed"] == NOW + DAY
    assert on_disk(kept)["pursued"] == NOW
    commit = committer.commits[-1]
    assert "Doctoral researcher" in commit.message
    assert commit.paths == [data_dir / "applications" / PURSUED, kept]


def test_left_out_then_shows_the_posting_dismissed_and_it_is_not_proposed_again(
    dashboard: TestClient, data_dir: Path, network: Pages, clock: SettableClock
) -> None:
    pursue(dashboard, data_dir, network)
    clock.now = NOW + DAY
    confirm(dashboard, PURSUED)

    clock.now = NOW + 2 * DAY
    do(dashboard, "/api/sources/hafenstadt/poll")

    assert roles(show(dashboard)) == []
    assert left_out(dashboard) == {"Doctoral researcher": ("Dismissed", "Dismissed on 2026-09-19")}


def test_deleting_one_brought_in_by_hand_dismisses_nothing(
    dashboard: TestClient, data_dir: Path, network: Pages, committer: RememberedCommits
) -> None:
    kept = pursue(dashboard, data_dir, network)
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK, text=TEXT)

    confirm(dashboard)

    assert "dismissed" not in on_disk(kept)
    assert committer.commits[-1].paths == [data_dir / "applications" / FOLDER]


def test_deleting_one_whose_posting_is_no_longer_kept_goes_ahead_and_dismisses_nothing(
    dashboard: TestClient, data_dir: Path, network: Pages, committer: RememberedCommits
) -> None:
    pursue(dashboard, data_dir, network).unlink()

    confirm(dashboard, PURSUED)

    assert not (data_dir / "applications" / PURSUED).exists()
    assert list((data_dir / "postings" / "hafenstadt").glob("*.yaml")) == []
    assert committer.commits[-1].paths == [data_dir / "applications" / PURSUED]
