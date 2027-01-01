// Earth & Universe: the tide, current, wave, sky, sunlight and sunburn cards. Everything they draw
// comes from the integration on this server; the cards load nothing else.
const TYPE = 'earth_universe/card';
const MINUTE = 60000;
const HOUR = 3600;
const DAY = 86400;
const RAD = Math.PI / 180;

const html = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const PLANETS = ['Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn'];
const COLORS = { Moon: '#d9dde3', Mercury: '#338ced', Mars: '#e76624', Venus: '#00a888', Jupiter: '#d28e05', Saturn: '#e24d8b' };

// Changes what is on the page into what it should be, keeping the elements, so that
// a finger or the keyboard does not lose hold of what it is on.
const morph = (from, to) => {
  const [old, next] = [[...from.childNodes], [...to.childNodes]];
  next.forEach((b, i) => {
    const a = old[i];
    if (!a) { from.appendChild(b); return; }
    if (a.nodeName !== b.nodeName) { from.replaceChild(b, a); return; }
    if (a.nodeType !== 1) { if (a.data !== b.data) a.data = b.data; return; }
    for (const { name, value } of b.attributes) if (a.getAttribute(name) !== value) a.setAttribute(name, value);
    if (a.localName.includes('-')) return;
    for (const { name } of [...a.attributes]) if (!b.hasAttribute(name)) a.removeAttribute(name);
    morph(a, b);
  });
  old.slice(next.length).forEach((a) => a.remove());
};

// A line that changes under a sliding finger keeps the room of its longest wording, or all below would jump.
// The first is what it says now, the rest what it may say; `as` is its tag, class and style.
const steady = (now, others = [], [tag, kind, style] = ['div', 'tip', '']) => {
  const most = [now, ...others].reduce((a, b) => (b.length >= a.length ? b : a));
  return `<${tag} class="steady ${kind}"${style ? ` style="${style}"` : ''} data-room="${html(most)}"><span>${html(now)}</span></${tag}>`;
};

const STYLE = `
  :host { display: block; }
  ha-card { padding: 16px 12px 12px; color: var(--primary-text-color); overflow: hidden; }
  h2 { font-size: 18px; font-weight: 500; line-height: 24px; margin: 0 4px 10px; }
  h3 { font-size: 14px; font-weight: 500; line-height: 20px; margin: 16px 4px 4px; }
  .facts { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 12px; margin: 0 4px 6px; }
  .facts.snug { grid-auto-columns: auto; justify-content: space-between; }
  .label, .tip, .note { font-size: 12px; line-height: 16px; color: var(--secondary-text-color); }
  .value { font-size: 17px; line-height: 22px; font-weight: 500; }
  .tip { text-align: center; min-height: 16px; margin-top: 2px; }
  .steady { display: grid; }
  .steady > span, .steady::after { grid-area: 1 / 1; min-width: 0; }
  .steady::after { content: attr(data-room); visibility: hidden; }
  .note { margin: 8px 4px 0; }
  svg { display: block; width: 100%; touch-action: pan-y; user-select: none; -webkit-user-select: none; overflow: hidden; }
  svg[data-drag] { cursor: crosshair; }
  svg[data-drag] * { pointer-events: none; }
  text { font-family: var(--ha-font-family-body, Roboto, "Helvetica Neue", Arial, sans-serif); font-size: 11px; fill: var(--secondary-text-color); }
  text.strong { fill: var(--primary-text-color); font-weight: 500; }
  .grid { stroke: var(--divider-color); stroke-width: 1; }
  .axis { stroke: var(--secondary-text-color); stroke-width: 1; }
  .dash { stroke-dasharray: 3 3; }
  .now { stroke: #f47230; stroke-width: 2; }
  .cursor { stroke: var(--primary-text-color); stroke-width: 1; }
  .halo { paint-order: stroke; stroke: var(--card-background-color, #fff); stroke-width: 3px; stroke-linejoin: round; }
  .night text { fill: #b9c7d8; }
  .night text.strong { fill: #fff; paint-order: stroke; stroke: #0b1a2e; stroke-width: 3px; }
  .stars { fill: none; stroke: #fff; stroke-linecap: round; }
  .shapes path { fill: none; stroke: #9db8d6; stroke-width: 0.75; opacity: 0.55; }
  .night .shapes text { font-size: 10px; font-weight: 300; letter-spacing: 0.3px; fill: #a9c0da; paint-order: stroke; stroke: #14294a; stroke-width: 2px; }
  .night .shapes text.star { font-size: 9px; font-weight: 400; letter-spacing: 0; fill: #f0dfb4; }
  .shapes.shown { animation: appear 0.4s ease-out; }
  @keyframes appear { from { opacity: 0; } }
  @media (prefers-reduced-motion: reduce) { .shapes.shown { animation: none; } }
  .compass { display: flex; gap: 12px; align-items: center; margin: 8px 4px 2px; }
  .compass svg { width: 72px; height: 72px; flex: none; touch-action: none; cursor: grab; border-radius: 50%; }
  .compass button { margin-left: auto; }
  svg[data-drag=turn] { cursor: grab; }
  .moon { display: flex; gap: 12px; align-items: center; margin: 14px 4px 0; }
  .moon svg { width: 52px; height: 52px; flex: none; }
  ul { list-style: none; margin: 4px 0 0; padding: 0; }
  li { display: grid; grid-template-columns: 26px 1fr auto; gap: 8px; padding: 6px 4px; align-items: start; }
  li + li { border-top: 1px solid var(--divider-color); }
  li ha-icon { --mdc-icon-size: 20px; color: var(--secondary-text-color); }
  li b { font-size: 14px; font-weight: 500; line-height: 18px; display: block; }
  li .when { text-align: right; font-size: 13px; line-height: 18px; white-space: nowrap; }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 2px 4px 0; font-size: 12px; color: var(--secondary-text-color); }
  .legend i { display: inline-block; width: 14px; height: 3px; border-radius: 2px; margin-right: 6px; vertical-align: middle; }
  .row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  button { font: inherit; font-size: 12px; line-height: 16px; min-height: 32px; padding: 6px 12px; border-radius: 16px; border: 1px solid var(--divider-color); background: none; color: var(--primary-text-color); cursor: pointer; flex: none; }
  button[aria-pressed=true] { background: var(--secondary-background-color, #eee); }
  :focus-visible { outline: 2px solid var(--primary-color, #257de0); outline-offset: 2px; }
  .summary { display: grid; grid-template-columns: 24px 1fr; gap: 12px; align-items: center; margin: 0 0 14px; padding: 10px 12px; border-radius: 14px; background: color-mix(in srgb, var(--primary-color, #03a9f4) 7%, transparent); border: 1px solid color-mix(in srgb, var(--primary-text-color) 9%, transparent); }
  .summary ha-icon { --mdc-icon-size: 22px; color: var(--primary-color, #03a9f4); }
  .summary b { display: block; font-size: 14px; font-weight: 500; line-height: 20px; letter-spacing: 0.1px; }
  .summary span { display: block; font-size: 12px; line-height: 16px; letter-spacing: 0.3px; }
  .time { display: block; width: 100%; height: 32px; margin: 4px 0 0; accent-color: #257de0; cursor: pointer; }
  .ends { display: flex; justify-content: space-between; margin: 0 4px; }
  .choice { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 12px 4px 0; }
  .big { font-size: 28px; line-height: 34px; font-weight: 400; margin: 0 4px; }
  .skin { margin: 14px 4px 0; }
  .skin input { -webkit-appearance: none; appearance: none; display: block; width: 100%; height: 44px; margin: 0; border-radius: 10px; cursor: pointer; border: 1px solid var(--divider-color); box-sizing: border-box; padding: 0; }
  .skin input::-webkit-slider-thumb { -webkit-appearance: none; width: calc(100% / 6); height: 42px; border-radius: 9px; border: 3px solid #fff; background: transparent; box-shadow: 0 0 0 2px #257de0, inset 0 0 0 1px rgba(0,0,0,.35); }
  .skin input::-moz-range-thumb { width: calc(100% / 6 - 6px); height: 36px; border-radius: 9px; border: 3px solid #fff; background: transparent; box-shadow: 0 0 0 2px #257de0, inset 0 0 0 1px rgba(0,0,0,.35); }
  .types { display: grid; grid-template-columns: repeat(6, 1fr); text-align: center; font-size: 12px; line-height: 20px; color: var(--secondary-text-color); }
  .types b { color: var(--primary-text-color); font-weight: 500; }
`;

const COMPASS = { name: 'compass', default: true, selector: { boolean: {} } };
const CLICKS = { name: 'clicks', default: true, selector: { boolean: {} } };
const SHAPES = { name: 'constellations', default: 'touch', selector: { select: { mode: 'dropdown', options: [{ value: 'touch', label: 'When the sky is touched' }, { value: 'always', label: 'Always' }, { value: 'never', label: 'Never' }] } } };
const PLACE = { name: 'place', selector: { config_entry: { integration: 'earth_universe' } } };
// The places on the shore that a wave card last showed, for its editor.
let shore = [];
const spots = () => ({ name: 'spot', selector: { select: { mode: 'dropdown', custom_value: true, options: shore } } });
const SUMMARY = { name: 'summary', selector: { boolean: {} } };
const LABELS = { spot: 'Start at this place (near home if empty)', constellations: 'Constellations', title: 'Title (leave empty for none)', summary: 'Summary at the top', place: 'Place (home if empty)', events: 'How many coming events', compass: 'Turn the sky with the phone’s compass', clicks: 'Clicks you can feel when you turn it by hand' };
const computeLabel = (s) => LABELS[s.name] || s.name;

class EarthCard extends HTMLElement {
  static linger = 5000;

  setConfig(config) {
    this._config = { ...config };
    if (!this.shadowRoot) {
      this.attachShadow({ mode: 'open' });
      this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card><div id="body"></div></ha-card>`;
      this._body = this.shadowRoot.getElementById('body');
      const touch = (event) => {
        const svg = event.target.closest?.('svg[data-drag]');
        if (!svg) return;
        if (event.type === 'pointerdown') {
          this._held = true;
          try { svg.setPointerCapture(event.pointerId); } catch { /* The finger is up already. */ }
        }
        if (!this._held && event.pointerType !== 'mouse') return;
        clearTimeout(this._fade);
        const box = svg.getBoundingClientRect();
        const [fx, fy] = [(event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height];
        this._drag(svg.dataset.drag, fx * this._width, this._held, { down: event.type === 'pointerdown', fx, fy });
      };
      // A reading stays a few seconds after the finger lifts.
      const leave = (event) => {
        if (event.type !== 'pointerleave') this._held = false;
        if (this._held) return;
        clearTimeout(this._fade);
        if (event.pointerType !== 'mouse') this._fade = setTimeout(() => this._drag(null), this.constructor.linger);
        else if (event.type === 'pointerleave') this._drag(null);
      };
      this._body.addEventListener('pointerdown', touch);
      this._body.addEventListener('pointermove', touch);
      for (const name of ['pointerup', 'pointercancel', 'pointerleave']) this._body.addEventListener(name, leave);
      this._body.addEventListener('input', (event) => { this._slide(Number(event.target.value)); this._draw(); });
      this._body.addEventListener('keydown', (event) => { if (this._key?.(event)) event.preventDefault(); });
      this._body.addEventListener('click', (event) => {
        const button = event.target.closest?.('button[data-act]');
        if (button) { this._act(button.dataset.act); this._draw(); } else this._tap?.(event.target.closest?.('svg[data-drag]')?.dataset.drag);
      });
    }
    this._draw();
  }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (!old) this._load();
  }

  connectedCallback() {
    this._timer = setInterval(() => {
      if (document.hidden) return;
      // Sooner while the weather is still starting.
      if (this._data?.waiting || Date.now() - (this._loaded || 0) > 5 * MINUTE) this._load();
      else this._draw();
    }, MINUTE / 4);
    this._resize = new ResizeObserver(() => {
      const width = Math.round(this._body?.clientWidth || 0);
      if (width && width !== this._width) { this._width = width; this._draw(); }
    });
    if (this._body) this._resize.observe(this._body);
    this._wake = () => { if (!document.hidden && Date.now() - (this._loaded || 0) > 5 * MINUTE) this._load(); };
    document.addEventListener('visibilitychange', this._wake);
    if (this._hass) this._load();
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    this._resize?.disconnect();
    document.removeEventListener('visibilitychange', this._wake);
  }

  async _load() {
    if (!this._hass || this._loading) return;
    this._loading = true;
    try {
      this._data = await this._hass.callWS({ type: TYPE, card: this.constructor.card, ...(this._config.place ? { place: this._config.place } : {}) });
      this._problem = this._data ? '' : this.constructor.nothing;
      this._loaded = Date.now();
    } catch (err) {
      this._problem = err?.code === 'unknown_command' || err?.code === 'not_ready'
        ? 'Earth & Universe is not set up or is still starting.' : 'Could not be read. It will be tried again.';
    }
    this._loading = false;
    this._draw();
  }

  // What a slider does.
  _slide(value) { this._skin = value; }

  // What a button does.
  _act(what) { this._open = this._open === what ? null : what; }

  _drag(chart, x) {
    if (!this._data) return;
    this._at = chart ? { chart, x } : null;
    this._draw();
  }

  _draw() {
    if (!this._body) return;
    if (!this._data) {
      this._show(this._problem ? `<div class="note">${html(this._problem)}</div>` : '');
      return;
    }
    if (!this._width) { this._width = Math.round(this._body.clientWidth); if (!this._width) return; }
    const title = this._config.title ?? this.constructor.heading;
    const now = Date.now() / 1000;
    this._show((title ? `<h2>${html(title)}</h2>` : '') + (this._config.summary ? this._capsule(...this._summary(this._data, now)) : '') + this._paint(this._data, this._width, now));
  }

  // The same in a few words, for those who ask for it.
  _capsule(icon, title, ...lines) {
    return `<div class="summary"><ha-icon icon="${icon}"></ha-icon><div><b>${html(title)}</b>${lines.filter(Boolean).map((l) => `<span>${html(l)}</span>`).join('')}</div></div>`;
  }

  _date(s) { return this._format({ weekday: 'short', month: 'short', day: 'numeric' })(s); }

  _show(markup) {
    const next = document.createElement('template');
    next.innerHTML = markup;
    morph(this._body, next.content);
  }

  // The time there, in the reader's language.
  _format(options) {
    const zone = this._data?.zone || this._hass?.config?.time_zone;
    const key = `${zone}${JSON.stringify(options)}`;
    this._formats ??= {};
    if (!this._formats[key]) {
      const l = this._hass?.locale || {};
      const twelve = l.time_format === '12' ? true : l.time_format === '24' ? false : undefined;
      const f = new Intl.DateTimeFormat(l.language || undefined, {
        timeZone: zone, ...(options.hour && twelve !== undefined && options.hourCycle === undefined ? { hour12: twelve } : {}), ...options,
      });
      this._formats[key] = (s) => f.format(new Date(s * 1000));
    }
    return this._formats[key];
  }

  _clock(s) { return s == null ? '–' : this._format({ hour: 'numeric', minute: '2-digit' })(s); }

  // The longest a weekday, a time and a date can be, for the room of a line. No digit is wider than a 0, and AM is wider than PM.
  get _longest() {
    const most = (n, step, name) => Array.from({ length: n }, (_, i) => name(i * step)).reduce((a, b) => (b.length > a.length ? b : a));
    this._formats ??= {};
    return this._formats.longest ??= {
      day: most(7, DAY, this._format({ weekday: 'long' })),
      clock: most(24, HOUR, (t) => this._clock(t)).replace(/\d/g, '0').replace('PM', 'AM'),
      date: most(24, 15 * DAY + HOUR, this._format({ month: 'long', day: 'numeric' })).replace(/\d/g, '0'),
    };
  }

  _hourOf(s) {
    const [h, m] = this._format({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })(s).split(':').map(Number);
    return h + m / 60;
  }

  _hourName(s) {
    const h = Math.round(this._hourOf(s)) % 24;
    return this._format({ hour: 'numeric' })(s).replace(/^(\d+)$/, h === 0 ? '0' : '$1');
  }

  _day(s, now) {
    const day = this._format({ weekday: 'long' });
    const date = this._format({ year: 'numeric', month: 'numeric', day: 'numeric' });
    if (date(s) === date(now)) return 'Today';
    if (date(s) === date(now + DAY)) return 'Tomorrow';
    if (date(s) === date(now - DAY)) return 'Yesterday';
    return day(s);
  }

  _nowBox(x, y, now, W) {
    const text = `Now ${this._clock(now)}`;
    const w = text.length * 6.4 + 12;
    const left = clamp(x - w / 2, 1, W - w - 1);
    return `<rect x="${left}" y="${y}" width="${w}" height="19" rx="4" fill="#a8431a"/><text x="${left + w / 2}" y="${y + 13.5}" text-anchor="middle" style="fill:#fff;font-weight:500;font-size:12px">${html(text)}</text>`;
  }

  static getConfigForm() {
    return { schema: [{ name: 'title', selector: { text: {} } }, SUMMARY, PLACE], computeLabel };
  }

  static getStubConfig() { return {}; }

  getCardSize() { return 7; }

  getGridOptions() { return { columns: 12, min_columns: 6, rows: 'auto' }; }
}

const listed = (names) => (names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`);
const line = (points) => points.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join('');

// ---- Tides ---------------------------------------------------------------------
class TideCard extends EarthCard {
  static card = 'tide';

  // Meters above the tide by NOAA's forecast: 0 without one, null after its end, which it fades to.
  _above(d, t) {
    const s = d.surge;
    if (!s) return 0;
    const x = Math.max(0, (t - s.start) / s.step);
    const over = x - (s.above.length - 1);
    if (over > 24) return null;
    if (over > 0) return s.above.at(-1) * (1 - over / 24);
    const i = Math.min(s.above.length - 2, Math.floor(x));
    return s.above[i] + (x - i) * (s.above[i + 1] - s.above[i]);
  }

  // The highs and lows as the sea will stand then.
  _turns(d) { return d.surge ? d.turns.map((t) => [t[0], t[1] + (this._above(d, t[0]) ?? 0), t[2]]) : d.turns; }

  _summary(d, now) {
    const turns = this._turns(d);
    const near = turns.find((t) => Math.abs(t[0] - now) < 1200);
    const ahead = turns.filter((t) => t[0] > now && t !== near);
    const [next, after] = ahead;
    const say = (t) => `${t[2] ? 'high' : 'low'} at ${this._clock(t[0])}, ${this._length(t[1])}`;
    const title = near ? `${near[2] ? 'High' : 'Low'} tide about now` : next ? `The tide is ${next[2] ? 'coming in' : 'going out'}` : 'Tides';
    const pool = d.pools?.[0];
    return [near ? 'mdi:waves' : next?.[2] ? 'mdi:waves-arrow-up' : 'mdi:wave-arrow-down', title,
      next && `Next ${say(next)}${after ? `, then ${say(after)}` : ''}.`,
      pool && pool[0] - now < 3 * DAY && `Very low in daylight on ${this._date(pool[0])} at ${this._clock(pool[0])}.`];
  }

  static heading = 'Tides';

  static nothing = 'There is no tide station near here. You can choose one in the options of Earth & Universe.';

  _length(m, digits = 1) {
    const feet = this._hass?.config?.unit_system?.length !== 'km';
    const v = feet ? m * 3.28084 : m;
    const text = (Math.abs(v) < 0.05 && digits === 1 ? 0 : v).toFixed(feet ? digits : digits + 1);
    return `${text.replace('-', '−')} ${feet ? 'ft' : 'm'}`;
  }

  _offTide(m) {
    if (m == null) return 'the tide alone';
    return Math.abs(m) < 0.03 ? 'the same as the tide' : `${this._length(Math.abs(m))} ${m > 0 ? 'above' : 'below'} the tide`;
  }

  // One line for what the forecasts add, and nothing for what they do not.
  _seaNote(d, now) {
    const words = [];
    if (d.surge) {
      const s = d.surge;
      const here = this._above(d, now);
      let top = 0;
      for (let i = 0; i < s.above.length; i += 1) if (s.start + i * s.step > now && (!top || s.above[i] > s.above[top])) top = i;
      const when = s.start + top * s.step;
      const more = s.above[top] - here >= 0.09 && s.above[top] >= 0.09
        ? `, up to ${this._length(s.above[top])}${here < 0.03 ? ' above' : ''} ${this._day(when, now) === 'Today' ? 'today' : `on ${this._format({ weekday: 'long' })(when)}`}` : '';
      words.push(`Sea ${this._offTide(here)}${more}.`);
    }
    if (d.water) {
      const f = this._hass?.config?.unit_system?.temperature !== '°C';
      const by = Math.round(Math.abs(d.water[0]) * (f ? 1.8 : 1));
      const day = this._format({ weekday: 'long' })(d.water[1]);
      if (by >= (f ? 2 : 1)) words.push(`Water about ${by}° ${d.water[0] > 0 ? 'warmer' : 'cooler'} by ${day}.`);
    }
    return words.length ? `<div class="note">${html(words.join(' '))}</div>` : '';
  }

  _paint(d, W, now) {
    const feet = this._hass?.config?.unit_system?.length !== 'km';
    const unit = feet ? 3.28084 : 1;
    const h = d.heights;
    const turns = this._turns(d);
    const alone = (t) => {
      const x = clamp((t - d.start) / d.step, 0, h.length - 1);
      const i = Math.min(h.length - 2, Math.floor(x));
      const f = x - i;
      const [p1, p2] = [h[i], h[i + 1]];
      const p0 = i ? h[i - 1] : 2 * p1 - p2;
      const p3 = i + 2 < h.length ? h[i + 2] : 2 * p2 - p1;
      return p1 + 0.5 * f * (p2 - p0 + f * (2 * p0 - 5 * p1 + 4 * p2 - p3 + f * (3 * (p1 - p2) + p3 - p0)));
    };
    const height = (t) => alone(t) + (this._above(d, t) ?? 0);
    const percent = (t) => {
      const i = d.turns.findIndex((q) => q[0] > t);
      if (i < 1) return null;
      const [a, b] = [d.turns[i - 1], d.turns[i]];
      const [lo, hi] = [Math.min(a[1], b[1]), Math.max(a[1], b[1])];
      return hi > lo ? Math.round(clamp((alone(t) - lo) / (hi - lo), 0, 1) * 100) : null;
    };
    const H = 250;
    const week = this._open === 'week';
    const [t0, t1] = [now - 6 * HOUR, now + (week ? 162 : 30) * HOUR];
    const [left, right, top, bottom] = [30, W - 8, 58, H - 40];
    const x = (t) => left + ((t - t0) / (t1 - t0)) * (right - left);
    const shown = turns.filter((t) => t[0] > t0 && t[0] < t1);
    const values = [...shown.map((t) => t[1]), height(t0), height(t1),
      ...(d.surge ? d.turns.filter((t) => t[0] > t0 && t[0] < t1).map((t) => t[1]) : [])].map((v) => v * unit);
    const range = Math.max(...values) - Math.min(...values);
    const tick = [0.1, 0.2, 0.5, 1, 2, 5, 10].find((s) => range / s <= 5) || 20;
    const low = Math.floor((Math.min(...values) - range * 0.24) / tick) * tick;
    const high = Math.ceil(Math.max(...values) / tick) * tick || tick;
    const y = (v) => top + ((high - v) / (high - low)) * (bottom - top);
    let s = '';
    for (let i = 0; low + i * tick <= high + 1e-6; i += 1) {
      const v = low + i * tick;
      s += `<line x1="${left}" x2="${right}" y1="${y(v)}" y2="${y(v)}" class="${Math.abs(v) < 1e-6 ? 'axis' : 'grid'}"/>
        <text x="${left - 6}" y="${y(v) + 4}" text-anchor="end">${v.toFixed(tick < 1 ? 1 : 0).replace('-', '−')}</text>`;
    }
    const curve = (a, b) => { const p = []; for (let t = a; t < b; t += week ? 1800 : 360) p.push([x(t), y(height(t) * unit)]); p.push([x(b), y(height(b) * unit)]); return p; };
    for (const [a, b, color] of [[t0, now, '#878787'], [now, t1, '#257de0']]) {
      const p = line(curve(a, b));
      s += `<path d="${p}L${x(b)} ${bottom}L${x(a)} ${bottom}Z" fill="${color}" opacity="0.2"/><path d="${p}" fill="none" stroke="${color}" stroke-width="2.5" stroke-linejoin="round"/>`;
    }
    if (d.surge) {
      const p = [];
      for (let t = t0; t <= t1; t += week ? 1800 : 900) p.push([x(t), y(alone(t) * unit)]);
      s += `<path d="${line(p)}" fill="none" stroke="var(--secondary-text-color)" stroke-width="1.2" stroke-dasharray="4 3" opacity="0.65"/>`;
    }
    const edges = [t0];
    for (let t = Math.ceil(t0 / 900) * 900; t < t1; t += 900) {
      const hour = this._hourOf(t);
      if (hour % 6) continue;
      if (hour === 0) { edges.push(t); s += `<line x1="${x(t)}" x2="${x(t)}" y1="${top - 6}" y2="${bottom}" class="axis dash"/>`; }
      if (!week) s += `<text x="${clamp(x(t), 16, W - 24)}" y="${bottom + 17}" text-anchor="middle">${hour === 0 ? 'Midnight' : hour === 12 ? 'Noon' : html(this._hourName(t))}</text>`;
    }
    edges.push(t1);
    for (let i = 0; i < edges.length - 1; i += 1) {
      const [a, b] = [edges[i], edges[i + 1]];
      if (week && x(b) - x(a) > 30) s += `<text class="strong" x="${(x(a) + x(b)) / 2}" y="${bottom + 17}" text-anchor="middle">${html(this._format({ weekday: 'short' })((a + b) / 2))}</text><text x="${(x(a) + x(b)) / 2}" y="${bottom + 31}" text-anchor="middle">${html(this._format({ day: 'numeric' })((a + b) / 2))}</text>`;
      if (!week && x(b) - x(a) > 64) s += `<text class="strong" x="${(x(a) + x(b)) / 2}" y="${H - 7}" text-anchor="middle">${html(this._day((a + b) / 2, now))}</text>`;
    }
    const nx = x(now);
    s += `<line class="now" x1="${nx}" x2="${nx}" y1="22" y2="${bottom}"/>`;
    const pools = d.pools || [];
    if (week) for (const [t, v] of pools) if (t < t1) s += `<circle cx="${x(t)}" cy="${y((v + (this._above(d, t) ?? 0)) * unit)}" r="5" fill="#00a888" stroke="var(--card-background-color, #fff)" stroke-width="2"/>`;
    for (const [t, v, isHigh] of week ? [] : shown) {
      const past = t < now;
      const time = this._clock(t);
      const half = time.length * 3.1;
      let cx = clamp(x(t), left + half, W - half - 2);
      if (Math.abs(cx - nx) < half + 5) {
        const aside = nx + (past ? -1 : 1) * (half + 5);
        if (past && aside - half < left) continue;
        cx = aside;
      }
      const cy = y(v * unit);
      s += `<circle cx="${x(t)}" cy="${cy}" r="3.5" fill="${past ? '#878787' : '#257de0'}"/>
        <text class="halo ${past ? '' : 'strong'}" x="${cx}" y="${cy + (isHigh ? -21 : 16)}" text-anchor="middle">${html(time)}</text>
        <text class="halo" x="${cx}" y="${cy + (isHigh ? -8 : 29)}" text-anchor="middle">${this._length(v)}</text>`;
    }
    s += `<circle cx="${nx}" cy="${y(height(now) * unit)}" r="5.5" fill="#f47230"/>${this._nowBox(nx, 3, now, W)}`;
    const idle = d.surge ? `${d.station}. Dashed: the tide alone.` : `Predicted tide, ${d.station}. Touch the curve for any time.`;
    let tip = idle;
    if (this._at) {
      const px = clamp(this._at.x, left, right);
      const t = t0 + ((px - left) / (right - left)) * (t1 - t0);
      const part = percent(t);
      s += `<line class="cursor" x1="${px}" x2="${px}" y1="${top - 6}" y2="${bottom}"/><circle cx="${px}" cy="${y(height(t) * unit)}" r="4" fill="var(--primary-text-color)"/>`;
      tip = `${this._format({ weekday: 'long' })(t)} ${this._clock(t)}: ${this._length(height(t))}${d.surge ? `, ${this._offTide(this._above(d, t))}` : part === null ? '' : `, ${part}% max`}`;
    }
    const pool = pools.length ? `<div class="note">Next very low tide in daylight: ${html(`${this._format({ weekday: 'short', month: 'short', day: 'numeric' })(pools[0][0])}, ${this._clock(pools[0][0])}`)}, ${this._length(pools[0][1])}${d.surge && Math.abs(this._above(d, pools[0][0]) ?? 0) >= 0.03 ? ` (${this._length(pools[0][1] + this._above(d, pools[0][0]))} expected)` : ''}.</div>` : '';
    const next = turns.find((t) => t[0] > now);
    const rising = next ? next[2] : height(now + 60) > height(now);
    const minutes = next ? Math.round((next[0] - now) / 60) : 0;
    const lift = d.pressure_lift;
    const pressure = !d.surge && lift != null && Math.abs(lift) >= 0.03
      ? `<div class="note">${lift > 0 ? 'Low' : 'High'} air pressure may be ${lift > 0 ? 'raising' : 'lowering'} the sea by about ${this._length(Math.abs(lift))}.</div>` : '';
    return `<div class="facts"><div><div class="label">Now, ${rising ? 'rising' : 'falling'}</div><div class="value">${this._length(height(now))} ${rising ? '↑' : '↓'}</div></div>
      ${next ? `<div><div class="label">${next[2] ? 'High' : 'Low'} tide in ${Math.floor(minutes / 60)}h ${minutes % 60}m</div><div class="value">${html(this._clock(next[0]))}, ${this._length(next[1])}</div></div>` : ''}</div>
      <svg data-drag="tide" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Tide curve">${s}</svg>${steady(tip, [idle, `${this._longest.day} ${this._longest.clock}: ${this._length(-1)}, ${d.surge ? this._offTide(-0.5) : '100% max'}`])}${this._seaNote(d, now)}<div class="row"><div>${pool}</div><button data-act="week" aria-pressed="${week}">Week</button></div>${week && pools.some((p) => p[0] < t1) ? '<div class="legend"><span><i style="background:#00a888;width:9px;height:9px;border-radius:50%"></i>Very low, in daylight</span></div>' : ''}${pressure}${d.free ? '' : '<div class="note">This station’s data is for non-commercial use (TICON-4, CC BY-NC 4.0).</div>'}`;
  }
}

// ---- Tidal currents --------------------------------------------------------------
const FLOW = { flood: '#257de0', ebb: '#f2a600' };
const compass = (deg) => ['north', 'northeast', 'east', 'southeast', 'south', 'southwest', 'west', 'northwest'][Math.round(deg / 45) % 8];

class CurrentCard extends EarthCard {
  static card = 'current';

  _summary(d, now) {
    const i = clamp((now - d.start) / d.step, 0, d.speeds.length - 2);
    const v = d.speeds[Math.floor(i)] + (i % 1) * (d.speeds[Math.floor(i) + 1] - d.speeds[Math.floor(i)]);
    const slack = Math.abs(v) < 0.1;
    const ahead = d.moments.filter((m) => m[0] > now);
    const turn = ahead.find((m) => m[2] === 'slack');
    const most = ahead.find((m) => m[2] !== 'slack');
    const say = (m) => `${m[2]} at ${this._clock(m[0])}, ${Math.abs(m[1]).toFixed(1)} kn`;
    const toward = v > 0 ? d.flood : d.ebb;
    return [slack ? 'mdi:swap-horizontal' : 'mdi:waves-arrow-right', slack ? 'The water is about still' : `Running ${v > 0 ? 'in' : 'out'}${toward == null ? '' : ` toward the ${compass(toward)}`} at ${Math.abs(v).toFixed(1)} kn`,
      [!slack && turn && `Turns at ${this._clock(turn[0])}.`, most && `Next strongest ${say(most)}.`].filter(Boolean).join(' ')];
  }

  static heading = 'Tidal current';

  static nothing = 'There is no tidal current station near here. You can choose one in the options of Earth & Universe. They cover US waters.';

  _paint(d, W, now) {
    const speed = (t) => {
      const x = clamp((t - d.start) / d.step, 0, d.speeds.length - 1);
      const i = Math.min(d.speeds.length - 2, Math.floor(x));
      return d.speeds[i] + (x - i) * (d.speeds[i + 1] - d.speeds[i]);
    };
    const kn = (v) => `${Math.abs(v).toFixed(1)} kn`;
    const kind = (v) => (Math.abs(v) < 0.1 ? 'Slack' : v > 0 ? 'Flood' : 'Ebb');
    const H = 240;
    const [t0, t1] = [now - 6 * HOUR, now + 30 * HOUR];
    const [left, right, top, bottom] = [34, W - 8, 54, H - 52];
    const x = (t) => left + ((t - t0) / (t1 - t0)) * (right - left);
    const inside = d.speeds.filter((v, i) => { const t = d.start + i * d.step; return t >= t0 && t <= t1; });
    const most = Math.max(0.2, ...inside.map(Math.abs));
    const tick = [0.1, 0.2, 0.5, 1, 2, 5].find((s) => most / s <= 2.6) || 10;
    const high = Math.max(tick, Math.ceil(Math.max(0, ...inside) / tick) * tick);
    const low = Math.min(-tick, Math.floor(Math.min(0, ...inside) / tick) * tick);
    const y = (v) => top + ((high - v) / (high - low)) * (bottom - top);
    let s = '';
    for (let v = low; v <= high + 1e-6; v += tick) {
      const zero = Math.abs(v) < 1e-6;
      s += `<line class="${zero ? 'axis' : 'grid'}" x1="${left}" x2="${right}" y1="${y(v)}" y2="${y(v)}"/><text x="${left - 6}" y="${y(v) + 4}" text-anchor="end">${zero ? '0' : Math.abs(v).toFixed(tick < 1 ? 1 : 0)}</text>`;
    }
    // One area for each run of flood or ebb, from slack to slack.
    const slacks = d.moments.filter((m) => m[2] === 'slack' && m[0] > t0 && m[0] < t1).map((m) => m[0]);
    const edges = [t0, ...slacks, t1];
    for (let i = 0; i < edges.length - 1; i += 1) {
      const [a, b] = [edges[i], edges[i + 1]];
      const color = FLOW[speed((a + b) / 2) >= 0 ? 'flood' : 'ebb'];
      const p = [[x(a), y(i ? 0 : speed(a))]];
      for (let t = a + 600; t < b; t += 600) p.push([x(t), y(speed(t))]);
      p.push([x(b), y(i === edges.length - 2 ? speed(b) : 0)]);
      s += `<path d="M${x(a)} ${y(0)}${line(p).replace('M', 'L')}L${x(b)} ${y(0)}Z" fill="${color}" opacity="0.24"/><path d="${line(p)}" fill="none" stroke="${color}" stroke-width="2.5" stroke-linejoin="round"/>`;
    }
    const days = [t0];
    for (let t = Math.ceil(t0 / 900) * 900; t < t1; t += 900) {
      const hour = this._hourOf(t);
      if (hour % 6) continue;
      if (hour === 0) { days.push(t); s += `<line x1="${x(t)}" x2="${x(t)}" y1="${top}" y2="${bottom}" class="axis dash"/>`; }
      s += `<text x="${clamp(x(t), 16, W - 24)}" y="${H - 25}" text-anchor="middle">${hour === 0 ? 'Midnight' : hour === 12 ? 'Noon' : html(this._hourName(t))}</text>`;
    }
    days.push(t1);
    for (let i = 0; i < days.length - 1; i += 1) {
      if (x(days[i + 1]) - x(days[i]) > 64) s += `<text class="strong" x="${(x(days[i]) + x(days[i + 1])) / 2}" y="${H - 7}" text-anchor="middle">${html(this._day((days[i] + days[i + 1]) / 2, now))}</text>`;
    }
    const nx = x(now);
    s += `<line class="now" x1="${nx}" x2="${nx}" y1="22" y2="${bottom}"/>`;
    for (const [t, v, k] of d.moments) {
      if (t < t0 || t > t1 || k === 'slack') continue;
      const text = this._clock(t);
      const half = text.length * 3.1;
      let cx = clamp(x(t), left + half, W - half - 2);
      if (Math.abs(cx - nx) < half + 5) {
        cx = nx + (t < now ? -1 : 1) * (half + 5);
        if (cx - half < left) continue;
      }
      const cy = y(v);
      s += `<circle cx="${x(t)}" cy="${cy}" r="3.5" fill="${FLOW[k]}"/><text class="halo ${t < now ? '' : 'strong'}" x="${cx}" y="${cy + (v > 0 ? -19 : 15)}" text-anchor="middle">${html(text)}</text><text class="halo" x="${cx}" y="${cy + (v > 0 ? -7 : 27)}" text-anchor="middle">${kn(v)}</text>`;
    }
    s += `<circle cx="${nx}" cy="${y(speed(now))}" r="5.5" fill="#f47230"/>${this._nowBox(nx, 3, now, W)}`;
    let tip = 'Touch the curve for any time.';
    if (this._at) {
      const px = clamp(this._at.x, left, right);
      const t = t0 + ((px - left) / (right - left)) * (t1 - t0);
      s += `<line class="cursor" x1="${px}" x2="${px}" y1="${top}" y2="${bottom}"/><circle cx="${px}" cy="${y(speed(t))}" r="4" fill="var(--primary-text-color)"/>`;
      tip = `${this._format({ weekday: 'long' })(t)} ${this._clock(t)}: ${kind(speed(t)).toLowerCase()}, ${kn(speed(t))}`;
    }
    const v = speed(now);
    const toward = v > 0 ? d.flood : d.ebb;
    const next = d.moments.find((m) => m[0] > now && m[2] === 'slack');
    const minutes = next ? Math.round((next[0] - now) / 60) : 0;
    const metric = this._hass?.config?.unit_system?.length === 'km';
    // A public page leaves the distance out: it would tell where the house is.
    const away = d.distance == null ? '' : `, ${metric ? `${d.distance.toFixed(0)} km` : `${(d.distance * 0.621371).toFixed(0)} miles`} ${d.home === false ? 'away' : 'from home'}`;
    return `<div class="facts"><div><div class="label">Now${Math.abs(v) >= 0.1 && toward != null ? `, toward the ${compass(toward)}` : ''}</div><div class="value">${kind(v)}, ${kn(v)}</div></div>
      ${next ? `<div><div class="label">Slack water in ${Math.floor(minutes / 60)}h ${minutes % 60}m</div><div class="value">${html(this._clock(next[0]))}</div></div>` : ''}</div>
      <svg data-drag="current" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Tidal current">${s}</svg>
      <div class="legend"><span><i style="background:${FLOW.flood}"></i>Flood, coming in</span><span><i style="background:${FLOW.ebb}"></i>Ebb, going out</span></div>${steady(tip, [`${this._longest.day} ${this._longest.clock}: flood, ${kn(8.8)}`])}
      <div class="note">Predicted at ${html(d.station)}${away}. The next channel may differ. Not for navigation.</div>`;
  }
}

// ---- The sky ---------------------------------------------------------------------
const EVENT_ICONS = {
  meteors: 'mdi:star-shooting', conjunction: 'mdi:circle-multiple-outline', full_moon: 'mdi:moon-full',
  season: 'mdi:white-balance-sunny', lunar_eclipse: 'mdi:moon-waning-crescent', solar_eclipse: 'mdi:weather-sunny-off',
};

// Degrees of the horizon that fit across the picture.
const VIEW = 200;

// <sky data>
// Packed by dev/build_sky.py from d3-celestial, (c) 2015 Olaf Frohn, BSD 3-Clause: see data/LICENSES.md.
const STARS = [
  '0s80kd0qq0ad1nj0ua1p908225n0zs0m511s0ly0mq0w00qg06v0950os0r2',
  '1mr0872at0rh1fz07f0ja0tm1k10lv1wu0hn0wg0ws2ns0gt1hg08d2ea11m1p908216d0sa0t60gy',
  '0vp0xu1ga09321b0ep0mp0qs0ms0wy12g05m0ng0oo2kd0c00ns0oh0y20bu1hu14i0ec12w24t0fg1a81640tu0ho1lk12o0yy08g21l0d20p411h1ya05t0rr0tk10i09s2da09a0dc1du0qo0k013j0mk08y0vk1760uh0350k226z0hp1mx0ev00p0x504z0yy0o90mb1pv19k2mr0c121d0sh0d710f08q10t1dd0t004215x1h00bd0xo0dv12r08i1t00we1250cw1jx1482cy10802y14r22t13b0n60ox00r15h1l30a41ut0ip1ya0fh1pe0bt1oy0d91a314m1pk0wh2io0rs21x0e601x0db1do13v1zo0km2o70wu0ux0gu2gu16f13409p2en0yh2oa0ta',
  '0cs0q61xd0m21m60bu1ax0uo1v60jh0n70k21ep0av1f70k327h0gq1rt0md1to0qr0830uu0no0fj0p40zc1gi0ig06315s1m20u31qj0cz0kr0y81900b81gq05r2140en0ug0eo24l0gq2ah0rz1vs0ny1wd16218q0721h00ok0ne0nd1jq0er1pz0ki21y0qa0lh0nm1wv0uy1zy0t01f608n21013j1t30dj0mw0j91xm0xr01v03l1xa0h52530hy0110ta0xy0i81uj07d0ge0xw20s09k2170b50fx0vq1if0s02iw0kk08b07y2ad11k0qq0v91s005w2l308b0ch0du27z0j60v60ra1i00zm1uq0hq0go1051wa0hv2ht0ni0cz13w14u06w2mr0xg0sj0ax1g70kd2k60oy0gn0la0nl0uw14t0vk23j0gk1jl0ij22a0dv27n0sv0940yr1am11b1ry18x1yf0ef2jd0eo0fn12b0qi0gn0th0id1et0io0l41171hc0611on0zm29e0ws2cx0kx0s60vz17c10h28117t24d0et11a0qm1980kg1cf07g2e30bw0og0f211l12b1yx09g1zz0vw1ql0da1330yj13q0941zy0z80rp0d013x13b1zg17926b0hi0lg10h1pg06x0k90qy0lb0it1ys0rl22g0eq2gi0xg2qo1am1s40do1w20no24l0o72hj18n0sd07s2c80ot0v90cy1mw0hk1qx0hy2760y30fr04f02u0xm20i0i22nl0kn0lu0ki16o05i1sa15d0j309q17z07u0q60v920s09c04p0c20d00zu1f614t1zu0cz2320ma27s0hc0hp07o1ay0t90wo0i308316q0mn0oc0s90sl0zm15u2920pw1s80ck10p0qr1kp0ot0ne0rs16x07x1hz0pw2ki1570is0tf0680d00gu0si1lq0de1ri0ai2ej1672mn0s207z0x91ut0eb2250wp2en06n12b08l16y0vh27q0no16z10w03j15404v0m80x60a91ro0y80bg0py1lr0d616a0tm1xq0zt07c0km0td0h81b80y51qq1072510c92n60as0sj0fz0up0v32n717g',
  '2bc0ug2n90vw0fm0mb14h0rq15j09t26k0ya2750j52kh0qr0is0uc0yl0rj1c80g41u20o121k0kq0i00fn0o70kw1nt0c624f1972c506n01g0ml09k0aq1ba0kv1yg0ef0we0vr11w1221on0xe1s50ew0uk0tl2cp0lk06y12k0m60n40o00is1dh0pg1fm08605y0ms0st0yf1070aa13q0dq1t70h62170850bx0wm0ec0rj16i0lj1ih05322807106h0tb0g10vp0we0eg1ym0d82o210t1d406f2e10t30i60td13v16h1tt0t923m0b32ls0p11sj0x21tb0gp1mp16u2fb08t0kc0ql10g0fr2ak0u62om0j602p1410850ap0l510f14p07m1d51282ie0kf0dy0iz22x0x42p50py0kk0pp0ou0l20wv0dp1u50q823m0ro2b40qt0ew0me0fr0vq0p51432fx1180ei0rq1pn0pi22l14t2im03j2nf0my07u0m61wa0ub2gm0zm11v0bw2290pr0n707n0oi0j70r40n127m0iz29a13e2lx1300c014k0fs10v0ie0tw0nn0oa0z506m1080c01yb08l2e70tg2hh0it2k90w30tr05f0v30wp15715d19h08m1pa0ss2er0me0db11i19h0yh1b70xq0df0gz0vy0hj1t10rw28e13u2cc1200j80gj17o08n1tk0wa2qk11y08l0pt12y0z71c51881wx0pj21n11s17l0ka1mc0da1px0300fl0710fq0y00is0tg1170841820rk18c0bk1ge04x23m0x02430j62ai18j0hp0da0o60at0qm0fp16s0d91gf18c1gq0bh1uj0tc24q0v225k0mq0420zr0jf0l20n30f61vx07a1xb03222t0zc2la0oo0ft0vt10m0c61md0cj1pg0ne1ul0gv2ax0pb00r0cc0800ue15a0w71rh0bg2oo0ch0cd0mk0su0ia12m0pm1fi0os2b60ys14d0on1be09t1kg0e00h00qp0z80nw1g20b01r00bw1t30kv1w411u1yy0xl28t0k22gp0qi01x0cx06f0bf0c913p0jb0o30w204t1aj08l1v90j92350pt04u09p0w50mc0wb0gy10k0u02fe10h08r1960rn0jn0hf12a0p00d411o10l12c07o28w0co28z0dq2ch12a2pj0jh0if0fl0ok0zw0uc0641070f61ex0af1u60fn2bm04s2lu0cz2n00vl0gq0yz2hy11p08g0j70q50n917e04e1k01482p608v11p06j1bm0rw1vm0jl07c1340jy0o40tl0up0ua0hk1pe0eh1uu1591w70b22680562dh0xh10y0ha1ep0i32780t727e0nf09o0yg0l915t10p0wy1hx09323h0pp2dr0s60020qy0hl0n41d50qs1o613d2m80p00da12t0yk03m10i0d41bf0qn1lp0tc1nw0eg1p40b82n80la0kp0ss0vs0wg1bo0k21fc0631fe0761pi0f71yz0a81nk0nb1r90ce1rw08n2ls15a03e0vs09w05z0b70p50cr0ih0sv0ln13y08i19x0jv26x1182g10k92h50uj0ni0rl1tz0u106u10k0bk12q0wn0c32560be2800e30b90dz0tj0kn1010d11560ku1860341d607z1t906k27z0eh2o10ae0b40630hv12h0pa0ro1eh0re2b50de2f20hk2lv0cw0ml0mu0r50um1ud0kc2eo0i02n202g2qq0qm0er0sm0fu0vo1020qk1el0701sv0xp1ul0wg2ip0w62kv0zj0u30ov20k0zb2qr11d0pf0vh0vc0xt1v30lt20t0ia02f16j0g00ez2ky0mw1nc0m41nk11s1xc0f72ks14w2mm0hj1lq0fe2690uq0n30qo0x70im17q0z61x410s2n00sf2no0g00ep15o0ik0v81xo1bs2df16j2hi06w0bz0zo0fu0ik0wx0bm1v90er1wo0jv24f18u26e0np26t07r26v0z92el0xk2gs0zz2oy0nd01i0710wb0x01j30wp1lh0fs1mk0pe1vc11h1xz03g27r0eq2il15d2iu12q0541d00aa0bs0bi0l71fe02x1gg10g1wz0fc21u0lf2p20mj05c05x0ha1300j90ru0jd10h0lk0ml0z210z1hu0dt1o91a02iq16104y12607f0rl0dy0d20ey0j10hu0aq0kn17g11i0s921j0e92370v02k017004h0r90bk0ru0hv0ri0jg0si0jq0ve1is0b31ry0bo28x0cl2eo0ti2pw0qt0im0vd14d1bk17n0gc20v0gp2cb14r2h60kd2kg0y92of0cy0f60p50ma0ld18h09i1dm0fj1ti1al1wy0kd2k80l72lz0g22ql1120460gw0ae0re0fs0vu0fy0el0ik0u00p511r10g0px19n0vu1ci0oq1de0781gc0kg1nw09b2co0lk10708d1ok01q1sa0zd1vb0j72e40oq0f712f0jk0jk0n70u60q70x710n0l713u0vc1eb07d1iz0tu1lw0ft1q20cv20e0lf0v80rh1ht0bd1oa0cd2010hm23t07b24g0z102o0yf02s0x705214d0ny06r0rb0ii0yp03g12p08z1450b91ml0cb1ta0d520s0q52670zg26d0u22ip0tv2lt12b0df0ui0kb0rh0rh0aa0t61580xw05x10t0ql1fz0wt1rv0gl20f1d224t07x28e0zm2ir0fv02a07k03409309c0ri0es12d0h40v60kg0ni0lv0lf0ox0f70t00k90y10o51mw0dj29u0oo0090ne0q80f80uk0i219y0d823p0us2bg0f81iz0nf2bw1am2pr0jb2q80ej07z0c60g51780nd0rn0oq0un0qr0qa0xm0pm16c0rq1qt0pk1yj0rt20f0j52a20u12a40tv2h10a70430vk0wl0hs0y20jn27606c2jo09s0si0a30u30xe1o20e02120w922z0xe2gu0yq2og1a02p70mi2p90g00pn0t40rq0jx0u60cl0u90ho0ye0ds1a40uk1py0h71tu0r12380pd2le13k2pp0vk0ft0lo0hu0mw0kt13y2870zw2bn0hc2d30xz2eg0t82er0nn0140js03i0r50hv08k0jk0de0qk15e0vm0is0y70dz0yp0es1or0ay2990vv0750qk0bu0g10ls0lq0py0sy1050pw11l0di18808z18v02l1b30ny1x10j128719e29n0r20aj17r0ge0o70lv0pt12913b1ar0im1eo0aw1wp0bs2nf0fx0bk0jw0e10x40ku0pi0r10fy0re0r10xa0bb11v04t13c0w914213f1di0cf1ou0x81qf0nr2gm0rt2k80e203812g0gr07r0im0td0sg0po16c0ov1sa08i1wh0jf2o80q42of0ig08n18r0j30gr0s60so0u40c00ww0e716b0yr1p90tj29r12z2g40i32io0x12qv0pj2qx0l000406u0no0q50oc09e10n09717709e1da0ul1lk0tt2cj0wr2ga0lw2hm0iz2kd0fw2kq1032ml11c',
];
const CONSTELLATIONS = [
  'Andromeda|00b110|08q10t04z0yy02u0xm00p0x5 0430vk03e0vs02s0x702u0xm02o0yf2ql1122o210t 2ql1122qr11d2qk11y 04z0yy0420zr03l10g04y12606y12k 2qr11d2r511y',
  'Aquila|28y0r9|2ah0rz2at0rh2b40qt2c80ot2ax0pb2920pw27n0sv2at0rh2920pw27q0no',
  'Aries|0bs0v5|0bx0wm08y0vk0830uu0800ue',
  'Auriga|0n20za|0p411h0m511s0lg10h0kr0y80ms0wy0p40zc0p411h0p51430m511s0l41170l510f',
  'Bootes|1q60yp|1lk0tt1m20u31nj0ua1on0xe1on0zm1qq1071ro0y81pk0wh1nj0ua1pa0ss 1on0zm1nk11s1nc13c1o613d1nk11s',
  'Canis Maior|0r60hs|0qo0k00s80kd0th0id0tu0ho0td0h80t60gy0qi0gn 0ux0gu0tu0ho 0s80kd0t00k90tj0kn0sv0ln0t00k9',
  'Carina|14206n|0rp0d00qq0ad12g05m16o05i18q07217z07u16x07x12r08i0yy08g0x60a90y20bu10i09s12r08i 18q0721ad07m1aj07r1at0871aj08l19h08m17z07u',
  'Cassiopeia|2qg14h|08316q06315s04215x02y14r00r15h',
  'Centaurus|1jj0du|1be09t1ep0av1g20b01h00bd1l30a41m60bu1lr0d61lq0de1mx0ev1oy0d91ql0da 1lq0de1jq0er 1p90821l30a41mr087 1g20b01ex0af1c508g',
  'Cetus|0810nn|0bg0py0ay0ql0ae0re0bk0ru0cl0ri0cs0q60bg0py0b70p509s0o807u0m607c0km0350k201g0ml04v0m805y0ms07u0m6',
  'Cygnus|2dh12x|2gi0xg2en0yh2cy1082ad11k29a13e28e13u 2ea11m2cy1082b60ys29e0ws',
  'Eridanus|0eo0k1|0lh0nm0jy0o40jb0o30hl0n40gn0la0ft0lo0fm0mb0ew0me0cd0mk0bi0l70bk0jw0cr0ih0dy0iz0ey0j10fu0ik0j80gj0if0fl0i00fn0g00ez0f50du0dy0d20ch0du0b90dz0aa0bs09k0aq0850ap06v095',
  'Gemini|0tx0vi|0q60v90qq0v90s60vz0u30xe0vp0xu0wg0ws0vs0wg0up0v30tl0up0rr0tk0s90sl 0up0v30uk0tl',
  'Leo|18a0t4|16d0sa16a0tm1760uh1ax0uo1dd0t01ay0t916d0sa 1760uh16y0vh15a0w714t0vk',
  'Orion|0ng0sm|0pn0t40oq0un0pe0ul0py0sy0pa0ro0os0r20mp0qs0kl0ru 0ku0pi0kk0pp0kc0ql0k90qy0kb0rh0kl0ru0kp0ss0la0ta0ln0tc 0ly0mq0mn0oc0n60ox0mp0qs0ne0rs0os0r20ns0oh0o90mb 0ns0oh0ng0oo0n60ox',
  'Pegasus|2l10ti|2kg0y92mr0xg2o70wu00p0x50110ta2oa0ta2n00sf2mn0s22kh0qr2io0rs 2oa0ta2o70wu2n90vw2n00vl2k90w32ip0w6',
  'Perseus|0ih11j|0fq0y00ge0xw0gq0yz0go1050fs10v0fn12b0f712f0ec12w0cz13w0c014k0c913p0da12t0db11i0d710f0df1010d00zu0ck1020cm10g0d710f 0ha1300hv12h0hf12a0fn12b 0da12t0bk12q07c134',
  'Sagittarius|29e0fl|24d0et24t0fg24l0gq2530hy2430j6 28w0co28z0dq27h0gq26b0hi2530hy 2b50de2bg0f82b60hq29u0i42920i828d0i026z0hp26b0hi24l0gq23j0gk24t0fg27h0gq27s0hc26z0hp27m0iz27z0j628i0jr28t0k228t0kl 27m0iz2750j526w0ip26z0hp',
  'Scorpius|1xb0ef|1uq0hq1ut0ip1v60jh 1ut0ip1wa0hv1wu0hn1xa0h51ya0fh1yf0ef1ym0d81zu0cz21l0d222a0dv21x0e621b0ep',
  'Taurus|0f40t7|0nl0uw0ja0tm0is0tf0i60td0ie0tw0is0uc0ms0wy 0i60td0gu0si0ei0rq0h00qp 0ei0rq0ec0rj0f60p5',
  'Ursa Maior|19y12a|1f614t1a81641a314m1do13v1f614t1hu14i1jx1481lk12o 1do13v1d51281b80y51b70xq 1d51281am11b17c10h 1am11b16z10w 1a816413v16h0zm15u15715d1a314m 1a314m15913z13x13b11l12b 11w12213x13b',
  'Virgo|1jj0nu|1d50qs1dh0pg1fi0os1h00ok1iz0nf1k10lv1nk0nb1pg0ne 1if0s01hz0pw1h00ok 1iz0nf1kp0ot1mk0pe1pn0pi',
  'Aquarius|2lv0no|2er0me2f40mj2ht0ni2k60oy2la0oo2ls0p12m80p02nf0my2p70mi2om0j6 2ht0ni2k80l7 2k60oy2ky0mw 2ls0p12lj0pf 2pj0jh2p70mi2qu0k4',
  'Camelopardalis|0nl190|0kt13y0l915t0kn17g0g818u0g51780ep15o 0kn17g0qj1890th1ad',
  'Cancer|0zr0wh|11i0s910k0u010h0uy10p0wz 10k0u00yl0rj',
  'Canes Venatici|1hg10w|1i00zm1gg10g',
  'Canis Minor|0uj0qd|0w00qg0v60ra',
  'Capricornus|2fm0ix|2co0lk2cx0kx2dg0k32eo0i02f20hk2hh0it2iw0kk2ie0kf2h60kd2g10k92co0lk',
  'Cepheus|2lt18s|2df16j2ej1672gu16f2il15d2ks14w2ki1572ls15a2n717g2qo1am2hj18n2gu16f 2hj18n2n717g',
  'Corona Borealis|1uc0xv|1sv0xp1sj0x21t00we1tk0wa1u10w81ul0wg1uv0xa',
  'Crux|1hw07q|1hg08d1f608n 1fz07f1ga093',
  'Draco|22l16s|22l14t22t13b21013j21414c22l14t28117t24f18u1zg1791wd1621uu1591sa15d1mp16u1gf18c1c5188 24f18u24f197 28117t2ai18j',
  'Hercules|1yi0yq|1wa0ub1wv0uy1xm0xr1xq0zt1x410s1w411u1vc11h1u810s 1xm0xr1yy0xl 1xq0zt1zy0z8 22t0zc20k0zb1zy0z81yy0xl1zz0vw2250wp22x0x423m0x0 1zy0t01wv0uy',
  'Hydra|15s0iv|10p0qr10t0ql10g0px1050pw1020qk10p0qr11a0qm12m0pm14d0on13j0mk1560ku16i0lj17l0ka1980kg1c80g41dm0fj1jl0ij1mw0hk1py0h7',
  'Libra|1sa0hr|1qx0hy1pz0ki1rt0md1t30kv1t70h61tb0gp 1pz0ki1t30kv',
  'Lyra|25l0xc|2670zg26510025n0zs2670zg26v0z92760y326k0ya2670zg',
  'Monoceros|0vz0nb|0w50mc0y10o50u30ov0r40n10q50n9 0u30ov0sg0po0qr0qa0re0r10rz0rr',
  'Ophiuchus|1zs0pu|2320ma2290pr21y0qa21d0sh1ys0rl1wx0pj1vs0ny1w20no1xd0m21zo0km 1ys0rl1xd0m21wy0kd1wo0jv1wh0jf1wk0ih 21y0qa1zo0km20i0i220v0gp',
  'Pavo|2ap07t|2da09a2en06n2c506n26t07r24t07x23t07b2280712680562bm04s2en06n2hi06w',
  'Phoenix|04o0d4|01x0db04p0c20680d006f0bf04u09p04p0c200r0cc01x0db',
  'Pisces|05j0t8|0580vv0530xe05n0wm0580vv0530uw06h0tb07f0rl08l0pt0800px0750qk06d0qr0580r504h0r903i0r50020qy2qq0qm2pw0qt2pd0qj2p50py2pt0pe2qv0pj2r60q12qq0qm 2p50py2o80q4',
  'Piscis Austrinus|2km0gz|2mm0hj2ns0gt2no0g02nf0fx2lz0g22kd0fw2ir0fv2iy0gg2kd0fw2mm0hj',
  'Puppis|0uw0c7|0rp0d00ug0eo0vp0h40vy0hj0wo0i30x70im0xy0i80xo0dv0y20bu 0wo0i30wl0hs0wb0gy0vp0h4',
  'Triangulum Australe|1uv068|1ya05t1uj07d1s005w1ya05t',
  'Ursa Minor|1qy17v|1ti1al1vu1a11ry18x1pv19k1ti1al1xo1bs20f1d20dc1du',
  'Vela|13v0c7|10i09s13409p15j09t1900b816s0d913q0dq1250cw0y20bu',
  'Antlia|17f0ey|13m0ez17n0gc19p0en',
  'Apus|1ux04f|1px0301we0341xz03g1xb032',
  'Ara|1zu09g|20s09c2170851yb08l1yx09g1yz0a82170b520s09k',
  'Caelum|0kh0dc|0iv0cj0jk0de0jo0ep0l80f6',
  'Chamaeleon|1go02g|0yk03m18603418u02m1fe02x1e3038186034',
  'Circinus|1ol06d|1rw08n1pg06x1sa08i',
  'Columba|0nt0e6|0qm0fp0og0f20no0fj0n30f6 0og0f20p00d4',
  'Coma Berenices|1hv0vm|1iz0tu1j30wp1fz0wt',
  'Corona Australis|26h0dw|2780ep27r0eq27z0eh2800e327w0ds27j0dc26l0cy25h0d9',
  'Corvus|1fs0jj|1ep0i31et0io1f70k31g70kd1gi0ig1et0io',
  'Crater|1cn0ks|1ci0m81bn0ly1ba0kv19x0jv1ar0im1bk0jr1bo0k21d20jv1du0k7 1ba0kv1bo0k2',
  'Delphinus|2dy0qp|2dr0s62e10t32e70tg2eo0ti2eg0t82e10t3',
  'Dorado|0la078|0hu0aq0j309q0n707n0ny06r0om07h0n707n0l90920j309q',
  'Equuleus|2h20s8|2gp0qi2gm0rt2gb0rv',
  'Fornax|0bc0h9|0df0gz0bu0g108r0gw',
  'Grus|2n40dj|2o10ae2n60as2mr0c12lv0cw2kd0c02mr0c1 2lu0cz2kw0dk2k80e22jd0eo',
  'Horologium|0e80al|0hp0da0bd0ax0b00ag0b809w0ct08g0cg078',
  'Hydrus|09m051|01v03l0fr04f0b406309w05z08106908b07y',
  'Indus|2gh09m|2e30bw2ek0am2fb08t2jo09s2h10a72e30bw',
  'Lacerta|2n3124|2le13k2lx1302lt12b2l811z2lv1112ml11c2lt12b2lg12s2le13k 2lv1112kq1032kv0zj',
  'Leo Minor|17v0xa|16b0yr17l0yc19h0yh17q0z616b0yr1400z3',
  'Lepus|0oo0i2|0pj0kv0ou0l20o70kw0n70k20lu0ki0lb0it0mw0j90o00is0oi0j7 0lv0lf0lu0ki0ma0ld',
  'Lupus|1ro0f9|1u60fn1te0ff1s50ew1s40do1qj0cz1pe0bt1ri0ai1ry0bo1s80ck1t30dj1ut0eb1v90er 1s40do1t30dj',
  'Lynx|0xw12l|0qk15e0t61580v612n0z210z11o10l12y0z71330yj',
  'Mensa|0mr02s|0pn0480mz03t0kg0470l0057',
  'Microscopium|2g20er|2ey0fn2eu0ct2h30dp2gv0g42fq0g32ey0fn',
  'Musca|1ib04o|1d406f1fc0631gq05r1hc0611ih0531ge04x1gq05r',
  'Norma|1vo0aj|1va0cf1wp0bs1w70b21v20bb1va0cf',
  'Octans|2bo02t|1ok01q2n202g2im03j1ok01q',
  'Pictor|0mz0b4|0sd07s0oc09e0o60at',
  'Pyxis|10r0ib|0xo0dv1070f610g0fr10y0ha',
  'Reticulum|0fg083|0hp07o0hv08k0gm07z0fl0710hp07o',
  'Sagitta|28x0u1|2a20u12ak0u62bc0ug 2a40tv2ak0u6',
  'Sculptor|00j0fw|0460gw2rc0h82p90g02q80ej',
  'Scutum|26g0lj|25k0mq26e0np2620mi2550kz25k0mq',
  'Serpens|1sp0qd|1tt0t91th0ug1tz0u11uj0tc1tt0t91t10rw1to0qr1u50q81vs0ny',
  'Serpens|2610pu|1zo0km21k0kq2320ma23c0mq24l0o72700q6',
  'Sextans|17v0n0|16c0ov1590mq17u0o717w0os',
  'Telescopium|2590a0|23y0c92510c92560be',
  'Triangulum|07m0yh|07z0x90940yr09o0yg07z0x9',
  'Tucana|2ot07a|2l308b2p608v02a07k01i07100406u2lq0702l308b',
  'Volans|0ut04p|11p06j0z506m0xw05x0uc0640tr05f0xw05x11p06j',
  'Vulpecula|2a60uv|28e0uy2990vv2az0vq2bi0wq2cj0wr',
];
// </sky data>

// Right ascension and declination in degrees, six characters each.
const unpack = (packed) => packed.match(/.{6}/g).map((p) => [parseInt(p.slice(0, 3), 36) / 10, parseInt(p.slice(3), 36) / 10 - 90]);
const SKY = {
  stars: STARS.map(unpack),
  shapes: CONSTELLATIONS.map((c) => { const [name, at, parts] = c.split('|'); return { name, at: unpack(at)[0], parts: parts.split(' ').map(unpack) }; }),
};
// Radius and opacity of the stars, from the brightest group to the faintest.
const STAR_SIZES = [[2.3, 0.95], [1.8, 0.9], [1.4, 0.85], [1, 0.7], [0.7, 0.5]];
const touching = () => window.matchMedia('(pointer: coarse)').matches;
// Kept for this browser only, and not needed.
const recall = (key) => { try { return localStorage.getItem(`earth-universe-${key}`); } catch { return null; } };
const remember = (key, value) => { try { localStorage.setItem(`earth-universe-${key}`, value); } catch { /* Not kept. */ } };

class SkyCard extends EarthCard {
  static card = 'sky';

  _summary(d, now) {
    const { dark, dawn } = d.night;
    const c = d.night_cloud;
    const title = !dark ? 'It does not get fully dark tonight' : c == null ? `Fully dark from ${this._clock(dark)}` : c < 25 ? 'Mostly clear tonight' : c < 60 ? 'Some clouds tonight' : c < 85 ? 'Mostly cloudy tonight' : 'Cloudy tonight';
    const [from, to] = [dark ?? d.start, dawn ?? d.start + (d.tracks.Moon.length - 1) * d.step];
    const times = (name, least) => d.tracks[name].flatMap(([alt], i) => { const t = d.start + i * d.step; return alt > least && t >= from && t <= to ? [t] : []; });
    const seen = PLANETS.filter((name) => d.tracks[name] && times(name, 10).length);
    const moon = times('Moon', 0);
    const lit = `${Math.round(d.moon.illumination)}% lit`;
    const next = d.events[0];
    return ['mdi:weather-night', title,
      seen.length ? `${listed(seen)} can be seen after dark.` : 'No bright planets after dark.',
      !moon.length ? 'No Moon while it is dark.' : moon[0] - from > d.step ? `The Moon rises at ${this._clock(d.moon.rise > from && d.moon.rise < to ? d.moon.rise : moon[0])}, ${lit}.` : `The Moon is up at nightfall, ${lit}.`,
      next && `Next: ${next.title} on ${this._date(next.time)}.`];
  }

  static heading = 'Night sky';

  static linger = 12000;

  static sky = SKY;

  // An iPhone has allowed its compass since this page was loaded. It forgets that afterwards.
  static allowed = false;

  // ---- Which way it faces: by hand, by the phone's compass, or where the planets cross ----
  connectedCallback() {
    super.connectedCallback();
    // Turned off by its button: it stays off, and the button stays to turn it on again.
    if (recall('compass') === 'off') this._follow = this._mayFollow() ? 'off' : 'none';
    else this._startCompass(false);
    // A phone that was asleep or showing something else may not have been sending yet.
    this._awake = () => { if (!document.hidden && ['wait', 'lost'].includes(this._follow)) this._startCompass(false); };
    document.addEventListener('visibilitychange', this._awake);
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    document.removeEventListener('visibilitychange', this._awake);
    this._stopCompass();
  }

  _facing() {
    if (this._follow === 'on' && this._heading != null) return this._heading;
    this._turned ??= Number(recall('facing') ?? NaN);
    return Number.isFinite(this._turned) ? this._turned : this._data.south ? 0 : 180;
  }

  _turn(to) {
    if (this._follow === 'on') this._stopCompass();
    this._turned = ((to % 360) + 360) % 360;
    remember('facing', Math.round(this._turned));
    this._draw();
  }

  _drag(chart, x, held, more) {
    // The constellations come with a finger or the mouse on the sky, and go a little after it.
    const turning = chart === 'turn' || chart === 'dial';
    const drawn = turning || !!(chart && this._drawnShapes);
    if (drawn !== !!this._drawnShapes && this._config.constellations !== 'always') {
      this._drawnShapes = drawn;
      if (drawn) this._draw();
    }
    if (!turning) { super._drag(chart, x, held, more); return; }
    if (!held || !this._data) return;
    const spin = Math.atan2(more.fx - 0.5, 0.5 - more.fy) / RAD;
    if (more.down) { this._grab = { fx: more.fx, spin, from: this._facing(), moved: false }; return; }
    const g = this._grab;
    if (!g) return;
    const by = chart === 'turn' ? (g.fx - more.fx) * VIEW : ((((g.spin - spin) % 360) + 540) % 360) - 180;
    if (!g.moved && Math.abs(by) < 3) return;
    this._click(g, g.from + (g.moved ? g.by : 0), g.from + by);
    g.moved = true;
    g.by = by;
    this._turn(g.from + by);
  }

  // A click every 15 degrees, firmer at north, east, south and west, for a finger only: never
  // when the phone's compass turns the sky. The app of Home Assistant makes it felt.
  _click(g, was, is) {
    if (this._config.clicks === false) return;
    if (g.mark != null && Math.abs(is - g.mark) >= 4) g.clear = true;
    const [low, high] = was < is ? [Math.floor(was / 15) + 1, Math.floor(is / 15)] : [Math.ceil(is / 15), Math.ceil(was / 15) - 1];
    const marks = [];
    for (let i = low; i <= high; i += 1) marks.push(i * 15);
    if (!marks.length) return;
    const mark = marks.find((m) => m % 90 === 0) ?? (was < is ? marks.at(-1) : marks[0]);
    // A finger that rests on a mark does not rattle.
    if (mark === g.mark && !g.clear) return;
    g.mark = mark;
    g.clear = false;
    this.dispatchEvent(new CustomEvent('haptic', { detail: mark % 90 === 0 ? 'medium' : 'selection', bubbles: true, composed: true }));
  }

  // A tap on the dial turns to that side.
  _tap(chart) {
    if (!this._grab || this._grab.moved) return;
    if (chart === 'dial') this._turn(Math.round((this._facing() + this._grab.spin) / 45) * 45);
  }

  _key(event) {
    if (!event.target.matches?.('svg[data-drag=dial]')) return false;
    const by = { ArrowRight: 15, ArrowUp: 15, ArrowLeft: -15, ArrowDown: -15 }[event.key];
    if (!by) return false;
    clearTimeout(this._fade);
    this._drawnShapes = true;
    this._fade = setTimeout(() => this._drag(null), this.constructor.linger);
    this._turn(Math.round((this._facing() + by) / 15) * 15);
    return true;
  }

  _act(what) {
    if (what !== 'compass') { super._act(what); return; }
    if (this._follow === 'on') { this._stopCompass(); remember('compass', 'off'); return; }
    remember('compass', 'on');
    this._startCompass(true);
  }

  _mayFollow() { return this._config?.compass !== false && touching() && window.isSecureContext && 'DeviceOrientationEvent' in window; }

  // Surely has a compass: an iPhone, which has to be asked, or one that has followed before.
  _hasCompass() { return typeof window.DeviceOrientationEvent?.requestPermission === 'function' || recall('has-compass') === 'yes'; }

  _canFollow() { return this._mayFollow() && (['on', 'off', 'ask', 'lost', 'denied'].includes(this._follow) || (this._follow === 'wait' && this._hasCompass())); }

  _compassWords() {
    if (this._follow === 'on') return 'Following your phone.';
    if (this._follow === 'ask') return 'Tap Compass to follow your phone, or drag the sky to turn it.';
    if (this._follow === 'lost') return 'Nothing from your phone’s compass yet. Tap Compass to try again, or drag the sky to turn it.';
    if (this._follow === 'denied') return 'Your phone did not allow its compass. To be asked again, close this page or app fully, open it and tap Compass.';
    const phone = touching() && Math.min(window.screen.width, window.screen.height) < 500;
    return `Drag the sky or the dial to turn.${phone && !window.isSecureContext && this._config.compass !== false ? ' Your phone’s compass needs an https address.' : ''}`;
  }

  async _startCompass(tapped) {
    this._stopCompass();
    if (!this._mayFollow()) { this._follow = 'none'; return; }
    const started = this._started = {};
    // An iPhone asks each time a page is opened, so it is left alone until the button is tapped.
    if (typeof window.DeviceOrientationEvent.requestPermission === 'function') {
      if (!tapped && !SkyCard.allowed) { this._follow = 'ask'; this._draw(); return; }
      let answer = 'later';
      try { answer = await window.DeviceOrientationEvent.requestPermission(); } catch { /* Not without a tap. */ }
      SkyCard.allowed = answer === 'granted';
      if (this._started !== started || !this.isConnected) return;
      if (answer !== 'granted') { this._follow = tapped && answer === 'denied' ? 'denied' : 'ask'; this._draw(); return; }
    }
    if (!this.isConnected) return;
    const kind = 'ondeviceorientationabsolute' in window ? 'deviceorientationabsolute' : 'deviceorientation';
    const turn = (event) => this._sensed(event);
    window.addEventListener(kind, turn);
    this._quiet = () => window.removeEventListener(kind, turn);
    this._follow = 'wait';
    // Many tablets have no compass: then there is nothing to follow, and no button. A phone
    // that has one can be slow to send. Either way it is still listened for.
    this._patience = setTimeout(() => { if (this._follow === 'wait') { this._follow = this._hasCompass() ? 'lost' : 'none'; this._draw(); } }, 4000);
  }

  _stopCompass() {
    clearTimeout(this._patience);
    this._started = null;
    this._quiet?.();
    this._quiet = null;
    this._soft = null;
    this._level = null;
    if (['on', 'wait', 'lost'].includes(this._follow)) this._follow = 'off';
  }

  _sensed(event) {
    const magnetic = this._bearing(event);
    if (magnetic == null) return;
    const real = (magnetic + (this._data?.declination || 0)) * RAD;
    // Steadied a little, going round the short way.
    const k = this._soft ? 0.25 : 1;
    this._soft = [0, 1].map((i) => (1 - k) * (this._soft?.[i] ?? 0) + k * (i ? Math.cos(real) : Math.sin(real)));
    const heading = (Math.atan2(...this._soft) / RAD + 360) % 360;
    const first = this._follow !== 'on';
    this._follow = 'on';
    if (first) remember('has-compass', 'yes');
    const moved = this._heading == null ? 360 : Math.abs(((heading - this._heading + 540) % 360) - 180);
    const box = this.getBoundingClientRect();
    if (!first && (moved < 0.7 || Date.now() - (this._drawn || 0) < 80 || box.bottom < 0 || box.top > window.innerHeight)) return;
    this._heading = heading;
    this._drawn = Date.now();
    this._draw();
  }

  // The way someone holding it faces, whether it lies flat or stands up: along the top of
  // the screen and out of its back, together.
  _bearing(event) {
    const { alpha, beta, gamma } = event;
    const apple = event.webkitCompassHeading;
    if (alpha == null || beta == null || gamma == null) return null;
    if (apple == null && !event.absolute) return null;
    if (apple != null && (apple < 0 || event.webkitCompassAccuracy < 0)) return null;
    const [ca, sa, cb, sb, cg, sg] = [alpha, beta, gamma].flatMap((v) => [Math.cos(v * RAD), Math.sin(v * RAD)]);
    const X = [ca * cg - sa * sb * sg, sa * cg + ca * sb * sg];
    const Y = [-sa * cb, ca * cb];
    const Z = [ca * sg + sa * sb * cg, sa * sg - ca * sb * cg];
    const turn = (window.screen.orientation?.angle ?? window.orientation ?? 0) * RAD;
    const ahead = [0, 1].map((i) => Math.cos(turn) * Y[i] + Math.sin(turn) * X[i] - Z[i]);
    const of = (v) => (Math.atan2(v[0], v[1]) / RAD + 360) % 360;
    if (apple == null) return of(ahead);
    // An iPhone counts alpha from wherever it was at first, and its compass is only sure
    // when it is not upright. So the one is set by the other while it is lying down.
    if (Math.abs(beta) < 50 && Math.abs(gamma) < 50) this._level = apple - of(Y);
    return this._level == null ? apple : (of(ahead) + this._level + 720) % 360;
  }

  // Turned so that the side being faced is at the top, like a compass in the hand.
  _dial(facing) {
    let s = '<circle cx="50" cy="50" r="47" fill="#0b1a2e" stroke="#3c5a7d" stroke-width="2"/>';
    let rose = '';
    for (let a = 0; a < 360; a += 15) rose += `<line x1="50" x2="50" y1="7" y2="${a % 45 ? 11 : 15}" stroke="#b9c7d8" stroke-width="${a % 45 ? 1 : 2}" transform="rotate(${a} 50 50)"/>`;
    ['N', 'E', 'S', 'W'].forEach((n, i) => {
      const at = (i * 90 - facing) * RAD;
      s += `<text x="${(50 + 26 * Math.sin(at)).toFixed(1)}" y="${(55.5 - 26 * Math.cos(at)).toFixed(1)}" text-anchor="middle" style="font-size:16px;font-weight:500;fill:${n === 'N' ? '#ff9b66' : '#fff'}">${n}</text>`;
    });
    return `${s}<g transform="rotate(${(-facing).toFixed(1)} 50 50)">${rose}</g><path d="M44 1h12l-6 11Z" fill="#f47230"/><circle cx="50" cy="50" r="3" fill="#b9c7d8"/>`;
  }

  static nothing = '';

  _where(name, t) {
    const d = this._data;
    const track = d.tracks[name];
    const x = clamp((t - d.start) / d.step, 0, track.length - 1);
    const i = Math.min(track.length - 2, Math.floor(x));
    const f = x - i;
    const turn = ((track[i + 1][1] - track[i][1] + 540) % 360) - 180;
    return [track[i][0] + f * (track[i + 1][0] - track[i][0]), (track[i][1] + f * turn + 360) % 360];
  }

  _paint(d, W, now) {
    const end = d.start + (d.tracks.Moon.length - 1) * d.step;
    const night = now >= d.start && now <= end;
    const [tl, tr] = [58, W - 10];
    let at = night ? now : d.view;
    if (this._at) at = this._at.chart === 'when' ? d.start + clamp((this._at.x - tl) / (tr - tl), 0, 1) * (end - d.start) : this._picked ?? at;
    else if (this._picked && this._kept) at = this._picked;
    this._picked = at;

    // What is seen when facing one way: a little more than half the horizon.
    const H = 210;
    const ground = H - 24;
    const facing = this._facing();
    const aside = (az) => ((((az - facing) % 360) + 540) % 360) - 180;
    const px = (az) => (0.5 + aside(az) / VIEW) * W;
    const py = (alt) => ground - (clamp(alt, 0, 90) / 90) * (ground - 14);
    let s = '<defs><linearGradient id="n" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0b1a2e"/><stop offset="1" stop-color="#1d3a5c"/></linearGradient></defs>'
      + `<rect width="${W}" height="${H}" rx="10" fill="url(#n)"/>`;
    for (const a of [30, 60]) s += `<line x1="0" x2="${W}" y1="${py(a)}" y2="${py(a)}" stroke="#fff" opacity="0.12"/><text x="4" y="${py(a) - 3}">${a}°</text>`;
    const st = d.stars;
    const sidereal = st.sidereal + ((at - st.at) / DAY) * 360.98565;
    const [sinLat, cosLat] = [Math.sin(st.latitude * RAD), Math.cos(st.latitude * RAD)];
    const seen = ([ra, dec]) => {
      const hour = (sidereal - ra) * RAD;
      const [sd, cd] = [Math.sin(dec * RAD), Math.cos(dec * RAD)];
      return [Math.asin(sinLat * sd + cosLat * cd * Math.cos(hour)) / RAD,
        (Math.atan2(-cd * Math.sin(hour), sd * cosLat - cd * sinLat * Math.cos(hour)) / RAD + 360) % 360];
    };
    // A dot of each size is a line of no length with round ends, so that many stars are few elements.
    SKY.stars.forEach((group, i) => {
      let dots = '';
      for (const star of group) {
        const [alt, az] = seen(star);
        if (alt > 0.5 && Math.abs(aside(az)) < VIEW / 2) dots += `M${px(az).toFixed(1)} ${py(alt).toFixed(1)}h0`;
      }
      s += `<path class="stars" d="${dots}" stroke-width="${STAR_SIZES[i][0] * 2}" opacity="${STAR_SIZES[i][1]}"/>`;
    });
    const under = s;
    s = '';
    const up = [];
    const behind = [];
    for (const name of Object.keys(d.tracks)) {
      let path = '';
      let last = null;
      for (const [alt, az] of d.tracks[name]) {
        if (alt < 0) { last = null; continue; }
        const p = [px(az), py(alt)];
        path += `${last && Math.abs(p[0] - last[0]) < W / 2 ? 'L' : 'M'}${p[0].toFixed(1)} ${p[1].toFixed(1)}`;
        last = p;
      }
      s += `<path d="${path}" fill="none" stroke="${COLORS[name]}" stroke-width="1.5" opacity="0.45"/>`;
      const [alt, az] = this._where(name, at);
      if (alt > 0) (Math.abs(aside(az)) < VIEW / 2 - 2 ? up : behind).push({ name, alt, az, x: px(az), y: py(alt) });
    }
    s += `<rect y="${ground}" width="${W}" height="${H - ground}" fill="#0a1424"/><rect y="${ground - 1}" width="${W}" height="2" fill="#3c5a7d"/>`;
    const names = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
    names.forEach((n, i) => {
      const xx = px(i * 45);
      if (xx > 10 && xx < W - 10) s += `<text class="${n.length === 1 ? 'strong' : ''}" x="${xx.toFixed(1)}" y="${H - 7}" text-anchor="middle">${n}</text>`;
    });
    s += `<path d="M${W / 2 - 5} ${ground + 1}h10l-5 5Z" fill="#f47230"/>`;
    const placed = [];
    // Room kept for the 30 and 60 degree marks.
    const labels = [30, 60].map((a) => [0, py(a) - 14, 28, py(a) - 1]);
    for (const b of up.sort((a, c) => a.y - c.y)) {
      const r = b.name === 'Moon' ? 7 : 4.5;
      s += b.name === 'Moon' ? `<g transform="translate(${b.x - 8} ${b.y - 8}) scale(0.16)">${this._moon(d)}</g>` : `<circle cx="${b.x}" cy="${b.y}" r="${r}" fill="${COLORS[b.name]}" stroke="#0b1a2e" stroke-width="1.5"/>`;
      const w = b.name.length * 6.2;
      const flip = b.x + w + 14 > W;
      let ly = b.y + 4;
      const lx = flip ? b.x - 11 : b.x + 11;
      const clash = () => placed.some((q) => Math.abs(q.y - ly) < 12 && Math.abs(q.x - lx) < 60);
      while (clash()) ly += 12;
      placed.push({ x: lx, y: ly });
      s += `<text class="strong" x="${lx}" y="${Math.min(ly, ground - 4)}" text-anchor="${flip ? 'end' : 'start'}">${b.name}</text>`;
      labels.push(flip ? [lx - w - 4, ly - 10, lx + 20, ly + 4] : [lx - 20, ly - 10, lx + w + 4, ly + 4]);
    }
    s = under + this._shapes(d, W, ground, { seen, aside, px, py }, labels) + s;

    // When each is up, from sunset to sunrise.
    const rows = Object.keys(d.tracks);
    const [rowH, rt] = [19, 6];
    const cloudy = d.clouds.length > 2;
    const rb = rt + (rows.length + (cloudy ? 1 : 0)) * rowH;
    const TH = rb + 20;
    const tx = (t) => tl + ((t - d.start) / (end - d.start)) * (tr - tl);
    let g = `<rect x="${tl}" y="${rt}" width="${tr - tl}" height="${rb - rt}" rx="4" fill="var(--secondary-background-color, #eee)"/>`;
    if (d.night.dark) g += `<rect x="${tx(d.night.dark)}" y="${rt}" width="${tx(d.night.dawn) - tx(d.night.dark)}" height="${rb - rt}" fill="#1d3a5c" opacity="0.28"/>`;
    rows.forEach((name, i) => {
      const y = rt + i * rowH;
      g += `<text x="${tl - 6}" y="${y + 13.5}" text-anchor="end">${name}</text>`;
      let from = null;
      const track = d.tracks[name];
      track.forEach(([alt], k) => {
        const t = d.start + k * d.step;
        if (alt > 0 && from === null) from = k ? t - d.step * (alt / (alt - track[k - 1][0])) : t;
        const out = alt <= 0 && from !== null;
        if (out || (from !== null && k === track.length - 1)) {
          const to = out ? t - d.step * (alt / (alt - track[k - 1][0])) : t;
          g += `<rect x="${tx(from).toFixed(1)}" y="${y + 5}" width="${Math.max(2, tx(to) - tx(from)).toFixed(1)}" height="9" rx="4" fill="${name === 'Moon' ? '#8d97a5' : COLORS[name]}"><title>${html(`${name}: ${this._clock(from)} to ${this._clock(to)}`)}</title></rect>`;
          from = null;
        }
      });
    });
    if (cloudy) {
      const y = rt + rows.length * rowH;
      g += `<text x="${tl - 6}" y="${y + 13.5}" text-anchor="end">Clouds</text>`;
      for (const [t, cover] of d.clouds) {
        const [a, b] = [clamp(tx(t - 1800), tl, tr), clamp(tx(t + 1800), tl, tr)];
        if (b > a) g += `<rect x="${a.toFixed(1)}" y="${y + 3}" width="${(b - a).toFixed(1)}" height="13" fill="var(--primary-text-color)" opacity="${(cover / 100 * 0.6).toFixed(2)}" shape-rendering="crispEdges"><title>${html(`${this._clock(t)}: ${Math.round(cover)}% cloud cover`)}</title></rect>`;
      }
    }
    const every = (end - d.start) / HOUR > 13 || W < 360 ? 3 : 2;
    for (let t = Math.ceil(d.start / 900) * 900; t < end; t += 900) {
      const hour = this._hourOf(t);
      if (hour % every === 0 && tx(t) > tl + 8 && tx(t) < tr - 8) g += `<line class="grid" x1="${tx(t)}" x2="${tx(t)}" y1="${rt}" y2="${rb}"/><text x="${tx(t)}" y="${rb + 14}" text-anchor="middle">${html(this._hourName(t))}</text>`;
    }
    if (night) g += `<line class="now" x1="${tx(now)}" x2="${tx(now)}" y1="${rt - 3}" y2="${rb}"/>`;
    g += `<line class="cursor" x1="${tx(at)}" x2="${tx(at)}" y1="${rt - 3}" y2="${rb}"/>`;
    const list = [...up, ...behind].filter((b) => b.alt > 5).map((b) => b.name);
    const hidden = behind.filter((b) => b.alt > 5).map((b) => b.name);
    const cloudAt = d.clouds.find(([t]) => Math.abs(t - at) <= 1800);
    const said = (time, names, cover) => `${time}: ${names.length ? `${names.join(', ')} up` : 'no planets up'}${cover == null ? '' : `, ${Math.round(cover)}% cloud cover`}`;
    const tip = said(this._clock(at), list, cloudAt?.[1]);
    const ask = '. Slide along the bars for another time.';
    // The most that are up together at any time of this night.
    const crowd = (d.tracks[rows[0]] || []).map((_, k) => rows.filter((name) => d.tracks[name][k]?.[0] > 5)).reduce((a, b) => (b.join().length > a.join().length ? b : a), []);

    const m = d.moon;
    const dayDate = this._format({ month: 'short', day: 'numeric' });
    const dark = d.night.dark ? `${this._clock(d.night.dark)} to ${this._clock(d.night.dawn)}` : d.night.sunset ? 'Not fully dark tonight' : 'The Sun does not set or rise today';
    const facts = `<div class="facts"><div><div class="label">Fully dark</div><div class="value">${html(dark)}</div></div>${d.night_cloud != null ? `<div><div class="label">Clouds tonight</div><div class="value">${d.night_cloud}%${d.night_cloud < 25 ? ', mostly clear' : d.night_cloud > 75 ? ', mostly cloudy' : ''}</div></div>` : ''}</div>`;
    const phase = m.illumination > 98.5 ? 'Full' : m.illumination < 1.5 ? 'New' : Math.abs(m.illumination - 50) < 4 ? (m.waxing ? 'First quarter' : 'Last quarter') : `${m.waxing ? 'Waxing' : 'Waning'} ${m.illumination > 50 ? 'gibbous' : 'crescent'}`;
    const moon = `<div class="moon"><svg viewBox="0 0 100 100" role="img" aria-label="The Moon tonight">${this._moon(d)}</svg><div><div class="value">${phase}, ${Math.round(m.illumination)}% lit</div>
      <div class="label">Rises ${html(this._clock(m.rise))}, sets ${html(this._clock(m.set))}. ${m.next_full < m.next_new ? `Full ${html(dayDate(m.next_full))}, new ${html(dayDate(m.next_new))}` : `New ${html(dayDate(m.next_new))}, full ${html(dayDate(m.next_full))}`}</div></div><button data-act="month" aria-pressed="${this._open === 'month'}" style="margin-left:auto">Month</button></div>${this._open === 'month' ? this._month(d, W, now) : ''}`;
    const far = this._format({ month: 'short', day: 'numeric', year: 'numeric' });
    const wanted = Number(this._config.events ?? 6);
    const events = d.events.slice(0, wanted).map((e) => `<li><ha-icon icon="${EVENT_ICONS[e.kind] || 'mdi:star'}"></ha-icon><div><b>${html(e.title)}</b><div class="label">${html(e.detail)}${e.cloud != null ? `. Forecast: ${Math.round(e.cloud)}% cloud cover` : ''}</div></div>
      <div class="when">${html(e.time - now > 300 * DAY ? far(e.time) : `${this._format({ weekday: 'short' })(e.time)} ${dayDate(e.time)}`)}<div class="label">${html(this._clock(e.time))}</div></div></li>`).join('');
    const eclipses = d.events.filter((e, i) => i >= wanted && /eclipse/.test(e.kind));
    const nextEclipse = eclipses.length ? `<div class="note">Next eclipse seen from here: ${html(eclipses[0].title.toLowerCase())}, ${html(far(eclipses[0].time))}.</div>` : '';
    const compassRow = `<div class="compass"><svg data-drag="dial" viewBox="0 0 100 100" role="slider" tabindex="0" aria-label="Direction you are facing" aria-valuemin="0" aria-valuemax="359" aria-valuenow="${Math.round(facing)}" aria-valuetext="${compass(facing)}">${this._dial(facing)}</svg>
      <div><div class="value">Facing ${compass(facing)}</div><div class="label">${html([this._compassWords(), ['always', 'never'].includes(this._config.constellations) || this._drawnShapes || ['ask', 'lost', 'denied'].includes(this._follow) ? '' : 'Touch the sky for the constellations.', hidden.length ? `Behind you: ${listed(hidden)}.` : ''].filter(Boolean).join(' '))}</div></div>
      ${this._canFollow() ? `<button data-act="compass" aria-pressed="${this._follow === 'on'}">Compass</button>` : ''}</div>`;
    return `${facts}<svg class="night" data-drag="turn" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="The sky at ${html(this._clock(at))}, facing ${compass(facing)}">${s}</svg>${compassRow}
      <svg data-drag="when" viewBox="0 0 ${W} ${TH}" height="${TH}" role="img" aria-label="When the Moon and planets are up" style="margin-top:6px">${g}</svg>
      ${steady(`${tip}${this._at ? '' : ask}`, [`${said(this._longest.clock, crowd, 100)}${ask}`])}${moon}${events ? `<h3>Coming up</h3><ul>${events}</ul>` : ''}${nextEclipse}`;
  }

  // The constellations: thin lines, and their names where there is room for them.
  _shapes(d, W, ground, { seen, aside, px, py }, labels) {
    const mode = this._config.constellations;
    if (mode === 'never' || (mode !== 'always' && !this._drawnShapes)) return '<g class="shapes"></g>';
    let path = '';
    let names = '';
    const free = (box) => box[0] > 2 && box[2] < W - 2 && box[1] > 2 && box[3] < ground - 2
      && !labels.some((q) => box[0] < q[2] && box[2] > q[0] && box[1] < q[3] && box[3] > q[1]);
    for (const { name, at, parts } of SKY.shapes) {
      for (const part of parts) {
        let last = null;
        for (const star of part) {
          const [alt, az] = seen(star);
          const p = { alt, side: aside(az), x: px(az), y: ground - (alt / 90) * (ground - 14) };
          // Not the ones that go round behind, or that run past straight overhead.
          if (last && Math.max(alt, last.alt) > 0 && Math.abs(p.side - last.side) < 90) path += `M${last.x.toFixed(1)} ${last.y.toFixed(1)}L${p.x.toFixed(1)} ${p.y.toFixed(1)}`;
          last = p;
        }
      }
      const [alt, az] = seen(at);
      if (alt < 4 || alt > 82) continue;
      const half = name.length * 2.6 + 3;
      // There, or a little to one side.
      const spot = [[0, 0], [0, 12], [0, -12], [18, 0], [-18, 0], [18, 12], [-18, 12]].map(([dx, dy]) => [px(az) + dx, py(alt) + dy])
        .find(([x, y]) => free([x - half, y - 9, x + half, y + 4]));
      if (!spot) continue;
      const [x, y] = spot;
      labels.push([x - half, y - 9, x + half, y + 4]);
      names += `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="middle">${name}</text>`;
    }
    // The brightest stars by name, where there is still room.
    for (const [name, ra, dec, mag] of d.stars.list) {
      const [alt, az] = seen([ra, dec]);
      if (mag > 1.3 || alt < 2 || Math.abs(aside(az)) > VIEW / 2) continue;
      const [x, y, w] = [px(az), py(alt), name.length * 4.9 + 3];
      const spot = [[x + 5, y + 3, 'start', x + 4], [x - 5, y + 3, 'end', x - w - 4]].find(([, ly, , left]) => free([left, ly - 8, left + w, ly + 2]));
      if (!spot) continue;
      labels.push([spot[3], spot[1] - 8, spot[3] + w, spot[1] + 2]);
      names += `<text class="star" x="${spot[0].toFixed(1)}" y="${spot[1].toFixed(1)}" text-anchor="${spot[2]}">${html(name)}</text>`;
    }
    return `<g class="shapes shown"><path d="${path}"/>${names}</g>`;
  }

  // Five weeks of the Moon, a row for each week.
  _month(d, W, now) {
    const [cell, row, top] = [W / 7, 46, 18];
    const date = this._format({ year: 'numeric', month: 'numeric', day: 'numeric' });
    const NAMES = { new: 'New', first: 'First', full: 'Full', last: 'Last' };
    let s = '';
    d.month.forEach(([t, lit, waxing, mark], i) => {
      const [cx, cy] = [cell * ((i % 7) + 0.5), top + row * Math.floor(i / 7)];
      if (i < 7) s += `<text x="${cx}" y="11" text-anchor="middle">${html(this._format({ weekday: 'narrow' })(t))}</text>`;
      if (date(t) === date(now)) s += `<rect x="${cx - cell / 2 + 2}" y="${cy}" width="${cell - 4}" height="${row - 2}" rx="8" fill="none" stroke="#f47230" stroke-width="1.5"/>`;
      s += `<g transform="translate(${cx - 11} ${cy + 4}) scale(0.22)">${this._moon({ moon: { illumination: lit, waxing }, south: d.south })}</g>
        <text class="${mark ? 'strong' : ''}" x="${cx}" y="${cy + 39}" text-anchor="middle">${html(this._format({ day: 'numeric' })(t))}${mark ? ` ${NAMES[mark]}` : ''}</text>`;
    });
    const H = top + row * 5;
    return `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="The Moon over five weeks" style="margin-top:8px">${s}</svg>`;
  }

  // The lit part of the Moon as seen from this side of the equator, in a 100 by 100 box.
  _moon(d) {
    const lit = d.moon.illumination / 100;
    const right = d.moon.waxing !== d.south;
    const rx = Math.abs(1 - 2 * lit) * 46;
    const outer = `M50 4A46 46 0 0 ${right ? 1 : 0} 50 96`;
    const inner = `A${rx.toFixed(1)} 46 0 0 ${(lit > 0.5) === right ? 1 : 0} 50 4Z`;
    return `<circle cx="50" cy="50" r="46" fill="#3a4656"/><path d="${outer}${inner}" fill="#e9ebee"/><circle cx="50" cy="50" r="46" fill="none" stroke="#8d97a5" stroke-width="2"/>`;
  }

  static getConfigForm() {
    return {
      schema: [{ name: 'title', selector: { text: {} } }, SUMMARY, { name: 'events', default: 6, selector: { number: { min: 0, max: 20, mode: 'box' } } }, SHAPES, COMPASS, CLICKS, PLACE],
      computeLabel,
    };
  }

  getCardSize() { return 13; }
}

// ---- Sunlight ------------------------------------------------------------------------
const UV_BANDS = [[0, 3, 'Low'], [3, 6, 'Moderate'], [6, 8, 'High'], [8, 11, 'Very high'], [11, 99, 'Extreme']];
const band = (v) => UV_BANDS.find(([a, b]) => Math.round(v) >= a && Math.round(v) < b)[2];

// Seconds from then until skin of one type starts to redden, following the UV through
// the day, under the forecast clouds where there are any. Null if the Sun sets first.
const uvAt = (p) => p[3] ?? p[1];
const uvBurn = (d, skin, start) => {
  let dose = 0;
  for (let i = 1; i < d.curve.length; i += 1) {
    const [a, b] = [d.curve[i - 1], d.curve[i]];
    if (b[0] <= start) continue;
    const since = Math.max(a[0], start);
    const first = uvAt(a) + ((uvAt(b) - uvAt(a)) * (since - a[0])) / (b[0] - a[0]);
    const gained = ((first + uvAt(b)) / 2) * d.strength * (b[0] - since);
    if (gained && dose + gained >= d.doses[skin]) return since - start + ((b[0] - since) * (d.doses[skin] - dose)) / gained;
    dose += gained;
  }
  return null;
};

class SunCard extends EarthCard {
  static card = 'sun';

  _summary(d, now) {
    const { sunrise, sunset } = d.day;
    const strong = d.curve.filter((p) => Math.round(uvAt(p)) >= 3).map((p) => p[0]);
    const left = strong.length && strong.at(-1) > now;
    const up = sunrise && sunset ? now > sunrise && now < sunset : d.uv > 0;
    const uv = d.uv ?? 0;
    // On a winter day it can be strong for a moment only, which has no "from" and "until" worth giving.
    const brief = left && strong[0] > now && strong.at(-1) - strong[0] < 3600;
    const title = up ? `UV is ${band(uv).toLowerCase()} now` : sunset && now > sunset ? 'The Sun has set' : 'The Sun is not up';
    return [up ? 'mdi:white-balance-sunny' : 'mdi:weather-sunset', title,
      brief ? `Protect your skin around ${this._clock((strong[0] + strong.at(-1)) / 2)}.` : left ? `Protect your skin ${strong[0] > now ? `from ${this._clock(strong[0])} ` : ''}until ${this._clock(strong.at(-1))}.` : up ? 'The UV stays low for the rest of the day.' : '',
      sunset && now < sunset ? `${d.day.golden_end > now ? `Golden light from ${this._clock(d.day.golden_end)}, s` : 'S'}unset at ${this._clock(sunset)}.` : '',
      !up && d.day.length ? `Daylight today: ${span(d.day.length)}.` : ''];
  }

  static heading = 'Sunlight';

  static nothing = '';

  _paint(d, W, now) {
    const c = d.curve;
    const clouds = c.some((p) => p[3] != null && p[1] > 0);
    const H = 200;
    const [left, right, top, bottom] = [36, W - 8, 34, H - 22];
    const lit = c.filter((p) => p[1] > 0);
    const [t0, t1] = lit.length ? [Math.floor((lit[0][0] - 1800) / 1800) * 1800, Math.ceil((lit.at(-1)[0] + 1800) / 1800) * 1800] : [c[0][0], c.at(-1)[0]];
    const x = (t) => left + ((t - t0) / (t1 - t0)) * (right - left);
    const most = Math.max(4, Math.ceil(Math.max(...c.map((p) => p[1])) + 0.5));
    const y = (v) => bottom - (v / most) * (bottom - top);
    const value = (t, k) => {
      const q = clamp((t - c[0][0]) / 900, 0, c.length - 1);
      const i = Math.min(c.length - 2, Math.floor(q));
      return c[i][k] == null || c[i + 1][k] == null ? null : c[i][k] + (q - i) * (c[i + 1][k] - c[i][k]);
    };
    let s = '';
    for (const [a, , name] of UV_BANDS) {
      if (a >= most) continue;
      s += `<line class="${a ? 'grid' : 'axis'}" x1="${left}" x2="${right}" y1="${y(a)}" y2="${y(a)}"/><text x="${left - 6}" y="${y(a) + 4}" text-anchor="end">${a}</text>`;
      if (y(a) - 5 > top - 6) s += `<text x="${left + 4}" y="${y(a) - 5}">${name}</text>`;
    }
    const pts = c.filter((p) => p[0] >= t0 && p[0] <= t1);
    const path = line(pts.map((p) => [x(p[0]), y(p[1])]));
    s += `<path d="${path}L${x(pts.at(-1)[0])} ${bottom}L${x(pts[0][0])} ${bottom}Z" fill="#f2a600" opacity="0.18"/><path d="${path}" fill="none" stroke="#d28e05" stroke-width="2.5"/>`;
    if (clouds) {
      let p = ''; let on = false;
      for (const q of pts) { if (q[3] == null) { on = false; continue; } p += `${on ? 'L' : 'M'}${x(q[0]).toFixed(1)} ${y(q[3]).toFixed(1)}`; on = true; }
      s += `<path d="${p}" fill="none" stroke="#257de0" stroke-width="2.5" stroke-dasharray="6 3"/>`;
    }
    const every = (t1 - t0) / HOUR > 13 || W < 360 ? 3 : 2;
    for (let t = t0; t <= t1; t += 900) {
      const hour = this._hourOf(t);
      if (hour % every === 0 && x(t) > left + 6 && x(t) < right - 10) s += `<text x="${x(t)}" y="${bottom + 16}" text-anchor="middle">${hour === 12 ? 'Noon' : html(this._hourName(t))}</text>`;
    }
    if (now > t0 && now < t1) s += `<line class="now" x1="${x(now)}" x2="${x(now)}" y1="20" y2="${bottom}"/><circle cx="${x(now)}" cy="${y(value(now, 1))}" r="5" fill="#f47230"/>${this._nowBox(x(now), 1, now, W)}`;
    const idle = 'UV index today. Touch the curve for any time.';
    let tip = idle;
    if (this._at?.chart === 'uv') {
      const px = clamp(this._at.x, left, right);
      const t = t0 + ((px - left) / (right - left)) * (t1 - t0);
      const cloudy = value(t, 3);
      s += `<line class="cursor" x1="${px}" x2="${px}" y1="${top}" y2="${bottom}"/><circle cx="${px}" cy="${y(value(t, 1))}" r="4" fill="var(--primary-text-color)"/>`;
      tip = `${this._clock(t)}: UV ${value(t, 1).toFixed(1)}, ${Math.round(value(t, 2))} W/m² in a clear sky${cloudy == null ? '' : `; UV ${cloudy.toFixed(1)} with clouds`}`;
    }

    // A year of days: each column runs from sunrise (bottom) to sunset (top).
    const YH = 150;
    const [yt, yb] = [6, YH - 18];
    const wx = (t) => left + ((t - d.year[0][0]) / (364 * DAY)) * (right - left);
    const hy = (h) => yb - (h / 24) * (yb - yt);
    let g = `<rect x="${left}" y="${yt}" width="${right - left}" height="${yb - yt}" fill="#1d3a5c"/>`;
    // From the darkest to the lightest: some twilight, bright twilight, the Sun up.
    for (const [k, color] of [[5, '#4d6d94'], [3, '#b58b8b'], [1, '#f2c14e']]) {
      let run = [];
      const flush = () => {
        if (run.length > 1) g += `<path d="${line(run.map((q) => [wx(q[0]), hy(q[1])]))}${run.slice().reverse().map((q) => `L${wx(q[0]).toFixed(1)} ${hy(q[2]).toFixed(1)}`).join('')}Z" fill="${color}"/>`;
        run = [];
      };
      for (const q of d.year) {
        if (q[k] == null || q[k + 1] == null) { flush(); continue; }
        if (q[k + 1] - q[k] >= DAY) { run.push([q[0], 0, 24]); continue; }
        const [a, b] = [this._hourOf(q[k]), this._hourOf(q[k + 1])];
        run.push([q[0], q[k] < q[0] - DAY / 2 && a > 12 ? 0 : a, b < a && b < 12 ? 24 : b]);
      }
      flush();
    }
    for (const h of [6, 12, 18]) g += `<line x1="${left}" x2="${right}" y1="${hy(h)}" y2="${hy(h)}" stroke="#fff" opacity="0.35"/><text x="${left - 5}" y="${hy(h) + 4}" text-anchor="end">${h === 12 ? 'Noon' : html(this._hourName(d.today + h * HOUR))}</text>`;
    let month = '';
    for (let t = d.year[0][0]; t < d.year[0][0] + 364 * DAY; t += DAY) {
      const name = this._format({ month: 'narrow' })(t) + this._format({ month: 'numeric' })(t);
      if (month && name !== month && wx(t) < right - 8) g += `<line x1="${wx(t)}" x2="${wx(t)}" y1="${yt}" y2="${yb}" stroke="#fff" opacity="0.18"/><text x="${wx(t + 14 * DAY)}" y="${yb + 14}" text-anchor="middle">${wx(t + 14 * DAY) < right ? html(this._format({ month: 'narrow' })(t)) : ''}</text>`;
      month = name;
    }
    const long = (t) => { const s2 = Math.round(t / 60); return `${Math.floor(s2 / 60)}h ${s2 % 60}m`; };
    const whole = 'Daylight through the year, starting today. Touch for any date.';
    let yearTip = whole;
    const hit = this._at?.chart === 'year' ? d.year.reduce((a, b) => (Math.abs(wx(b[0]) - this._at.x) < Math.abs(wx(a[0]) - this._at.x) ? b : a)) : null;
    if (hit) {
      g += `<line x1="${wx(hit[0])}" x2="${wx(hit[0])}" y1="${yt}" y2="${yb}" stroke="#fff" stroke-width="1.5"/>`;
      yearTip = `${this._format({ month: 'long', day: 'numeric' })(hit[0])}: ${hit[1] && hit[2] && hit[2] - hit[1] < DAY ? `${this._clock(hit[1])} to ${this._clock(hit[2])}, ${long(hit[2] - hit[1])} of daylight` : hit[1] ? 'the Sun does not set' : 'the Sun does not rise'}`;
    }
    const burn = uvBurn(d, d.skin, now);
    const q = d.day;
    const uv = d.uv ?? 0;
    return `<div class="facts snug"><div><div class="label">UV now${d.cloud != null ? ' (clouds)' : ''}</div><div class="value">${uv.toFixed(1)} ${band(uv).toLowerCase()}</div></div>
      <div><div class="label">Clear-sky peak</div><div class="value">${d.uv_peak.toFixed(1)} ${band(d.uv_peak).toLowerCase()}</div></div>
      <div><div class="label">Sunburn in about</div><div class="value">${burn == null ? 'Not today' : burn > 240 * 60 ? 'over 4 h' : `${Math.round(burn / 60)} min`}</div></div></div>
      <div class="note" style="margin-bottom:10px">Sunburn time is a rough estimate for unprotected skin of type ${d.skin}. Water, sand and snow make it shorter.</div>
      <svg data-drag="uv" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="UV index through the day">${s}</svg>
      ${clouds ? '<div class="legend"><span><i style="background:#d28e05"></i>Clear sky</span><span><i style="background:#257de0"></i>With clouds</span></div>' : ''}${steady(tip, [idle, `${this._longest.clock}: UV ${d.uv_peak.toFixed(1)}, 1000 W/m² in a clear sky${clouds ? `; UV ${d.uv_peak.toFixed(1)} with clouds` : ''}`])}
      <h3>Daylight: ${html(this._clock(q.sunrise))} to ${html(this._clock(q.sunset))}${q.length ? `, ${long(q.length)}` : ''}</h3>
      <div class="note" style="margin:0 4px 6px">${html([q.civil_start && q.civil_end ? `First light ${this._clock(q.civil_start)}, last light ${this._clock(q.civil_end)}` : '', `Sun highest ${this._clock(q.noon)}`, q.change == null ? '' : Math.abs(q.change) < 30 ? 'Same length as yesterday' : `${Math.round(Math.abs(q.change) / 60)} min ${q.change > 0 ? 'longer' : 'shorter'} than yesterday`].filter(Boolean).join('. '))}.</div>
      <svg data-drag="year" viewBox="0 0 ${W} ${YH}" height="${YH}" role="img" aria-label="Sunrise and sunset through the year">${g}</svg><div class="legend"><span><i style="background:#f2c14e"></i>Sun up</span><span><i style="background:#b58b8b"></i>Bright twilight</span><span><i style="background:#4d6d94"></i>Faint twilight</span><span><i style="background:#1d3a5c"></i>Dark</span></div>${steady(yearTip, [whole, `${this._longest.date}: ${this._longest.clock} to ${this._longest.clock}, 14h 48m of daylight`])}`;
  }

  getCardSize() { return 9; }
}

// ---- Sunburn -------------------------------------------------------------------------
// The six types of the Fitzpatrick scale.
const SKIN = [
  ['I', '#f6dcc8', 'Always burns, never tans'], ['II', '#eec5a5', 'Usually burns, tans a little'],
  ['III', '#d9a577', 'Sometimes burns, tans evenly'], ['IV', '#b57c4f', 'Rarely burns, tans easily'],
  ['V', '#7f4f2e', 'Very rarely burns'], ['VI', '#4a2c1b', 'Almost never burns'],
];

const span = (s) => { const m = Math.max(1, Math.round(s / 60)); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ''}`; };

class BurnCard extends EarthCard {
  static card = 'sun';

  static heading = 'Time to sunburn';

  _summary(d, now) {
    const skin = this._skin ?? d.skin;
    const name = `Type ${SKIN[skin - 1][0]}`;
    const time = uvBurn(d, skin, now);
    // The start that burns soonest.
    const best = d.curve.map((p) => [p[0], uvBurn(d, skin, p[0])]).filter((p) => p[1] != null).sort((a, b) => a[1] - b[1])[0];
    const ahead = best && best[0] > now;
    return ['mdi:sun-wireless', time == null ? `${name} would not burn if out from now` : `${name} burns in about ${span(time)}`,
      ahead ? `Quickest today from ${this._clock(best[0])}: about ${span(best[1])}.` : time == null ? 'Too little UV for the rest of the day.' : 'The UV is past its strongest for today.',
      (ahead ? best[1] : time ?? HOUR) < HOUR ? 'Shade, clothing and sunscreen are a good idea.' : ''];
  }

  static nothing = '';

  _act() { this._start = null; }

  _drag(chart, x, held) {
    if (!this._data || !chart || !held) return;
    this._start = x;
    this._draw();
  }

  _paint(d, W, now) {
    const c = d.curve;
    const lit = c.filter((p) => p[1] > 0.05);
    if (!lit.length) return '<div class="note">The Sun is too low to burn today.</div>';
    const skin = this._skin ?? d.skin;
    const [left, right] = [30, W - 10];
    const [t0, t1] = [Math.floor((lit[0][0] - 900) / 1800) * 1800, Math.ceil((lit.at(-1)[0] + 900) / 1800) * 1800];
    const x = (t) => left + ((t - t0) / (t1 - t0)) * (right - left);
    // Dragging gives a place on the chart; it becomes a time, to the nearest 5 minutes.
    if (this._start != null && this._start < 1e6) this._start = Math.round((t0 + clamp((this._start - left) / (right - left), 0, 1) * (t1 - t0)) / 300) * 300;
    if (this._start != null && (this._start < c[0][0] || this._start > c.at(-1)[0])) this._start = null;
    const up = now > t0 && now < lit.at(-1)[0];
    const start = this._start ?? (up ? now : d.day.noon);

    const [top, base, rowH] = [30, 104, 27];
    const H = base + 24 + rowH * 6;
    const most = Math.max(3, ...c.map((p) => p[1])) * 1.08;
    const y = (v) => base - (v / most) * (base - top);
    const uv = (t) => { const q = clamp((t - c[0][0]) / 900, 0, c.length - 1); const i = Math.min(c.length - 2, Math.floor(q)); return uvAt(c[i]) + (q - i) * (uvAt(c[i + 1]) - uvAt(c[i])); };
    const pts = c.filter((p) => p[0] >= t0 && p[0] <= t1);
    const curve = line(pts.map((p) => [x(p[0]), y(uvAt(p))]));
    const early = x(clamp(start, t0, t1)) < W / 2;
    let s = `<text x="${early ? right : left}" y="${top - 6}" text-anchor="${early ? 'end' : 'start'}">UV index</text>`;
    for (const v of most > 8 ? [0, 3, 6, 9, 12] : [0, 1, 2, 3, 4, 6].filter((q) => most > 5 ? q % 2 === 0 : q < 5)) {
      if (v < most) s += `<line class="${v ? 'grid' : 'axis'}" x1="${left}" x2="${right}" y1="${y(v)}" y2="${y(v)}"/><text x="${left - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
    }
    s += `<path d="${curve}L${x(pts.at(-1)[0])} ${base}L${x(pts[0][0])} ${base}Z" fill="#f2a600" opacity="0.18"/><path d="${curve}" fill="none" stroke="#d28e05" stroke-width="2.5"/>`;
    const every = (t1 - t0) / HOUR > 13 || W < 360 ? 3 : 2;
    for (let t = t0; t <= t1; t += 900) {
      const hour = this._hourOf(t);
      if (hour % every === 0 && x(t) > left + 6 && x(t) < right - 10) s += `<text x="${x(t)}" y="${base + 15}" text-anchor="middle">${hour === 12 ? 'Noon' : html(this._hourName(t))}</text>`;
    }
    const sunset = d.day.sunset ?? lit.at(-1)[0];
    SKIN.forEach(([name, tone], i) => {
      const chosen = i + 1 === skin;
      const ry = base + 22 + i * rowH;
      const time = uvBurn(d, i + 1, start);
      const to = x(time == null ? Math.max(start, Math.min(sunset, t1)) : start + time);
      const from = x(clamp(start, t0, t1));
      if (chosen) s += `<rect x="1" y="${ry}" width="${W - 2}" height="${rowH - 1}" rx="7" fill="var(--secondary-background-color, #eee)"/>`;
      s += `<text class="${chosen ? 'strong' : ''}" x="${left - 8}" y="${ry + 17}" text-anchor="end">${name}</text>
        <rect x="${from}" y="${ry + 6}" width="${Math.max(3, to - from)}" height="14" rx="4" fill="${tone}" stroke="var(--secondary-text-color)" stroke-width="1" ${time == null ? 'opacity="0.55" stroke-dasharray="3 3"' : ''}/>`;
      if (time != null) s += `<circle cx="${to}" cy="${ry + 13}" r="4.5" fill="#d0342c" stroke="var(--card-background-color, #fff)" stroke-width="1.5"/>`;
      const text = time == null ? 'not before sunset' : span(time);
      const wide = text.length * 6 + 10;
      const after = to + wide < W;
      const before = from - wide > left;
      // Beside the bar if there is room, otherwise on it.
      s += `<text class="${chosen ? 'strong' : ''}" x="${after ? to + 9 : before ? from - 6 : to - 10}" y="${ry + 17}" text-anchor="${after ? 'start' : 'end'}" ${after || before ? '' : `style="fill:${i < 3 ? '#141414' : '#fff'};font-weight:500"`}>${text}</text>`;
    });
    const sx = x(clamp(start, t0, t1));
    s += `<line x1="${sx}" x2="${sx}" y1="18" y2="${H}" stroke="#f47230" stroke-width="2"/><circle cx="${sx}" cy="${y(uv(start))}" r="6" fill="#f47230" stroke="var(--card-background-color, #fff)" stroke-width="2"/>`;
    const label = this._start == null && up ? `Now ${this._clock(now)}` : this._clock(start);
    const w = label.length * 6.4 + 12;
    const lx = clamp(sx - w / 2, 1, W - w - 1);
    s += `<rect x="${lx}" y="0" width="${w}" height="19" rx="4" fill="#a8431a"/><text x="${lx + w / 2}" y="13.5" text-anchor="middle" style="fill:#fff;font-weight:500;font-size:12px">${html(label)}</text>`;

    const time = uvBurn(d, skin, start);
    const [name, , words] = SKIN[skin - 1];
    const tones = SKIN.map(([, tone], i) => `${tone} ${(i * 100) / 6}% ${((i + 1) * 100) / 6}%`).join(',');
    const clouds = c.some((p) => p[3] != null && p[1] > 0);
    const enough = (by) => `Enough UV to redden the skin by ${by}. It shows hours later.`;
    return `<div class="row"><div><div class="label" style="margin:0 4px">Type ${name}, in the sun from ${html(this._clock(start))}</div>
      <div class="big" aria-live="polite">${time == null ? 'Not before sunset' : span(time)}</div>
      ${steady(time == null ? 'The UV is too weak for the rest of the day' : enough(this._clock(start + time)), [enough(this._longest.clock)], ['div', 'label', 'margin:0 4px'])}</div>
      <button data-act="now"${this._start == null ? ' style="visibility:hidden"' : ''}>${up ? 'Now' : 'Reset'}</button></div>
      <div class="skin"><input type="range" min="1" max="6" step="1" value="${skin}" aria-label="Skin type" aria-valuetext="Type ${name}: ${words}" style="background:linear-gradient(to right,${tones}) border-box">
      <div class="types">${SKIN.map(([n], i) => (i + 1 === skin ? `<b>${n}</b>` : `<span>${n}</span>`)).join('')}</div></div>
      ${steady(`${words}. Slide to change.`, SKIN.map(([, , all]) => `${all}. Slide to change.`), ['div', 'tip', 'margin-bottom:10px'])}
      <svg data-drag="start" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Time to sunburn for each skin type">${s}</svg>
      <div class="tip">Drag across the chart to start at another time.</div>
      <div class="note">${clouds ? 'Uses the cloud forecast.' : 'For a clear sky.'} A rough estimate for skin without sunscreen, not medical advice. People of one type differ, water, sand and snow shorten the time, and UV harms every skin type before it shows.</div>`;
  }

  getCardSize() { return 9; }
}

// ---- Waves ---------------------------------------------------------------------
const WINDS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
const wind = (deg) => WINDS[Math.round(deg / 22.5) % 16];

// Lines of equal height through a grid of bytes, as one path for each level, in the grid's meters.
// With `out`, what lies beyond the grid counts as that byte: every line then closes, and can be filled.
function contours(map, levels, out) {
  const { wide, step } = map;
  let all = Array.from(atob(map.heights), (v) => v.charCodeAt(0));
  const high = all.length / wide;
  // The bytes are whole numbers, so gentle slopes have steps: these are evened out.
  for (const by of [1, wide, 1, wide]) all = all.map((v, i) => (v && all[i - by] && all[i + by] ? (all[i - by] + 2 * v + all[i + by]) / 4 : v));
  if (out != null) all = all.map((v, i) => (v && i % wide && i % wide < wide - 1 && i >= wide && i < all.length - wide ? v : out));
  const z = (i, j) => all[j * wide + i];
  return levels.map((level) => {
    // Every line crosses the sides of the grid's squares: ends that meet are joined by the side's number.
    const next = new Map();
    const link = (a, b) => { for (const [p, q] of [[a, b], [b, a]]) { if (!next.has(p)) next.set(p, []); next.get(p).push(q); } };
    for (let j = 0; j < high - 1; j += 1) {
      for (let i = 0; i < wide - 1; i += 1) {
        const c = [z(i, j), z(i + 1, j), z(i + 1, j + 1), z(i, j + 1)];
        if (out == null && !(c[0] && c[1] && c[2] && c[3])) continue;
        const at = 2 * (j * wide + i);
        const sides = [at, at + 3, at + 2 * wide, at + 1];
        const cut = sides.filter((_, n) => (c[n] < level) !== (c[(n + 1) % 4] < level));
        if (cut.length === 2) link(cut[0], cut[1]);
        else if (cut.length === 4) { const flip = (c[0] < level) === ((c[0] + c[1] + c[2] + c[3]) / 4 < level); link(sides[0], sides[flip ? 1 : 3]); link(sides[2], sides[flip ? 3 : 1]); }
      }
    }
    // Even numbers are the sides along a row, odd ones along a column.
    const point = (side) => {
      const n = side >> 1;
      const [i, j] = [n % wide, Math.floor(n / wide)];
      const [a, b] = [z(i, j), side & 1 ? z(i, j + 1) : z(i + 1, j)];
      const f = (level - a) / (b - a);
      return `${Math.round(map.x + (i + (side & 1 ? 0 : f)) * step)} ${Math.round(map.y + (j + (side & 1 ? f : 0)) * step)}`;
    };
    let path = '';
    const seen = new Set();
    const walk = (from) => {
      const ends = [from];
      seen.add(from);
      for (let to = from; to != null;) { to = next.get(to).find((q) => !seen.has(q)); if (to != null) { seen.add(to); ends.push(to); } }
      const closed = ends.length > 2 && next.get(ends.at(-1)).includes(from);
      // Specks say nothing at this size.
      if (ends.length > 7) path += `M${ends.map(point).join('L')}${closed ? 'Z' : ''}`;
    };
    for (const [side, to] of next) if (to.length === 1 && !seen.has(side)) walk(side);
    for (const side of next.keys()) if (!seen.has(side)) walk(side);
    return path;
  });
}

class WaveCard extends EarthCard {
  static card = 'waves';

  static heading = 'Waves';

  static nothing = 'Waves are off, or the sea is far away. The forecast is fetched from the internet, so it has to be turned on in the options of Earth & Universe.';

  static getConfigForm() {
    return { schema: [{ name: 'title', selector: { text: {} } }, SUMMARY, spots(), PLACE], computeLabel };
  }

  disconnectedCallback() { super.disconnectedCallback(); clearTimeout(this._back); }

  // A time stays long enough to look at the shore, and to touch a place on it.
  _drag(chart, x, held, more) {
    if (!this._data) return;
    clearTimeout(this._back);
    if (chart === 'past') {
      this._over = null;
      this._was = this._timeAt?.(x) ?? this._was;
      this._draw();
      return;
    }
    if (!chart) {
      this._over = null;
      this._back = setTimeout(() => { this._time = null; this._draw(); }, 6000);
    } else if (chart === 'waves') {
      this._time = x;
      this._over = null;
    } else {
      this._over = this._nearest?.(x);
      if (more?.down) this._down = this._over;
    }
    this._draw();
  }

  _tap(chart) {
    if (chart !== 'shore' || this._down == null) return;
    this._spot = this._down;
    this._down = null;
    this.shadowRoot.activeElement?.blur();
    this._draw();
  }

  _key(event) {
    const svg = event.target.closest?.('svg[data-drag=shore]');
    const step = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[event.key];
    if (!svg || !step || !this._data?.spots.length) return false;
    this._spot = clamp(this._chosen(this._data) + step, 0, this._data.spots.length - 1);
    this._draw();
    return true;
  }

  _act(what) {
    if (what === 'past') {
      this._looking = !this._looking;
      this._was = null;
      this._time = null;
      if (this._looking) this._whole();
    } else if (what.startsWith('ahead')) this._ahead = Number(what.slice(5));
  }

  // The slider goes through the record, and takes the chart with it.
  _slide(value) { this._was = this._read.start + value * this._read.step; this._left = null; }

  // The whole record. Where only the last two weeks are given, such as to visitors, those do.
  async _whole() {
    try {
      const d = await this._hass.callWS({ type: TYPE, card: 'waves', past: true, ...(this._config.place ? { place: this._config.place } : {}) });
      if (!this._looking || !d?.past) return;
      this._long = d;
      this._draw();
    } catch { /* The two weeks are there. */ }
  }

  _record(d) {
    const long = this._long?.past;
    // The places have to be the same ones: one that Scripps leaves out moves the others.
    const past = long && this._long.spots.length === d.spots.length ? long : d.past;
    if (!past) return null;
    if (this._read?.from !== past) {
      const open = (text) => new Uint16Array(Uint8Array.from(atob(text), (c) => c.charCodeAt(0)).buffer);
      this._read = { ...past, from: past, seen: open(past.seen), ahead: Object.fromEntries(Object.entries(past.ahead).map(([k, v]) => [k, open(v)])) };
    }
    return this._read;
  }

  _draw() {
    super._draw();
    // A slider that was moved by hand no longer follows its attribute.
    const slider = this._body?.querySelector('input.time');
    if (slider && slider.value !== slider.getAttribute('value')) slider.value = slider.getAttribute('value');
  }

  // The last estimate for a place, if there is one from the last hours.
  _seen(d, i) {
    const list = d.seen?.height[i];
    if (!list) return null;
    let n = list.length - 1;
    while (n >= 0 && list[n] == null) n -= 1;
    const at = d.seen.start + n * d.seen.step;
    if (n < 0 || Date.now() / 1000 - at > 7 * HOUR) return null;
    const [, period, from] = d.seen.last[i]?.[0] === at ? d.seen.last[i] : [];
    return { at, height: list[n], period, from };
  }

  // The place on the shore the curve is for: touched, written in the card, or near home.
  _chosen(d) {
    if (this._spot != null && this._spot < d.spots.length) return this._spot;
    const plain = (v) => String(v || '').normalize('NFD').toLowerCase().replace(/[^a-z]/g, '');
    const want = plain(this._config.spot);
    const found = want ? d.spots.findIndex((s) => plain(s.name) === want) : -1;
    return found < 0 ? d.here : found;
  }

  _named(d, i) {
    if (d.spots[i].name) return d.spots[i].name;
    if (d.spots.length < 2) return '';
    const names = d.spots.map((s, j) => [s, j]).filter(([s]) => s.name);
    const away = ([s]) => Math.hypot(s.at[0] - d.spots[i].at[0], s.at[1] - d.spots[i].at[1]);
    const near = names.sort((a, b) => away(a) - away(b))[0];
    if (!near) return 'This shore';
    const feet = this._feet;
    const far = away(near) / (feet ? 1609.34 : 1000);
    return `${far < 0.95 ? far.toFixed(1) : far.toFixed(far < 9.5 ? 1 : 0)} ${feet ? 'mi' : 'km'} ${i > near[1] ? 'up' : 'down'} the coast from ${near[0].name}`;
  }

  get _feet() { return this._hass?.config?.unit_system?.length !== 'km'; }

  _high(cm, digits = 1) { return `${this._feet ? (cm / 30.48).toFixed(digits) : (cm / 100).toFixed(1)} ${this._feet ? 'ft' : 'm'}`; }

  // Smooth between the hours of the forecast.
  _level(list, d, t) {
    const x = clamp((t - d.start) / d.step, 0, list.length - 1);
    const i = Math.min(list.length - 2, Math.floor(x));
    const f = x - i;
    const [p1, p2] = [list[i], list[i + 1]];
    const p0 = i ? list[i - 1] : 2 * p1 - p2;
    const p3 = i + 2 < list.length ? list[i + 2] : 2 * p2 - p1;
    return Math.max(0, p1 + 0.5 * f * (p2 - p0 + f * (2 * p0 - 5 * p1 + 4 * p2 - p3 + f * (3 * (p1 - p2) + p3 - p0))));
  }

  // The hour closest to a time, for what cannot be in between: directions and periods.
  _of(list, d, t) { return list[clamp(Math.round((t - d.start) / d.step), 0, list.length - 1)]; }

  _span(d, now) {
    const end = d.start + d.step * (d.spots[0].height.length - 1);
    return [Math.max(d.start, now - 6 * HOUR), Math.min(end, now + 5 * DAY)];
  }

  _peak(d, spot, now) {
    const end = this._span(d, now)[1];
    let best = now;
    for (let t = now; t <= end; t += HOUR / 2) if (this._level(spot.height, d, t) > this._level(spot.height, d, best)) best = t;
    return best;
  }

  _when(t, now) {
    const hour = this._format({ hour: 'numeric' })(t);
    const day = this._day(t, now);
    return `${day === 'Today' ? 'today' : day === 'Tomorrow' ? 'tomorrow' : day} at ${hour}`;
  }

  _summary(d, now) {
    if (!d.spots.length) return ['mdi:waves', 'Waves', d.problem ? 'The forecast cannot be reached just now.' : 'Reading the forecast.'];
    const i = this._chosen(d);
    const spot = d.spots[i];
    const t = this._peak(d, spot, now);
    const [v, most] = [this._level(spot.height, d, now), this._level(spot.height, d, t)];
    const end = this._span(d, now)[1];
    const last = this._level(spot.height, d, end);
    const day = this._day(t, now);
    const on = day === 'Today' ? 'today' : day === 'Tomorrow' ? 'tomorrow' : `on ${day}`;
    const grows = most > v * 1.4 && most - v > 40;
    const title = grows ? `${most >= 240 ? 'Big' : 'Bigger'} waves ${on}` : v > last * 1.6 && v - last > 40 ? 'The waves are easing' : 'Little change in the waves';
    const share = (this._level(spot.swell, d, t) / Math.max(1, most)) ** 2;
    const kind = share > 0.6 ? 'Mostly swell from far away.' : share < 0.4 ? 'Mostly waves from winds nearby.' : '';
    const name = spot.name ? ` at ${spot.name}` : '';
    const seen = this._seen(d, i);
    const first = seen ? `Estimated from buoys: ${this._high(seen.height)}${name} at ${this._clock(seen.at)}. Forecast: `
      : `Forecast${name}: ${this._high(v)} now, `;
    return ['mdi:waves', title, `${first}${grows ? 'up to' : 'at most'} ${this._high(most)} ${this._when(t, now)}. ${kind}`];
  }

  _paint(d, W, now) {
    if (!d.spots.length) return this._config.summary ? '' : `<div class="note">${d.problem ? 'The wave forecast cannot be reached just now. It will be tried again.' : 'Reading the wave forecast.'}</div>`;
    const chosen = this._chosen(d);
    if (this._looking && this._record(d)) return this._paintPast(d, W, now, chosen);
    const spot = d.spots[chosen];
    const seen = this._seen(d, chosen);
    const feet = this._feet;
    const unit = feet ? 1 / 30.48 : 0.01;
    const [t0, t1] = this._span(d, now);
    const H = 276;
    const [left, right, top, bottom] = [28, W - 8, 54, H - 74];
    const x = (t) => left + ((t - t0) / (t1 - t0)) * (right - left);
    const peak = this._peak(d, spot, now);
    let most = 0;
    for (let t = t0; t <= t1; t += HOUR) most = Math.max(most, this._level(spot.height, d, t) * unit);
    if (seen) for (const v of d.seen.height[chosen]) most = Math.max(most, (v ?? 0) * unit);
    const tick = [0.2, 0.5, 1, 2, 5, 10].find((s) => most / s <= 5) || 20;
    const high = Math.max(feet ? 3 : 1, Math.ceil(most / tick) * tick);
    const y = (v) => top + ((high - v) / high) * (bottom - top);
    let s = '';
    for (let v = 0; v <= high + 1e-6; v += tick) s += `<line class="${v ? 'grid' : 'axis'}" x1="${left}" x2="${right}" y1="${y(v)}" y2="${y(v)}"/><text x="${left - 6}" y="${y(v) + 4}" text-anchor="end">${v.toFixed(tick < 1 ? 1 : 0)}</text>`;
    const curve = (list, a, b) => { const p = []; for (let t = a; t < b; t += HOUR / 2) p.push([x(t), y(this._level(list, d, t) * unit)]); p.push([x(b), y(this._level(list, d, b) * unit)]); return line(p); };
    // What was estimated from buoys, and from there on the forecast. Without estimates it is all forecast.
    const turn = seen ? Math.max(t0, seen.at) : t0;
    const known = seen ? d.seen.height[chosen].map((v, i) => [d.seen.start + i * d.seen.step, v]).filter(([t, v]) => v != null && t >= t0).map(([t, v]) => [x(t), y(v * unit)]) : [];
    for (const [p, a, b, color] of [[known.length > 1 ? line(known) : '', known[0]?.[0], known.at(-1)?.[0], '#878787'], [curve(spot.height, turn, t1), x(turn), x(t1), '#257de0']]) {
      if (p) s += `<path d="${p}L${b} ${bottom}L${a} ${bottom}Z" fill="${color}" opacity="0.2"/><path d="${p}" fill="none" stroke="${color}" stroke-width="2.5" stroke-linejoin="round"/>`;
    }
    s += `<path d="${curve(spot.swell, turn, t1)}" fill="none" stroke="#00a888" stroke-width="2" stroke-dasharray="5 3"/>`;
    const edges = [t0];
    for (let t = Math.ceil(t0 / 900) * 900; t < t1; t += 900) {
      if (this._hourOf(t) !== 0) continue;
      edges.push(t);
      s += `<line x1="${x(t)}" x2="${x(t)}" y1="${top - 6}" y2="${bottom}" class="axis dash" opacity="0.6"/>`;
    }
    edges.push(t1);
    const short = this._format({ weekday: 'short' });
    for (let i = 0; i < edges.length - 1; i += 1) {
      const [a, b] = [edges[i], edges[i + 1]];
      if (x(b) - x(a) < 27) continue;
      const middle = (a + b) / 2;
      const cx = x(middle);
      const t = Math.max(middle, now);
      const today = this._day(middle, now) === 'Today' && x(b) - x(a) > 34;
      s += `<text class="strong" x="${cx}" y="${bottom + 17}" text-anchor="middle">${html(today ? 'Today' : short(middle))}</text><text x="${cx}" y="${bottom + 31}" text-anchor="middle">${html(this._format({ day: 'numeric' })(middle))}</text>
        <g transform="translate(${cx} ${bottom + 48}) rotate(${this._of(spot.from, d, t) + 180})"><path d="M0 -7.5L5 1.5L1.3 0.6V7.5H-1.3V0.6L-5 1.5Z" fill="var(--primary-text-color)" opacity="0.75"/></g>
        <text x="${cx}" y="${bottom + 69}" text-anchor="middle">${this._of(spot.period, d, t)} s</text>`;
    }
    const nx = x(now);
    const value = this._level(spot.height, d, now);
    const top_ = this._level(spot.height, d, peak);
    const px = this._time == null ? null : clamp(this._time, left, right);
    const at = px == null ? now : t0 + ((px - left) / (right - left)) * (t1 - t0);
    if (peak > now + 3 * HOUR && (px == null || Math.abs(px - x(peak)) > 34)) {
      const cx = clamp(x(peak), left + 26, W - 28);
      if (cx - nx > 60) s += `<circle cx="${x(peak)}" cy="${y(top_ * unit)}" r="3.5" fill="#257de0"/><text class="halo strong" x="${cx}" y="${y(top_ * unit) - 20}" text-anchor="middle">${html(`${short(peak)} ${this._format({ hour: 'numeric' })(peak)}`)}</text><text class="halo" x="${cx}" y="${y(top_ * unit) - 7}" text-anchor="middle">${this._high(top_)}</text>`;
    }
    s += `<line class="now" x1="${nx}" x2="${nx}" y1="22" y2="${bottom}"/>${seen ? `<circle cx="${x(seen.at)}" cy="${y(seen.height * unit)}" r="4.5" fill="#878787" stroke="var(--card-background-color, #fff)" stroke-width="1.5"/>` : ''}${this._nowBox(nx, 3, now, W)}`;
    const idle = d.spots.length > 1 ? 'Touch the curve for any time, and the shore below for any place.' : 'Touch the curve for any time.';
    const said = (day, time, high, from, period, swell) => `Forecast for ${day} ${time}: ${high} from the ${from}, every ${period} s. Swell ${swell}.`;
    let tip = idle;
    if (px != null) {
      const was = seen && at <= seen.at ? d.seen.height[chosen][Math.max(0, Math.round((at - d.seen.start) / d.seen.step))] : null;
      const v = was ?? this._level(spot.height, d, at);
      s += `<line class="cursor" x1="${px}" x2="${px}" y1="${top - 6}" y2="${bottom}"/><circle cx="${px}" cy="${y(v * unit)}" r="4" fill="var(--primary-text-color)"/>`;
      const day = this._format({ weekday: 'long' })(at);
      tip = was != null ? `${day} ${this._clock(at)}: ${this._high(v)}, estimated from buoys.` : said(day, this._clock(at), this._high(v), wind(this._of(spot.from, d, at)), this._of(spot.period, d, at), this._high(this._level(spot.swell, d, at)));
    }
    const name = this._named(d, chosen);
    const days = Math.round((t1 - now) / DAY);
    const source = d.source === 'scripps'
      ? `${seen ? 'Estimates from buoys and forecast' : 'Forecast'} by CDIP, Scripps Institution of Oceanography, for water 30 to 50 ft deep.${seen ? ' Both come from a model: nothing is measured at the beach itself.' : ''} Heights are the average of the larger waves: some are bigger, and surf differs. Not for navigation.`
      : 'Forecast by Open-Meteo.com for the open sea, from MeteoFrance, ECMWF, NOAA and DWD models. The surf at a beach differs. Not for navigation.';
    return `${name ? `<h3 style="margin-top:0">${html(name)}</h3>` : ''}<div class="facts snug"><div><div class="label">${seen ? `Estimated from buoys, ${html(this._clock(seen.at))}` : `Forecast for now, from the ${wind(this._of(spot.from, d, now))}`}</div><div class="value">${this._high(seen ? seen.height : value)}${seen ? seen.period ? ` every ${seen.period} s` : '' : ` every ${this._of(spot.period, d, now)} s`}</div></div>
      <div><div class="label">Forecast high, ${days} days</div><div class="value">${html(`${short(peak)} ${this._format({ hour: 'numeric' })(peak)}`)}, ${this._high(top_)}</div></div></div>
      <svg data-drag="waves" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Wave height">${s}</svg>
      <div class="legend">${seen ? '<span><i style="background:#878787"></i>Estimated from buoys</span>' : ''}<span><i style="background:#257de0"></i>Forecast</span><span><i style="background:repeating-linear-gradient(90deg,#00a888 0 5px,transparent 5px 8px)"></i>Forecast swell from far away</span></div>
      ${steady(tip, [idle, said(this._longest.day, this._longest.clock, this._high(top_), 'WNW', Math.max(...spot.period), this._high(Math.max(...spot.swell)))], ['div', 'tip', 'margin-top:6px'])}${this._record(d) ? '<div class="choice" style="justify-content:center"><button data-act="past">Look back</button></div>' : ''}${d.shore.length ? this._shoreline(d, W, this._along(d, now, at, px == null, t0, t1), chosen) : ''}<div class="note">${feet ? source : source.replace('30 to 50 ft', '10 to 15 m')}${d.shore.length && d.relief ? ` The stronger the color, the higher the land and the deeper the sea. The lines are the land every ${this._drawn.every} ${feet ? 'ft' : 'm'}, and the sea floor ${this._drawn.sea.join(', ').replace(/, (\d+)$/, ' and $1')} ${feet ? 'ft' : 'm'} deep.` : ''}</div>`;
  }

  // The lines of the map: the land in even steps, the sea floor closer together where it is shallow.
  _map(d, feet) {
    if (!d.relief) return null;
    if (this._drawn?.from === d.relief && this._drawn.feet === feet) return this._drawn;
    const code = (v) => 128 + Math.sign(v) * 3 * Math.sqrt(Math.abs(v) * (feet ? 0.3048 : 1));
    const raw = atob(d.relief.heights);
    let [top, deep] = [0, 255];
    for (let i = 0; i < raw.length; i += 1) { const v = raw.charCodeAt(i); if (v) { top = Math.max(top, v); deep = Math.min(deep, v); } }
    const peak = ((top - 128) / 3) ** 2 / (feet ? 0.3048 : 1);
    const every = (feet ? [50, 100, 200, 400, 500, 1000] : [20, 50, 100, 200, 300]).find((v) => peak / v < 8) || (feet ? 1000 : 300);
    const land = Array.from({ length: Math.floor(peak / every) }, (_, i) => (i + 1) * every);
    const sea = (feet ? [30, 60, 120, 300, 600, 1200, 2400, 4800] : [10, 20, 50, 100, 200, 500, 1000]).filter((v) => code(-v) > deep);
    // Water on the land's side of the shore, such as the next bay: the runs of the grid deeper than 2 m.
    let wet = '';
    const { x, y, step, wide } = d.relief;
    for (let i = 0; i < raw.length; i += 1) {
      const from = i;
      const row = Math.floor(i / wide);
      while (i < (row + 1) * wide && raw.charCodeAt(i) && raw.charCodeAt(i) < 124) i += 1;
      if (i > from) wet += `M${x + (from - row * wide - 0.5) * step} ${y + (row - 0.5) * step}h${(i - from) * step}v${step * 1.03}h${(from - i) * step}Z`;
      if (i > from) i -= 1;
    }
    // Past the edge of what is known at sea the shading goes on with the last depth.
    const more = 60;
    const filled = new Uint8Array(raw.length + more * wide);
    for (let i = 0; i < raw.length; i += 1) filled[i + more * wide] = raw.charCodeAt(i);
    const past = [];
    for (let i = filled.length - wide - 1; i >= 0; i -= 1) if (!filled[i] && filled[i + wide] && filled[i + wide] < 128) { filled[i] = filled[i + wide]; past.push(i); }
    // Evened out, so that no edge looks like a real one.
    const soft = Float32Array.from(filled);
    for (let n = 0; n < 120; n += 1) {
      for (const i of past) {
        let sum = 0;
        for (const p of [i + wide, i - wide, i % wide ? i - 1 : i, i % wide < wide - 1 ? i + 1 : i]) { const v = p < 0 ? 0 : soft[p]; sum += v && v < 128 ? v : soft[i]; }
        soft[i] = sum / 4;
      }
    }
    for (const i of past) filled[i] = Math.round(soft[i]);
    const full = { ...d.relief, y: y - more * step, heights: btoa(Array.from(filled, (v) => String.fromCharCode(v)).join('')) };
    this._drawn = { from: d.relief, feet, every, sea, wet, land: contours(d.relief, land.map((v) => code(v) + 0.01)).join(''), floor: contours(d.relief, sea.map((v) => code(-v) + 0.01)).join(''),
      hills: contours(full, land.map((v) => code(v) + 0.01), 1), deeps: contours(full, sea.map((v) => code(-v) + 0.01), 255),
      height: (i) => { const v = raw.charCodeAt(i); return v ? (Math.sign(v - 128) * ((v - 128) / 3) ** 2) / (feet ? 0.3048 : 1) : null; }, count: raw.length };
    return this._drawn;
  }

  // What the bars along the shore show: the last estimates, or the forecast for a time.
  _along(d, now, at, live, t0, t1) {
    let most = 0;
    for (const spot of d.spots) for (let i = 0; i < spot.height.length; i += 1) { const t = d.start + i * d.step; if (t > t0 - d.step && t < t1 + d.step) most = Math.max(most, spot.height[i]); }
    const seen = live ? d.spots.map((_, i) => this._seen(d, i)) : [];
    const last = Math.max(0, ...seen.map((v) => v?.at ?? 0));
    // One kind for the whole shore, but for the few without an estimate.
    const use = seen.filter(Boolean).length > d.spots.length / 2;
    const day = this._day(at, now);
    return {
      most, peak: (i) => Math.max(...d.spots[i].height, seen[i]?.height ?? 0),
      level: (i) => (use && seen[i] ? seen[i].height : this._level(d.spots[i].height, d, at)),
      long: `Along the shore, forecast for ${this._longest.day} ${this._longest.clock}`,
      title: use ? `Along the shore, estimated from buoys, ${this._clock(last)}` : live ? 'Along the shore, forecast for now' : `Along the shore, forecast for ${day === 'Today' ? 'today' : day === 'Tomorrow' ? 'tomorrow' : day} ${this._clock(at)}`,
    };
  }

  // Back through what the waves were, with what was forecast for then.
  _paintPast(d, W, now, chosen) {
    const r = this._record(d);
    const feet = this._feet;
    const unit = feet ? 1 / 30.48 : 0.01;
    const wide = d.spots.length;
    const get = (list, n) => { const v = list?.[n * wide + chosen]; return v == null || v === 65535 ? null : v; };
    const lead = this._ahead || 2;
    const ahead = r.ahead[lead];
    const shown = Math.min(r.count - 1, 32);
    // The moment looked at and the left end are kept as times: the record grows meanwhile.
    const time = (i) => r.start + i * r.step;
    const index = (t) => Math.round((t - r.start) / r.step);
    const n = this._was == null ? r.count - 1 : clamp(index(this._was), 0, r.count - 1);
    const a = clamp(this._left == null ? n - shown / 2 : index(this._left), 0, r.count - 1 - shown);
    const b = a + shown;
    this._left = time(a);
    const H = 236;
    const [left, right, top, bottom] = [28, W - 8, 14, H - 26];
    const x = (i) => left + ((i - a) / shown) * (right - left);
    this._timeAt = (px) => time(clamp(Math.round(a + ((px - left) / (right - left)) * shown), a, b));
    let most = 0;
    for (let i = a; i <= b; i += 1) most = Math.max(most, (get(r.seen, i) ?? 0) * unit, (get(ahead, i) ?? 0) * unit);
    const tick = [0.2, 0.5, 1, 2, 5, 10].find((v) => most / v <= 5) || 20;
    const high = Math.max(feet ? 3 : 1, Math.ceil((most + 1e-6) / tick) * tick);
    const y = (v) => top + ((high - v) / high) * (bottom - top);
    let s = '';
    for (let v = 0; v <= high + 1e-6; v += tick) s += `<line class="${v ? 'grid' : 'axis'}" x1="${left}" x2="${right}" y1="${y(v)}" y2="${y(v)}"/><text x="${left - 6}" y="${y(v) + 4}" text-anchor="end">${v.toFixed(tick < 1 ? 1 : 0)}</text>`;
    const edges = [time(a)];
    for (let t = Math.ceil(time(a) / 900) * 900; t < time(b); t += 900) if (t > time(a) && this._hourOf(t) === 0) { edges.push(t); s += `<line x1="${x((t - r.start) / r.step)}" x2="${x((t - r.start) / r.step)}" y1="${top}" y2="${bottom}" class="axis dash" opacity="0.6"/>`; }
    edges.push(time(b));
    for (let i = 0; i < edges.length - 1; i += 1) {
      const [p, q] = [x((edges[i] - r.start) / r.step), x((edges[i + 1] - r.start) / r.step)];
      if (q - p > 40) s += `<text x="${(p + q) / 2}" y="${bottom + 17}" text-anchor="middle">${html(this._format({ weekday: 'short', day: 'numeric' })((edges[i] + edges[i + 1]) / 2))}</text>`;
    }
    // A gap where nothing was kept.
    const curve = (list) => { let [p, open] = ['', false]; for (let i = a; i <= b; i += 1) { const v = get(list, i); if (v == null) open = false; else { p += `${open ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v * unit).toFixed(1)}`; open = true; } } return p; };
    s += `<path d="${curve(r.seen)}" fill="none" stroke="#878787" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/><path d="${curve(ahead)}" fill="none" stroke="#257de0" stroke-width="2.5" stroke-dasharray="2 4" stroke-linejoin="round" stroke-linecap="round"/>`;
    const [was, said] = [get(r.seen, n), get(ahead, n)];
    const cx = x(n);
    s += `<line class="cursor" x1="${cx}" x2="${cx}" y1="${top}" y2="${bottom}"/>`;
    for (const [v, color] of [[was, '#878787'], [said, '#257de0']]) if (v != null) s += `<circle cx="${cx}" cy="${y(v * unit)}" r="4.5" fill="${color}" stroke="var(--card-background-color, #fff)" stroke-width="1.5"/>`;
    const round = (cm) => Number((cm * unit).toFixed(1));
    const off = was != null && said != null ? Math.round((round(said) - round(was)) * 10) / 10 : null;
    const size = `${Math.abs(off ?? 0).toFixed(1)} ${feet ? 'ft' : 'm'}`;
    const words = off == null ? 'Touch the curve or move the slider.' : off ? `The forecast was ${size} too ${off > 0 ? 'high' : 'low'}.` : 'The forecast was right.';
    // How good it has been, once there is enough to tell.
    let [sum, bias, pairs, since] = [0, 0, 0, null];
    for (let i = 0; i < r.count; i += 1) { const [v, w] = [get(r.seen, i), get(ahead, i)]; if (v != null && w != null) { sum += Math.abs(w - v); bias += w - v; pairs += 1; since ??= i; } }
    const days = Math.round((pairs * r.step) / DAY);
    const before = `${lead} day${lead > 1 ? 's' : ''}`;
    const date = this._format({ month: 'short', day: 'numeric' });
    const score = pairs >= 80 ? `Over ${days} days, forecasts made ${before} ahead were off by ${this._high(sum / pairs)} on average${Math.abs(bias) > sum / 2 ? `, mostly too ${bias > 0 ? 'high' : 'low'}` : ''}.`
      : r.since ? `Forecasts have been kept here since ${date(r.since)}, so those made ${before} ahead can be compared from ${date(r.since + lead * DAY)}. After ten days this says how good they were.` : 'No forecast has been kept yet.';
    const name = this._named(d, chosen);
    const moment = `${this._format({ weekday: 'long', month: 'long', day: 'numeric' })(time(n))}, ${this._clock(time(n))}`;
    const all = (i) => { const v = r.seen[n * wide + i]; return v === 65535 ? 0 : v; };
    let peak = 0;
    for (let i = r.seen.length - 1; i >= 0; i -= 1) if (r.seen[i] !== 65535) peak = Math.max(peak, r.seen[i]);
    const along = { most: peak, peak: () => peak, level: all, title: 'Along the shore then, estimated from buoys' };
    return `<div class="row"><h3 style="margin-top:0">${html(name || 'Looking back')}</h3><button data-act="past" aria-pressed="true">Back to the forecast</button></div>
      <div class="label" style="margin:0 4px 8px">${html(moment)}</div>
      <div class="facts snug"><div><div class="label">Estimated from buoys</div><div class="value">${was == null ? '–' : this._high(was)}</div></div><div><div class="label">Forecast ${before} before</div><div class="value">${said == null ? 'Not kept' : this._high(said)}</div></div></div>
      <svg data-drag="past" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Wave height in the past, and what was forecast">${s}</svg>
      <div class="legend"><span><i style="background:#878787"></i>Estimated from buoys</span><span><i style="background:repeating-linear-gradient(90deg,#257de0 0 3px,transparent 3px 6px)"></i>Forecast ${before} before</span></div>
      ${steady(words, ['Touch the curve or move the slider.', `The forecast was ${this._high(peak)} too high.`], ['div', 'tip', 'margin-top:6px'])}
      <input class="time" type="range" min="0" max="${r.count - 1}" step="1" value="${n}" aria-label="Look back" aria-valuetext="${html(moment)}"><div class="ends label"><span>${html(date(time(0)))}</span><span>${html(date(time(r.count - 1)))}</span></div>
      <div class="choice"><span class="label">Forecast made</span>${[1, 2, 3].map((v) => `<button data-act="ahead${v}" aria-pressed="${v === lead}">${v} day${v > 1 ? 's' : ''}</button>`).join('')}<span class="label">before</span></div>
      <div class="note">${html(score)}</div>${d.shore.length ? this._shoreline(d, W, along, chosen) : ''}<div class="note">The estimates are by CDIP, Scripps Institution of Oceanography: its model with what buoys measured. Nothing is measured at the beach itself.</div>`;
  }

  // How deep and how high, written once or twice where there is room.
  _heights(d, map, { W, H, k, side, x0, y0, roof, names, ground, bars }) {
    const key = [W, H, roof, k, names.map((n) => `${n.i}${n.row}`), bars.map((b) => Math.round(b[1]))].join();
    if (this._marks?.key === key && this._marks.map === map) return this._marks.text;
    const { x, y, step, wide } = d.relief;
    const taken = names.filter((n) => n.row != null).flatMap((n) => [[n.x - n.half, ground + 12 + 27 * n.row, n.x + n.half, ground + 42 + 27 * n.row], [n.px - 3, n.py, n.px + 3, ground + 8], [Math.min(n.px, n.x) - 3, ground + 8, Math.max(n.px, n.x) + 3, ground + 16 + 27 * n.row]]);
    for (const [px, up, low] of bars) taken.push([px - 4, up - 4, px + 4, low + 4]);
    taken.push([0, 0, W, 20]);
    const [high, deep, tops, n0] = [[], [], [0, 0], 20];
    for (let i = 0; i < map.count; i += 1) {
      const v = map.height(i);
      const px = side + (x + (i % wide) * step - x0) * k;
      const py = roof + (y + Math.floor(i / wide) * step - y0) * k;
      const half = v > 0 ? 17 : 33;
      if (v > 0 && py > n0) { const s = px < W / 2 ? 0 : 1; tops[s] = Math.max(tops[s], v); }
      if (v == null || Math.abs(v) < 30 || px < half + 4 || px > W - half - 4 || py < 24 || py > H - 16) continue;
      if (taken.some(([a, b, c, e]) => px + half > a && px - half < c && py + 13 > b && py - 9 < e)) continue;
      (v > 0 ? high : deep).push([Math.abs(v), px, py]);
    }
    const best = (list) => list.reduce((a, b) => (a && a[0] >= b[0] ? a : b), null);
    // A height is only worth writing near the top of the land around it.
    const good = high.filter(([v, px]) => v > 0.72 * tops[px < W / 2 ? 0 : 1]);
    const top = best(good);
    const other = top && best(good.filter((p) => Math.abs(p[1] - top[1]) > W * 0.42));
    const most = Math.max(0, ...deep.map((p) => p[0]));
    const low = deep.filter((p) => p[0] > 0.6 * most).reduce((a, b) => (a && a[2] >= b[2] ? a : b), null);
    const unit = this._feet ? 'ft' : 'm';
    const say = ([v, px, py], text) => `<text class="halo" x="${px.toFixed(1)}" y="${(py + 4).toFixed(1)}" text-anchor="middle" font-size="11" opacity="0.9">${text(Math.round(v / 10) * 10)}</text>`;
    const text = [top, other].filter(Boolean).map((p) => say(p, (v) => `${v} ${unit}`)).join('') + (low ? say(low, (v) => `${v} ${unit} deep`) : '');
    this._marks = { key, map, text };
    return text;
  }

  // The shore as seen from the land: the sea is up, and the bars stand where the waves are.
  _shoreline(d, W, along, chosen) {
    shore = d.spots.map((spot) => spot.name).filter(Boolean);
    const [first, last] = [d.shore[0], d.shore.at(-1)];
    const turn = -Math.atan2(last[1] - first[1], last[0] - first[0]);
    const spin = ([e, n]) => [e * Math.cos(turn) - n * Math.sin(turn), -(e * Math.sin(turn) + n * Math.cos(turn))];
    const coast = d.shore.map(spin);
    const [xs, ys] = [coast.map((p) => p[0]), coast.map((p) => p[1])];
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const pad = 12;
    const k = Math.min((W - 2 * pad) / (x1 - x0), 130 / Math.max(1, y1 - y0));
    const side = (W - (x1 - x0) * k) / 2;
    // The bars keep one scale through the days, so that they grow and shrink with the waves.
    const tall = 64 / Math.max(180, along.most);
    const place = d.spots.map((spot) => { const [px, py] = spin(spot.at); return [side + (px - x0) * k, (py - y0) * k, spot]; });
    const roof = 24 - Math.min(...place.map(([, py], i) => py - along.peak(i) * tall));
    const dot = ([px, py]) => [side + (px - x0) * k, roof + (py - y0) * k];
    const shape = line(coast.map(dot));
    const ground = roof + (y1 - y0) * k;
    // Names go under the shore, on as many rows as they need.
    const rows = [];
    const label = { 'Marine Street': 'Marine St', 'La Jolla Cove': 'Cove', 'La Jolla Shores': 'Shores', 'Scripps Pier': 'Pier', 'Sumner Canyon': 'Sumner Canyon', 'Black’s Beach': 'Black’s' };
    const names = place.map(([px, py, spot], i) => ({ px, py: py + roof, spot, i })).filter((n) => n.spot.name || n.i === chosen);
    for (const n of names) {
      n.text = n.spot.name ? label[n.spot.name] || n.spot.name : '';
      const half = Math.max(n.text.length * 3.2, 14) + 3;
      n.x = clamp(n.px, half + 2, W - half - 2);
      n.row = [0, 1, 2, 3].find((r) => (rows[r] ?? -1e9) <= n.x - half);
      // Where there is no room the dot is enough, except for the chosen place.
      if (n.row == null && n.i === chosen) { n.row = 3; for (const o of names) if (o !== n && o.row === 3 && o.x + o.half > n.x - half) o.row = null; }
      n.half = half;
      if (n.row != null) rows[n.row] = n.x + half;
    }
    const H = ground + 30 + 27 * rows.length + 4;
    const color = (v) => { const f = clamp(v / 490, 0, 1); return `rgb(${[158, 202, 245].map((c, i) => Math.round(c + ([13, 71, 161][i] - c) * f)).join(',')})`; };
    const over = this._over != null && this._over < d.spots.length ? this._over : null;
    let s = `<path d="${shape}L${W} ${dot(coast.at(-1))[1]}V${H}H0V${dot(coast[0])[1]}Z" fill="#b9a777" opacity="0.2"/>`;
    const map = this._map(d, this._feet);
    if (map) s += `<path d="${map.wet}" transform="translate(${side - x0 * k} ${roof - y0 * k}) scale(${k})" fill="color-mix(in srgb, #257de0 8%, var(--ha-card-background, var(--card-background-color, #fff)))"/>`;
    // Each step up or down lays one more pale coat over the last.
    if (map) s += `<g transform="translate(${side - x0 * k} ${roof - y0 * k}) scale(${k})" fill-rule="evenodd" pointer-events="none">${map.deeps.map((p) => `<path d="${p}" fill="#1f5fc4" opacity="0.055"/>`).join('')}${map.hills.map((p) => `<path d="${p}" fill="#94682a" opacity="0.085"/>`).join('')}</g>`;
    if (map) s += `<g transform="translate(${side - x0 * k} ${roof - y0 * k}) scale(${k})" fill="none" stroke-linejoin="round" pointer-events="none"><path d="${map.floor}" stroke="#257de0" stroke-width="0.8" opacity="0.32" vector-effect="non-scaling-stroke"/><path d="${map.land}" stroke="#8a7a52" stroke-width="0.8" opacity="0.42" vector-effect="non-scaling-stroke"/></g>`;
    const wide = clamp((0.62 * (W - 2 * pad)) / d.spots.length, 2, 6);
    place.forEach(([px, py], i) => {
      const v = along.level(i);
      const h = Math.max(1, v * tall);
      const on = i === chosen || i === over;
      s += `<rect x="${(px - wide / 2).toFixed(1)}" y="${(roof + py - h).toFixed(1)}" width="${wide.toFixed(1)}" height="${h.toFixed(1)}" rx="1.5" fill="${on ? '#f47230' : color(v)}" stroke="var(--card-background-color, #fff)" stroke-width="1" paint-order="stroke"/>`;
    });
    // The Golden Gate and the harbors have no shore to draw.
    const parts = [];
    coast.forEach((p, i) => { if (!i || Math.hypot(p[0] - coast[i - 1][0], p[1] - coast[i - 1][1]) > 1000) parts.push([]); parts.at(-1).push(dot(p)); });
    s += `<path d="${parts.map(line).join('')}" fill="none" stroke="var(--secondary-text-color)" stroke-width="1.5" stroke-linejoin="round"/>`;
    for (const n of names) {
      if (n.row == null) continue;
      const ty = ground + 26 + 27 * n.row;
      s += `<path d="M${n.px} ${n.py + 3}L${n.px} ${ground + 8}L${n.x} ${ty - 11}" fill="none" stroke="var(--secondary-text-color)" opacity="0.45"/>`;
    }
    for (const n of names) {
      const ty = ground + 26 + 27 * n.row;
      s += `<circle cx="${n.px}" cy="${n.py}" r="3" fill="${n.i === chosen ? '#f47230' : 'var(--primary-text-color)'}" stroke="var(--card-background-color, #fff)" stroke-width="1.5"/>`;
      if (n.row != null) s += `<text class="halo strong" x="${n.x}" y="${ty}" text-anchor="middle">${html(n.text)}</text><text class="halo" x="${n.x}" y="${ty + 12}" text-anchor="middle">${this._high(along.level(n.i), 0)}</text>`;
    }
    if (map) s += this._heights(d, map, { W, H, k, side, x0, y0, roof, names, ground, bars: place.map(([px, py], i) => [px, roof + py - along.peak(i) * tall, roof + py]) });
    const bearing = (Math.atan2(last[0] - first[0], last[1] - first[1]) / RAD + 360) % 360;
    const far = compass(bearing);
    const near = compass(bearing + 180);
    const cap = (v) => v[0].toUpperCase() + v.slice(1);
    s += `<text x="8" y="14">← ${cap(near)}</text><text x="${W / 2}" y="14" text-anchor="middle">Open sea</text><text x="${W - 8}" y="14" text-anchor="end">${cap(far)} →</text>`;
    this._nearest = (px) => place.reduce((best, p, i) => (Math.abs(p[0] - px) < Math.abs(place[best][0] - px) ? i : best), 0);
    const curve = this._looking ? 'curve' : 'forecast';
    const idle = `Seen from the land. Tap a place for its ${curve}.`;
    if (this._wordy?.d !== d || this._wordy.feet !== this._feet) this._wordy = { d, feet: this._feet, i: d.spots.reduce((best, _, i) => (this._named(d, i).length > this._named(d, best).length ? i : best), 0) };
    const said = (i, v) => `${cap(this._named(d, i))}: ${this._high(v)}. Tap for its ${curve}.`;
    const tip = over == null ? idle : said(over, along.level(over));
    return `${steady(along.title, along.long ? [along.long] : [], ['h3', '', ''])}<svg data-drag="shore" tabindex="0" viewBox="0 0 ${W} ${H.toFixed(1)}" height="${H.toFixed(1)}" style="border-radius:12px;background:color-mix(in srgb, #257de0 8%, transparent);cursor:pointer" role="img" aria-label="Wave height along the shore. The arrow keys choose a place.">${s}</svg>${steady(tip, [idle, said(this._wordy.i, along.most)], ['div', 'tip', 'margin-top:6px'])}`;
  }

  getCardSize() { return 11; }
}

for (const [type, element, name, description] of [
  ['earth-universe-tide-card', TideCard, 'Earth & Universe: Tides', 'The tide curve for the station nearest home'],
  ['earth-universe-current-card', CurrentCard, 'Earth & Universe: Tidal current', 'Flood, ebb and slack water at the nearest station'],
  ['earth-universe-sky-card', SkyCard, 'Earth & Universe: Night sky', 'Tonight’s Moon and planets, and what is coming up'],
  ['earth-universe-burn-card', BurnCard, 'Earth & Universe: Time to sunburn', 'How long each skin type can be in today’s sun'],
  ['earth-universe-wave-card', WaveCard, 'Earth & Universe: Waves', 'What the waves are and will be, along the shore in California'],
  ['earth-universe-sun-card', SunCard, 'Earth & Universe: Sunlight', 'UV through the day and daylight through the year'],
]) {
  if (!customElements.get(type)) customElements.define(type, element);
  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === type)) window.customCards.push({ type, name, description, preview: true, documentationURL: 'https://github.com/FortranFour/earth-universe' });
}
