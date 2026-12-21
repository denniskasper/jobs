"""What the pages show while something is slow, in the real browser: a button says that what it
started is still going and cannot be pressed twice, and what goes on in the background shows
itself once it is done, but never under the user's hands.

Every page here is invented, as is every host.
"""

import threading

import pytest
from playwright.sync_api import Page, expect
from starlette.testclient import TestClient

from conftest import Pages, ScriptedModel, run_next_registration
from test_rederivation import redesign_the_portal, register_institute
from test_registrations import BAKERY, hand_in, registrations_on
from test_sources import FOLLOW_TO_LISTING

A_TURN = 3_000


@pytest.mark.parametrize(
    ("address", "button", "meanwhile", "said"),
    [
        (
            "/sources",
            "Poll all now",
            "Polling…",
            "Walking every enabled Source in turn. This can take a few minutes.",
        ),
        ("/sources/hafenstadt", "Poll now", "Polling…", None),
        (
            "/sources/hafenstadt",
            "Derive again",
            "Deriving…",
            "Exploring the site again. Nothing is written until you accept the difference.",
        ),
    ],
)
def test_what_waits_on_the_network_or_the_model_says_so_until_it_is_done(
    page: Page,
    dashboard: TestClient,
    network: Pages,
    model: ScriptedModel,
    address: str,
    button: str,
    meanwhile: str,
    said: str | None,
) -> None:
    register_institute(dashboard, network, model)
    let_go = threading.Event()
    network.when_fetched = lambda url: None if let_go.wait(timeout=10) else None
    page.goto(address)

    page.get_by_role("button", name=button).click()

    busy = page.get_by_role("button", name=meanwhile)
    expect(busy).to_be_disabled()
    expect(busy).to_have_attribute("aria-busy", "true")
    if said:
        expect(page.get_by_role("status")).to_have_text(said)

    let_go.set()
    expect(page.get_by_role("button", name=button)).to_be_enabled()
    expect(busy).to_have_count(0)


def test_the_sources_page_keeps_itself_up_to_date_but_not_under_the_users_hands(
    page: Page, dashboard: TestClient
) -> None:
    # Nothing runs this one, so it waits for as long as the test looks.
    hand_in(dashboard, BAKERY, label="Bakery")
    page.clock.install()
    page.goto("/sources")
    going = page.locator("#registrations")
    expect(going).to_contain_text("next in line")
    page.wait_for_load_state("networkidle")
    asked: list[str] = []
    page.on("request", lambda request: asked.append(request.url))
    # No model answers, so it ends refused.
    run_next_registration(dashboard)

    page.get_by_label("Label").fill("Ank")
    page.clock.fast_forward(A_TURN)
    assert asked == []
    expect(going).to_contain_text("next in line")

    page.get_by_label("Label").blur()
    page.clock.fast_forward(A_TURN)
    expect(going).to_contain_text("Refused")
    # Nothing else on the page was touched.
    expect(page.get_by_label("Label")).to_have_value("Ank")

    # Nothing is waiting any more, so no further turn asks.
    page.wait_for_load_state("networkidle")
    asked.clear()
    page.clock.fast_forward(A_TURN)
    page.clock.fast_forward(A_TURN)
    assert asked == []


def test_a_registration_that_ends_in_a_source_stays_in_view_while_another_goes_on(
    page: Page, dashboard: TestClient, network: Pages, model: ScriptedModel
) -> None:
    register_institute(dashboard, network, model)
    redesign_the_portal(network)
    model.answers = [FOLLOW_TO_LISTING]
    hand_in(dashboard, BAKERY, label="Bakery")
    hand_in(dashboard, "https://anker.example/", label="Anker")
    page.clock.install()
    page.goto("/sources")
    going = page.locator("#registrations")
    expect(going).to_contain_text("Bakery")
    run_next_registration(dashboard)

    for _ in range(3):
        page.clock.fast_forward(A_TURN)
        expect(going).to_contain_text("Refused")
    assert len(registrations_on(dashboard)) == 2
