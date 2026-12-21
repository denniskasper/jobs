"""A preview of a waiting Revision: the PDF of the Letter it would make, beside its difference,
built from the waiting body when it is asked for and kept nowhere.

Every Application, address, body and answer here is invented.
"""

from pathlib import Path

from starlette.testclient import TestClient

from conftest import (
    PDF,
    RememberedCommits,
    RememberedPages,
    ScriptedModel,
    WriteApplication,
    fetch_next_answer,
    look,
)
from test_letter_pdf import LETTER_PDF, everything_in, pdf_can_be_shown, save_address
from test_letter_revision import (
    BODY,
    FOLDER,
    PAGE,
    RECORD,
    accept,
    difference_on,
    letter_path,
)
from test_letter_steering import REVISED, a_first_revision_waits, reject, say

# Where the preview is asked for, whether or not a Revision waits.
PREVIEW_PDF = f"{PAGE}/letter/revision.pdf"


def printed_for_the_preview(dashboard: TestClient, printer: RememberedPages) -> str:
    """Ask for the preview, and give back the page the printer was handed for it."""
    assert look(dashboard, PAGE)["letter"]["revision_waits"]
    assert dashboard.get(PREVIEW_PDF).status_code == 200
    return printer.printed[-1]


def test_a_waiting_revision_is_there_as_a_difference_and_as_a_preview(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    printer: RememberedPages,
) -> None:
    a_first_revision_waits(dashboard, data_dir, write_application, model)

    page = look(dashboard, PAGE)

    assert page["letter"]["revision_waits"]
    assert difference_on(page) is not None
    assert page["no_letter_printer"] is None
    # Showing the page builds nothing: the preview is built when it is asked for.
    assert printer.printed == []

    served = dashboard.get(PREVIEW_PDF)

    assert served.status_code == 200
    assert served.headers["content-type"] == "application/pdf"
    assert served.headers["cache-control"] == "no-store"
    assert served.content == PDF
    # Told from the Letter's own by name, should it be saved.
    assert 'filename="revision.pdf"' in served.headers["content-disposition"]
    assert len(printer.printed) == 1


def test_the_page_printed_for_the_preview_carries_the_waiting_body_and_not_the_letter(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    printer: RememberedPages,
) -> None:
    a_first_revision_waits(dashboard, data_dir, write_application, model)
    accept(dashboard)
    model.answers.append(REVISED)
    say(dashboard, "Shorter, and do not say believe.")
    fetch_next_answer(dashboard)

    page = printed_for_the_preview(dashboard, printer)

    assert "<p>towing tanks are where I learned to measure.</p>" in page
    assert "before I believe" not in page
    # The Letter as it stands is still the one its own PDF is built from.
    assert dashboard.get(LETTER_PDF).status_code == 200
    assert "before I believe" in printer.printed[-1]


def test_the_preview_is_set_as_the_letters_own_pdf_is_with_the_address_and_the_day(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    printer: RememberedPages,
) -> None:
    a_first_revision_waits(dashboard, data_dir, write_application, model)
    save_address(dashboard, "Hafenstadt Institute\r\nAm Beispielkai 7")
    (data_dir / "letter").mkdir()
    (data_dir / "letter" / "template.html").write_text(
        "<p class='to'>{{ address|join(' / ') }}</p><p class='day'>{{ date.isoformat() }}</p>"
        "{{ body }}",
        encoding="utf-8",
    )

    assert dashboard.get(PREVIEW_PDF).status_code == 200

    page = printer.printed[-1]
    assert "<p class='to'>Hafenstadt Institute / Am Beispielkai 7</p>" in page
    assert "<p class='day'>2026-09-18</p>" in page
    assert "<p>Dear Dr. Musterfrau,</p>" in page


def test_after_a_message_revises_the_revision_the_preview_is_of_the_latest_body(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    printer: RememberedPages,
) -> None:
    a_first_revision_waits(dashboard, data_dir, write_application, model)
    assert dashboard.get(PREVIEW_PDF).status_code == 200
    assert "before I believe" in printer.printed[-1]
    model.answers.append(REVISED)
    say(dashboard, "Shorter, and do not say believe.")
    fetch_next_answer(dashboard)

    page = printed_for_the_preview(dashboard, printer)

    assert "<p>towing tanks are where I learned to measure.</p>" in page
    assert "before I believe" not in page


def test_building_the_preview_writes_nothing_and_commits_nothing(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    printer: RememberedPages,
    committer: RememberedCommits,
) -> None:
    a_first_revision_waits(dashboard, data_dir, write_application, model)
    before, commits = everything_in(data_dir), list(committer.commits)

    printed_for_the_preview(dashboard, printer)

    assert everything_in(data_dir) == before
    assert committer.commits == commits
    assert not letter_path(data_dir).exists()


def test_with_no_revision_waiting_there_is_no_preview_and_asking_for_one_is_not_found(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    printer: RememberedPages,
) -> None:
    # Of an Application that is not there, of one nothing was asked about, and of one whose
    # Revision was accepted.
    assert dashboard.get(PREVIEW_PDF).status_code == 404
    write_application(FOLDER, RECORD)
    assert dashboard.get(PREVIEW_PDF).status_code == 404
    a_first_revision_waits(dashboard, data_dir, write_application, model)
    accept(dashboard)

    shown = look(dashboard, PAGE)
    assert not shown["letter"]["revision_waits"]
    assert pdf_can_be_shown(shown)
    asked_anyway = dashboard.get(PREVIEW_PDF)

    assert asked_anyway.status_code == 404
    assert "has no Revision waiting" in asked_anyway.text
    assert printer.printed == []


def test_without_a_printer_the_preview_says_that_no_pdf_can_be_built_and_the_difference_shows(
    without_a_printer: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    dashboard = without_a_printer
    a_first_revision_waits(dashboard, data_dir, write_application, model)

    page = look(dashboard, PAGE)

    assert difference_on(page) is not None
    why = "No PDF can be built: this service was started without a printer."
    assert page["no_letter_printer"] == why
    refused = dashboard.get(PREVIEW_PDF)
    assert refused.status_code == 503
    assert refused.text == why


def test_a_revision_is_accepted_from_the_preview(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    printer: RememberedPages,
) -> None:
    a_first_revision_waits(dashboard, data_dir, write_application, model)
    printed_for_the_preview(dashboard, printer)

    accepted = accept(dashboard)

    assert letter_path(data_dir).read_text(encoding="utf-8") == BODY + "\n"
    # The Revision has ended, and with it the preview: what there is now is the Letter's own PDF.
    assert not accepted["letter"]["revision_waits"]
    assert pdf_can_be_shown(accepted)
    assert dashboard.get(PREVIEW_PDF).status_code == 404
    assert dashboard.get(LETTER_PDF).status_code == 200


def test_a_revision_is_rejected_from_the_preview(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
    printer: RememberedPages,
) -> None:
    a_first_revision_waits(dashboard, data_dir, write_application, model)
    printed_for_the_preview(dashboard, printer)

    rejected = reject(dashboard)

    assert not letter_path(data_dir).exists()
    assert not rejected["letter"]["revision_waits"]
    assert not pdf_can_be_shown(rejected)
    assert rejected["letter"]["messages"][-1]["revision"] == "rejected"
    assert dashboard.get(PREVIEW_PDF).status_code == 404
