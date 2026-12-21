"""What the pages say when something was refused, was written and not committed, or when the
service cannot be reached, in the real browser. What a page shows may change with the very answer
that refused, and the reason has to outlive that.

Everything here is invented.
"""

import shutil
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from starlette.testclient import TestClient

from conftest import (
    Pages,
    RememberedCommits,
    ScriptedModel,
    SettableClock,
    WriteApplication,
    do,
    fetch_next_answer,
    look,
)
from test_application_documents import create_nordwind
from test_bringing_in import FOLDER as NORDWIND
from test_bringing_in import LINK, create
from test_letter_by_hand import BY_HAND
from test_letter_revision import (
    ANSWER,
    BODY,
    FOLDER,
    PAGE,
    RECORD,
    accept,
    ask_for_a_first_version,
    conversation_path,
    letter_path,
    write_brief,
)
from test_packet import build, ready
from test_proposals import on_disk, write_posting
from test_rederivation import register_institute
from test_text_later import brought_in_without_text

HERE = f"/applications/{FOLDER}"
NORDWIND_HERE = f"/applications/{NORDWIND}"
DISK = "the disk is full"


@pytest.fixture
def waiting(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> None:
    """An Application whose first version waits."""
    write_application(FOLDER, RECORD)
    write_brief(data_dir)
    model.answers.append(ANSWER)
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)


@pytest.mark.parametrize("decision", ["Accept", "Reject"])
def test_a_decision_that_was_not_committed_says_so_beside_what_became_of_it(
    page: Page, committer: RememberedCommits, waiting: None, decision: str
) -> None:
    page.goto(HERE)
    committer.commit_failure = DISK

    page.get_by_role("button", name=decision).click()

    expect(page.get_by_role("button", name=decision)).to_have_count(0)
    expect(page.locator("#letter").get_by_role("alert")).to_contain_text(DISK)


def test_marking_sent_that_was_not_committed_says_so_beside_the_new_status(
    page: Page,
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    committer: RememberedCommits,
) -> None:
    ready(dashboard, write_application, data_dir)
    build(dashboard)
    page.goto(HERE)
    page.get_by_label("Where it went").fill("the portal")
    committer.commit_failure = DISK

    page.get_by_role("button", name="Mark sent").click()

    expect(page.locator("#submissions")).to_contain_text("the portal")
    alert = page.locator("#packet").get_by_role("alert")
    expect(alert).to_contain_text("Not marked sent.")
    expect(alert).to_contain_text(DISK)


def test_a_postings_text_that_was_not_committed_says_so_beside_the_text(
    page: Page, dashboard: TestClient, committer: RememberedCommits
) -> None:
    brought_in_without_text(dashboard)
    page.goto(NORDWIND_HERE)
    text = page.get_by_label("The Posting's text")
    text.fill("You measure.")
    committer.commit_failure = DISK

    page.locator("#posting form", has=text).get_by_role("button", name="Save").click()

    expect(page.locator("#posting [data-citable]")).to_have_text("You measure.")
    expect(page.locator("#posting").get_by_role("alert")).to_contain_text(DISK)


def test_a_source_that_was_not_committed_says_so_and_the_next_change_clears_it(
    page: Page,
    dashboard: TestClient,
    network: Pages,
    model: ScriptedModel,
    committer: RememberedCommits,
) -> None:
    register_institute(dashboard, network, model)
    page.goto("/sources/hafenstadt")
    config = page.get_by_label("sources/hafenstadt.yaml")
    config.fill(config.input_value() + "# by hand\n")
    committer.commit_failure = DISK

    page.get_by_role("button", name="Save").click()
    expect(page.get_by_role("alert")).to_contain_text(DISK)

    committer.commit_failure = None
    page.get_by_role("button", name="Disable").click()
    expect(page.get_by_role("button", name="Enable")).to_be_visible()
    expect(page.get_by_role("alert")).to_have_count(0)


def test_an_application_that_was_created_and_not_committed_is_shown_among_the_others(
    page: Page, committer: RememberedCommits
) -> None:
    page.goto("/applications/new")
    page.get_by_label("Company").fill("Nordwind Robotics")
    page.get_by_label("Role").fill("Simulation Engineer")
    committer.commit_failure = DISK

    page.get_by_role("button", name="Create").click()

    expect(page.locator("#applications")).to_contain_text("Nordwind Robotics")
    expect(page.get_by_role("alert")).to_contain_text(DISK)


def test_an_application_that_was_deleted_and_not_committed_is_gone_from_the_others(
    page: Page, dashboard: TestClient, committer: RememberedCommits
) -> None:
    create_nordwind(dashboard)
    page.goto(f"{NORDWIND_HERE}/delete")
    committer.commit_failure = DISK

    page.get_by_role("button", name="Delete").click()

    expect(page.get_by_text("No Applications yet.")).to_be_visible()
    expect(page.get_by_role("alert")).to_contain_text(DISK)


def test_a_message_sent_while_another_answer_is_under_way_is_refused_and_kept(
    page: Page, dashboard: TestClient, model: ScriptedModel, waiting: None
) -> None:
    page.goto(HERE)
    page.get_by_label("Message").fill("Shorter, please.")
    do(dashboard, f"{PAGE}/letter/say", message="Said in another tab.")

    page.get_by_role("button", name="Send", exact=True).click()

    conversation = page.locator("#conversation")
    expect(conversation).to_contain_text("An answer is under way")
    expect(conversation.get_by_role("alert")).to_contain_text("Not done.")
    # It is back in its box once something can be said again.
    model.answers.append("Shorter now.")
    fetch_next_answer(dashboard)
    expect(page.get_by_label("Message")).to_have_value("Shorter, please.")


def test_what_was_typed_over_a_letter_is_not_saved_over_the_one_accepted_since(
    page: Page, waiting: None, data_dir: Path
) -> None:
    page.goto(HERE)
    page.get_by_text("Edit by hand").click()
    box = page.get_by_label("The body, as Markdown")
    box.fill("Something else")
    page.get_by_text("Edit by hand").click()

    page.get_by_role("button", name="Accept").click()
    expect(page.get_by_title("The Letter as a PDF")).to_be_visible()

    page.get_by_text("Edit by hand").click()
    expect(box).to_have_value(BODY)
    # And from there on, what is typed is typed over this one.
    box.fill(BY_HAND)
    expect(box).to_have_value(BY_HAND)
    page.locator("#letter").get_by_role("button", name="Save").click()
    expect(box).not_to_be_visible()
    assert letter_path(data_dir).read_text(encoding="utf-8").strip() == BY_HAND


def test_an_edit_refused_because_the_conversation_cannot_be_read_stays_in_its_box(
    page: Page, dashboard: TestClient, waiting: None, data_dir: Path
) -> None:
    accept(dashboard)
    page.goto(HERE)
    page.get_by_text("Edit by hand").click()
    box = page.get_by_label("The body, as Markdown")
    box.fill(BY_HAND)
    conversation_path(data_dir).write_text("messages: [", encoding="utf-8")

    page.locator("#letter").get_by_role("button", name="Save").click()

    expect(page.locator("#letter").get_by_text("See the Conversation.")).to_be_visible()
    expect(page.locator("#letter").get_by_text("Not done.")).to_be_visible()
    expect(box).to_have_value(BY_HAND)


def test_what_is_around_the_pages_is_as_fresh_as_each_of_them(
    page: Page,
    data_dir: Path,
    clock: SettableClock,
    committer: RememberedCommits,
) -> None:
    page.goto("/")
    expect(page.get_by_role("banner")).to_contain_text("2026-09-18")
    clock.now = clock.now.replace(day=19)
    committer.push_failure = "the remote is away"
    write_posting(data_dir, "doctoral-researcher")

    page.get_by_role("link", name="Documents", exact=True).click()

    expect(page.get_by_role("banner")).to_contain_text("2026-09-19")
    expect(page.get_by_role("banner")).to_contain_text("1 new Proposal")
    expect(page.get_by_role("alert")).to_contain_text("the remote is away")


def test_an_application_that_is_gone_is_not_shown_from_memory(
    page: Page, dashboard: TestClient, data_dir: Path
) -> None:
    create_nordwind(dashboard)
    page.goto(NORDWIND_HERE)
    expect(page.get_by_label("Notes")).to_be_visible()
    page.get_by_role("link", name="Documents", exact=True).click()
    shutil.rmtree(data_dir / "applications" / NORDWIND)
    # Past the moment for which what was just read is taken as it was.
    page.wait_for_timeout(2_100)

    page.go_back()

    expect(page.get_by_role("alert")).to_contain_text("Nothing to show.")
    expect(page.get_by_label("Notes")).to_have_count(0)


def test_a_service_that_does_not_answer_is_said_and_asked_again(
    page: Page, dashboard: TestClient
) -> None:
    create_nordwind(dashboard)
    page.goto("/")
    status = page.get_by_label("Change the Status of")
    expect(status).to_have_value("todo")
    page.route("**/api/**", lambda route: route.abort())

    status.select_option("Closed")

    expect(page.get_by_role("alert")).to_contain_text("The service did not answer.")
    # The list says what is so, not what was wished for.
    expect(status).to_have_value("todo")
    outdated = page.get_by_role("status")
    expect(outdated).to_contain_text("This page may be out of date.")

    page.unroute("**/api/**")
    outdated.get_by_role("button", name="Try again").click()
    expect(outdated).to_have_count(0)


def test_offline_a_change_fails_at_once_and_is_not_made_later_by_itself(
    page: Page, dashboard: TestClient
) -> None:
    create_nordwind(dashboard)
    page.goto(NORDWIND_HERE)
    notes = page.get_by_label("Notes")
    notes.fill("Mention the towing tank.")
    page.context.set_offline(True)

    page.locator("#posting form", has=notes).get_by_role("button", name="Save").click()
    expect(page.locator("#posting").get_by_role("alert")).to_contain_text("did not answer")

    page.context.set_offline(False)
    page.wait_for_timeout(300)
    assert look(dashboard, f"/api{NORDWIND_HERE}")["notes"] == ""
    expect(notes).to_have_value("Mention the towing tank.")


def test_coming_back_online_does_not_count_as_looking_at_the_proposals(
    page: Page, data_dir: Path
) -> None:
    write_posting(data_dir, "doctoral-researcher")
    page.goto("/proposals")
    expect(page.locator("#proposals > li")).to_have_count(1)
    found_since = write_posting(data_dir, "laboratory-engineer")
    page.wait_for_timeout(2_100)

    page.context.set_offline(True)
    page.context.set_offline(False)
    page.wait_for_timeout(300)

    assert "first_shown" not in on_disk(found_since)


def test_a_form_that_could_not_be_filled_in_is_filled_in_the_next_time(page: Page) -> None:
    page.goto("/")
    page.route("**/api/applications/new*", lambda route: route.abort())
    page.get_by_role("link", name="New Application").click()
    expect(page.get_by_role("alert")).to_contain_text("The service did not answer.")

    page.unroute("**/api/applications/new*")
    page.get_by_role("link", name="Documents", exact=True).click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Documents")
    page.go_back()

    expect(page.get_by_label("Company")).to_be_visible()
    expect(page.get_by_role("alert")).to_have_count(0)


def test_what_is_said_once_goes_with_the_next_change(page: Page, dashboard: TestClient) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", link=LINK, text="x")
    create(dashboard, company="Helios Antriebe", role="Test Engineer")
    page.goto(f"/applications/new?link={LINK}")
    again = page.get_by_text("already brought in")
    expect(again).to_be_visible()
    notes = page.get_by_label("Notes")
    notes.fill("Mention the towing tank.")
    page.locator("#posting form", has=notes).get_by_role("button", name="Save").click()
    expect(again).to_have_count(0)
    expect(notes).to_have_value("Mention the towing tank.")

    page.get_by_role("link", name="Delete this Application…").click()
    page.get_by_role("button", name="Delete").click()
    deleted = page.get_by_text("Deleted Simulation Engineer")
    expect(deleted).to_be_visible()
    page.get_by_label("Change the Status of").select_option("Waiting")
    expect(deleted).to_have_count(0)


@pytest.mark.parametrize("address", ["/health", f"/api{NORDWIND_HERE}/letter.pdf"])
def test_asking_for_the_headers_alone_is_answered_like_the_whole(
    dashboard: TestClient, address: str
) -> None:
    create_nordwind(dashboard)
    do(dashboard, f"/api{NORDWIND_HERE}/letter/edit", body=BODY)

    assert dashboard.head(address).status_code == dashboard.get(address).status_code == 200
