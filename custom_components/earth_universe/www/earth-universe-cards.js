// Earth & Universe: the tide, current, sky, sunlight and sunburn cards. Everything they draw is
// worked out by the integration on this server; the cards load nothing else.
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
  .big { font-size: 34px; line-height: 40px; font-weight: 500; margin: 0 4px; }
  .skin { margin: 14px 4px 0; }
  .skin input { -webkit-appearance: none; appearance: none; display: block; width: 100%; height: 44px; margin: 0; border-radius: 10px; cursor: pointer; border: 1px solid var(--divider-color); box-sizing: border-box; padding: 0; }
  .skin input::-webkit-slider-thumb { -webkit-appearance: none; width: calc(100% / 6); height: 42px; border-radius: 9px; border: 3px solid #fff; background: transparent; box-shadow: 0 0 0 2px #257de0, inset 0 0 0 1px rgba(0,0,0,.35); }
  .skin input::-moz-range-thumb { width: calc(100% / 6 - 6px); height: 36px; border-radius: 9px; border: 3px solid #fff; background: transparent; box-shadow: 0 0 0 2px #257de0, inset 0 0 0 1px rgba(0,0,0,.35); }
  .types { display: grid; grid-template-columns: repeat(6, 1fr); text-align: center; font-size: 12px; line-height: 20px; color: var(--secondary-text-color); }
  .types b { color: var(--primary-text-color); font-weight: 500; }
`;

const COMPASS = { name: 'compass', default: true, selector: { boolean: {} } };
const PLACE = { name: 'place', selector: { config_entry: { integration: 'earth_universe' } } };
const SUMMARY = { name: 'summary', selector: { boolean: {} } };
const LABELS = { title: 'Title (leave empty for none)', summary: 'Summary at the top', place: 'Place (home if empty)', events: 'How many coming events', compass: 'Turn the sky with the phone’s compass' };
const computeLabel = (s) => LABELS[s.name] || s.name;

class EarthCard extends HTMLElement {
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
        if (event.pointerType !== 'mouse') this._fade = setTimeout(() => this._drag(null), 5000);
        else if (event.type === 'pointerleave') this._drag(null);
      };
      this._body.addEventListener('pointerdown', touch);
      this._body.addEventListener('pointermove', touch);
      for (const name of ['pointerup', 'pointercancel', 'pointerleave']) this._body.addEventListener(name, leave);
      this._body.addEventListener('input', (event) => { this._skin = Number(event.target.value); this._draw(); });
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

  _summary(d, now) {
    const near = d.turns.find((t) => Math.abs(t[0] - now) < 1200);
    const ahead = d.turns.filter((t) => t[0] > now && t !== near);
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

  _paint(d, W, now) {
    const feet = this._hass?.config?.unit_system?.length !== 'km';
    const unit = feet ? 3.28084 : 1;
    const h = d.heights;
    const height = (t) => {
      const x = clamp((t - d.start) / d.step, 0, h.length - 1);
      const i = Math.min(h.length - 2, Math.floor(x));
      const f = x - i;
      const [p1, p2] = [h[i], h[i + 1]];
      const p0 = i ? h[i - 1] : 2 * p1 - p2;
      const p3 = i + 2 < h.length ? h[i + 2] : 2 * p2 - p1;
      return p1 + 0.5 * f * (p2 - p0 + f * (2 * p0 - 5 * p1 + 4 * p2 - p3 + f * (3 * (p1 - p2) + p3 - p0)));
    };
    const percent = (t) => {
      const i = d.turns.findIndex((q) => q[0] > t);
      if (i < 1) return null;
      const [a, b] = [d.turns[i - 1], d.turns[i]];
      const [lo, hi] = [Math.min(a[1], b[1]), Math.max(a[1], b[1])];
      return hi > lo ? Math.round(clamp((height(t) - lo) / (hi - lo), 0, 1) * 100) : null;
    };
    const H = 250;
    const week = this._open === 'week';
    const [t0, t1] = [now - 6 * HOUR, now + (week ? 162 : 30) * HOUR];
    const [left, right, top, bottom] = [30, W - 8, 58, H - 40];
    const x = (t) => left + ((t - t0) / (t1 - t0)) * (right - left);
    const shown = d.turns.filter((t) => t[0] > t0 && t[0] < t1);
    const values = [...shown.map((t) => t[1]), height(t0), height(t1)].map((v) => v * unit);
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
    if (week) for (const [t, v] of pools) if (t < t1) s += `<circle cx="${x(t)}" cy="${y(v * unit)}" r="5" fill="#00a888" stroke="var(--card-background-color, #fff)" stroke-width="2"/>`;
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
    let tip = `Predicted tide, ${html(d.station)}. Touch the curve for any time.`;
    if (this._at) {
      const px = clamp(this._at.x, left, right);
      const t = t0 + ((px - left) / (right - left)) * (t1 - t0);
      const part = percent(t);
      s += `<line class="cursor" x1="${px}" x2="${px}" y1="${top - 6}" y2="${bottom}"/><circle cx="${px}" cy="${y(height(t) * unit)}" r="4" fill="var(--primary-text-color)"/>`;
      tip = html(`${this._format({ weekday: 'long' })(t)} ${this._clock(t)}: ${this._length(height(t))}${part === null ? '' : `, ${part}% max`}`);
    }
    const pool = pools.length ? `<div class="note">Next very low tide in daylight: ${html(`${this._format({ weekday: 'short', month: 'short', day: 'numeric' })(pools[0][0])}, ${this._clock(pools[0][0])}`)}, ${this._length(pools[0][1])}.</div>` : '';
    const next = d.turns.find((t) => t[0] > now);
    const rising = next ? next[2] : height(now + 60) > height(now);
    const minutes = next ? Math.round((next[0] - now) / 60) : 0;
    const lift = d.pressure_lift;
    const pressure = lift != null && Math.abs(lift) >= 0.03
      ? `<div class="note">${lift > 0 ? 'Low' : 'High'} air pressure may be ${lift > 0 ? 'raising' : 'lowering'} the sea by about ${this._length(Math.abs(lift))}.</div>` : '';
    return `<div class="facts"><div><div class="label">Now, ${rising ? 'rising' : 'falling'}</div><div class="value">${this._length(height(now))} ${rising ? '↑' : '↓'}</div></div>
      ${next ? `<div><div class="label">${next[2] ? 'High' : 'Low'} tide in ${Math.floor(minutes / 60)}h ${minutes % 60}m</div><div class="value">${html(this._clock(next[0]))}, ${this._length(next[1])}</div></div>` : ''}</div>
      <svg data-drag="tide" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Tide curve">${s}</svg><div class="tip">${tip}</div><div class="row"><div>${pool}</div><button data-act="week" aria-pressed="${week}">Week</button></div>${week && pools.some((p) => p[0] < t1) ? '<div class="legend"><span><i style="background:#00a888;width:9px;height:9px;border-radius:50%"></i>Very low, in daylight</span></div>' : ''}${pressure}${d.free ? '' : '<div class="note">This station’s data is for non-commercial use (TICON-4, CC BY-NC 4.0).</div>'}`;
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
      <div class="legend"><span><i style="background:${FLOW.flood}"></i>Flood, coming in</span><span><i style="background:${FLOW.ebb}"></i>Ebb, going out</span></div><div class="tip">${html(tip)}</div>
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
    if (chart !== 'turn' && chart !== 'dial') { super._drag(chart, x, held, more); return; }
    if (!held || !this._data) return;
    const spin = Math.atan2(more.fx - 0.5, 0.5 - more.fy) / RAD;
    if (more.down) { this._grab = { fx: more.fx, spin, from: this._facing(), moved: false }; return; }
    const g = this._grab;
    if (!g) return;
    const by = chart === 'turn' ? (g.fx - more.fx) * VIEW : ((((g.spin - spin) % 360) + 540) % 360) - 180;
    if (!g.moved && Math.abs(by) < 3) return;
    g.moved = true;
    this._turn(g.from + by);
  }

  // A tap on the dial turns to that side; a tap on the sky lets an iPhone ask about its compass.
  _tap(chart) {
    if (!this._grab || this._grab.moved) return;
    if (chart === 'dial') this._turn(Math.round((this._facing() + this._grab.spin) / 45) * 45);
    else if (chart === 'turn' && this._follow === 'ask') this._startCompass(true);
  }

  _key(event) {
    if (!event.target.matches?.('svg[data-drag=dial]')) return false;
    const by = { ArrowRight: 15, ArrowUp: 15, ArrowLeft: -15, ArrowDown: -15 }[event.key];
    if (!by) return false;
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
    if (this._follow === 'ask') return 'Tap the sky to follow your phone’s compass, or drag it to turn.';
    if (this._follow === 'lost') return 'Nothing from your phone’s compass yet. Tap Compass to try again, or drag the sky to turn it.';
    if (this._follow === 'denied') return 'Your phone did not allow its compass. To be asked again, close this page or app fully, open it and tap the sky.';
    const phone = touching() && Math.min(window.screen.width, window.screen.height) < 500;
    return `Drag the sky or the dial to turn.${phone && !window.isSecureContext && this._config.compass !== false ? ' Your phone’s compass needs an https address.' : ''}`;
  }

  async _startCompass(tapped) {
    this._stopCompass();
    if (!this._mayFollow()) { this._follow = 'none'; return; }
    const started = this._started = {};
    // An iPhone lets a page ask only when it is tapped.
    if (typeof window.DeviceOrientationEvent.requestPermission === 'function') {
      let answer = 'later';
      try { answer = await window.DeviceOrientationEvent.requestPermission(); } catch { /* Not without a tap. */ }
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
    for (const [name, ra, dec, mag] of st.list) {
      const hour = (sidereal - ra) * RAD;
      const [la, de] = [st.latitude * RAD, dec * RAD];
      const alt = Math.asin(Math.sin(la) * Math.sin(de) + Math.cos(la) * Math.cos(de) * Math.cos(hour)) / RAD;
      if (alt < 1) continue;
      const az = (Math.atan2(-Math.cos(de) * Math.sin(hour), Math.sin(de) * Math.cos(la) - Math.cos(de) * Math.sin(la) * Math.cos(hour)) / RAD + 360) % 360;
      s += `<circle cx="${px(az).toFixed(1)}" cy="${py(alt).toFixed(1)}" r="${clamp(2.1 - mag * 0.5, 0.7, 2.6).toFixed(1)}" fill="#fff" opacity="0.85"><title>${html(name)}</title></circle>`;
    }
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
    }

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
    const tip = `${this._clock(at)}: ${list.length ? `${list.join(', ')} up` : 'no planets up'}${cloudAt ? `, ${Math.round(cloudAt[1])}% cloud cover` : ''}`;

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
      <div><div class="value">Facing ${compass(facing)}</div><div class="label">${html([this._compassWords(), hidden.length ? `Behind you: ${listed(hidden)}.` : ''].filter(Boolean).join(' '))}</div></div>
      ${this._canFollow() ? `<button data-act="compass" aria-pressed="${this._follow === 'on'}">Compass</button>` : ''}</div>`;
    return `${facts}<svg class="night" data-drag="turn" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="The sky at ${html(this._clock(at))}, facing ${compass(facing)}">${s}</svg>${compassRow}
      <svg data-drag="when" viewBox="0 0 ${W} ${TH}" height="${TH}" role="img" aria-label="When the Moon and planets are up" style="margin-top:6px">${g}</svg>
      <div class="tip">${html(tip)}${this._at ? '' : '. Slide along the bars for another time.'}</div>${moon}${events ? `<h3>Coming up</h3><ul>${events}</ul>` : ''}${nextEclipse}`;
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
      schema: [{ name: 'title', selector: { text: {} } }, SUMMARY, { name: 'events', default: 6, selector: { number: { min: 0, max: 20, mode: 'box' } } }, COMPASS, PLACE],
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
    const title = up ? `UV is ${band(uv).toLowerCase()} now` : sunset && now > sunset ? 'The Sun has set' : 'The Sun is not up';
    return [up ? 'mdi:white-balance-sunny' : 'mdi:weather-sunset', title,
      left ? `Protect your skin ${strong[0] > now ? `from ${this._clock(strong[0])} ` : ''}until ${this._clock(strong.at(-1))}.` : up ? 'The UV stays low for the rest of the day.' : '',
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
    let tip = 'UV index today. Touch the curve for any time.';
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
    let yearTip = 'Daylight through the year, starting today. Touch for any date.';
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
      ${clouds ? '<div class="legend"><span><i style="background:#d28e05"></i>Clear sky</span><span><i style="background:#257de0"></i>With forecast clouds</span></div>' : ''}<div class="tip">${html(tip)}</div>
      <h3>Daylight: ${html(this._clock(q.sunrise))} to ${html(this._clock(q.sunset))}${q.length ? `, ${long(q.length)}` : ''}</h3>
      <div class="note" style="margin:0 4px 6px">${html([q.civil_start && q.civil_end ? `First light ${this._clock(q.civil_start)}, last light ${this._clock(q.civil_end)}` : '', `Sun highest ${this._clock(q.noon)}`, q.change == null ? '' : Math.abs(q.change) < 30 ? 'Same length as yesterday' : `${Math.round(Math.abs(q.change) / 60)} min ${q.change > 0 ? 'longer' : 'shorter'} than yesterday`].filter(Boolean).join('. '))}.</div>
      <svg data-drag="year" viewBox="0 0 ${W} ${YH}" height="${YH}" role="img" aria-label="Sunrise and sunset through the year">${g}</svg><div class="legend"><span><i style="background:#f2c14e"></i>Sun up</span><span><i style="background:#b58b8b"></i>Bright twilight</span><span><i style="background:#4d6d94"></i>Faint twilight</span><span><i style="background:#1d3a5c"></i>Dark</span></div><div class="tip">${html(yearTip)}</div>`;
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
    return `<div class="row"><div><div class="label" style="margin:0 4px">Type ${name}, in the sun from ${html(this._clock(start))}</div>
      <div class="big" aria-live="polite">${time == null ? 'Not before sunset' : span(time)}</div>
      <div class="label" style="margin:0 4px">${time == null ? 'The UV is too weak for the rest of the day' : `Enough UV to redden the skin by ${html(this._clock(start + time))}. It shows hours later.`}</div></div>
      ${this._start == null ? '' : `<button data-act="now">${up ? 'Now' : 'Reset'}</button>`}</div>
      <div class="skin"><input type="range" min="1" max="6" step="1" value="${skin}" aria-label="Skin type" aria-valuetext="Type ${name}: ${words}" style="background:linear-gradient(to right,${tones}) border-box">
      <div class="types">${SKIN.map(([n], i) => (i + 1 === skin ? `<b>${n}</b>` : `<span>${n}</span>`)).join('')}</div></div>
      <div class="tip" style="margin-bottom:10px">${words}. Slide to change.</div>
      <svg data-drag="start" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Time to sunburn for each skin type">${s}</svg>
      <div class="tip">Drag across the chart to start at another time.</div>
      <div class="note">${clouds ? 'Uses the cloud forecast.' : 'For a clear sky.'} A rough estimate for skin without sunscreen, not medical advice. People of one type differ, water, sand and snow shorten the time, and UV harms every skin type before it shows.</div>`;
  }

  getCardSize() { return 9; }
}

for (const [type, element, name, description] of [
  ['earth-universe-tide-card', TideCard, 'Earth & Universe: Tides', 'The tide curve for the station nearest home'],
  ['earth-universe-current-card', CurrentCard, 'Earth & Universe: Tidal current', 'Flood, ebb and slack water at the nearest station'],
  ['earth-universe-sky-card', SkyCard, 'Earth & Universe: Night sky', 'Tonight’s Moon and planets, and what is coming up'],
  ['earth-universe-burn-card', BurnCard, 'Earth & Universe: Time to sunburn', 'How long each skin type can be in today’s sun'],
  ['earth-universe-sun-card', SunCard, 'Earth & Universe: Sunlight', 'UV through the day and daylight through the year'],
]) {
  if (!customElements.get(type)) customElements.define(type, element);
  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === type)) window.customCards.push({ type, name, description, preview: true, documentationURL: 'https://github.com/FortranFour/earth-universe' });
}
