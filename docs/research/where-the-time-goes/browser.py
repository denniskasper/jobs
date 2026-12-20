"""What the browser adds on top of the server, against the dev server. Route names and numbers."""

import statistics, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
from jobs.applications import list_applications

BASES = {"loopback http": sys.argv[1], "tailnet https": sys.argv[2]}
data = Path("data").resolve()
folders = [a.folder for a in list_applications(data).applications]
big = max(folders, key=lambda f: sum(1 for _ in (data / "applications" / f).iterdir()))
PAGES = {
    "/": "/",
    "/applications/{folder}": f"/applications/{big}",
    "/sources": "/sources",
    "/documents": "/documents",
}
PHONE = dict(
    offline=False, latency=150, downloadThroughput=1_600_000 / 8, uploadThroughput=750_000 / 8
)

TIMING = """() => { const n = performance.getEntriesByType('navigation')[0];
  const p = performance.getEntriesByType('paint').find(e => e.name === 'first-contentful-paint');
  return {ttfb: n.responseStart, dcl: n.domContentLoadedEventEnd, load: n.loadEventEnd, fcp: p ? p.startTime : null,
          html: n.transferSize, htmlRaw: n.decodedBodySize}; }"""


def session(browser, phone):
    context = browser.new_context(
        ignore_https_errors=True, **({"viewport": {"width": 390, "height": 844}} if phone else {})
    )
    page = context.new_page()
    cdp = context.new_cdp_session(page)
    cdp.send("Network.enable")
    seen = {"count": 0, "bytes": 0, "fonts": 0}
    cdp.on(
        "Network.loadingFinished",
        lambda e: seen.update(
            count=seen["count"] + 1, bytes=seen["bytes"] + e["encodedDataLength"]
        ),
    )
    cdp.on(
        "Network.responseReceived",
        lambda e: seen.update(fonts=seen["fonts"] + (e["type"] == "Font")),
    )
    if phone:
        cdp.send("Network.emulateNetworkConditions", PHONE)
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    return context, page, seen


def load(page, seen, url):
    seen.update(count=0, bytes=0, fonts=0)
    page.goto(url, wait_until="load")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(300)
    t = page.evaluate(TIMING)
    fonts_done = page.evaluate(
        "Math.max(0, ...performance.getEntriesByType('resource').filter(r => r.name.includes('/fonts/')).map(r => r.responseEnd))"
    )
    return {**t, "fontsDone": fonts_done, **seen}


def med(rows, key):
    values = [r[key] for r in rows if r[key] is not None]
    return statistics.median(values) if values else float("nan")


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for base_name, base in BASES.items():
        for phone in (False, True):
            print(
                f"\n== {base_name}, {'phone emulated: 150 ms latency, 1.6 Mbit/s, CPU 4x slower' if phone else 'as fast as this box'} =="
            )
            print(
                f"{'page':<26}{'':<6}{'TTFB':>6}{'FCP':>6}{'DCL':>6}{'load':>6}{'fonts in':>9}{'requests':>9}{'fonts':>6}{'kB wire':>8}{'html kB wire/raw':>18}"
            )
            for name, path in PAGES.items():
                cold, warm = [], []
                for _ in range(5 if not phone else 3):
                    context, page, seen = session(browser, phone)
                    cold.append(load(page, seen, base + path))
                    warm.append(load(page, seen, base + path))
                    context.close()
                for kind, rows in (("cold", cold), ("warm", warm)):
                    print(
                        f"{name:<26}{kind:<6}{med(rows, 'ttfb'):>6.0f}{med(rows, 'fcp'):>6.0f}{med(rows, 'dcl'):>6.0f}{med(rows, 'load'):>6.0f}{med(rows, 'fontsDone'):>9.0f}"
                        f"{med(rows, 'count'):>9.0f}{med(rows, 'fonts'):>6.0f}{med(rows, 'bytes') / 1000:>8.1f}{med(rows, 'html') / 1000:>9.1f}/{med(rows, 'htmlRaw') / 1000:.1f}"
                    )
            # Moving between pages and one action, warm, as a user does them.
            context, page, seen = session(browser, phone)
            page.goto(base + "/", wait_until="load")
            tab, action = [], []
            for _ in range(3):
                began = time.perf_counter()
                page.click("a[href$='/sources']")
                page.wait_for_load_state("load")
                tab.append((time.perf_counter() - began) * 1000)
                page.goto(base + "/", wait_until="load")
            for _ in range(2):  # an even number of changes of one Application's Status
                select = page.locator("select.status-change").first
                value = select.locator("option:not([disabled])").first.get_attribute("value")
                seen.update(count=0, bytes=0, fonts=0)
                began = time.perf_counter()
                with page.expect_navigation(wait_until="load"):
                    select.select_option(value)
                action.append((time.perf_counter() - began) * 1000)
            print(f"tab link / -> /sources, to load: median {statistics.median(tab):.0f} ms")
            print(
                f"POST /applications/{{folder}}/status from the dashboard, to the page loaded again: {', '.join(f'{a:.0f}' for a in action)} ms, {seen['count']} requests"
            )
            context.close()
    browser.close()
