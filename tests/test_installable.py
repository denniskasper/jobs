"""The app installed on a phone's home screen, and in its share sheet: a manifest, its icons, and a
share target that opens the page that creates an Application. No service worker is needed for
that, and none is added.

Installing the app and sharing to it are not covered here; that is tried by hand, once.
"""

import json
import re
import struct
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from playwright.sync_api import Page, expect

FRONTEND = Path(__file__).parent.parent / "frontend"
PUBLIC = FRONTEND / "public"
MANIFEST: dict[str, Any] = json.loads((PUBLIC / "manifest.webmanifest").read_text(encoding="utf-8"))


def the_ground() -> str:
    """The colour of the desk, as the stylesheet sets it where nothing is dark."""
    stylesheet = (FRONTEND / "src" / "styles.css").read_text(encoding="utf-8")
    found = re.search(r"--ground:\s*(#[0-9A-Fa-f]{6})", stylesheet)
    assert found is not None
    return found[1]


def test_the_manifest_names_the_app_and_takes_its_colours_from_the_stylesheet() -> None:
    assert MANIFEST["name"] == "Job search"
    assert MANIFEST["short_name"]
    assert MANIFEST["display"] == "standalone"
    assert MANIFEST["background_color"] == the_ground()
    assert MANIFEST["theme_color"] == the_ground()


def test_the_pages_link_the_manifest_and_register_no_service_worker(page: Page) -> None:
    page.goto("/")

    linked = page.locator("link[rel=manifest]").get_attribute("href")
    assert linked is not None
    served = page.request.get(linked)
    assert served.headers["content-type"].startswith("application/manifest+json")
    assert served.json() == MANIFEST
    page.wait_for_load_state("networkidle")
    # 127.0.0.1 counts as secure, so the browser would take one.
    assert page.evaluate("navigator.serviceWorker.getRegistrations().then(all => all.length)") == 0


def test_the_share_target_opens_the_page_that_creates_an_application_filled_in(page: Page) -> None:
    target = MANIFEST["share_target"]
    assert target["method"] == "GET"
    # What a phone does with a share: the page's title, its text and its link, as a query.
    params = target["params"]
    shared = {
        params["title"]: "Simulation Engineer at Nordwind Robotics | Stellenwerk",
        params["text"]: "You build simulations of towing tanks.",
        params["url"]: "https://www.stellenwerk.example/jobs/4711",
    }

    page.goto(f"{target['action']}?{urlencode(shared)}")

    expect(page.get_by_label("Company")).to_have_value("Nordwind Robotics")
    expect(page.get_by_label("Role")).to_have_value("Simulation Engineer")
    expect(page.get_by_label("The Posting's text")).to_have_value(
        "You build simulations of towing tanks."
    )
    expect(page.get_by_label("Link to the Posting")).to_have_value(
        "https://www.stellenwerk.example/jobs/4711"
    )


def png_size(content: bytes) -> tuple[int, int]:
    assert content.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = struct.unpack(">II", content[16:24])
    return width, height


def test_its_icons_are_there_in_the_two_sizes_a_phone_asks_for() -> None:
    sizes = set()
    for icon in MANIFEST["icons"]:
        width, height = png_size((PUBLIC / icon["src"].lstrip("/")).read_bytes())
        assert icon["sizes"] == f"{width}x{height}"
        sizes.add(icon["sizes"])

    assert sizes == {"192x192", "512x512"}
    assert {icon.get("purpose", "any") for icon in MANIFEST["icons"]} == {"any", "maskable"}
