"""Draws the cards in headless Chromium and checks them. Run from the repository root.

pip install playwright && playwright install chromium
CARD_DATA=dev python -m pytest && python dev/check.py [folder for pictures]
"""
import functools
import http.server
import json
import sys
import threading

from playwright.sync_api import sync_playwright

server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(
    type("Quiet", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory="."))
threading.Thread(target=server.serve_forever, daemon=True).start()
NOW = json.load(open("dev/cards.json"))["sky"]["now"]
OUT = sys.argv[1] if len(sys.argv) > 1 else None
ALL = "['earth-universe-tide-card','earth-universe-sky-card','earth-universe-sun-card','earth-universe-current-card']"
failed = []


def check(name, got, want):
    good = want(got) if callable(want) else got == want
    print("ok  " if good else "FAIL", name, "" if good else got)
    if not good:
        failed.append(name)


with sync_playwright() as p:
    browser = p.chromium.launch()
    errors = []
    for name, dark, width, at, zone, units in (
        ("light", "false", 380, NOW, "America/Los_Angeles", "mi"),
        ("dark", "true", 330, NOW + 14 * 3600, "America/Los_Angeles", "mi"),
        ("metric", "false", 450, NOW + 4 * 3600, "Europe/Paris", "km"),
    ):
        page = browser.new_page(viewport={"width": 4 * width + 80, "height": 1080}, device_scale_factor=1.4)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.clock.set_fixed_time(at)
        page.goto(f"http://127.0.0.1:{server.server_port}/dev/harness.html")
        page.evaluate(f"make({ALL},{dark},{width},'{zone}','{units}')")
        page.wait_for_timeout(500)
        text = page.evaluate("[...page.children].map(c=>c.shadowRoot.textContent)")
        check(f"{name}: tide unit", text[0], lambda t: (" ft" if units == "mi" else " m") in t)
        check(f"{name}: high tide marked", page.evaluate("page.children[0].shadowRoot.querySelectorAll('circle').length"), lambda n: n >= 5)
        check(f"{name}: no undefined values", " ".join(text), lambda t: "NaN" not in t and "undefined" not in t)
        overflow = """()=>[...page.children].flatMap(c=>[...c.shadowRoot.querySelectorAll('svg')].flatMap(s=>{const b=s.getBoundingClientRect();
          return [...s.querySelectorAll('text')].filter(t=>{const r=t.getBoundingClientRect();return r.left<b.left-1||r.right>b.right+1||r.bottom>b.bottom+1}).map(t=>t.textContent)}))"""
        check(f"{name}: labels inside", page.evaluate(overflow), [])
        if OUT:
            page.screenshot(path=f"{OUT}/{name}.png")
        for card, chart, want in ((0, "tide", "% max"), (1, "when", "cloud"), (2, "uv", "W/m²"), (2, "year", "of daylight"), (3, "current", " kn")):
            box = page.evaluate(f"""(()=>{{const b=page.children[{card}].shadowRoot.querySelector('svg[data-drag={chart}]').getBoundingClientRect();return [b.x,b.y,b.width,b.height]}})()""")
            page.mouse.move(box[0] + box[2] * 0.62, box[1] + box[3] * 0.5)
            page.wait_for_timeout(60)
            tips = page.evaluate(f"[...page.children[{card}].shadowRoot.querySelectorAll('.tip')].map(e=>e.textContent).join(' | ')")
            check(f"{name}: touch {chart}", tips, lambda t: want in t)
            if name == "light":
                print("     ", tips)
        if OUT:
            page.screenshot(path=f"{OUT}/{name}-touched.png")
    check("no script errors", errors, [])
sys.exit(bool(failed))
