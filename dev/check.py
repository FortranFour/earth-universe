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
ALL = "['earth-universe-tide-card','earth-universe-sky-card','earth-universe-sun-card','earth-universe-current-card','earth-universe-burn-card']"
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
        page = browser.new_page(viewport={"width": 5 * width + 90, "height": 1180}, device_scale_factor=1.4)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.clock.set_fixed_time(at)
        page.goto(f"http://127.0.0.1:{server.server_port}/dev/harness.html")
        page.evaluate(f"make({ALL},{dark},{width},'{zone}','{units}',{{summary:true}})")
        page.wait_for_timeout(500)
        capsules = page.evaluate("[...page.children].map(c=>c.shadowRoot.querySelector('.summary')?.innerText)")
        check(f"{name}: summaries", capsules, lambda c: all(c) and "NaN" not in str(c) and "undefined" not in str(c) and "–" not in str(c))
        for text in capsules:
            print("     ", " | ".join((text or "").split("\n")))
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
        burn = "page.children[4].shadowRoot"
        page.evaluate(f"(()=>{{const i={burn}.querySelector('input');i.value=1;i.dispatchEvent(new Event('input',{{bubbles:true}}))}})()")
        first = page.evaluate(f"{burn}.querySelector('.big').textContent")
        page.evaluate(f"{burn}.querySelector('input').focus()")
        page.keyboard.press("ArrowRight")
        check(f"{name}: skin slider by keyboard", page.evaluate(f"{burn}.querySelector('.label').textContent"), lambda t: t.startswith("Type II,"))
        box = page.evaluate(f"(()=>{{const b={burn}.querySelector('svg').getBoundingClientRect();return [b.x,b.y,b.width]}})()")
        page.mouse.move(box[0] + box[2] * 0.3, box[1] + 60)
        page.mouse.down()
        page.mouse.move(box[0] + box[2] * 0.45, box[1] + 60, steps=5)
        page.mouse.up()
        dragged = page.evaluate(f"{burn}.querySelector('.big').textContent")
        check(f"{name}: start time dragged", page.evaluate(f"!!{burn}.querySelector('button')"), True)
        if name == "light":
            print("     ", first, "->", dragged)
        for card, act in ((0, "week"), (1, "month")):
            page.evaluate(f"page.children[{card}].shadowRoot.querySelector('button[data-act={act}]').click()")
        check(f"{name}: labels inside, opened", page.evaluate(overflow), [])
        if OUT:
            page.screenshot(path=f"{OUT}/{name}-touched.png", full_page=True)
    # A finger, on a phone.
    page = browser.new_context(viewport={"width": 390, "height": 900}, has_touch=True, is_mobile=True, device_scale_factor=2).new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.clock.install(time=NOW + 4 * 3600)
    page.goto(f"http://127.0.0.1:{server.server_port}/dev/harness.html")
    page.evaluate("make(['earth-universe-burn-card','earth-universe-tide-card'],false,370); page.style.flexDirection='column'")
    page.clock.run_for(500)
    finger = page.context.new_cdp_session(page)

    def swipe(card, begin, end):
        b = page.evaluate(f"(()=>{{const b=page.children[{card}].shadowRoot.querySelector('svg[data-drag]').getBoundingClientRect();return [b.x,b.y,b.width]}})()")
        for i in range(9):
            at = [{"x": b[0] + b[2] * (begin + (end - begin) * i / 8), "y": b[1] + 70}]
            finger.send("Input.dispatchTouchEvent", {"type": "touchMove" if i else "touchStart", "touchPoints": at})
        finger.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})

    check("phone: no summary unless asked for", page.evaluate("page.children[0].shadowRoot.querySelector('.summary')"), None)
    if OUT:
        page.screenshot(path=f"{OUT}/phone.png", full_page=True)
    chip = "page.children[0].shadowRoot.querySelector('.label').textContent"
    before = page.evaluate(chip)
    swipe(0, 0.5, 0.3)
    check("phone: finger moves the start time", page.evaluate(chip), lambda t: t != before)
    swipe(1, 0.3, 0.7)
    tip = "page.children[1].shadowRoot.querySelector('.tip').textContent"
    check("phone: reading stays after the finger lifts", page.evaluate(tip), lambda t: "% max" in t)
    page.clock.run_for(6000)
    check("phone: and then goes", page.evaluate(tip), lambda t: "Touch the curve" in t)
    check("no script errors", errors, [])
sys.exit(bool(failed))
