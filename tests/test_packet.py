"""A Packet: an Application's Letter and Documents built into the files a portal or an email takes,
in one of five shapes, written into its folder and offered for download.

Every company, role, applicant, Letter and file here is invented.
"""

import io
from pathlib import Path

import pypdf
import pytest
from PIL import Image
from starlette.testclient import TestClient

from conftest import (
    PDF,
    Answer,
    Pages,
    RememberedCommits,
    RememberedPages,
    ScriptedModel,
    SettableClock,
    WriteApplication,
    do,
    fetch_next_answer,
    look,
    no_chromium,
    pdf_of,
    refused,
)
from jobs.printing import ChromiumPrinter
from jobs.web import create_app
from test_letter_revision import ANSWER, BODY, FOLDER, PAGE, RECORD, write_brief

RESUME = pdf_of("Resume of Erika Mustermann", "Resume, second page")
CERTIFICATE = pdf_of("Certificate in welding")
ZEUGNIS = pdf_of("Zeugnis from a shipyard")

LETTER_TEXT = "Printed by the fixtures"


def photo() -> bytes:
    """A real PNG, wider than it is high."""
    out = io.BytesIO()
    Image.new("RGB", (300, 200), (30, 60, 200)).save(out, format="PNG")
    return out.getvalue()


@pytest.fixture(name="ready")
def ready_fixture(
    dashboard: TestClient, write_application: WriteApplication, data_dir: Path
) -> Path:
    return ready(dashboard, write_application, data_dir)


def ready(dashboard: TestClient, write_application: WriteApplication, data_dir: Path) -> Path:
    """An Application that is `todo`, has a Letter and holds a certificate, a resume and a
    Zeugnis, in that order, from an applicant whose surname is known. Gives back its folder."""
    write_application(FOLDER, RECORD)
    say_who(data_dir)
    do(dashboard, f"{PAGE}/letter/edit", body=BODY)
    for name, content in (
        ("certificate.pdf", CERTIFICATE),
        ("Lebenslauf.pdf", RESUME),
        ("zeugnis.pdf", ZEUGNIS),
    ):
        upload(dashboard, name, content)
    return data_dir / "applications" / FOLDER


def say_who(data_dir: Path, text: str = "surname: Mustermann\n") -> None:
    """Say who the Letters are from, as the applicant does: by hand, in the data directory."""
    (data_dir / "letter").mkdir(exist_ok=True)
    (data_dir / "letter" / "applicant.yaml").write_text(text, encoding="utf-8")


def upload(dashboard: TestClient, name: str, content: bytes) -> None:
    uploaded = dashboard.post(f"{PAGE}/documents/upload", files={"file": (name, content)})
    assert uploaded.status_code == 200, uploaded.text


def build(dashboard: TestClient, shape: str | None = None) -> Answer:
    """Build a Packet in `shape`, or in the default one when none is said, and give back the page
    as it stands then."""
    return do(dashboard, f"{PAGE}/packet", **({"shape": shape} if shape else {}))


def not_built(dashboard: TestClient, shape: str | None = None, status: int = 422) -> str:
    """Try to build a Packet, which has to be refused, and give back why."""
    return refused(dashboard, f"{PAGE}/packet", status, **({"shape": shape} if shape else {}))


def built_files(folder: Path) -> list[str]:
    """The files built into the Packet, without what it keeps about what it was built from."""
    packet = folder / "packet"
    if not packet.is_dir():
        return []
    return sorted(each.name for each in packet.iterdir() if not each.name.startswith("."))


def texts(content: bytes) -> list[str]:
    """The text of each page of a PDF, in order."""
    return [page.extract_text().strip() for page in pypdf.PdfReader(io.BytesIO(content)).pages]


def test_the_page_offers_the_five_shapes_with_the_letter_the_resume_and_the_rest_chosen(
    dashboard: TestClient, ready: Path
) -> None:
    page = look(dashboard, PAGE)
    assert page["no_packet_printer"] is None
    assert page["shapes"] == [
        {"value": "everything", "label": "Everything in one PDF"},
        {"value": "letter-and-rest", "label": "The Letter and the rest"},
        {"value": "letter-resume-and-rest", "label": "The Letter, the resume and the rest"},
        {"value": "resume-and-rest", "label": "The resume, and the Letter with the rest"},
        {"value": "each", "label": "One file per Document"},
    ]
    assert page["default_shape"] == "letter-resume-and-rest"


def test_the_default_builds_the_letter_the_resume_and_the_rest(
    dashboard: TestClient, ready: Path
) -> None:
    build(dashboard)

    assert built_files(ready) == [
        "Mustermann_Anlagen.pdf",
        "Mustermann_Anschreiben.pdf",
        "Mustermann_Lebenslauf.pdf",
    ]
    packet = ready / "packet"
    assert texts((packet / "Mustermann_Anschreiben.pdf").read_bytes()) == [LETTER_TEXT]
    assert texts((packet / "Mustermann_Lebenslauf.pdf").read_bytes()) == texts(RESUME)
    assert texts((packet / "Mustermann_Anlagen.pdf").read_bytes()) == [
        "Certificate in welding",
        "Zeugnis from a shipyard",
    ]
    # The Documents stay as they are, apart from what was built.
    assert (ready / "Lebenslauf.pdf").read_bytes() == RESUME


@pytest.mark.parametrize(
    ("shape", "files"),
    [
        ("everything", ["Mustermann_Bewerbung.pdf"]),
        ("letter-and-rest", ["Mustermann_Anlagen.pdf", "Mustermann_Anschreiben.pdf"]),
        (
            "letter-resume-and-rest",
            ["Mustermann_Anlagen.pdf", "Mustermann_Anschreiben.pdf", "Mustermann_Lebenslauf.pdf"],
        ),
        ("resume-and-rest", ["Mustermann_Anlagen.pdf", "Mustermann_Lebenslauf.pdf"]),
        (
            "each",
            ["Lebenslauf.pdf", "Mustermann_Anschreiben.pdf", "certificate.pdf", "zeugnis.pdf"],
        ),
    ],
)
def test_each_shape_builds_its_files_under_their_names(
    dashboard: TestClient, ready: Path, shape: str, files: list[str]
) -> None:
    build(dashboard, shape)

    assert built_files(ready) == files


def test_everything_in_one_has_the_letter_first_the_resume_next_and_the_rest_in_order(
    dashboard: TestClient, ready: Path
) -> None:
    build(dashboard, "everything")

    assert texts((ready / "packet" / "Mustermann_Bewerbung.pdf").read_bytes()) == [
        LETTER_TEXT,
        "Resume of Erika Mustermann",
        "Resume, second page",
        "Certificate in welding",
        "Zeugnis from a shipyard",
    ]


def test_the_letter_goes_first_in_the_rest_when_only_the_resume_is_apart(
    dashboard: TestClient, ready: Path
) -> None:
    page = build(dashboard, "resume-and-rest")

    assert texts((ready / "packet" / "Mustermann_Lebenslauf.pdf").read_bytes()) == texts(RESUME)
    assert texts((ready / "packet" / "Mustermann_Anlagen.pdf").read_bytes()) == [
        LETTER_TEXT,
        "Certificate in welding",
        "Zeugnis from a shipyard",
    ]
    assert page["packet"] == ["Mustermann_Lebenslauf.pdf", "Mustermann_Anlagen.pdf"]


def test_the_rest_follows_the_order_of_the_documents_with_the_resume_first(
    dashboard: TestClient, ready: Path
) -> None:
    for _ in range(2):
        do(dashboard, f"{PAGE}/documents/move", name="zeugnis.pdf", up=True)

    build(dashboard, "letter-and-rest")

    assert texts((ready / "packet" / "Mustermann_Anlagen.pdf").read_bytes()) == [
        "Resume of Erika Mustermann",
        "Resume, second page",
        "Zeugnis from a shipyard",
        "Certificate in welding",
    ]


def test_one_file_per_document_keeps_each_documents_bytes(
    dashboard: TestClient, ready: Path
) -> None:
    picture = photo()
    upload(dashboard, "photo.png", picture)

    build(dashboard, "each")

    packet = ready / "packet"
    assert (packet / "photo.png").read_bytes() == picture
    assert (packet / "certificate.pdf").read_bytes() == CERTIFICATE
    assert (packet / "Mustermann_Anschreiben.pdf").read_bytes() == PDF


def test_an_image_becomes_one_page_of_a_merged_pdf(dashboard: TestClient, ready: Path) -> None:
    upload(dashboard, "photo.png", photo())

    build(dashboard, "letter-and-rest")

    reader = pypdf.PdfReader(io.BytesIO((ready / "packet" / "Mustermann_Anlagen.pdf").read_bytes()))
    assert len(reader.pages) == 5
    page = reader.pages[4]
    assert len(page.images) == 1
    # An A4 page, like the Letter's.
    assert (round(float(page.mediabox.width)), round(float(page.mediabox.height))) == (595, 842)


def test_the_letter_is_printed_as_the_letters_own_pdf_is(
    dashboard: TestClient, ready: Path, printer: RememberedPages
) -> None:
    letter_pdf = dashboard.get(f"{PAGE}/letter.pdf")
    assert letter_pdf.status_code == 200

    build(dashboard)

    assert len(printer.printed) == 2
    assert printer.printed[0] == printer.printed[1]


def test_the_built_files_are_offered_for_download(dashboard: TestClient, ready: Path) -> None:
    page = build(dashboard)

    assert page["packet"] == [
        "Mustermann_Anschreiben.pdf",
        "Mustermann_Lebenslauf.pdf",
        "Mustermann_Anlagen.pdf",
    ]
    for name in page["packet"]:
        downloaded = dashboard.get(f"{PAGE}/packet/{name}")
        assert downloaded.status_code == 200
        assert downloaded.content == (ready / "packet" / name).read_bytes()
        assert downloaded.headers["content-type"] == "application/pdf"
        assert f'attachment; filename="{name}"' == downloaded.headers["content-disposition"]


def test_one_file_per_document_is_offered_in_the_order_of_the_documents(
    dashboard: TestClient, ready: Path
) -> None:
    page = build(dashboard, "each")

    assert page["packet"] == [
        "Mustermann_Anschreiben.pdf",
        "certificate.pdf",
        "Lebenslauf.pdf",
        "zeugnis.pdf",
    ]


def test_only_a_built_file_can_be_downloaded(dashboard: TestClient, ready: Path) -> None:
    build(dashboard)

    assert dashboard.get(f"{PAGE}/packet/Mustermann_Bewerbung.pdf").status_code == 404
    assert dashboard.get(f"{PAGE}/packet/..%2Fapplication.yaml").status_code == 404
    assert dashboard.get(f"{PAGE}/packet/.draft").status_code == 404


def test_building_again_replaces_the_files_built_before(dashboard: TestClient, ready: Path) -> None:
    build(dashboard, "each")

    page = build(dashboard, "everything")

    assert built_files(ready) == ["Mustermann_Bewerbung.pdf"]
    assert page["packet"] == ["Mustermann_Bewerbung.pdf"]


def test_building_is_committed_with_the_files_it_wrote_and_removed(
    dashboard: TestClient, ready: Path, committer: RememberedCommits
) -> None:
    build(dashboard, "each")
    build(dashboard, "everything")

    last = committer.commits[-1]
    assert last.message == f"Build Packet of {FOLDER}"
    assert last.paths == [ready / "packet"]


def test_a_failed_commit_says_so_and_the_files_are_built(
    dashboard: TestClient, ready: Path, committer: RememberedCommits
) -> None:
    committer.commit_failure = "the disk is full"

    why = not_built(dashboard, status=500)

    assert "could not be committed: the disk is full" in why
    assert look(dashboard, PAGE)["packet"] != []
    assert built_files(ready) != []


def test_nothing_is_built_while_the_application_is_not_todo(
    dashboard: TestClient, ready: Path
) -> None:
    do(dashboard, f"{PAGE}/status", status="waiting")
    assert look(dashboard, PAGE)["status"] == "waiting"

    assert not_built(dashboard, "everything") == (
        "This Application is Waiting, so no Packet can be built for it. Set it back to To do to "
        "build one."
    )
    assert built_files(ready) == []


def test_nothing_is_built_without_a_letter(
    dashboard: TestClient, write_application: WriteApplication, data_dir: Path
) -> None:
    write_application(FOLDER, RECORD)
    say_who(data_dir)

    why = not_built(dashboard)

    assert why == "This Application has no Letter yet, and a Packet begins with it."
    assert not (data_dir / "applications" / FOLDER / "packet").exists()


def test_nothing_is_built_while_a_revision_waits(
    dashboard: TestClient, ready: Path, data_dir: Path, model: ScriptedModel
) -> None:
    write_brief(data_dir)
    do(dashboard, f"{PAGE}/letter/say", message="Shorter, please.")
    model.answers.append(ANSWER.replace("Kind regards", "Best regards"))
    fetch_next_answer(dashboard)

    why = not_built(dashboard)

    assert why == "A Revision is waiting: accept or reject it first."
    assert built_files(ready) == []


def test_nothing_is_built_while_an_answer_is_under_way(
    dashboard: TestClient, ready: Path, data_dir: Path
) -> None:
    write_brief(data_dir)
    do(dashboard, f"{PAGE}/letter/say", message="Shorter, please.")

    why = not_built(dashboard)

    assert why.startswith("An answer about its Letter is under way, so no Packet can be built yet")
    assert built_files(ready) == []


def test_without_a_printer_the_page_says_no_packet_can_be_built(
    without_a_printer: TestClient, write_application: WriteApplication, data_dir: Path
) -> None:
    write_application(FOLDER, RECORD)
    say_who(data_dir)
    do(without_a_printer, f"{PAGE}/letter/edit", body=BODY)

    page = look(without_a_printer, PAGE)

    why = "No Packet can be built: this service was started without a printer."
    assert page["no_packet_printer"] == why
    assert not_built(without_a_printer, "everything") == why
    assert not (data_dir / "applications" / FOLDER / "packet").exists()


def test_nothing_is_built_without_the_applicants_surname(
    dashboard: TestClient, ready: Path, data_dir: Path
) -> None:
    (data_dir / "letter" / "applicant.yaml").unlink()

    why = not_built(dashboard)

    assert "until letter/applicant.yaml in the data directory names the surname" in why
    assert built_files(ready) == []


def test_a_surname_that_cannot_name_a_file_builds_nothing(
    dashboard: TestClient, ready: Path, data_dir: Path
) -> None:
    say_who(data_dir, "surname: ../Mustermann\n")

    why = not_built(dashboard)

    assert why == ("The surname in letter/applicant.yaml cannot name a file: '../Mustermann'.")
    assert built_files(ready) == []


@pytest.mark.parametrize("shape", ["letter-resume-and-rest", "resume-and-rest"])
def test_a_file_for_the_resume_needs_a_document_recognised_as_the_resume(
    dashboard: TestClient, ready: Path, shape: str
) -> None:
    do(dashboard, f"{PAGE}/documents/remove", name="Lebenslauf.pdf")

    why = not_built(dashboard, shape)

    assert why.startswith("No Document is taken for the resume")
    assert built_files(ready) == []
    # The other shapes do without one.
    build(dashboard, "letter-and-rest")
    assert texts((ready / "packet" / "Mustermann_Anlagen.pdf").read_bytes()) == [
        "Certificate in welding",
        "Zeugnis from a shipyard",
    ]


def test_with_nothing_but_the_letter_there_is_no_file_for_the_rest(
    dashboard: TestClient, ready: Path
) -> None:
    for name in ("certificate.pdf", "zeugnis.pdf"):
        do(dashboard, f"{PAGE}/documents/remove", name=name)

    build(dashboard)

    assert built_files(ready) == ["Mustermann_Anschreiben.pdf", "Mustermann_Lebenslauf.pdf"]


def test_a_document_that_cannot_be_read_builds_nothing_and_is_named(
    dashboard: TestClient, ready: Path
) -> None:
    upload(dashboard, "scan.pdf", b"%PDF-1.7 not really a PDF")

    why = not_built(dashboard, "everything")

    assert why.startswith("scan.pdf could not be read")
    assert built_files(ready) == []


def test_the_real_printers_letter_is_merged_first(
    data_dir: Path,
    clock: SettableClock,
    network: Pages,
    committer: RememberedCommits,
    model: ScriptedModel,
    write_application: WriteApplication,
) -> None:
    if reason := no_chromium():
        pytest.skip(reason)
    real = TestClient(
        create_app(
            data_dir=data_dir,
            clock=clock,
            network=network,
            committer=committer,
            model=model,
            printer=ChromiumPrinter(),
            sleep=lambda seconds: None,
        )
    )
    ready(real, write_application, data_dir)

    build(real, "everything")

    pages = texts(
        (data_dir / "applications" / FOLDER / "packet" / "Mustermann_Bewerbung.pdf").read_bytes()
    )
    assert len(pages) == 5
    assert "towing tanks are where I learned" in pages[0]
    assert pages[1:] == [
        "Resume of Erika Mustermann",
        "Resume, second page",
        "Certificate in welding",
        "Zeugnis from a shipyard",
    ]
