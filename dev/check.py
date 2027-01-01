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
ALL = "['earth-universe-tide-card','earth-universe-sky-card','earth-universe-sun-card','earth-universe-current-card','earth-universe-burn-card','earth-universe-wave-card']"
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
        page = browser.new_page(viewport={"width": 6 * width + 100, "height": 1180}, device_scale_factor=1.4)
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
        for card, chart, want in ((0, "tide", "% max"), (1, "when", "cloud"), (2, "uv", "W/m²"), (2, "year", "of daylight"), (3, "current", " kn"), (5, "waves", "well"), (5, "shore", "Tap for its forecast")):
            box = page.evaluate(f"""(()=>{{const b=page.children[{card}].shadowRoot.querySelector('svg[data-drag={chart}]').getBoundingClientRect();return [b.x,b.y,b.width,b.height]}})()""")
            page.mouse.move(box[0] + box[2] * 0.62, box[1] + box[3] * 0.5)
            page.wait_for_timeout(60)
            tips = page.evaluate(f"[...page.children[{card}].shadowRoot.querySelectorAll('.tip')].map(e=>e.textContent).join(' | ')")
            check(f"{name}: touch {chart}", tips, lambda t: want in t)
            if name == "light":
                print("     ", tips)
        shore = "page.children[5].shadowRoot.querySelector('svg[data-drag=shore]')"
        check(f"{name}: land and sea are shaded", page.evaluate(f"[...{shore}.querySelectorAll('g[fill-rule] path')].filter(p=>p.getAttribute('d').endsWith('Z')).length"), lambda n: n >= 6)
        check(f"{name}: a height and a depth are written", page.evaluate(f"[...{shore}.querySelectorAll('text')].map(t=>t.textContent).join(' | ')"), lambda t: " deep" in t)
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

    sun = page.context.new_page()
    sun.goto(f"http://127.0.0.1:{server.server_port}/dev/harness.html")
    sun.evaluate("make(['earth-universe-sun-card'],false,370)")
    sun.wait_for_timeout(400)
    check("sun: the sunburn note is under the sunburn time", sun.evaluate("(()=>{const n=page.children[0].shadowRoot.querySelectorAll('.note');return [[...n].filter((e)=>e.textContent.startsWith('Sunburn')).length,n[0].previousElementSibling.classList.contains('facts'),n[0].textContent.startsWith('Sunburn')]})()"), [1, True, True])
    if OUT:
        sun.screenshot(path=f"{OUT}/sun.png", full_page=True)
    say = """(peaks)=>{const card=page.children[0],S=card.constructor.prototype._summary,noon=1e9-1e9%86400+72000;
      const d={day:{sunrise:noon-18000,sunset:noon+18000,golden_end:noon+15000,length:36000},uv:1,curve:[...Array(21)].map((_,i)=>[noon-18000+i*1800,0,0,peaks.includes(i)?2.6:1])};
      return [S.call(card,d,noon-9000)[2],card._clock(noon),card._clock(noon+900),card._clock(noon+3600)]}"""
    one, two, long = (sun.evaluate(say, p) for p in ([10], [10, 11], [10, 11, 12]))
    check("sun: strong for a moment", one[0], f"Protect your skin around {one[1]}.")
    check("sun: for half an hour", two[0], f"Protect your skin around {two[2]}.")
    check("sun: for an hour", long[0], f"Protect your skin from {long[1]} until {long[3]}.")
    check("sun: not at all", sun.evaluate(say, [])[0], "The UV stays low for the rest of the day.")
    sun.close()
    # The sea level forecast on the tide card: one dashed line and one sentence more.
    level = page.context.new_page()
    level.on("pageerror", lambda e: errors.append(str(e)))
    level.clock.install(time=json.load(open("dev/sea.json"))["tide"]["surge"]["start"] + 12 * 3600)
    level.goto(f"http://127.0.0.1:{server.server_port}/dev/harness.html")
    level.evaluate("window.DATA='sea.json'; make(['earth-universe-tide-card'],false,370)")
    level.clock.run_for(500)
    tide = "page.children[0].shadowRoot"
    dashed = f"{tide}.querySelectorAll('path[stroke-dasharray]').length"
    check("sea level: a dashed line for the tide alone", level.evaluate(dashed), 1)
    check("sea level: in words", level.evaluate(f"{tide}.querySelector('.note').textContent"), lambda t: t.startswith("Sea ") and "above the tide, up to 1.7 ft on" in t and "cooler by" in t)
    check("sea level: not the air pressure as well", level.evaluate(f"{tide}.textContent"), lambda t: "air pressure" not in t)
    level.evaluate("(async()=>{const d=await (await fetch('sea.json')).json();d.tide.surge=null;d.tide.water=null;window.hass.callWS=async()=>({...d.tide,zone:'America/Los_Angeles'});const c=document.createElement('earth-universe-tide-card');c.setConfig({});c.hass=window.hass;page.replaceChildren(c)})()")
    level.clock.run_for(500)
    check("sea level: nothing of it when it is off", [level.evaluate(dashed), "above the tide" in level.evaluate(f"{tide}.textContent")], [0, False])
    level.close()
    # Looking back on the wave card, first with the two weeks that come by themselves, then with the whole record.
    whole = json.load(open("dev/past.json"))
    for name, dark, width, units in (("light", "false", 370, "mi"), ("dark", "true", 330, "km")):
        back = browser.new_page(viewport={"width": width + 24, "height": 1300}, device_scale_factor=2)
        back.on("pageerror", lambda e: errors.append(str(e)))
        back.clock.set_fixed_time(whole["past"]["start"] + whole["past"]["count"] * whole["past"]["step"] + 1800)
        back.goto(f"http://127.0.0.1:{server.server_port}/dev/harness.html")
        back.evaluate(f"window.DATA='past.json'; make(['earth-universe-wave-card'],{dark},{width},undefined,'{units}',{{summary:true,spot:'Scripps Pier'}})")
        back.evaluate("(async()=>{const d=await (await fetch('past.json')).json();const c=page.children[0];window.asked=[];window.hass.callWS=async(m)=>{window.asked.push(m);const v=structuredClone(d);if(!m.past){const cut=v.past.count-112;const wide=v.spots.length;const last=(t)=>{const b=atob(t).slice(cut*wide*2);return btoa(b)};v.past={...v.past,start:v.past.start+cut*v.past.step,count:112,seen:last(v.past.seen),ahead:Object.fromEntries(Object.entries(v.past.ahead).map(([k,t])=>[k,last(t)]))}}return v};await c._load()})()")
        back.wait_for_timeout(300)
        root = "page.children[0].shadowRoot"
        text = f"{root}.textContent"
        said = back.evaluate(text)
        check(f"back {name}: now is called an estimate, and the rest a forecast", said, lambda t: "Estimated from buoys, " in t and "Forecast high, " in t and "Along the shore, estimated from buoys" in t and "Now, from" not in t)
        check(f"back {name}: the summary too", back.evaluate(f"{root}.querySelector('.summary').innerText"), lambda t: "Estimated from buoys: " in t and "Forecast: " in t)
        if OUT:
            back.screenshot(path=f"{OUT}/waves-{name}.png", full_page=True)
        back.evaluate(f"{root}.querySelector('button[data-act=past]').click()")
        back.wait_for_timeout(300)
        check(f"back {name}: the whole record is asked for", back.evaluate("window.asked.at(-1).past"), True)
        slider = f"{root}.querySelector('input.time')"
        check(f"back {name}: three months", back.evaluate(f"[{slider}.max, {slider}.value]"), ["719", "719"])
        check(f"back {name}: how far off", back.evaluate(f"{root}.querySelector('.tip').textContent"), lambda t: "too low" in t)
        check(f"back {name}: how good on the whole", back.evaluate(text), lambda t: "forecasts made 2 days ahead were off by" in t and "mostly too low" in t)
        if OUT:
            back.screenshot(path=f"{OUT}/back-{name}.png", full_page=True)
        values = f"[...{root}.querySelectorAll('.value')].map((e) => e.textContent)"
        two = back.evaluate(values)
        back.evaluate(f"{root}.querySelector('button[data-act=ahead1]').click()")
        check(f"back {name}: another day", back.evaluate(values), lambda v: v[0] == two[0] and v[1] != two[1])
        box = back.evaluate(f"(()=>{{const b={root}.querySelector('svg[data-drag=past]').getBoundingClientRect();return [b.x,b.y,b.width]}})()")
        label = f"{slider}.getAttribute('aria-valuetext')"
        late = back.evaluate(label)
        back.mouse.move(box[0] + box[2] * 0.4, box[1] + 80)
        back.mouse.down()
        back.mouse.move(box[0] + box[2] * 0.3, box[1] + 80)
        back.mouse.up()
        check(f"back {name}: touch the curve", back.evaluate(f"[{label} !== '{late}', {slider}.value === {slider}.getAttribute('value')]"), [True, True])
        back.evaluate(f"(()=>{{const i={slider};i.value=100;i.dispatchEvent(new Event('input',{{bubbles:true}}))}})()")
        check(f"back {name}: before any was kept", back.evaluate(values), lambda v: v[1] == "Not kept" and v[0] != "–")
        check(f"back {name}: labels inside", back.evaluate(overflow), [])
        check(f"back {name}: no undefined values", back.evaluate(text), lambda t: "NaN" not in t and "undefined" not in t and "Infinity" not in t)
        back.evaluate(f"{root}.querySelector('button[data-act=past]').click()")
        check(f"back {name}: and again the forecast", back.evaluate(f"!!{root}.querySelector('svg[data-drag=waves]') && !{slider}"), True)
        back.close()
    # Nothing below a line may jump while a finger slides over a chart, whatever the line says.
    record = whole["past"]["start"] + whole["past"]["count"] * whole["past"]["step"] + 1800
    for units in ("mi", "km"):
        for width in (320, 350, 370, 400, 480):
            jumps = []
            for card, data, at, open_ in (*((c, None, NOW, None) for c in ("tide", "sky", "sun", "current", "burn", "wave")), ("tide", "sea.json", json.load(open("dev/sea.json"))["tide"]["surge"]["start"] + 12 * 3600, None),
                                          ("wave", "past.json", record, None), ("wave", "past.json", record, "past")):
                still = browser.new_page(viewport={"width": width + 24, "height": 2600})
                still.on("pageerror", lambda e: errors.append(str(e)))
                still.clock.set_fixed_time(at)
                still.goto(f"http://127.0.0.1:{server.server_port}/dev/harness.html")
                still.evaluate(f"{f'window.DATA={data!r}; ' if data else ''}make(['earth-universe-{card}-card'],false,{width},'America/Los_Angeles','{units}',{{summary:true,spot:'Scripps Pier'}})")
                if data == "past.json":
                    still.evaluate("(async()=>{const d=await (await fetch('past.json')).json();window.hass.callWS=async()=>structuredClone(d);await page.children[0]._load()})()")
                still.wait_for_timeout(250)
                root = "page.children[0].shadowRoot"
                tall = "Math.round(page.children[0].getBoundingClientRect().height)"
                if open_:
                    still.evaluate(f"{root}.querySelector('button[data-act={open_}]').click()")
                    still.wait_for_timeout(200)
                for chart in still.evaluate(f"[...{root}.querySelectorAll('svg[data-drag]')].map(s=>s.dataset.drag)"):
                    b = still.evaluate(f"(()=>{{const b={root}.querySelector('svg[data-drag={chart}]').getBoundingClientRect();return [b.x,b.y,b.width,b.height]}})()")
                    heights = {still.evaluate(tall)}
                    still.mouse.move(b[0] + b[2] * 0.1, b[1] + b[3] * 0.5)
                    still.mouse.down()
                    for i in range(10, 98, 2):
                        still.mouse.move(b[0] + b[2] * i / 100, b[1] + b[3] * 0.5)
                        still.wait_for_timeout(18)
                        heights.add(still.evaluate(tall))
                    still.mouse.up()
                    if max(heights) - min(heights) > 1:
                        jumps.append((card, data, open_, chart, sorted(heights)))
                still.close()
            check(f"still {width} {units}: nothing jumps while sliding", jumps, [])
    # Without estimates it all is a forecast, and says so.
    plain = browser.new_page(viewport={"width": 400, "height": 1200})
    plain.on("pageerror", lambda e: errors.append(str(e)))
    plain.clock.set_fixed_time(whole["past"]["start"] + whole["past"]["count"] * whole["past"]["step"] + 1800)
    plain.goto(f"http://127.0.0.1:{server.server_port}/dev/harness.html")
    plain.evaluate("make([],false,370)")
    plain.evaluate("(async()=>{const d=await (await fetch('past.json')).json();d.seen=null;d.past=null;window.hass={locale:{language:'en'},config:{time_zone:'America/Los_Angeles',unit_system:{length:'mi'}},callWS:async()=>structuredClone(d)};const c=document.createElement('earth-universe-wave-card');c.style.width='370px';c.setConfig({summary:true});c.hass=window.hass;page.replaceChildren(c)})()")
    plain.wait_for_timeout(300)
    check("no estimates: all forecast", plain.evaluate("page.children[0].shadowRoot.textContent"), lambda t: "Forecast for now, from" in t and "Along the shore, forecast for now" in t and "stimate" not in t and "Look back" not in t)
    plain.close()
    check("phone: no summary unless asked for", page.evaluate("page.children[0].shadowRoot.querySelector('.summary')"), None)
    # The phone's compass, on the night sky. This browser only pretends to have one.
    sky = page.context.new_page()
    sky.on("pageerror", lambda e: errors.append(str(e)))
    sky.goto(f"http://127.0.0.1:{server.server_port}/dev/harness.html")
    sky.evaluate("localStorage.clear(); delete DeviceOrientationEvent.requestPermission; make(['earth-universe-sky-card'],false,370)")
    sky.wait_for_timeout(400)
    facing = "page.children[0].shadowRoot.querySelector('.compass .value').textContent"
    check("compass: faces south at first", sky.evaluate(facing), "Facing south")
    # The constellations: with a finger on the sky, and for a while after.
    shapes = "[...page.children[0].shadowRoot.querySelectorAll('.shapes text')].map((t) => t.textContent)"
    spot = sky.evaluate("(()=>{const b=page.children[0].shadowRoot.querySelector('[data-drag=turn]').getBoundingClientRect();return [b.x+b.width/2,b.y+60]})()")
    check("sky: many stars", sky.evaluate("page.children[0].shadowRoot.querySelectorAll('.stars').length && [...page.children[0].shadowRoot.querySelectorAll('.stars')].map((p) => p.getAttribute('d').split('M').length - 1).reduce((a, b) => a + b)"), lambda n: 150 < n < 700)
    check("sky: no constellations before a touch", sky.evaluate(shapes), [])
    sky.touchscreen.tap(*spot)
    check("sky: constellations at a touch", sky.evaluate(shapes), lambda t: len(t) > 8 and "Orion" in t)
    check("sky: names do not overlap", sky.evaluate("""(() => { const b = [...page.children[0].shadowRoot.querySelectorAll('.shapes text')].map((t) => [t.textContent, t.getBoundingClientRect()]);
      return b.flatMap(([n, p], i) => b.slice(i + 1).filter(([, q]) => p.left < q.right && p.right > q.left && p.top + 2 < q.bottom - 2 && p.bottom - 2 > q.top + 2).map(([m]) => `${n}/${m}`)); })()"""), [])
    # Each named star lies on one that is drawn.
    check("sky: bright stars in their places", sky.evaluate("""(() => { const c = page.children[0], d = c._data;
      const drawn = SKYTEST(c); return d.stars.list.filter(([, ra, dec]) => !drawn.some(([r, e]) => Math.abs(e - dec) < 0.4 && Math.abs(((r - ra + 540) % 360) - 180) * Math.cos(dec * Math.PI / 180) < 0.4)).map(([n]) => n); })()""".replace("SKYTEST(c)", "c.constructor.sky.stars.flat()")), [])
    sky.wait_for_timeout(12600)
    check("sky: and they go again", sky.evaluate(shapes), [])
    sky.evaluate("page.children[0].setConfig({ constellations: 'always' })")
    check("sky: constellations always", len(sky.evaluate(shapes)), lambda n: n > 8)
    sky.evaluate("page.children[0].setConfig({ constellations: 'never' })")
    sky.touchscreen.tap(*spot)
    check("sky: constellations never", sky.evaluate(shapes), [])
    sky.evaluate("page.children[0].setConfig({})")
    held = """([alpha, beta, gamma]) => { for (let i = 0; i < 40; i++) window.dispatchEvent(new DeviceOrientationEvent(
      'deviceorientationabsolute', { alpha, beta, gamma, absolute: true })); }"""

    def heading(alpha, beta, gamma):
        for _ in range(3):
            sky.evaluate(held, [alpha, beta, gamma])
            sky.wait_for_timeout(120)
        sky.evaluate(held, [alpha, beta, gamma])
        return sky.evaluate("Number(page.children[0].shadowRoot.querySelector('[data-drag=dial]').getAttribute('aria-valuenow'))")

    # Alpha counts the other way round from a compass; San Diego is 11 degrees off magnetic north.
    close = lambda want: lambda got: abs((got - want + 540) % 360 - 180) <= 2
    check("compass: flat, west", heading(90, 0, 0), close(281))
    check("compass: upright, west", heading(90, 90, 0), close(281))
    check("compass: tilted back over the head, north", heading(0, 120, 0), close(11))
    check("compass: a little aslant, east", heading(270, 45, 0), close(101))
    check("compass: says so", sky.evaluate("page.children[0].shadowRoot.querySelector('.compass').textContent"), lambda t: "Following your phone" in t)
    if OUT:
        sky.screenshot(path=f"{OUT}/compass.png")
    # An iPhone: asks at a tap, and counts alpha from anywhere.
    sky.evaluate("""() => { localStorage.clear(); let tapped = false; window.addEventListener('click', () => { tapped = true; }, true);
      window.asked = 0;
      DeviceOrientationEvent.requestPermission = async () => { window.asked += 1; if (!tapped) throw new Error('tap'); return 'granted'; };
      make(['earth-universe-sky-card'], false, 370); }""")
    sky.wait_for_timeout(400)
    check("iPhone: waits for the button", sky.evaluate("page.children[0].shadowRoot.querySelector('.compass').textContent"), lambda t: "Tap Compass" in t)
    box = sky.evaluate("(()=>{const b=page.children[0].shadowRoot.querySelector('[data-drag=turn]').getBoundingClientRect();return [b.x,b.y,b.width,b.height]})()")
    sky.touchscreen.tap(box[0] + 100, box[1] + 60)
    sky.wait_for_timeout(200)
    check("iPhone: does not ask when opened or touched", sky.evaluate("asked"), 0)
    sky.evaluate("page.children[0].shadowRoot.querySelector('button[data-act=compass]').click()")
    sky.wait_for_timeout(200)
    check("iPhone: asks at the button", sky.evaluate("asked"), 1)
    apple = """([kind, alpha, beta, compass]) => { for (let i = 0; i < 40; i++) { const e = new DeviceOrientationEvent(kind, { alpha, beta, gamma: 0 });
      Object.defineProperty(e, 'webkitCompassHeading', { value: compass }); Object.defineProperty(e, 'webkitCompassAccuracy', { value: 10 }); window.dispatchEvent(e); } }"""
    now = "Number(page.children[0].shadowRoot.querySelector('[data-drag=dial]').getAttribute('aria-valuenow'))"
    for kind in ("deviceorientation", "deviceorientationabsolute"):
        # Flat and facing 200 by its compass; then upright and turned 40 to the right, where its compass misleads.
        for args in ([kind, 77, 5, 200], [kind, 37, 88, 60]):
            for _ in range(4):
                sky.evaluate(apple, args)
                sky.wait_for_timeout(120)
    check("iPhone: upright", sky.evaluate(now), close(251))
    # The button is there for as long as the phone has a compass.
    button = "page.children[0].shadowRoot.querySelector('button[data-act=compass]')"
    pressed = f"{button}?.getAttribute('aria-pressed') ?? null"
    words = "page.children[0].shadowRoot.querySelector('.compass').textContent"
    again = "make(['earth-universe-sky-card'], false, 370)"
    check("iPhone: button while following", sky.evaluate(pressed), "true")
    sky.evaluate(f"{button}.click()")
    check("iPhone: button after turning it off", sky.evaluate(pressed), "false")
    sky.evaluate(again)
    sky.wait_for_timeout(400)
    check("iPhone: button when opened again, turned off", sky.evaluate(pressed), "false")
    sky.evaluate(f"{button}.click()")
    sky.wait_for_timeout(200)
    for kind in ("deviceorientation", "deviceorientationabsolute"):
        sky.evaluate(apple, [kind, 77, 5, 200])
    check("iPhone: turned on again", sky.evaluate(pressed), "true")
    sky.evaluate(again)
    sky.wait_for_timeout(4600)
    check("iPhone: button when nothing comes at first", [sky.evaluate(pressed), "Tap Compass" in sky.evaluate(words)], ["false", True])
    for kind in ("deviceorientation", "deviceorientationabsolute"):
        sky.evaluate(apple, [kind, 77, 5, 200])
    check("iPhone: follows when it comes late", sky.evaluate(pressed), "true")
    sky.evaluate("DeviceOrientationEvent.requestPermission = async () => 'denied'")
    sky.evaluate(again)
    sky.wait_for_timeout(300)
    sky.evaluate(f"{button}.click()")
    sky.wait_for_timeout(200)
    check("iPhone: says when it was not allowed", [sky.evaluate(pressed), "did not allow" in sky.evaluate(words)], ["false", True])
    sky.evaluate("localStorage.clear(); delete DeviceOrientationEvent.requestPermission; " + again)
    sky.wait_for_timeout(4600)
    check("tablet without a compass: no button", sky.evaluate(pressed), None)
    # As it was: an iPhone, following.
    sky.evaluate("DeviceOrientationEvent.requestPermission = async () => 'granted'; " + again)
    sky.wait_for_timeout(300)
    sky.evaluate(f"{button}.click()")
    sky.wait_for_timeout(200)
    for kind in ("deviceorientation", "deviceorientationabsolute"):
        for _ in range(4):
            sky.evaluate(apple, [kind, 77, 5, 200])
            sky.wait_for_timeout(120)
    # Turning by hand lets go of the compass, and clicks.
    felt = "window.felt.splice(0)"
    sky.evaluate("window.felt = []; window.addEventListener('haptic', (e) => window.felt.push(e.detail))")
    for compass in (200, 240, 290):
        for kind in ("deviceorientation", "deviceorientationabsolute"):
            for _ in range(4):
                sky.evaluate(apple, [kind, 77, 5, compass])
                sky.wait_for_timeout(90)
    check("clicks: the phone did turn it", sky.evaluate(now), close(301))
    check("clicks: none when the phone turns it", sky.evaluate(felt), [])
    dial = sky.evaluate("(()=>{const b=page.children[0].shadowRoot.querySelector('[data-drag=dial]').getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2,b.width/2]})()")
    before = sky.evaluate(now)
    sky.mouse.move(dial[0], dial[1] - dial[2] * 0.7)
    sky.mouse.down()
    sky.mouse.move(dial[0] - dial[2] * 0.5, dial[1] - dial[2] * 0.5, steps=4)
    sky.mouse.move(dial[0] - dial[2] * 0.7, dial[1], steps=4)
    sky.mouse.up()
    check("dial: a quarter turn by hand", sky.evaluate(now), close(before + 90))
    check("clicks: every 15 degrees by hand, one of them firm", sky.evaluate(felt), lambda f: 4 <= len(f) <= 6 and f.count("medium") == 1 and set(f) == {"medium", "selection"})
    sky.mouse.down()
    sky.mouse.up()
    sky.evaluate(felt)
    sky.evaluate("page.children[0].shadowRoot.querySelector('[data-drag=dial]').focus()")
    before = sky.evaluate(now)
    sky.keyboard.press("ArrowLeft")
    check("dial: by keyboard", sky.evaluate(now), lambda n: 0 < (before - n) % 360 <= 23)
    before = sky.evaluate(now)
    sky.mouse.move(box[0] + 200, box[1] + 60)
    sky.mouse.down()
    sky.mouse.move(box[0] + 100, box[1] + 60, steps=5)
    sky.mouse.up()
    check("sky: dragged sideways", sky.evaluate(now), close(before + 100 / box[2] * 200))
    check("clicks: when the sky is dragged", sky.evaluate(felt), lambda f: 3 <= len(f) <= 5)
    # A finger that trembles on a mark: one click, not a rattle.
    sky.evaluate("(()=>{const c=page.children[0];window.g={};let at=100;for(const to of [106,104,105.5,104.2,106,104.8,105.3]){c._click(window.g,at,to);at=to}})()")
    check("clicks: no rattle on a mark", sky.evaluate(felt), ["selection"])
    sky.evaluate("(()=>{const c=page.children[0];const g={};c._click(g,80,95);c._click(g,95,99);c._click(g,99,85);c._config.clicks=false;c._click({},0,100);c._config.clicks=true})()")
    check("clicks: again after leaving a mark, and none when turned off", sky.evaluate(felt), ["medium", "medium"])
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
