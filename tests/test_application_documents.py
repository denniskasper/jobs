"""An Application's Documents: what it will send, in order, changed on its page until it is sent.

Every company, role and file here is invented.
"""

from pathlib import Path
from typing import Any

import yaml
from starlette.testclient import TestClient

from conftest import Answer, RememberedCommits, WriteApplication, do, look, refused

RESUME = b"%PDF-1.7 an invented resume"
CERTIFICATE = b"%PDF-1.7 an invented certificate"
PHOTO = b"\x89PNG\r\n\x1a\n an invented photo"
FORM = b"\xff\xd8\xff\xe0 an invented form, scanned"

NORDWIND = "nordwind-robotics/2026-09-18-simulation-engineer"
HELIOS = "helios-antriebe/2026-09-18-test-engineer"


def share(dashboard: TestClient, name: str, content: bytes) -> None:
    added = dashboard.post("/api/documents", files={"file": (name, content)})
    assert added.status_code == 200, added.text


def create(dashboard: TestClient, company: str, role: str) -> None:
    do(dashboard, "/api/applications", company=company, role=role)


def create_nordwind(dashboard: TestClient) -> None:
    create(dashboard, "Nordwind Robotics", "Simulation Engineer")


def create_helios(dashboard: TestClient) -> None:
    create(dashboard, "Helios Antriebe", "Test Engineer")


def listed(dashboard: TestClient, folder: str) -> list[str]:
    """The Documents the Application's page lists, in the order it lists them."""
    return [each["name"] for each in look(dashboard, f"/api/applications/{folder}")["documents"]]


def shared_names(dashboard: TestClient) -> list[str]:
    """What the Documents tab lists."""
    return [each["name"] for each in look(dashboard, "/api/documents")["documents"]]


def record(data_dir: Path, folder: str) -> dict[str, Any]:
    text = (data_dir / "applications" / folder / "application.yaml").read_text(encoding="utf-8")
    loaded = yaml.safe_load(text)
    assert isinstance(loaded, dict)
    return loaded


def upload(dashboard: TestClient, folder: str, name: str, content: bytes) -> Answer:
    uploaded = dashboard.post(
        f"/api/applications/{folder}/documents/upload", files={"file": (name, content)}
    )
    assert uploaded.status_code == 200, uploaded.text
    page: Answer = uploaded.json()
    return page


def refused_upload(
    dashboard: TestClient, address: str, name: str, content: bytes, status: int = 422
) -> str:
    """Upload a file, which has to be refused with `status`, and give back why."""
    refusal = dashboard.post(address, files={"file": (name, content)})
    assert refusal.status_code == status, refusal.text
    why: str = refusal.json()["detail"]
    return why


def add(dashboard: TestClient, folder: str, name: str) -> Answer:
    return do(dashboard, f"/api/applications/{folder}/documents/add", name=name)


def remove(dashboard: TestClient, folder: str, name: str) -> Answer:
    return do(dashboard, f"/api/applications/{folder}/documents/remove", name=name)


def move(dashboard: TestClient, folder: str, name: str, *, up: bool) -> Answer:
    return do(dashboard, f"/api/applications/{folder}/documents/move", name=name, up=up)


def set_status(dashboard: TestClient, folder: str, status: str) -> None:
    do(dashboard, f"/api/applications/{folder}/status", status=status)


def test_a_new_application_starts_with_every_shared_document_in_the_tabs_order(
    dashboard: TestClient, data_dir: Path
) -> None:
    share(dashboard, "zeugnis.pdf", CERTIFICATE)
    share(dashboard, "resume.pdf", RESUME)
    share(dashboard, "photo.png", PHOTO)

    create_nordwind(dashboard)

    assert listed(dashboard, NORDWIND) == ["photo.png", "resume.pdf", "zeugnis.pdf"]
    assert record(data_dir, NORDWIND)["documents"] == [
        {"shared": "photo.png"},
        {"shared": "resume.pdf"},
        {"shared": "zeugnis.pdf"},
    ]


def test_an_existing_application_keeps_the_shared_documents_it_is_linked_to(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    share(dashboard, "certificate.pdf", CERTIFICATE)
    share(dashboard, "photo.png", PHOTO)
    path = write_application(
        "tuhh/2026-08-01-research-engineer",
        "company: TUHH\nrole: Research Engineer\ndate: 2026-08-01\nstatus: todo\n",
    )
    folder = path.parent
    store = data_dir / "documents" / "store"
    (stored_resume,) = [each for each in store.iterdir() if each.read_bytes() == RESUME]
    (stored_photo,) = [each for each in store.iterdir() if each.read_bytes() == PHOTO]
    (folder / "resume.pdf").symlink_to(Path("../../../documents/store") / stored_resume.name)
    (folder / "photo.png").symlink_to(Path("../../../documents/store") / stored_photo.name)

    assert listed(dashboard, "tuhh/2026-08-01-research-engineer") == ["photo.png", "resume.pdf"]


def test_a_shared_document_can_be_added_to_an_application_made_before_it(
    dashboard: TestClient, data_dir: Path
) -> None:
    create_nordwind(dashboard)
    share(dashboard, "resume.pdf", RESUME)

    page = add(dashboard, NORDWIND, "resume.pdf")

    assert page["documents"] == [{"name": "resume.pdf", "shared": True, "size": len(RESUME)}]
    assert listed(dashboard, NORDWIND) == ["resume.pdf"]
    assert (data_dir / "applications" / NORDWIND / "resume.pdf").read_bytes() == RESUME


def test_the_page_offers_only_the_shared_documents_the_application_does_not_hold(
    dashboard: TestClient,
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    create_nordwind(dashboard)
    share(dashboard, "certificate.pdf", CERTIFICATE)

    assert look(dashboard, f"/api/applications/{NORDWIND}")["to_add"] == ["certificate.pdf"]


def test_removing_a_shared_document_leaves_the_tab_and_the_other_applications_alone(
    dashboard: TestClient, data_dir: Path
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    share(dashboard, "certificate.pdf", CERTIFICATE)
    create_nordwind(dashboard)
    create_helios(dashboard)

    remove(dashboard, NORDWIND, "certificate.pdf")

    assert listed(dashboard, NORDWIND) == ["resume.pdf"]
    assert not (data_dir / "applications" / NORDWIND / "certificate.pdf").exists()
    assert listed(dashboard, HELIOS) == ["certificate.pdf", "resume.pdf"]
    assert shared_names(dashboard) == ["certificate.pdf", "resume.pdf"]
    assert any(
        each.read_bytes() == CERTIFICATE for each in (data_dir / "documents" / "store").iterdir()
    )


def test_a_file_uploaded_to_one_application_appears_only_there(
    dashboard: TestClient, data_dir: Path
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    create_nordwind(dashboard)
    create_helios(dashboard)

    page = upload(dashboard, NORDWIND, "form.jpg", FORM)

    assert page["documents"] == [
        {"name": "resume.pdf", "shared": True, "size": len(RESUME)},
        {"name": "form.jpg", "shared": False, "size": len(FORM)},
    ]
    assert listed(dashboard, NORDWIND) == ["resume.pdf", "form.jpg"]
    held = data_dir / "applications" / NORDWIND / "form.jpg"
    assert held.read_bytes() == FORM and not held.is_symlink()
    assert listed(dashboard, HELIOS) == ["resume.pdf"]
    assert shared_names(dashboard) == ["resume.pdf"]
    assert record(data_dir, NORDWIND)["documents"][-1] == {"own": "form.jpg"}


def test_a_file_of_its_own_can_be_removed(dashboard: TestClient, data_dir: Path) -> None:
    create_nordwind(dashboard)
    upload(dashboard, NORDWIND, "tailored-resume.pdf", RESUME)

    remove(dashboard, NORDWIND, "tailored-resume.pdf")

    assert listed(dashboard, NORDWIND) == []
    assert not (data_dir / "applications" / NORDWIND / "tailored-resume.pdf").exists()


def test_documents_can_be_moved_up_and_down_and_the_order_is_kept(
    dashboard: TestClient, data_dir: Path
) -> None:
    share(dashboard, "certificate.pdf", CERTIFICATE)
    share(dashboard, "resume.pdf", RESUME)
    create_nordwind(dashboard)
    upload(dashboard, NORDWIND, "photo.png", PHOTO)

    move(dashboard, NORDWIND, "resume.pdf", up=True)
    move(dashboard, NORDWIND, "photo.png", up=True)
    move(dashboard, NORDWIND, "resume.pdf", up=False)

    assert listed(dashboard, NORDWIND) == ["photo.png", "resume.pdf", "certificate.pdf"]
    assert [next(iter(each.values())) for each in record(data_dir, NORDWIND)["documents"]] == [
        "photo.png",
        "resume.pdf",
        "certificate.pdf",
    ]


def test_moving_the_first_one_up_changes_nothing(
    dashboard: TestClient, committer: RememberedCommits
) -> None:
    share(dashboard, "certificate.pdf", CERTIFICATE)
    share(dashboard, "resume.pdf", RESUME)
    create_nordwind(dashboard)
    made = len(committer.commits)

    move(dashboard, NORDWIND, "certificate.pdf", up=True)
    move(dashboard, NORDWIND, "resume.pdf", up=False)

    assert listed(dashboard, NORDWIND) == ["certificate.pdf", "resume.pdf"]
    assert len(committer.commits) == made


def test_an_upload_that_is_no_pdf_or_image_is_refused_on_the_application_page(
    dashboard: TestClient, data_dir: Path
) -> None:
    create_nordwind(dashboard)

    address = f"/api/applications/{NORDWIND}/documents/upload"
    for name, content in (
        ("letter.docx", b"PK\x03\x04 an invented word file"),
        ("notes.txt", b"invented notes"),
        ("resume.pdf", b"PK\x03\x04 a word file named as a PDF"),
    ):
        why = refused_upload(dashboard, address, name, content)
        assert why == f"Only a PDF, JPG or PNG can be a Document, and {name} is none of them."

    assert listed(dashboard, NORDWIND) == []
    assert sorted(each.name for each in (data_dir / "applications" / NORDWIND).iterdir()) == [
        "application.yaml"
    ]


def test_an_upload_that_is_no_pdf_or_image_is_refused_on_the_documents_tab(
    dashboard: TestClient, data_dir: Path
) -> None:
    why = refused_upload(
        dashboard, "/api/documents", "letter.docx", b"PK\x03\x04 an invented word file"
    )

    assert why == "Only a PDF, JPG or PNG can be a Document, and letter.docx is none of them."
    assert not (data_dir / "documents").exists()


def test_an_upload_under_a_name_the_application_holds_already_is_refused(
    dashboard: TestClient, data_dir: Path
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    create_nordwind(dashboard)

    address = f"/api/applications/{NORDWIND}/documents/upload"
    why = refused_upload(dashboard, address, "resume.pdf", CERTIFICATE)

    assert why == "This Application holds a Document called resume.pdf already."
    assert (data_dir / "applications" / NORDWIND / "resume.pdf").read_bytes() == RESUME
    assert listed(dashboard, NORDWIND) == ["resume.pdf"]


def test_a_sent_application_lists_its_documents_and_takes_no_changes(
    dashboard: TestClient, data_dir: Path
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    create_nordwind(dashboard)
    upload(dashboard, NORDWIND, "form.jpg", FORM)
    share(dashboard, "certificate.pdf", CERTIFICATE)
    set_status(dashboard, NORDWIND, "waiting")
    # Ever sent is sent, whatever it stands at now.
    set_status(dashboard, NORDWIND, "todo")

    assert look(dashboard, f"/api/applications/{NORDWIND}")["sent"] is True
    assert listed(dashboard, NORDWIND) == ["resume.pdf", "form.jpg"]

    documents = f"/api/applications/{NORDWIND}/documents"
    for why in (
        refused(dashboard, f"{documents}/add", name="certificate.pdf"),
        refused(dashboard, f"{documents}/remove", name="form.jpg"),
        refused(dashboard, f"{documents}/move", name="form.jpg", up=True),
        refused_upload(dashboard, f"{documents}/upload", "photo.png", PHOTO),
    ):
        assert why == (
            "Simulation Engineer at Nordwind Robotics was sent, so its Documents stay as they are."
        )
    assert listed(dashboard, NORDWIND) == ["resume.pdf", "form.jpg"]
    assert (data_dir / "applications" / NORDWIND / "form.jpg").exists()


def test_each_change_is_one_commit(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    folder = data_dir / "applications" / NORDWIND
    create_nordwind(dashboard)
    share(dashboard, "resume.pdf", RESUME)
    made = len(committer.commits)

    add(dashboard, NORDWIND, "resume.pdf")
    upload(dashboard, NORDWIND, "form.jpg", FORM)
    move(dashboard, NORDWIND, "form.jpg", up=True)
    remove(dashboard, NORDWIND, "resume.pdf")

    added, uploaded, moved, removed = committer.commits[made:]
    record_path = folder / "application.yaml"
    assert sorted(added.paths) == [record_path, folder / "resume.pdf"]
    assert sorted(uploaded.paths) == [record_path, folder / "form.jpg"]
    assert moved.paths == [record_path]
    assert sorted(removed.paths) == [record_path, folder / "resume.pdf"]
    assert all(NORDWIND in commit.message for commit in (added, uploaded, moved, removed))


def test_a_change_that_could_not_be_committed_says_so(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    create_nordwind(dashboard)
    committer.commit_failure = "the disk is full"

    address = f"/api/applications/{NORDWIND}/documents/upload"
    why = refused_upload(dashboard, address, "form.jpg", FORM, status=500)

    assert why.startswith(f"{NORDWIND} was written but could not be committed: the disk is full.")
    assert listed(dashboard, NORDWIND) == ["form.jpg"]


REVISED = b"%PDF-1.7 a revised invented resume, two pages longer" + b" " * 2048


def test_a_new_version_reaches_every_unsent_application_holding_it(
    dashboard: TestClient, data_dir: Path
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    create_nordwind(dashboard)
    create_helios(dashboard)

    share(dashboard, "resume.pdf", REVISED)

    for folder in (NORDWIND, HELIOS):
        assert (data_dir / "applications" / folder / "resume.pdf").read_bytes() == REVISED
        (held,) = look(dashboard, f"/api/applications/{folder}")["documents"]
        assert held == {"name": "resume.pdf", "shared": True, "size": len(REVISED)}


def test_an_application_ever_sent_keeps_the_version_it_held(
    dashboard: TestClient, data_dir: Path
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    create_nordwind(dashboard)
    create_helios(dashboard)
    set_status(dashboard, NORDWIND, "waiting")
    set_status(dashboard, NORDWIND, "todo")
    set_status(dashboard, HELIOS, "interview")

    share(dashboard, "resume.pdf", REVISED)

    for folder in (NORDWIND, HELIOS):
        assert (data_dir / "applications" / folder / "resume.pdf").read_bytes() == RESUME


def test_an_application_without_the_shared_document_is_untouched(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    create_nordwind(dashboard)
    remove(dashboard, NORDWIND, "resume.pdf")
    by_hand = write_application(
        "tuhh/2026-08-01-research-engineer",
        "company: TUHH\nrole: Research Engineer\ndate: 2026-08-01\nstatus: todo\n",
    ).parent
    (by_hand / "resume.pdf").write_bytes(b"%PDF-1.7 a resume of its own, kept by hand")

    share(dashboard, "resume.pdf", REVISED)

    assert not (data_dir / "applications" / NORDWIND / "resume.pdf").exists()
    assert listed(dashboard, NORDWIND) == []
    assert not (by_hand / "resume.pdf").is_symlink()
    assert (by_hand / "resume.pdf").read_bytes() == b"%PDF-1.7 a resume of its own, kept by hand"


def test_an_application_with_a_link_but_no_list_follows_too(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    folder = write_application(
        "tuhh/2026-08-01-research-engineer",
        "company: TUHH\nrole: Research Engineer\ndate: 2026-08-01\nstatus: todo\n",
    ).parent
    (stored_resume,) = (data_dir / "documents" / "store").iterdir()
    (folder / "resume.pdf").symlink_to(Path("../../../documents/store") / stored_resume.name)

    share(dashboard, "resume.pdf", REVISED)

    assert (folder / "resume.pdf").read_bytes() == REVISED


def test_the_new_version_is_committed_with_the_applications_it_changes(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    create_nordwind(dashboard)
    create_helios(dashboard)
    set_status(dashboard, HELIOS, "waiting")
    made = len(committer.commits)

    share(dashboard, "resume.pdf", REVISED)

    (replaced,) = committer.commits[made:]
    store = data_dir / "documents" / "store"
    (stored_revised,) = [each for each in store.iterdir() if each.read_bytes() == REVISED]
    assert sorted(replaced.paths) == sorted(
        [
            stored_revised,
            data_dir / "documents" / "shared.yaml",
            data_dir / "applications" / NORDWIND / "resume.pdf",
        ]
    )


def test_a_new_version_that_could_not_be_committed_says_so(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    share(dashboard, "resume.pdf", RESUME)
    create_nordwind(dashboard)
    committer.commit_failure = "the disk is full"

    why = refused_upload(dashboard, "/api/documents", "resume.pdf", REVISED, status=500)

    assert why.startswith("resume.pdf was stored but could not be committed: the disk is full.")
    assert (data_dir / "applications" / NORDWIND / "resume.pdf").read_bytes() == REVISED
