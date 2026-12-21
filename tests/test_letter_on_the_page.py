"""The Letter and its Conversation as the Application's page shows them, in the real browser: how
a Revision is read and decided on, and how an answer arrives.

Every Application and person here is invented.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from starlette.testclient import TestClient

from conftest import (
    RememberedCommits,
    ScriptedModel,
    WriteApplication,
    do,
    fetch_next_answer,
    look,
)
from test_letter_by_hand import BY_HAND, save_by_hand
from test_letter_revision import (
    ANSWER,
    BODY,
    FOLDER,
    PAGE,
    RECORD,
    accept,
    ask_for_a_first_version,
    letter_path,
    write_brief,
)

HERE = f"/applications/{FOLDER}"
A_TURN = 3_000
WARMER = BODY.replace("Kind regards", "Warm regards")
WARMER_ANSWER = f"Warmer now.\n\n<letter>\n{WARMER}\n</letter>\n"
UNDER_WAY = "An answer is under way"


@pytest.fixture(autouse=True)
def application(write_application: WriteApplication, data_dir: Path) -> None:
    write_application(FOLDER, RECORD)
    write_brief(data_dir)


@pytest.fixture
def first_version(dashboard: TestClient, model: ScriptedModel) -> None:
    """A first version that waits, with the answer it came in."""
    model.answers.append(ANSWER)
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)


@pytest.fixture
def revision(dashboard: TestClient, model: ScriptedModel, first_version: None) -> None:
    """A Revision that waits, beside a Letter there is."""
    accept(dashboard)
    model.answers.append(WARMER_ANSWER)
    do(dashboard, f"{PAGE}/letter/say", message="Warmer, please.")
    fetch_next_answer(dashboard)


def test_a_first_version_is_asked_for_and_accepted(
    page: Page, dashboard: TestClient, model: ScriptedModel, data_dir: Path
) -> None:
    page.clock.install()
    page.goto(HERE)
    letter, conversation = page.locator("#letter"), page.locator("#conversation")
    expect(letter).to_contain_text("There is no Letter yet.")
    expect(conversation).to_contain_text("Nothing has been asked yet.")

    page.get_by_role("button", name="Ask for a first version").click()

    expect(conversation.locator("[aria-busy=true]")).to_contain_text(UNDER_WAY)
    # Nothing can be said while the answer is on its way.
    expect(page.get_by_label("Message")).to_have_count(0)
    expect(page.get_by_role("button", name="Ask for a first version")).to_have_count(0)

    model.answers.append(ANSWER)
    fetch_next_answer(dashboard)
    page.clock.fast_forward(A_TURN)
    expect(letter).to_contain_text("A first version is waiting.")
    expect(conversation).to_contain_text("Revision: Waiting")
    # Read as it will be in the Letter, with nothing marked.
    expect(letter.locator("strong", has_text="Application as Research Engineer")).to_be_visible()
    expect(letter.locator("ins")).to_have_count(0)

    page.get_by_role("button", name="Accept").click()

    expect(page.get_by_title("The Letter as a PDF")).to_be_visible()
    expect(conversation).to_contain_text("Revision: Accepted")
    expect(page.get_by_role("button", name="Accept")).to_have_count(0)
    assert letter_path(data_dir).read_text(encoding="utf-8") == BODY + "\n"


def test_a_revision_is_read_as_a_difference_or_as_the_pdf_it_would_make(
    page: Page, revision: None
) -> None:
    page.goto(HERE)
    letter = page.locator("#letter")
    views = page.get_by_role("navigation", name="The waiting Revision")

    expect(views.locator("[aria-current]")).to_have_text("Difference")
    expect(letter.locator("del").first).to_contain_text("Kind")
    expect(letter.locator("ins").first).to_contain_text("Warm")

    views.get_by_role("link", name="Preview").click()
    expect(views.locator("[aria-current]")).to_have_text("Preview")
    shown = page.get_by_title("The waiting Revision as a PDF")
    expect(shown).to_have_attribute("src", f"{PAGE}/letter/revision.pdf")
    expect(letter.locator("ins")).to_have_count(0)
    # It has an address of its own, and is decided on there as well.
    page.reload()
    expect(shown).to_be_visible()

    page.get_by_role("button", name="Reject").click()
    expect(page.get_by_title("The Letter as a PDF")).to_be_visible()
    expect(views).to_have_count(0)
    expect(page.locator("#conversation")).to_contain_text("Revision: Rejected")


def test_a_revision_undecided_when_the_status_changed_can_only_be_read(
    page: Page, dashboard: TestClient, revision: None
) -> None:
    do(dashboard, f"{PAGE}/status", status="closed")

    page.goto(HERE)

    expect(page.locator("#letter")).to_contain_text("stays undecided")
    for name in ("Accept", "Reject", "Send"):
        expect(page.get_by_role("button", name=name, exact=True)).to_have_count(0)
    expect(page.get_by_text("Edit by hand")).to_have_count(0)


def test_the_letter_can_be_read_as_text(
    page: Page, dashboard: TestClient, first_version: None
) -> None:
    accept(dashboard)
    page.goto(HERE)

    page.get_by_text("Read as text").click()

    expect(page.locator("#letter [data-citable]")).to_have_text(BODY)


def test_no_answer_says_why_and_can_be_asked_for_again(
    page: Page, dashboard: TestClient, model: ScriptedModel
) -> None:
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)
    page.goto(HERE)
    conversation = page.locator("#conversation")
    expect(conversation.get_by_role("alert")).to_have_text("No answer came: no model is available.")

    conversation.get_by_role("button", name="Send again").click()

    expect(conversation).to_contain_text(UNDER_WAY)
    expect(conversation.get_by_role("alert")).to_have_count(0)


def test_a_message_that_was_refused_stays_in_its_box(
    page: Page, data_dir: Path, first_version: None
) -> None:
    page.goto(HERE)
    (data_dir / "brief.md").unlink()

    page.get_by_label("Message").fill("Shorter, please.")
    page.get_by_role("button", name="Send", exact=True).click()

    expect(page.get_by_role("alert")).to_contain_text("There is no Brief")
    expect(page.get_by_label("Message")).to_have_value("Shorter, please.")


def test_a_message_that_was_sent_leaves_its_box_and_the_page_where_it_was(
    page: Page, first_version: None
) -> None:
    # Narrow and short, so that the message box is far down the page.
    page.set_viewport_size({"width": 400, "height": 500})
    page.goto(HERE)
    page.get_by_label("Message").fill("Shorter, please.")
    page.get_by_role("button", name="Send", exact=True).scroll_into_view_if_needed()
    before = page.evaluate("scrollY")
    assert before > 0

    page.get_by_role("button", name="Send", exact=True).click()

    expect(page.locator("#conversation")).to_contain_text(UNDER_WAY)
    expect(page.locator("#conversation li").last).to_contain_text("Shorter, please.")
    assert page.evaluate("scrollY") == pytest.approx(before, abs=120)


def test_an_answer_shows_when_it_arrives_but_never_under_the_users_hands(
    page: Page, dashboard: TestClient, model: ScriptedModel
) -> None:
    ask_for_a_first_version(dashboard)
    page.clock.install()
    page.goto(HERE)
    conversation = page.locator("#conversation")
    expect(conversation).to_contain_text(UNDER_WAY)
    page.wait_for_load_state("networkidle")
    asked: list[str] = []
    page.on("request", lambda request: asked.append(request.url))
    model.answers.append(ANSWER)
    fetch_next_answer(dashboard)

    # With a field focused a turn passes, and the page asks for nothing.
    page.get_by_label("Notes").fill("Mention the towing tank.")
    page.clock.fast_forward(A_TURN)
    page.wait_for_timeout(100)
    assert asked == []
    expect(conversation).to_contain_text(UNDER_WAY)

    # Left alone, the next turn brings the answer.
    page.get_by_label("Notes").blur()
    page.clock.fast_forward(A_TURN)
    expect(conversation).to_contain_text("Here is a first version.")
    expect(page.locator("#letter")).to_contain_text("towing tanks are where I learned")
    # What was typed and not saved is still there.
    expect(page.get_by_label("Notes")).to_have_value("Mention the towing tank.")

    # Nothing is under way any more, so no further turn asks.
    page.wait_for_load_state("networkidle")
    asked.clear()
    page.clock.fast_forward(A_TURN)
    page.clock.fast_forward(A_TURN)
    page.wait_for_timeout(100)
    assert asked == []


def test_an_answer_does_not_arrive_under_an_open_box(
    page: Page, dashboard: TestClient, model: ScriptedModel
) -> None:
    ask_for_a_first_version(dashboard)
    page.clock.install()
    page.goto(HERE)
    conversation = page.locator("#conversation")
    expect(conversation).to_contain_text(UNDER_WAY)
    model.answers.append(ANSWER)
    fetch_next_answer(dashboard)

    # Focused or not.
    page.get_by_text("Edit by hand").click()
    page.get_by_label("The body, as Markdown").fill(BY_HAND)
    page.get_by_label("The body, as Markdown").blur()
    page.clock.fast_forward(A_TURN)
    page.wait_for_timeout(100)
    expect(page.get_by_label("The body, as Markdown")).to_have_value(BY_HAND)
    expect(conversation).to_contain_text(UNDER_WAY)

    # Closed again, the next turn brings the answer.
    page.get_by_text("Edit by hand").click()
    page.clock.fast_forward(A_TURN)
    expect(conversation).to_contain_text("Here is a first version.")


def test_an_edit_by_hand_starts_from_the_letter_and_is_saved(
    page: Page, dashboard: TestClient, data_dir: Path
) -> None:
    save_by_hand(dashboard, BODY)
    page.goto(HERE)
    page.get_by_text("Edit by hand").click()
    box = page.get_by_label("The body, as Markdown")
    expect(box).to_have_value(BODY)

    box.fill(BY_HAND)
    page.locator("#letter").get_by_role("button", name="Save").click()

    expect(box).not_to_be_visible()
    expect(page.locator("#conversation")).to_contain_text("The Letter was edited by hand.")
    assert letter_path(data_dir).read_text(encoding="utf-8").strip() == BY_HAND


def test_an_edit_by_hand_that_was_not_committed_stays_in_its_box(
    page: Page, committer: RememberedCommits
) -> None:
    page.goto(HERE)
    page.get_by_text("Edit by hand").click()
    committer.commit_failure = "the disk is full"

    page.get_by_label("The body, as Markdown").fill(BY_HAND)
    page.locator("#letter").get_by_role("button", name="Save").click()

    expect(page.locator("#letter").get_by_role("alert")).to_contain_text("the disk is full")
    expect(page.get_by_label("The body, as Markdown")).to_have_value(BY_HAND)


# What the page is told when it goes out of sight or comes back, as a browser tells it.
SHOWN_AS = """shown => {
    Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => shown});
    document.dispatchEvent(new Event('visibilitychange'));
}"""


def test_answers_that_came_since_the_last_visit_are_marked_new_and_the_tab_says_so(
    page: Page, dashboard: TestClient, model: ScriptedModel, first_version: None
) -> None:
    messages = page.locator("#conversation li")
    new = messages.filter(has=page.get_by_text("New", exact=True))
    icon = page.locator("link[rel=icon]")
    # The first visit has nothing to compare with: nothing is new.
    page.goto(HERE)
    expect(messages).to_have_count(2)
    expect(new).to_have_count(0)

    # Away from the page, a message is sent and answered.
    do(dashboard, f"{PAGE}/letter/say", message="Shorter, please.")
    model.answers.append("Shorter now.")
    fetch_next_answer(dashboard)

    # Back again: the answer is new, and neither the earlier one nor what was said is.
    page.goto(HERE)
    expect(new).to_have_count(1)
    expect(new).to_contain_text("Shorter now.")
    expect(page).to_have_title("Research Engineer, TUHH · Job search")

    # Seen once, it is not new on the next visit.
    page.goto(HERE)
    expect(messages).to_have_count(4)
    expect(new).to_have_count(0)

    # An answer that arrives while the page is out of sight marks its tab until it is seen.
    page.clock.install()
    do(dashboard, f"{PAGE}/letter/say", message="And warmer.")
    page.goto(HERE)
    expect(page.locator("#conversation")).to_contain_text(UNDER_WAY)
    page.evaluate(SHOWN_AS, "hidden")
    model.answers.append("Warmer now.")
    fetch_next_answer(dashboard)
    page.clock.fast_forward(A_TURN)
    expect(new).to_contain_text("Warmer now.")
    expect(page).to_have_title("● Research Engineer, TUHH · Job search")
    expect(icon).to_have_attribute("href", "/static/favicon-new.svg")

    page.evaluate(SHOWN_AS, "visible")
    expect(page).to_have_title("Research Engineer, TUHH · Job search")
    expect(icon).to_have_attribute("href", "/static/favicon.svg")
    # For as long as this visit lasts, it is still marked.
    expect(new).to_contain_text("Warmer now.")


def test_what_a_model_wrote_runs_nothing(
    page: Page, dashboard: TestClient, model: ScriptedModel, first_version: None
) -> None:
    do(dashboard, f"{PAGE}/letter/say", message="Shorter, please.")
    model.answers.append("**Shorter** <img src=x onerror=\"document.title='run'\">")
    fetch_next_answer(dashboard)
    assert look(dashboard, PAGE)["letter"]["messages"][-1]["html"]

    page.goto(HERE)

    expect(page.locator("#conversation strong", has_text="Shorter")).to_be_visible()
    expect(page.locator("#conversation img")).to_have_count(0)
