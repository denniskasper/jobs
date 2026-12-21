"""The bookmark button: a link on the page that creates an Application, which, kept in the
bookmarks bar and pressed on another site's page, opens that page with the other page's title,
address and selection, in the real browser.

Every page, title and Posting here is invented.
"""

import re
from base64 import b64decode
from html import unescape
from pathlib import Path
from urllib.parse import unquote

from playwright.sync_api import Dialog, Page, expect

from test_bringing_in import LINK

PUBLIC = Path(__file__).resolve().parent.parent / "frontend" / "public"

TITLE = "Simulation Engineer at Nordwind Robotics | Stellenwerk"
POSTING_PAGE = f"""\
<!doctype html>
<html><head><title>{TITLE}</title></head>
<body>
  <h1>Simulation Engineer</h1>
  <p id="description">You build simulations of towing tanks.</p>
  <p id="more">You measure before you believe.</p>
</body></html>
"""


def bookmark(page: Page) -> str:
    """Where the bookmark button leads, as the browser keeps it."""
    page.goto("/applications/new")
    href = page.get_by_role("link", name="Bring in").get_attribute("href")
    assert href is not None
    return href


def test_the_page_that_creates_an_application_carries_the_button_and_how_to_keep_it(
    page: Page,
) -> None:
    button = bookmark(page)

    assert button.startswith("javascript:")
    # Where it leads is the app's own address, as the browser reached it.
    origin = page.evaluate("location.origin")
    assert f'"{origin}/applications/new"' in unquote(button)
    expect(page.get_by_text("bookmarks bar")).to_be_visible()


def test_the_button_is_downloaded_with_the_apps_icon_as_a_file_of_bookmarks(page: Page) -> None:
    button = bookmark(page)

    with page.expect_download() as downloading:
        page.get_by_role("button", name="Download with icon").click()

    assert downloading.value.suggested_filename == "bring-in-bookmark.html"
    kept = downloading.value.path().read_text(encoding="utf-8")
    assert kept.startswith("<!DOCTYPE NETSCAPE-Bookmark-file-1>")
    found = re.search(r'<A HREF="([^"]*)" ICON="data:image/png;base64,([^"]*)">Bring in</A>', kept)
    assert found is not None
    assert unescape(found[1]) == button
    assert b64decode(found[2]) == (PUBLIC / "static" / "icon-192.png").read_bytes()


def press(page: Page, button: str) -> None:
    """Press a bookmark kept in the bookmarks bar, on the page that is open."""
    page.evaluate("button => { location.href = button }", button)


def on_the_posting(page: Page) -> str:
    """The button, read off the app's page, with the invented Posting's page open after it."""
    button = bookmark(page)
    page.route(
        f"{LINK}**", lambda route: route.fulfill(body=POSTING_PAGE, content_type="text/html")
    )
    page.goto(LINK)
    return button


def select(page: Page, selector: str) -> None:
    page.evaluate(
        """selector => {
            const range = document.createRange();
            range.selectNodeContents(document.querySelector(selector));
            getSelection().removeAllRanges();
            getSelection().addRange(range);
        }""",
        selector,
    )


def test_pressed_on_a_page_with_a_selection_it_opens_the_form_filled_in(page: Page) -> None:
    button = on_the_posting(page)
    select(page, "#description")

    press(page, button)

    expect(page.get_by_label("Link to the Posting")).to_have_value(LINK)
    expect(page.get_by_label("Company")).to_have_value("Nordwind Robotics")
    expect(page.get_by_label("Role")).to_have_value("Simulation Engineer")
    expect(page.get_by_label("The Posting's text")).to_have_value(
        "You build simulations of towing tanks."
    )


def test_a_selection_arrives_whole_and_as_it_was_however_long_it_is(page: Page) -> None:
    # Several times what the service takes in the line of a request, with what an address escapes.
    long = "100 % Sie & wir: 1+1=2 #text= %26 — 🌊.\n" * 1000
    button = on_the_posting(page)
    page.evaluate(
        """long => {
            const more = document.querySelector('#more');
            more.style.whiteSpace = 'pre-wrap';
            more.textContent = long;
        }""",
        long,
    )
    select(page, "#more")

    press(page, button)

    expect(page.get_by_label("Link to the Posting")).to_have_value(LINK)
    assert page.get_by_label("The Posting's text").input_value().strip() == long.strip()


def test_pressed_with_nothing_selected_it_says_so_and_stays_on_the_posting(page: Page) -> None:
    button = on_the_posting(page)
    asked: list[str] = []

    def cancel(dialog: Dialog) -> None:
        asked.append(dialog.message)
        dialog.dismiss()

    page.once("dialog", cancel)
    press(page, button)

    expect(page.get_by_role("heading", name="Simulation Engineer")).to_be_visible()
    assert len(asked) == 1
    assert "No text is selected" in asked[0]
    assert page.url == LINK


def test_told_to_go_on_with_nothing_selected_it_opens_the_form_without_a_text(page: Page) -> None:
    button = on_the_posting(page)
    page.once("dialog", lambda dialog: dialog.accept())

    press(page, button)

    expect(page.get_by_label("Link to the Posting")).to_have_value(LINK)
    expect(page.get_by_label("The Posting's text")).to_have_value("")


def test_pressed_again_with_a_selection_it_brings_the_text_the_posting_lacks(page: Page) -> None:
    button = on_the_posting(page)
    page.once("dialog", lambda dialog: dialog.accept())
    press(page, button)
    page.get_by_role("button", name="Create").click()
    expect(page.get_by_text("was brought in without its text")).to_be_visible()

    page.goto(LINK)
    select(page, "#description")
    press(page, button)

    expect(page.get_by_text("was already brought in")).to_be_visible()
    expect(page.get_by_label("The Posting's text")).to_have_value(
        "You build simulations of towing tanks."
    )
