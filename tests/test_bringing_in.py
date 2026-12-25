"""The form that creates an Application, and a Posting brought in by hand with it.

Every title, link, company and Posting here is invented.
"""

import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest
import yaml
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
from jobs.guess import link_in
from test_proposals import write_posting

FOLDER = "nordwind-robotics/2026-09-18-simulation-engineer"
LINK = "https://www.stellenwerk.example/jobs/4711"
TEXT = "You build simulations of towing tanks.\nYou measure before you believe."


def opened(dashboard: TestClient, **query: str) -> Answer:
    """The form that creates an Application, opened at an address carrying `query`."""
    return look(dashboard, f"/api/applications/new?{urlencode(query)}")


def create(dashboard: TestClient, **entered: str) -> Answer:
    """Hand in the form, and give back which Application it led to."""
    return do(dashboard, "/api/applications", **entered)


def page_of(dashboard: TestClient, created: Answer) -> Answer:
    """The page of the Application a Create led to."""
    return look(dashboard, f"/api/applications/{created['folder']}")


def posting_in(data_dir: Path, folder: str = FOLDER) -> dict[str, Any]:
    text = (data_dir / "applications" / folder / "posting.yaml").read_text(encoding="utf-8")
    record = yaml.safe_load(text)
    assert isinstance(record, dict)
    return record


def test_opened_on_its_own_the_form_is_empty(dashboard: TestClient) -> None:
    assert opened(dashboard) == {
        "company": "",
        "role": "",
        "link": "",
        "deadline": "",
        "text": "",
        "holder": None,
    }


def test_opened_with_a_title_a_link_and_a_text_it_shows_them_and_creates_nothing(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    page = opened(
        dashboard,
        title="Simulation Engineer at Nordwind Robotics | Stellenwerk",
        link=LINK,
        text=TEXT,
    )

    assert page == {
        "company": "Nordwind Robotics",
        "role": "Simulation Engineer",
        "link": LINK,
        "deadline": "",
        "text": TEXT,
        "holder": None,
    }
    assert not (data_dir / "applications").exists()
    assert committer.commits == []


@pytest.mark.parametrize(
    ("title", "link", "company", "role"),
    [
        (
            "Simulation Engineer at Nordwind Robotics | Stellenwerk",
            LINK,
            "Nordwind Robotics",
            "Simulation Engineer",
        ),
        (
            "Simulation Engineer at Nordwind Robotics",
            "",
            "Nordwind Robotics",
            "Simulation Engineer",
        ),
        (
            "Nordwind Robotics is hiring a Simulation Engineer - Stellenwerk",
            LINK,
            "Nordwind Robotics",
            "Simulation Engineer",
        ),
        (
            "Helios Antriebe is hiring: Test Engineer (m/w/d) – Stellenwerk.example",
            LINK,
            "Helios Antriebe",
            "Test Engineer (m/w/d)",
        ),
        (
            "Prüfingenieur (m/w/d) bei Helios Antriebe · Jobbörse Nord",
            "https://jobboerse-nord.example/stelle/12",
            "Helios Antriebe",
            "Prüfingenieur (m/w/d)",
        ),
        (
            "Join us and shape the future of towing tanks | Stellenwerk",
            LINK,
            "",
            "Join us and shape the future of towing tanks",
        ),
        (
            "Simulation Engineer – Nordwind Robotics",
            LINK,
            "",
            "Simulation Engineer – Nordwind Robotics",
        ),
    ],
)
def test_a_title_proposes_the_company_and_role_a_reader_would(
    dashboard: TestClient, title: str, link: str, company: str, role: str
) -> None:
    page = opened(dashboard, title=title, link=link)

    assert page["company"] == company
    assert page["role"] == role


def test_a_company_or_role_in_the_address_is_shown_instead_of_a_guess(
    dashboard: TestClient,
) -> None:
    page = opened(
        dashboard, title="Simulation Engineer at Nordwind Robotics", company="Nordwind AG"
    )

    assert page["company"] == "Nordwind AG"
    assert page["role"] == ""


@pytest.mark.parametrize("text", [f"{LINK}\n{TEXT}", f"{TEXT}\n\n{LINK}", f"  {LINK}  "])
def test_a_link_at_the_start_or_end_of_the_text_becomes_the_link(
    dashboard: TestClient, text: str
) -> None:
    page = opened(dashboard, text=text)

    assert page["link"] == LINK
    assert page["text"] == ("" if text.strip() == LINK else TEXT)


def test_a_link_in_the_text_stays_there_when_a_link_was_given(dashboard: TestClient) -> None:
    page = opened(dashboard, link="https://www.stellenwerk.example/jobs/12", text=f"{TEXT}\n{LINK}")

    assert page["link"] == "https://www.stellenwerk.example/jobs/12"
    assert page["text"] == f"{TEXT}\n{LINK}"


def test_a_long_run_of_spaces_in_the_text_does_not_slow_the_form_down() -> None:
    text = "Simulation Engineer" + " " * 50_000 + "Hamburg"

    started = time.perf_counter()
    link, left = link_in(text)

    # Seconds, when the time grows with the square of the length.
    assert time.perf_counter() - started < 1
    assert (link, left) == ("", text)


def test_a_link_in_the_middle_of_the_text_stays_there(dashboard: TestClient) -> None:
    text = f"Apply at {LINK} until Friday."

    page = opened(dashboard, text=text)

    assert page["link"] == ""
    assert page["text"] == text


def test_create_writes_the_application_and_its_posting_in_one_commit_and_leads_to_its_page(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    created = create(
        dashboard,
        company="Nordwind Robotics",
        role="Simulation Engineer",
        link=LINK,
        deadline="2026-10-15",
        text=TEXT.replace("\n", "\r\n"),
    )

    assert created == {"folder": FOLDER, "created": True, "text": ""}
    record = yaml.safe_load(
        (data_dir / "applications" / FOLDER / "application.yaml").read_text(encoding="utf-8")
    )
    assert record["status"] == "todo"
    assert str(record["date"]) == "2026-09-18"
    posting = posting_in(data_dir)
    assert posting["company"] == "Nordwind Robotics"
    assert posting["role"] == "Simulation Engineer"
    assert posting["url"] == LINK
    assert posting["description"] == TEXT
    assert str(posting["deadline"]) == "2026-10-15"
    assert str(posting["brought_in_by_hand"]) == "2026-09-18"
    (commit,) = committer.commits
    directory = data_dir / "applications" / FOLDER
    assert {directory / "application.yaml", directory / "posting.yaml"} <= set(commit.paths)


def test_a_text_alone_brings_in_a_posting_without_a_link(
    dashboard: TestClient, data_dir: Path
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", text=TEXT)

    posting = posting_in(data_dir)
    assert "url" not in posting
    assert "deadline" not in posting
    assert posting["description"] == TEXT


def test_a_link_alone_brings_in_a_posting_without_a_text(
    dashboard: TestClient, data_dir: Path
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK)

    posting = posting_in(data_dir)
    assert posting["url"] == LINK
    assert "description" not in posting


def test_a_link_handed_in_inside_the_text_is_kept_as_the_link(
    dashboard: TestClient, data_dir: Path
) -> None:
    create(
        dashboard, company="Nordwind Robotics", role="Simulation Engineer", text=f"{TEXT}\n{LINK}"
    )

    posting = posting_in(data_dir)
    assert posting["url"] == LINK
    assert posting["description"] == TEXT


def test_company_and_role_alone_create_an_application_with_no_posting(
    dashboard: TestClient, data_dir: Path
) -> None:
    created = create(
        dashboard, company="Nordwind Robotics", role="Simulation Engineer", link="", text="  "
    )

    assert created == {"folder": FOLDER, "created": True, "text": ""}
    assert not (data_dir / "applications" / FOLDER / "posting.yaml").exists()
    page = page_of(dashboard, created)
    assert page["posting"] is None
    assert page["posting_problem"] is None


@pytest.mark.parametrize(
    ("entered", "complaint"),
    [
        (
            {"company": ""},
            "The company needs at least one letter or digit to name the folder after.",
        ),
        (
            {"deadline": "next Friday"},
            "The deadline has to be a date written as YYYY-MM-DD.",
        ),
        (
            {"link": "javascript:alert(1)"},
            "The link has to be an address beginning with http:// or https://.",
        ),
    ],
)
def test_a_refused_create_says_why_and_creates_nothing(
    dashboard: TestClient,
    data_dir: Path,
    committer: RememberedCommits,
    entered: dict[str, str],
    complaint: str,
) -> None:
    form: dict[str, Any] = {
        "company": "Nordwind Robotics",
        "role": "Simulation Engineer",
        "link": LINK,
        "deadline": "2026-10-15",
        "text": TEXT,
        **entered,
    }

    assert refused(dashboard, "/api/applications", **form) == complaint

    assert not list((data_dir / "applications").glob("*/*"))
    assert committer.commits == []


def test_the_applications_page_shows_the_posting_and_says_it_was_brought_in_by_hand(
    dashboard: TestClient,
) -> None:
    text = "<script>alert('run')</script>\n<b>Second</b> line"

    created = create(
        dashboard,
        company="Nordwind Robotics",
        role="Simulation Engineer",
        link=LINK,
        deadline="2026-10-15",
        text=text,
    )

    posting = page_of(dashboard, created)["posting"]
    assert posting["url"] == LINK
    assert posting["deadline"] == "2026-10-15"
    assert posting["brought_in_by_hand"] == "2026-09-18"
    assert posting["description"] == text


def test_a_posting_brought_in_by_hand_is_on_no_sources_page_and_in_no_proposals(
    dashboard: TestClient,
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK, text=TEXT)

    assert look(dashboard, "/api/sources") == {"sources": [], "problems": [], "registrations": []}
    proposals = do(dashboard, "/api/proposals/show")
    assert proposals["proposals"] == []
    assert proposals["left_out"] == []


def test_a_first_version_of_the_letter_is_written_from_the_postings_text(
    dashboard: TestClient, data_dir: Path, model: ScriptedModel
) -> None:
    (data_dir / "brief.md").write_text("I write plainly.", encoding="utf-8")
    created = create(
        dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK, text=TEXT
    )
    model.answers.append("A first version.\n\n<letter>\nDear Sir or Madam,\n</letter>\n")
    assert page_of(dashboard, created)["letter"]["first_version_can_be_asked_for"]

    do(dashboard, f"/api/applications/{FOLDER}/letter/ask")
    fetch_next_answer(dashboard)

    (prompt,) = model.asked
    assert TEXT in prompt


def test_nothing_is_fetched_while_a_posting_is_brought_in(
    dashboard: TestClient, network: Pages
) -> None:
    opened(dashboard, title="Simulation Engineer at Nordwind Robotics", link=LINK, text=TEXT)
    created = create(
        dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK, text=TEXT
    )
    page_of(dashboard, created)
    refused(
        dashboard,
        "/api/applications",
        company="",
        role="Simulation Engineer",
        link="https://www.stellenwerk.example/jobs/12",
        text=TEXT,
    )

    assert network.fetched == []
    assert network.rendered == []


def already_brought_in(dashboard: TestClient, created: Answer) -> Answer:
    """The page of the Application a Create led to, which has to have found its link on record."""
    assert created["created"] is False
    return page_of(dashboard, created)


@pytest.mark.parametrize(
    "again",
    [
        LINK,
        f"{LINK}#apply",
        f"{LINK}?utm_source=newsletter&utm_medium=email",
        f"{LINK}?fbclid=abc123",
        "https://WWW.Stellenwerk.Example/jobs/4711",
    ],
)
def test_the_same_link_again_creates_nothing_and_leads_to_the_application_that_holds_it(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits, again: str
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK, text=TEXT)

    created = create(dashboard, company="Nordwind AG", role="Simulation lead", link=again)

    assert created == {"folder": FOLDER, "created": False, "text": ""}
    assert already_brought_in(dashboard, created)["company"] == "Nordwind Robotics"
    assert [
        path.relative_to(data_dir / "applications").as_posix()
        for path in sorted((data_dir / "applications").glob("*/*"))
    ] == [FOLDER]
    assert len(committer.commits) == 1
    assert posting_in(data_dir)["description"] == TEXT


def test_a_link_handed_in_inside_the_text_is_found_on_record_too(
    dashboard: TestClient, data_dir: Path
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK, text=TEXT)

    created = create(dashboard, company="Nordwind AG", role="Lead", text=f"{TEXT}\n{LINK}#top")

    assert created == {"folder": FOLDER, "created": False, "text": ""}
    assert not (data_dir / "applications" / "nordwind-ag").exists()


def test_the_link_of_a_posting_pursued_at_the_pursue_gate_is_on_record(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    write_posting(data_dir, "doctoral-researcher")
    do(dashboard, "/api/proposals/show")
    do(dashboard, "/api/proposals", postings=["hafenstadt/doctoral-researcher"])
    pursued = "hafenstadt-institute-of-technology/2026-09-18-doctoral-researcher"
    commits = len(committer.commits)

    created = create(
        dashboard,
        company="Hafenstadt Institute of Technology",
        role="Doctoral researcher",
        link="https://PORTAL.example/jobs/posting/doctoral-researcher?utm_campaign=autumn#top",
        text=TEXT,
    )

    assert created == {"folder": pursued, "created": False, "text": ""}
    posting = already_brought_in(dashboard, created)["posting"]
    assert posting["description"] == "Research position in experimental fluid dynamics."
    assert len(committer.commits) == commits
    assert [path.name for path in (data_dir / "applications").glob("*/*")] == [
        pursued.split("/")[1]
    ]


def test_a_different_link_is_not_on_record(dashboard: TestClient, data_dir: Path) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK)

    created = create(
        dashboard, company="Nordwind Robotics", role="Test Engineer", link=f"{LINK}?page=2"
    )

    assert created["created"] is True
    assert len(list((data_dir / "applications").glob("*/*"))) == 2


def test_applications_without_links_never_match(dashboard: TestClient, data_dir: Path) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", text=TEXT)
    create(dashboard, company="Helios Antriebe", role="Test Engineer")

    created = create(dashboard, company="Nordwind Robotics", role="Test Engineer", text=TEXT)

    assert created["created"] is True
    assert len(list((data_dir / "applications").glob("*/*"))) == 3


def test_nothing_is_fetched_to_find_a_link_on_record(dashboard: TestClient, network: Pages) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK)
    created = create(dashboard, company="Nordwind AG", role="Lead", link=f"{LINK}#top")
    page_of(dashboard, created)

    assert network.fetched == []
    assert network.rendered == []
