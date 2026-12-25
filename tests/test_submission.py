"""Marking an Application sent: a Submission with its Channel, where it went and the Manifest of
the Packet as it was built, and the Status from `todo` to `waiting`, all in one commit.

Every company, role, applicant, address and file here is invented.
"""

import hashlib
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from starlette.testclient import TestClient

from conftest import (
    Answer,
    RememberedCommits,
    SettableClock,
    WriteApplication,
    do,
    look,
    pdf_of,
    refused,
)
from jobs.applications import _EMAIL_ADDRESS
from test_letter_revision import BODY, FOLDER, PAGE
from test_packet import CERTIFICATE, build, ready, upload

POSTING_URL = "https://jobs.example.org/research-engineer"
# Built rather than written out: email addresses belong in the corpus.
APPLICATIONS_DESK = "@".join(["bewerbung", "tuhh.example.org"])
HR_DESK = "@".join(["hr", "tuhh.example.org"])
SHIPYARD = "@".join(["jobs", "werft.example.org"])

CHANGED_SINCE = (
    "The Letter or the Documents changed after the Packet was built, so it is not what this "
    "Application would send now: build it again first."
)


@pytest.fixture(name="ready")
def ready_fixture(
    dashboard: TestClient, write_application: WriteApplication, data_dir: Path
) -> Path:
    """An Application that is `todo`, has a Letter and holds a certificate, a resume and a
    Zeugnis, from an applicant whose surname is known."""
    return ready(dashboard, write_application, data_dir)


def mark_sent(dashboard: TestClient, channel: str = "portal", where: str = POSTING_URL) -> Answer:
    """Mark the Application sent, and give back the page as it stands then."""
    return do(dashboard, f"{PAGE}/sent", channel=channel, where=where)


def not_marked_sent(
    dashboard: TestClient, channel: str = "portal", where: str = POSTING_URL
) -> str:
    """Try to mark the Application sent, which has to be refused, and give back why."""
    return refused(dashboard, f"{PAGE}/sent", channel=channel, where=where)


def record_of(folder: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((folder / "application.yaml").read_text("utf-8"))
    return loaded


def with_posting(folder: Path) -> None:
    (folder / "posting.yaml").write_text(
        f"company: TUHH\nrole: Research Engineer\nurl: {POSTING_URL}\n", encoding="utf-8"
    )


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def test_marking_sent_records_a_submission_and_moves_todo_to_waiting_in_one_commit(
    dashboard: TestClient, ready: Path, data_dir: Path, committer: RememberedCommits
) -> None:
    with_posting(ready)
    build(dashboard)
    committer.commits.clear()

    marked = mark_sent(dashboard)

    assert marked["status"] == "waiting"
    assert marked["sent"]
    record = record_of(ready)
    assert record["status"] == "waiting"
    assert record["history"][-1] == {"status": "waiting", "date": datetime(2026, 9, 18).date()}
    (submission,) = record["submissions"]
    assert submission["at"] == datetime(2026, 9, 18, 9, 30, tzinfo=UTC)
    assert submission["channel"] == "portal"
    assert submission["where"] == POSTING_URL
    packet = ready / "packet"
    assert submission["manifest"] == {
        name: sha256((packet / name).read_bytes())
        for name in (
            "Mustermann_Anschreiben.pdf",
            "Mustermann_Lebenslauf.pdf",
            "Mustermann_Anlagen.pdf",
        )
    }
    (commit,) = committer.commits
    assert FOLDER in commit.message
    assert ready / "application.yaml" in commit.paths
    # The built files are kept in the store by their hashes, and committed with the rest.
    store = data_dir / "documents" / "store"
    for name, hashed in submission["manifest"].items():
        stored = store / f"{hashed}.pdf"
        assert stored.read_bytes() == (packet / name).read_bytes()
        assert stored in commit.paths


def test_the_manifest_holds_the_built_files_not_the_documents(
    dashboard: TestClient, ready: Path
) -> None:
    build(dashboard, "each")

    mark_sent(dashboard, where="https://portal.example.org/apply")

    (submission,) = record_of(ready)["submissions"]
    built = ready / "packet"
    assert submission["manifest"] == {
        each.name: sha256(each.read_bytes()) for each in built.iterdir() if each.name[0] != "."
    }
    assert submission["manifest"]["certificate.pdf"] == sha256(CERTIFICATE)
    assert submission["where"] == "https://portal.example.org/apply"


def test_the_page_carries_the_postings_url_for_where_and_an_email_address_is_taken(
    dashboard: TestClient, ready: Path
) -> None:
    with_posting(ready)
    build(dashboard)

    page = look(dashboard, PAGE)
    assert page["posting"]["url"] == POSTING_URL
    assert page["channels"] == [
        {"value": "portal", "label": "Portal"},
        {"value": "email", "label": "Email"},
    ]
    mark_sent(dashboard, channel="email", where=APPLICATIONS_DESK)

    (submission,) = record_of(ready)["submissions"]
    assert submission["channel"] == "email"
    assert submission["where"] == APPLICATIONS_DESK


def test_without_a_posting_there_is_no_url_and_where_has_to_be_said(
    dashboard: TestClient, ready: Path, committer: RememberedCommits
) -> None:
    build(dashboard)
    assert look(dashboard, PAGE)["posting"] is None
    committer.commits.clear()

    why = not_marked_sent(dashboard, where="  ")

    assert why == "Say where it went: the portal's address, or the email address."
    assert record_of(ready)["status"] == "todo"
    assert committer.commits == []


def test_an_email_address_may_have_several_dots_and_none_side_by_side() -> None:
    assert _EMAIL_ADDRESS.fullmatch("@".join(["hr.desk", "mail.tuhh.example.org"]))
    for domain in ("example", "example..org", ".example.org", "example.org."):
        assert not _EMAIL_ADDRESS.fullmatch("@".join(["hr", domain]))


def test_a_long_email_address_is_checked_quickly() -> None:
    started = time.perf_counter()

    assert not _EMAIL_ADDRESS.fullmatch("@".join(["hr", "a." * 25_000, ""]))

    # Seconds, when the time grows with the square of the length.
    assert time.perf_counter() - started < 1


def test_an_email_has_to_go_to_an_address(dashboard: TestClient, ready: Path) -> None:
    build(dashboard)

    why = not_marked_sent(dashboard, channel="email", where="the HR department")

    assert why == "An Email goes to an email address, and the HR department is none."
    assert "submissions" not in record_of(ready)


def test_marking_sent_is_refused_without_a_packet(
    dashboard: TestClient, ready: Path, committer: RememberedCommits
) -> None:
    committer.commits.clear()

    why = not_marked_sent(dashboard)

    assert why == "No Packet has been built: build the one you sent first."
    assert record_of(ready)["status"] == "todo"
    assert committer.commits == []


def test_marking_sent_is_refused_once_the_letter_changed_after_building(
    dashboard: TestClient, ready: Path, committer: RememberedCommits
) -> None:
    build(dashboard)
    do(dashboard, f"{PAGE}/letter/edit", body=BODY + "\n\nOne more line.")
    committer.commits.clear()

    assert not_marked_sent(dashboard) == CHANGED_SINCE
    assert record_of(ready)["status"] == "todo"
    assert committer.commits == []


def test_marking_sent_is_refused_once_the_documents_changed_after_building(
    dashboard: TestClient, ready: Path
) -> None:
    build(dashboard)
    upload(dashboard, "form.pdf", CERTIFICATE)

    assert not_marked_sent(dashboard) == CHANGED_SINCE
    assert "submissions" not in record_of(ready)


def test_marking_sent_is_refused_once_a_shared_document_has_a_newer_version(
    dashboard: TestClient, ready: Path
) -> None:
    shared = dashboard.post("/api/documents", files={"file": ("photo.pdf", CERTIFICATE)})
    assert shared.status_code == 200, shared.text
    do(dashboard, f"{PAGE}/documents/add", name="photo.pdf")
    build(dashboard)
    newer = dashboard.post("/api/documents", files={"file": ("photo.pdf", pdf_of("A newer photo"))})
    assert newer.status_code == 200, newer.text

    assert not_marked_sent(dashboard) == CHANGED_SINCE
    assert record_of(ready)["status"] == "todo"


def test_a_sent_application_shows_its_submissions_and_their_files(
    dashboard: TestClient, ready: Path
) -> None:
    with_posting(ready)
    build(dashboard)
    mark_sent(dashboard)

    page = look(dashboard, PAGE)

    packet = ready / "packet"
    assert page["submissions"] == [
        {
            "at": "2026-09-18T09:30:00Z",
            "channel": "portal",
            "channel_label": "Portal",
            "where": POSTING_URL,
            "files": [
                {"name": name, "sha256": sha256((packet / name).read_bytes())}
                for name in (
                    "Mustermann_Anschreiben.pdf",
                    "Mustermann_Lebenslauf.pdf",
                    "Mustermann_Anlagen.pdf",
                )
            ],
        }
    ]
    # Each file as it was sent, from the store.
    sent = dashboard.get(f"{PAGE}/sent/1/Mustermann_Anschreiben.pdf")
    assert sent.status_code == 200
    assert sent.content == (packet / "Mustermann_Anschreiben.pdf").read_bytes()
    # And no second Submission while it is waiting.
    assert page["status"] == "waiting"
    assert "cannot be marked sent" in not_marked_sent(dashboard)


def test_the_sent_date_is_the_day_of_the_first_submission(
    dashboard: TestClient, write_application: WriteApplication
) -> None:
    write_application(
        "werft/2026-06-01-engineer",
        "company: Werft Nord\nrole: Engineer\ndate: 2026-06-01\nstatus: waiting\n"
        "history:\n- status: todo\n  date: 2026-06-01\n- status: waiting\n  date: 2026-07-20\n"
        "submissions:\n- at: 2026-07-03 10:00:00+00:00\n  channel: email\n"
        "  where: " + SHIPYARD + "\n  manifest:\n    Bewerbung.pdf: " + "a" * 64 + "\n",
    )

    assert look(dashboard, "/api/applications")["applications"] == [
        {
            "folder": "werft/2026-06-01-engineer",
            "company": "Werft Nord",
            "role": "Engineer",
            "date": "2026-06-01",
            "status": "waiting",
            "sent_on": "2026-07-03",
        }
    ]


def test_setting_waiting_by_hand_still_works_and_records_no_submission(
    dashboard: TestClient, ready: Path
) -> None:
    changed = do(dashboard, f"{PAGE}/status", status="waiting")

    record = record_of(ready)
    assert record["status"] == "waiting"
    assert "submissions" not in record
    (row,) = changed["applications"]
    assert (row["status"], row["sent_on"]) == ("waiting", "2026-09-18")


def test_a_second_submission_after_todo_again_leaves_the_first_as_it_was(
    dashboard: TestClient, ready: Path, clock: SettableClock
) -> None:
    with_posting(ready)
    build(dashboard)
    mark_sent(dashboard)
    (first,) = record_of(ready)["submissions"]

    clock.now = datetime(2026, 10, 2, 14, 0, tzinfo=UTC)
    do(dashboard, f"{PAGE}/status", status="todo")
    build(dashboard, "everything")
    mark_sent(dashboard, channel="email", where=HR_DESK)

    record = record_of(ready)
    assert record["status"] == "waiting"
    assert record["submissions"][0] == first
    second = record["submissions"][1]
    assert second["at"] == datetime(2026, 10, 2, 14, 0, tzinfo=UTC)
    assert list(second["manifest"]) == ["Mustermann_Bewerbung.pdf"]
    # The first one's files are still there to be had, though the folder was built anew.
    shown = look(dashboard, PAGE)["submissions"]
    assert [[file["name"] for file in each["files"]] for each in shown] == [
        ["Mustermann_Anschreiben.pdf", "Mustermann_Lebenslauf.pdf", "Mustermann_Anlagen.pdf"],
        ["Mustermann_Bewerbung.pdf"],
    ]
    resume = dashboard.get(f"{PAGE}/sent/1/Mustermann_Lebenslauf.pdf")
    assert resume.status_code == 200
    assert sha256(resume.content) == first["manifest"]["Mustermann_Lebenslauf.pdf"]
    (row,) = look(dashboard, "/api/applications")["applications"]
    assert row["sent_on"] == "2026-09-18"


def test_an_application_with_a_submission_counts_as_sent_and_cannot_be_deleted(
    dashboard: TestClient, write_application: WriteApplication
) -> None:
    record = write_application(
        "werft/2026-06-01-engineer",
        "company: Werft Nord\nrole: Engineer\ndate: 2026-06-01\nstatus: todo\n"
        "submissions:\n- at: 2026-07-03 10:00:00+00:00\n  channel: portal\n"
        "  where: https://werft.example.org\n  manifest:\n    Bewerbung.pdf: " + "a" * 64 + "\n",
    )

    why = refused(dashboard, "/api/applications/werft/2026-06-01-engineer/delete")

    assert why == (
        "Engineer at Werft Nord was sent, so it cannot be deleted: set it to closed instead."
    )
    assert record.is_file()
