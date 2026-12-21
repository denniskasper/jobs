"""Citing: text selected in the Letter, the Posting or a model's answer is quoted into the
message about the Letter, in the real browser.

Every Application, Posting and person here is invented.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from starlette.testclient import TestClient

from conftest import ScriptedModel, WriteApplication, fetch_next_answer
from test_letter_revision import ANSWER, FOLDER, RECORD, ask_for_a_first_version, write_brief

POSTING = """\
company: TUHH
role: Research Engineer
description: You will build test rigs for towing tanks and keep their data in order.
"""


def select(page: Page, within: str, text: str) -> None:
    """Select `text` where it stands inside `within`, as a reader does with the mouse."""
    page.evaluate(
        """([within, text]) => {
            const walker = document.createTreeWalker(
                document.querySelector(within), NodeFilter.SHOW_TEXT);
            for (let node = walker.nextNode(); node; node = walker.nextNode()) {
                const at = node.data.indexOf(text);
                if (at < 0) continue;
                const range = document.createRange();
                range.setStart(node, at);
                range.setEnd(node, at + text.length);
                const selection = getSelection();
                selection.removeAllRanges();
                selection.addRange(range);
                document.dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
                return;
            }
            throw new Error('not found: ' + text);
        }""",
        [within, text],
    )


@pytest.fixture
def reader(
    page: Page,
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    model: ScriptedModel,
) -> Page:
    """The page of an Application with a Posting, whose first version waits with the model's
    answer."""
    write_application(FOLDER, RECORD)
    (data_dir / "applications" / FOLDER / "posting.yaml").write_text(POSTING, encoding="utf-8")
    write_brief(data_dir)
    model.answers.append(ANSWER)
    ask_for_a_first_version(dashboard)
    fetch_next_answer(dashboard)
    page.goto(f"/applications/{FOLDER}")
    expect(page.get_by_text("A first version is waiting.")).to_be_visible()
    return page


def test_text_selected_in_the_letter_the_posting_and_an_answer_is_quoted_into_the_message(
    reader: Page,
) -> None:
    cite = reader.get_by_role("button", name="Cite")
    message = reader.get_by_label("Message")
    expect(cite).to_have_count(0)

    select(reader, "#letter [data-citable]", "learned to measure before I believe")
    cite.click()

    expect(message).to_have_value("> learned to measure before I believe\n\n")
    # What is typed goes below the quote.
    expect(message).to_be_focused()
    expect(cite).to_have_count(0)

    reader.keyboard.type("Say it without believe.")
    select(reader, "#posting", "keep their data in order")
    cite.click()
    select(reader, "#conversation [data-citable]", "I left out the salary.")
    cite.click()

    expect(message).to_have_value(
        "> learned to measure before I believe\n\n"
        "Say it without believe.\n\n"
        "> keep their data in order\n\n"
        "> I left out the salary.\n\n"
    )


def test_text_selected_elsewhere_or_across_parts_offers_nothing_to_cite(reader: Page) -> None:
    cite = reader.get_by_role("button", name="Cite")

    select(reader, "h1", "Research")
    reader.wait_for_timeout(100)
    expect(cite).to_have_count(0)

    # From the Posting into the Letter: no one passage of one text.
    reader.evaluate(
        """() => {
            const range = document.createRange();
            range.setStart(document.querySelector('#posting [data-citable]').firstChild, 9);
            range.setEnd(document.querySelectorAll('#letter [data-citable] p')[1].firstChild, 3);
            getSelection().removeAllRanges();
            getSelection().addRange(range);
            document.dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
        }"""
    )
    reader.wait_for_timeout(100)
    expect(cite).to_have_count(0)
