"""What the pages do with what the API gives them, in the real browser: what each offers, what it
says when something is refused, and that what was typed is then still there. What is allowed and
what becomes of it is covered at the API.

Every Application, Posting, Source and Document here is invented.
"""

import re
from pathlib import Path

from playwright.sync_api import Locator, Page, expect
from starlette.testclient import TestClient

from conftest import (
    Pages,
    RememberedCommits,
    ScriptedModel,
    WriteApplication,
    do,
    look,
    run_next_registration,
)
from test_application_documents import create_nordwind, share
from test_bringing_in import FOLDER, LINK, TEXT, create
from test_deletion import WAS_SENT
from test_packet import ready
from test_proposals import left_out, write_posting, write_settings
from test_rederivation import FOLLOW_TO_MOVED, redesign_the_portal, register_institute
from test_registrations import hand_in, refuse_the_bakery, registrations_on
from test_sources import FOLLOW_TO_LISTING, FOLLOW_TO_POSTINGS, INSTITUTE, serve_institute
from test_submission import with_posting
from test_text_later import brought_in_without_text
from test_timeline import write_the_desk

HERE = f"/applications/{FOLDER}"
LETTER_HERE = "/applications/tuhh/2026-09-01-research-engineer"


def button(within: Page | Locator, name: str) -> Locator:
    return within.get_by_role("button", name=name, exact=True)


# ── the list of Applications, and one brought in ──


def test_with_no_applications_the_first_page_says_so_and_leads_to_the_form(page: Page) -> None:
    page.goto("/")
    expect(page.get_by_text("No Applications yet.")).to_be_visible()

    page.get_by_role("link", name="New Application").click()

    expect(page).to_have_url(re.compile("/applications/new$"))
    expect(page.get_by_label("Company")).to_have_value("")


def test_an_application_is_created_and_its_page_opens(page: Page, dashboard: TestClient) -> None:
    page.goto("/applications/new")
    page.get_by_label("Company").fill("Nordwind Robotics")
    page.get_by_label("Role").fill("Simulation Engineer")
    page.get_by_label("Link to the Posting").fill(LINK)
    page.get_by_label("Deadline").fill("2026-10-01")
    page.get_by_label("The Posting's text").fill(TEXT)

    button(page, "Create").click()

    expect(page).to_have_url(re.compile(f"{HERE}$"))
    posting = page.locator("#posting")
    expect(posting).to_contain_text("Brought in by hand on 2026-09-18")
    expect(posting.get_by_role("link", name="Simulation Engineer")).to_have_attribute("href", LINK)
    expect(posting.locator("[data-citable]")).to_have_text(TEXT)
    # And the list knows of it, without being loaded anew.
    page.get_by_role("link", name="Applications", exact=True).click()
    expect(page.locator("#applications")).to_contain_text("Nordwind Robotics")


def test_an_application_that_is_refused_keeps_everything_entered(page: Page) -> None:
    page.goto("/applications/new")
    page.get_by_label("Company").fill("???")
    page.get_by_label("Role").fill("Simulation Engineer")
    page.get_by_label("The Posting's text").fill(TEXT)

    button(page, "Create").click()

    expect(page.get_by_role("alert")).to_contain_text("Not done.")
    expect(page.get_by_label("Company")).to_have_value("???")
    expect(page.get_by_label("The Posting's text")).to_have_value(TEXT)


def test_a_link_brought_in_again_leads_to_its_application_with_the_text_it_came_with(
    page: Page, dashboard: TestClient
) -> None:
    brought_in_without_text(dashboard)

    page.goto(f"/applications/new?link={LINK}&text=You+measure.")

    expect(page).to_have_url(re.compile(HERE))
    expect(page.get_by_role("status").first).to_contain_text("already brought in")
    text = page.get_by_label("The Posting's text")
    expect(text).to_have_value("You measure.")
    # Nothing is kept until it is saved, and then it is what the Posting says.
    page.locator("#posting form", has=text).get_by_role("button", name="Save").click()
    expect(page.locator("#posting [data-citable]")).to_have_text("You measure.")
    expect(text).to_have_count(0)
    expect(page.get_by_text("The Posting has no text")).to_have_count(0)


def test_opened_on_its_own_an_application_says_nothing_of_being_brought_in_again(
    page: Page, dashboard: TestClient
) -> None:
    brought_in_without_text(dashboard)

    page.goto(HERE)

    expect(page.get_by_label("The Posting's text")).to_have_value("")
    expect(page.get_by_text("already brought in")).to_have_count(0)
    page.get_by_role("link", name="Give the Posting its text").click()
    expect(page).to_have_url(re.compile("#posting-text$"))


def test_the_timeline_names_the_interviews_and_a_dot_opens_its_application(
    page: Page, write_application: WriteApplication
) -> None:
    write_the_desk(write_application)
    page.goto("/")
    timeline = page.locator("#timeline")

    expect(page.get_by_role("heading", level=1)).to_contain_text("roles still need an application")
    expect(timeline.get_by_text("Werft Nord")).to_be_visible()
    expect(timeline.get_by_text("Hafenamt")).to_have_count(0)
    dot = timeline.get_by_role("link", name="Hafenamt, Engineer: sent 2026-08-10, Waiting")
    dot.click()

    expect(page).to_have_url(re.compile("/applications/hafenamt/2026-06-01-engineer$"))


def test_the_status_is_changed_where_it_is_shown(
    page: Page, dashboard: TestClient, committer: RememberedCommits
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")
    page.goto("/")
    status = page.get_by_label("Change the Status of Nordwind Robotics, Simulation Engineer")
    expect(status).to_have_value("todo")

    status.select_option("Interview")
    expect(status).to_have_value("interview")
    expect(page.get_by_text("reached interview")).to_be_visible()
    assert look(dashboard, f"/api{HERE}")["status"] == "interview"

    committer.commit_failure = "the disk is full"
    status.select_option("Closed")
    expect(page.get_by_role("alert")).to_contain_text("the disk is full")


def test_a_record_that_cannot_be_read_is_named_beside_the_others(
    page: Page, dashboard: TestClient, write_application: WriteApplication
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer")
    write_application("anker/2026-09-02-naval-architect", "company: [")

    page.goto("/")

    expect(page.get_by_role("alert")).to_contain_text("1 Application record could not be read.")
    expect(page.get_by_role("alert")).to_contain_text("anker/2026-09-02-naval-architect")
    expect(page.locator("#applications li")).to_have_count(1)


# ── one Application ──


def test_an_application_nobody_has_says_so(page: Page) -> None:
    page.goto("/applications/anker/2026-09-02-naval-architect")

    expect(page.get_by_role("alert")).to_be_visible()
    expect(button(page, "Try again")).to_be_visible()


def test_the_parts_of_an_application_stand_in_order(page: Page, dashboard: TestClient) -> None:
    create_nordwind(dashboard)

    page.goto(HERE)

    expect(page.get_by_role("heading", level=2)).to_have_text(
        ["Posting", "Documents", "Packet", "Letter", "Conversation", "Danger zone"]
    )
    expect(page.locator("#posting")).to_contain_text("This Application holds no Posting.")


def test_markup_in_a_posting_is_shown_as_the_text_it_is(page: Page, dashboard: TestClient) -> None:
    text = "<b>Measure</b> first.\nThen believe."
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", text=text)

    page.goto(HERE)

    expect(page.locator("#posting [data-citable]")).to_have_text(text)


def test_what_is_written_down_is_kept_and_stays_when_it_was_not_committed(
    page: Page, dashboard: TestClient, committer: RememberedCommits
) -> None:
    create_nordwind(dashboard)
    page.goto(HERE)
    notes, address = page.get_by_label("Notes"), page.get_by_label("Employer's address")
    save = button(page.locator("#posting form", has=notes), "Save")

    notes.fill("Mention the towing tank.")
    address.fill("Hafenstrasse 1\n20457 Hafenstadt")
    save.click()
    expect(save).to_be_enabled()
    page.reload()
    expect(notes).to_have_value("Mention the towing tank.")
    expect(address).to_have_value("Hafenstrasse 1\n20457 Hafenstadt")

    committer.commit_failure = "the disk is full"
    notes.fill("Mention the wind tunnel.")
    save.click()
    expect(page.locator("#posting").get_by_role("alert")).to_contain_text("the disk is full")
    expect(notes).to_have_value("Mention the wind tunnel.")


def test_the_documents_of_an_application_are_added_moved_and_removed(
    page: Page, dashboard: TestClient
) -> None:
    create_nordwind(dashboard)
    share(dashboard, "resume.pdf", b"%PDF-1.7 an invented resume")
    page.goto(HERE)
    documents = page.locator("#documents")
    held = documents.locator("ol > li")
    expect(documents).to_contain_text("This Application holds no Documents.")

    expect(documents.get_by_label("A shared Document").locator("option")).to_have_text("resume.pdf")
    button(documents, "Add").click()
    expect(held).to_contain_text(["resume.pdf"])
    expect(documents.get_by_label("A shared Document")).to_have_count(0)

    documents.get_by_label("A file for this Application alone").set_input_files(
        {"name": "form.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7 " + b" " * 2048}
    )
    button(documents, "Upload").click()
    expect(held).to_contain_text(["resume.pdf", "form.pdf"])
    expect(held.last).to_contain_text("Its own, 2.0 KB")
    # The first cannot go up, nor the last down.
    expect(button(held.first, "Move resume.pdf up")).to_have_count(0)
    expect(button(held.last, "Move form.pdf down")).to_have_count(0)

    button(documents, "Move form.pdf up").click()
    expect(held).to_contain_text(["form.pdf", "resume.pdf"])

    button(documents, "Remove form.pdf").click()
    expect(held).to_contain_text(["resume.pdf"])


def test_a_file_that_is_refused_says_so_beside_its_form(page: Page, dashboard: TestClient) -> None:
    create_nordwind(dashboard)
    page.goto(HERE)
    documents = page.locator("#documents")

    documents.get_by_label("A file for this Application alone").set_input_files(
        {"name": "notes.txt", "mimeType": "text/plain", "buffer": b"just words"}
    )
    button(documents, "Upload").click()

    expect(documents.get_by_role("alert")).to_contain_text("Not added.")


def test_a_packet_is_built_and_marked_sent(
    page: Page, dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    with_posting(ready(dashboard, write_application, data_dir))
    page.goto(LETTER_HERE)
    packet = page.locator("#packet")
    default = look(dashboard, f"/api{LETTER_HERE}")["default_shape"]
    expect(packet.locator("input[name=shape]:checked")).to_have_value(default)

    packet.get_by_label("Everything in one PDF").check()
    button(packet, "Build").click()

    file = packet.locator("a[download]")
    expect(file).to_have_count(1)
    href = file.get_attribute("href")
    assert href is not None
    assert page.request.get(href).body().startswith(b"%PDF")
    where = packet.get_by_label("Where it went")
    expect(where).to_have_value("https://jobs.example.org/research-engineer")

    where.fill("")
    button(packet, "Mark sent").click()
    expect(packet.get_by_role("alert")).to_contain_text("Not marked sent.")

    where.fill("the portal")
    button(packet, "Mark sent").click()
    submissions = page.locator("#submissions")
    expect(submissions).to_contain_text("2026-09-18 09:30")
    expect(submissions).to_contain_text("to the portal")
    sent = submissions.locator("a[download]").get_attribute("href")
    assert sent is not None
    assert page.request.get(sent).ok
    # What was sent stays as it is.
    expect(packet).to_contain_text("This Application is Waiting, so no Packet can be built for it.")
    expect(page.locator("#documents")).to_contain_text("so its Documents stay as they are")
    expect(page.locator("#documents button")).to_have_count(0)
    expect(page.locator("#danger")).to_contain_text("so it cannot be deleted")
    expect(page.locator("#danger a")).to_have_count(0)


def test_a_packet_that_is_refused_says_so_beside_its_form(
    page: Page, dashboard: TestClient
) -> None:
    create_nordwind(dashboard)
    page.goto(HERE)

    button(page.locator("#packet"), "Build").click()

    expect(page.locator("#packet").get_by_role("alert")).to_contain_text("Not built.")


def test_an_application_is_deleted_after_a_look_at_what_goes(
    page: Page, dashboard: TestClient
) -> None:
    create(dashboard, company="Nordwind Robotics", role="Simulation Engineer", text=TEXT)
    page.goto(HERE)
    page.get_by_role("link", name="Delete this Application…").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Delete Simulation Engineer?")
    expect(page.locator("#goes")).to_contain_text("Posting")

    page.get_by_role("link", name="Keep it").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Simulation Engineer")

    page.get_by_role("link", name="Delete this Application…").click()
    button(page, "Delete").click()
    expect(page.get_by_role("status")).to_have_text(
        "Deleted Simulation Engineer at Nordwind Robotics."
    )
    expect(page.get_by_text("No Applications yet.")).to_be_visible()


def test_an_application_that_cannot_be_deleted_offers_no_button_to(
    page: Page, dashboard: TestClient
) -> None:
    create_nordwind(dashboard)
    do(dashboard, f"/api{HERE}/status", status="waiting")

    page.goto(f"{HERE}/delete")

    expect(page.get_by_role("alert")).to_contain_text(WAS_SENT)
    expect(button(page, "Delete")).to_have_count(0)
    expect(page.get_by_role("link", name="Back to the Application")).to_be_visible()


# ── Proposals ──


def test_what_is_ticked_is_pursued_and_the_rest_stays(
    page: Page, dashboard: TestClient, data_dir: Path
) -> None:
    write_posting(data_dir, "doctoral-researcher")
    write_posting(data_dir, "laboratory-engineer")
    page.goto("/proposals")
    proposals = page.locator("#proposals > li")
    expect(proposals).to_have_count(2)

    page.get_by_label("Pursue Hafenstadt Institute of Technology, Laboratory engineer").check()
    page.get_by_role("button", name="Pursue what is ticked: 1").click()

    expect(proposals).to_have_count(1)
    expect(proposals).to_contain_text("Doctoral researcher")
    page.get_by_role("link", name="Applications", exact=True).click()
    expect(page.locator("#applications")).to_contain_text("Laboratory engineer")


def test_nothing_ticked_is_refused_beside_the_list(page: Page, data_dir: Path) -> None:
    write_posting(data_dir, "doctoral-researcher")
    page.goto("/proposals")

    button(page, "Pursue what is ticked").click()

    expect(page.get_by_role("alert")).to_contain_text("Not done.")
    expect(page.locator("#proposals > li")).to_have_count(1)


def test_a_dismissed_proposal_goes_and_is_listed_as_not_proposed(
    page: Page, dashboard: TestClient, data_dir: Path
) -> None:
    write_posting(data_dir, "doctoral-researcher")
    page.goto("/proposals")

    button(page, "Dismiss Hafenstadt Institute of Technology, Doctoral researcher").click()

    expect(page.get_by_text("Nothing is proposed.")).to_be_visible()
    page.get_by_role("link", name="Not proposed: 1").click()
    ((_, (_, reason)),) = left_out(dashboard).items()
    expect(page.locator("#left-out")).to_contain_text(reason)
    page.get_by_role("link", name="Back to the proposals").click()
    expect(page.get_by_text("Nothing is proposed.")).to_be_visible()


def test_a_long_description_opens_behind_its_start_and_what_is_held_back_is_said(
    page: Page, data_dir: Path
) -> None:
    write_settings(data_dir, "cap: 1\n")
    long = "Research position in experimental fluid dynamics. " * 30 + "It ends here."
    write_posting(data_dir, "doctoral-researcher", description=long)
    write_posting(data_dir, "laboratory-engineer", description=long)

    page.goto("/proposals")

    expect(page.get_by_text("1 more is held back by the cap of 1 a day.")).to_be_visible()
    end = page.get_by_text("It ends here.")
    expect(end).not_to_be_visible()
    page.get_by_text("Read on").click()
    expect(end).to_be_visible()


def test_proposals_that_could_not_be_committed_as_shown_are_listed_all_the_same(
    page: Page, data_dir: Path, committer: RememberedCommits
) -> None:
    write_posting(data_dir, "doctoral-researcher")
    committer.commit_failure = "the disk is full"

    page.goto("/proposals")

    expect(page.get_by_role("alert")).to_contain_text("the disk is full")
    expect(page.locator("#proposals > li")).to_have_count(1)


# ── Sources ──


def test_a_source_is_handed_in_and_what_is_refused_stays_in_the_form(page: Page) -> None:
    page.goto("/sources")
    expect(page.get_by_text("No Sources yet.")).to_be_visible()

    page.get_by_label("URL").fill("not an address")
    page.locator("form").evaluate("form => { form.noValidate = true }")
    button(page, "Register").click()
    expect(page.get_by_role("alert")).to_contain_text("Not registered.")
    expect(page.get_by_label("URL")).to_have_value("not an address")

    page.get_by_label("URL").fill("https://anker.example/")
    page.get_by_label("Label").fill("Anker")
    button(page, "Register").click()
    expect(page.locator("#registrations")).to_contain_text("Anker")
    expect(page.get_by_label("URL")).to_have_value("")


def test_a_refused_registration_fills_the_form_again_and_is_cleared(
    page: Page, dashboard: TestClient, network: Pages, model: ScriptedModel
) -> None:
    refuse_the_bakery(dashboard, network, model)
    (refused,) = registrations_on(dashboard)
    page.goto("/sources")
    registrations = page.locator("#registrations")
    expect(registrations).to_contain_text("Refused")
    expect(registrations).to_contain_text(refused["said"])

    button(registrations, "Try again").click()
    expect(page.get_by_label("URL")).to_have_value(refused["url"])
    expect(page.get_by_label("URL")).to_be_focused()
    assert len(registrations_on(dashboard)) == 1

    registrations.get_by_role("button", name="Clear").click()
    expect(registrations).to_have_count(0)


def test_a_source_that_was_registered_leads_to_its_config_and_is_then_gone_from_the_list(
    page: Page, dashboard: TestClient, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_POSTINGS]
    hand_in(dashboard, INSTITUTE, label="Hafenstadt")
    run_next_registration(dashboard)
    page.goto("/sources")
    expect(page.locator("#registrations")).to_contain_text("Registered")

    page.get_by_role("link", name="Check its config").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Hafenstadt")

    page.get_by_role("link", name="Sources", exact=True).click()
    expect(page.locator("#sources")).to_contain_text("Hafenstadt")
    expect(page.locator("#registrations")).to_have_count(0)


def test_a_source_is_polled_disabled_and_edited_on_its_page(
    page: Page,
    dashboard: TestClient,
    data_dir: Path,
    network: Pages,
    model: ScriptedModel,
) -> None:
    path = data_dir / register_institute(dashboard, network, model)
    page.goto("/sources/hafenstadt")
    expect(page.get_by_text("Never polled.")).to_be_visible()

    button(page, "Poll now").click()
    expect(page.locator("#postings > li")).to_have_count(2)
    expect(page.get_by_text("2 Postings, 2 new, 0 changed.")).to_be_visible()

    button(page, "Disable").click()
    expect(page.get_by_text("Disabled. Everything kept for it stays.")).to_be_visible()
    expect(button(page, "Poll now")).to_have_count(0)
    config = page.get_by_label("sources/hafenstadt.yaml")
    expect(config).to_have_value(re.compile("enabled: false"))

    config.fill("url: [")
    button(page, "Save").click()
    expect(page.get_by_role("alert")).to_contain_text("Not done.")
    expect(config).to_have_value("url: [")
    assert "url: [" not in path.read_text(encoding="utf-8")


def test_a_source_that_cannot_be_read_can_be_fixed_on_its_page(
    page: Page,
    dashboard: TestClient,
    data_dir: Path,
    network: Pages,
    model: ScriptedModel,
) -> None:
    path = data_dir / register_institute(dashboard, network, model)
    fine = path.read_text(encoding="utf-8")
    path.write_text("url: [", encoding="utf-8")
    page.goto("/sources")
    expect(page.get_by_role("alert")).to_contain_text("1 Source file could not be read.")

    page.get_by_role("link", name="hafenstadt").click()
    expect(page.get_by_role("alert")).to_contain_text("This Source cannot be read.")
    page.get_by_label("sources/hafenstadt.yaml").fill(fine)
    button(page, "Save").click()

    expect(page.get_by_role("heading", level=1)).to_have_text("Hafenstadt")
    expect(page.get_by_role("alert")).to_have_count(0)


def test_a_config_derived_again_is_read_as_a_difference_and_accepted_or_not(
    page: Page,
    dashboard: TestClient,
    data_dir: Path,
    network: Pages,
    model: ScriptedModel,
) -> None:
    path = data_dir / register_institute(dashboard, network, model)
    before = path.read_text(encoding="utf-8")
    redesign_the_portal(network)
    page.goto("/sources/hafenstadt")
    derived = page.locator("#rederivation")

    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_MOVED]
    button(page, "Derive again").click()
    expect(derived.locator("ins", has_text="careers")).to_have_count(1)
    expect(derived.locator("del", has_text="posting")).to_have_count(1)
    button(derived, "Reject").click()
    expect(derived).to_have_count(0)
    assert path.read_text(encoding="utf-8") == before

    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_MOVED]
    button(page, "Derive again").click()
    button(derived, "Accept").click()
    expect(derived).to_have_count(0)
    expect(page.get_by_label("sources/hafenstadt.yaml")).to_have_value(re.compile("careers"))
    assert "careers" in path.read_text(encoding="utf-8")


# ── Documents ──


def test_a_shared_document_is_added_under_its_own_name_or_another(page: Page) -> None:
    page.goto("/documents")
    expect(page.get_by_text("No shared Documents yet.")).to_be_visible()

    page.get_by_label("File").set_input_files(
        {"name": "scan.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7 " + b" " * 2048}
    )
    page.get_by_label("Link it in as").fill("resume.pdf")
    button(page, "Add").click()

    documents = page.locator("#shared-documents")
    expect(documents).to_contain_text("resume.pdf")
    expect(documents).to_contain_text("2.0 KB")
    expect(page.get_by_label("Link it in as")).to_have_value("")


def test_a_shared_document_that_is_refused_keeps_the_name_entered(page: Page) -> None:
    page.goto("/documents")

    page.get_by_label("File").set_input_files(
        {"name": "scan.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7"}
    )
    page.get_by_label("Link it in as").fill("../resume.pdf")
    button(page, "Add").click()

    expect(page.get_by_role("alert")).to_contain_text("Not added.")
    expect(page.get_by_label("Link it in as")).to_have_value("../resume.pdf")


# ── the service away ──


def test_a_service_that_does_not_answer_is_said_and_asked_again(
    page: Page, dashboard: TestClient
) -> None:
    create_nordwind(dashboard)
    page.goto("/")
    expect(page.locator("#applications")).to_be_visible()
    page.route("**/api/**", lambda route: route.abort())

    status = page.get_by_label("Change the Status of")
    status.select_option("Closed")
    expect(page.get_by_role("alert")).to_contain_text("The service did not answer.")
    # The list says what is so, not what was wished for.
    expect(status).to_have_value("todo")
