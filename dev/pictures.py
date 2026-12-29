"""Takes the pictures in docs/. Run from the repository root, with Playwright and Pillow.

for t in day:2026-12-29T19:45 night:2026-12-30T05:30; do mkdir -p /tmp/shots/${t%%:*}
  CARD_NOW=${t#*:}:00+00:00 CARD_DATA=/tmp/shots/${t%%:*} python -m pytest -k cards_and_calendar; done
cp <what the wave card gets in a real Home Assistant, from about that day> /tmp/shots/waves.json
python dev/pictures.py /tmp/shots
"""
import functools
import http.server
import io
import json
import sys
import threading

from PIL import Image
from playwright.sync_api import sync_playwright

server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(
    type("Quiet", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory="."))
threading.Thread(target=server.serve_forever, daemon=True).start()
CARDS = ("tide", "wave", "current", "sky", "sun", "burn")
WIDTH = 350


def press(page, card, act):
    page.evaluate(f"page.children[{CARDS.index(card)}].shadowRoot.querySelector('button[data-act={act}]').click()")


def slide(page, card, chart, part, drag=False):
    """A pointer on a chart, left there. A mouse can only be on one card, so its leaving is held back."""
    page.evaluate("""([i, chart, part, drag]) => {
      const card = page.children[i];
      const svg = card.shadowRoot.querySelector(`svg[data-drag=${chart}]`);
      const b = svg.getBoundingClientRect();
      card._drag(chart, part * b.width, drag);
    }""", [CARDS.index(card), chart, part, drag])


def skin(page, value):
    page.evaluate("""(v) => { const i = page.children[5].shadowRoot.querySelector('input');
      i.value = v; i.dispatchEvent(new Event('input', { bubbles: true })); }""", value)


def picture(browser, folder, dark, choose):
    data = open(f"{folder}/cards.json").read()
    page = browser.new_page(viewport={"width": 6 * WIDTH + 84, "height": 1000}, device_scale_factor=2)
    page.route("**/cards.json", lambda route: route.fulfill(body=data, content_type="application/json"))
    waves = open(f"{folder}/../waves.json").read()
    page.route("**/waves.json", lambda route: route.fulfill(body=waves, content_type="application/json"))
    page.clock.set_fixed_time(json.loads(data)["sky"]["now"])
    page.goto(f"http://127.0.0.1:{server.server_port}/dev/harness.html")
    types = json.dumps([f"earth-universe-{card}-card" for card in CARDS])
    page.evaluate(f"make({types},{json.dumps(dark)},{WIDTH},undefined,undefined,{{summary:{json.dumps(not dark)},spot:'Scripps Pier'}})")
    page.wait_for_timeout(500)
    choose(page)
    page.wait_for_timeout(200)
    whole = Image.open(io.BytesIO(page.locator("#page").screenshot())).convert("RGB")
    cards = [Image.open(io.BytesIO(page.locator(f"#page > :nth-child({i + 1})").screenshot())).convert("RGB")
             for i in range(len(CARDS))]
    return whole, cards


def light(page):
    slide(page, "tide", "tide", 0.29)
    slide(page, "sky", "when", 0.3)
    slide(page, "sun", "uv", 0.68)
    slide(page, "current", "current", 0.45)
    slide(page, "wave", "waves", 0.76)


def dark(page):
    press(page, "tide", "week")
    press(page, "sky", "month")
    page.evaluate("page.children[3]._turn(120)")
    slide(page, "sun", "year", 0.5)
    skin(page, 4)
    slide(page, "burn", "start", 0.38, True)


def save(image, name):
    image.save(f"docs/{name}.png", optimize=True)


with sync_playwright() as p:
    browser = p.chromium.launch()
    shots = sys.argv[1]
    day, day_cards = picture(browser, f"{shots}/day", False, light)
    night, night_cards = picture(browser, f"{shots}/night", True, dark)
save(day, "cards-light")
save(night, "cards")
for name, a, b in zip(CARDS, day_cards, night_cards):
    gap = 24
    pair = Image.new("RGB", (a.width + b.width + 3 * gap, max(a.height, b.height) + 2 * gap), "#f0f0f0")
    pair.paste("#111111", (a.width + 3 * gap // 2, 0, pair.width, pair.height))
    pair.paste(a, (gap, gap))
    pair.paste(b, (a.width + 2 * gap, gap))
    save(pair, name)
