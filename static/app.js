/* OSINT//FR — client PWA (aucune dépendance) */
'use strict';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

/** Construit un élément sans jamais injecter de HTML (protection XSS). */
function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'text') el.textContent = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'dataset') Object.assign(el.dataset, v);
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

const SAFE_URL = /^(https?:|tel:|mailto:)/i;
const store = {
  get(k, d) { try { const v = localStorage.getItem('osintfr.' + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem('osintfr.' + k, JSON.stringify(v)); } catch { /* quota */ } },
};

const KINDS = [
  ['auto', 'AUTO'], ['username', 'PSEUDO'], ['email', 'E-MAIL'], ['phone', 'TÉL'],
  ['company', 'ENTREPRISE'], ['siren', 'SIREN'], ['person', 'PERSONNE'],
  ['address', 'ADRESSE'], ['domain', 'DOMAINE'], ['ip', 'IP'],
];
const KIND_LABEL = Object.fromEntries(KINDS);
const MODULE_LABEL = {
  username: 'PSEUDO', email: 'E-MAIL', phone: 'TÉL', company: 'SIRENE', siren: 'SIRENE', person: 'PERSONNE',
  address: 'ADRESSE', domain: 'DOMAINE', ip: 'IP', bodacc: 'BODACC', dorks: 'DORKS', core: 'CORE',
};

const DEPARTEMENTS = [
  '01 Ain', '02 Aisne', '03 Allier', '04 Alpes-de-Haute-Provence', '05 Hautes-Alpes', '06 Alpes-Maritimes', '07 Ardèche', '08 Ardennes', '09 Ariège',
  '10 Aube', '11 Aude', '12 Aveyron', '13 Bouches-du-Rhône', '14 Calvados', '15 Cantal', '16 Charente', '17 Charente-Maritime', '18 Cher', '19 Corrèze',
  '2A Corse-du-Sud', '2B Haute-Corse', '21 Côte-d\'Or', '22 Côtes-d\'Armor', '23 Creuse', '24 Dordogne', '25 Doubs', '26 Drôme', '27 Eure', '28 Eure-et-Loir',
  '29 Finistère', '30 Gard', '31 Haute-Garonne', '32 Gers', '33 Gironde', '34 Hérault', '35 Ille-et-Vilaine', '36 Indre', '37 Indre-et-Loire', '38 Isère',
  '39 Jura', '40 Landes', '41 Loir-et-Cher', '42 Loire', '43 Haute-Loire', '44 Loire-Atlantique', '45 Loiret', '46 Lot', '47 Lot-et-Garonne', '48 Lozère',
  '49 Maine-et-Loire', '50 Manche', '51 Marne', '52 Haute-Marne', '53 Mayenne', '54 Meurthe-et-Moselle', '55 Meuse', '56 Morbihan', '57 Moselle', '58 Nièvre',
  '59 Nord', '60 Oise', '61 Orne', '62 Pas-de-Calais', '63 Puy-de-Dôme', '64 Pyrénées-Atlantiques', '65 Hautes-Pyrénées', '66 Pyrénées-Orientales', '67 Bas-Rhin',
  '68 Haut-Rhin', '69 Rhône', '70 Haute-Saône', '71 Saône-et-Loire', '72 Sarthe', '73 Savoie', '74 Haute-Savoie', '75 Paris', '76 Seine-Maritime',
  '77 Seine-et-Marne', '78 Yvelines', '79 Deux-Sèvres', '80 Somme', '81 Tarn', '82 Tarn-et-Garonne', '83 Var', '84 Vaucluse', '85 Vendée', '86 Vienne',
  '87 Haute-Vienne', '88 Vosges', '89 Yonne', '90 Territoire de Belfort', '91 Essonne', '92 Hauts-de-Seine', '93 Seine-Saint-Denis', '94 Val-de-Marne',
  '95 Val-d\'Oise', '971 Guadeloupe', '972 Martinique', '973 Guyane', '974 La Réunion', '976 Mayotte',
];

const state = {
  kind: 'auto',
  detected: null,
  running: null,          // AbortController
  current: null,          // {q, kind, events: []}
  trail: [],              // [{q, kind, label}]
  cache: new Map(),       // clé -> events
  status: null,
  mode: 'server',         // 'server' (API Python) ou 'static' (moteur autonome)
  settings: Object.assign({ scope: 'fr+top', timeout: 8, dep: '', matrix: true, scan: true, wake: true }, store.get('settings', {})),
  history: store.get('history', []),
  dossier: store.get('dossier', []),
  wakeLock: null,
  t0: 0,
  timer: null,
};

/* ------------------------------------------------------------- utilitaires */

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove('show'), 1800);
}

async function copy(text) {
  try { await navigator.clipboard.writeText(text); toast('Copié ✓'); }
  catch { toast('Copie impossible'); }
}

function hhmmss(d = new Date()) { return d.toTimeString().slice(0, 8); }

async function api(path, opts = {}) {
  const r = await fetch(path, { credentials: 'same-origin', ...opts, headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) } });
  if (r.status === 401) { showLogin(); throw new Error('401'); }
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return r.json();
}

/* ------------------------------------------------------------- connexion */

function showLogin(msg) {
  $('#app').hidden = true;
  $('#login').hidden = false;
  $('#login-error').textContent = msg || '';
  setTimeout(() => $('#login-token').focus(), 50);
}

async function login(token) {
  const r = await fetch('api/login', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token }) });
  return r.ok;
}

async function boot() {
  if (!boot.once) {
    applySettings();
    startClock();
    Matrix.init();
    boot.once = true;
  }

  // Jeton passé par le QR code : /#t=XXXX
  const m = location.hash.match(/[#&]t=([^&]+)/);
  if (m) {
    history.replaceState(null, '', location.pathname);
    await login(decodeURIComponent(m[1]));
  }
  try {
    const r = await fetch('api/status', { credentials: 'same-origin' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    state.status = await r.json();
    state.mode = 'server';
    setNet(true);
  } catch {
    // Pas de serveur (GitHub Pages, fichier statique…) : moteur autonome dans le navigateur
    if (window.OsintEngine) {
      state.mode = 'static';
      state.status = { version: OsintEngine.version, authorized: true, scopes: null };
      setNet(navigator.onLine);
      startApp();
      return;
    }
    setNet(false);
    showLogin('Serveur injoignable');
    return;
  }
  if (!state.status.authorized) { showLogin(); return; }
  startApp();
}

function startApp() {
  $('#login').hidden = true;
  $('#app').hidden = false;
  document.body.classList.toggle('mode-static', state.mode === 'static');
  $('#mode-note').hidden = state.mode !== 'static';
  $('#hits-src').textContent = state.mode === 'static' ? 'vérification directe · comptes confirmés' : 'maigret · comptes trouvés';
  fillSettings();
  renderChips();
  renderHistory();
  renderDossier();
  $('#about-version').textContent = 'v' + (state.status?.version || '?');
  if (!startApp.done) {
    bindUI();
    startApp.done = true;
  }
  setTimeout(() => $('#q').focus(), 100);
}

/* ------------------------------------------------------------- en-tête */

function startClock() {
  const tick = () => { $('#clock').textContent = hhmmss().slice(0, 5); };
  tick();
  setInterval(tick, 10000);
}

function setNet(ok, busy) {
  const dot = $('#net-dot');
  dot.className = 'dot ' + (busy ? 'busy' : ok ? 'on' : 'off');
  $('#net-label').textContent = busy ? 'SCAN' : !ok ? 'HORS LIGNE' : state.mode === 'static' ? 'AUTONOME' : 'EN LIGNE';
}
window.addEventListener('online', () => setNet(true));
window.addEventListener('offline', () => setNet(false));

/* ------------------------------------------------------------- types / chips */

function renderChips() {
  const wrap = $('#chips');
  wrap.replaceChildren();
  for (const [k, label] of KINDS) {
    const active = state.kind === k;
    const chip = h('button', { class: 'chip' + (active ? ' active' : ''), type: 'button', role: 'radio', 'aria-checked': String(active), onclick: () => { state.kind = k; renderChips(); } });
    chip.append(label);
    if (k === 'auto' && state.detected) chip.append(' → ', h('span', { class: 'det', text: KIND_LABEL[state.detected] || state.detected }));
    wrap.append(chip);
  }
}

let detectTimer = null;
function onInput() {
  const q = $('#q').value.trim();
  $('#btn-clear').hidden = !q;
  clearTimeout(detectTimer);
  if (!q) { state.detected = null; renderChips(); return; }
  detectTimer = setTimeout(async () => {
    try {
      const d = state.mode === 'static' ? OsintEngine.detect(q) : await api('api/detect?q=' + encodeURIComponent(q));
      if ($('#q').value.trim() === q) { state.detected = d.type; renderChips(); }
    } catch { /* ignore */ }
  }, 180);
}

/* ------------------------------------------------------------- recherche */

function cacheKey(q, kind) { return kind + '|' + q.toLowerCase(); }

function resetResults() {
  $('#welcome').hidden = true;
  $('#run-head').hidden = false;
  $('#progress').hidden = true;
  $('#progress-fill').style.width = '0%';
  $('#log').replaceChildren();
  $('#log-count').textContent = '0';
  $('#log-box').hidden = false;
  $('#hits').hidden = true;
  $('#hits-list').replaceChildren();
  $('#cards').replaceChildren();
}

function setRunning(on) {
  $('#btn-run').textContent = on ? '···' : 'RUN';
  $('#btn-run').classList.toggle('busy', on);
  $('#btn-stop').hidden = !on;
  setNet(true, on);
  clearInterval(state.timer);
  if (on) {
    state.t0 = performance.now();
    state.timer = setInterval(() => { $('#run-time').textContent = ((performance.now() - state.t0) / 1000).toFixed(0) + ' s'; }, 500);
    if (state.settings.wake) requestWake();
  } else {
    releaseWake();
  }
}

async function requestWake() {
  try { if ('wakeLock' in navigator) state.wakeLock = await navigator.wakeLock.request('screen'); } catch { /* non supporté */ }
}
function releaseWake() { try { state.wakeLock?.release(); } catch { /* */ } state.wakeLock = null; }

function pushTrail(q, kind) {
  const idx = state.trail.findIndex(t => t.q.toLowerCase() === q.toLowerCase() && t.kind === kind);
  if (idx >= 0) state.trail = state.trail.slice(0, idx + 1);
  else state.trail.push({ q, kind });
  if (state.trail.length > 12) state.trail = state.trail.slice(-12);
  renderTrail();
}

function renderTrail() {
  const nav = $('#trail');
  nav.replaceChildren();
  nav.hidden = state.trail.length < 2;
  state.trail.forEach((t, i) => {
    if (i) nav.append(h('span', { class: 'sep', text: '›' }));
    const cur = state.current && cacheKey(state.current.q, state.current.kind) === cacheKey(t.q, t.kind);
    nav.append(h('button', { type: 'button', class: cur ? 'cur' : '', title: t.q, onclick: () => search(t.q, t.kind, { fromTrail: true }) }, t.q));
  });
  nav.scrollLeft = nav.scrollWidth;
}

async function search(q, kind = state.kind, { fromTrail = false, force = false } = {}) {
  q = (q || '').trim();
  if (!q) return;
  if (state.running) state.running.abort();
  showView('search');
  $('#q').value = q;
  $('#btn-clear').hidden = false;
  $('#q').blur();

  const key = cacheKey(q, kind);
  resetResults();
  $('#run-query').textContent = q;
  $('#run-kind').textContent = KIND_LABEL[kind] || kind;
  pushTrail(q, kind);

  // Résultats déjà en mémoire (navigation dans la piste) : affichage instantané
  if (!force && state.cache.has(key)) {
    state.current = { q, kind, events: state.cache.get(key) };
    for (const ev of state.current.events) handleEvent(ev, true);
    renderTrail();
    return;
  }

  state.current = { q, kind, events: [] };
  const ctrl = new AbortController();
  state.running = ctrl;
  setRunning(true);

  const params = new URLSearchParams({ q, type: kind, scope: state.settings.scope, timeout: state.settings.timeout, dep: state.settings.dep });
  let gotDone = false;
  if (state.mode === 'static') {
    const onEv = ev => {
      if (state.running !== ctrl) return; // recherche annulée ou remplacée
      state.current.events.push(ev);
      handleEvent(ev, false);
      if (ev.type === 'done') gotDone = true;
    };
    ctrl.signal.addEventListener('abort', () => logLine({ module: 'core', level: 'warn', msg: 'scan interrompu' }));
    try { await OsintEngine.run(q, kind === 'auto' ? null : kind, { dep: state.settings.dep }, onEv); }
    catch (e) { logLine({ module: 'core', level: 'err', msg: e.message }); }
    finally {
      if (state.running === ctrl) { state.running = null; setRunning(false); }
      if (gotDone) state.cache.set(key, state.current.events);
      addHistory(q, kind, state.current.events);
      if (!fromTrail) renderTrail();
    }
    return;
  }
  try {
    const resp = await fetch('api/search?' + params, { credentials: 'same-origin', signal: ctrl.signal, headers: { Accept: 'text/event-stream' } });
    if (resp.status === 401) { showLogin(); return; }
    if (!resp.ok || !resp.body) throw new Error('HTTP ' + resp.status);
    const reader = resp.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf('\n\n')) >= 0) {
        const chunk = buf.slice(0, i);
        buf = buf.slice(i + 2);
        for (const line of chunk.split('\n')) {
          if (!line.startsWith('data: ')) continue;
          let ev;
          try { ev = JSON.parse(line.slice(6)); } catch { continue; }
          state.current.events.push(ev);
          handleEvent(ev, false);
          if (ev.type === 'done') gotDone = true;
        }
      }
    }
  } catch (e) {
    if (e.name === 'AbortError') logLine({ module: 'core', level: 'warn', msg: 'scan interrompu' });
    else logLine({ module: 'core', level: 'err', msg: 'connexion perdue : ' + e.message });
  } finally {
    if (state.running === ctrl) { state.running = null; setRunning(false); }
    if (gotDone) state.cache.set(key, state.current.events);
    addHistory(q, kind, state.current.events);
    if (!fromTrail) renderTrail();
  }
}

function handleEvent(ev, replay) {
  switch (ev.type) {
    case 'start':
      $('#run-kind').textContent = KIND_LABEL[ev.kind] || ev.kind_label || ev.kind;
      state.primary = PRIMARY_MODULE[ev.kind] || ev.kind;
      state.detected = ev.detected;
      renderChips();
      break;
    case 'log': logLine(ev); break;
    case 'card': insertRanked(renderCard(ev), ev); break;
    case 'progress': updateProgress(ev); break;
    case 'hit': addHit(ev); break;
    case 'done':
      $('#run-time').textContent = (ev.elapsed ?? 0) + ' s';
      if (!replay) toast('Terminé · ' + $$('#cards .card').length + ' carte(s)');
      break;
  }
}

const PRIMARY_MODULE = { siren: 'company' };

/** Cartes du module principal en haut, dorks en bas ; ordre d'arrivée conservé sinon. */
function insertRanked(el, c) {
  const rank = c.module === 'dorks' ? 3 : c.module === state.primary ? 0 : c.module === 'bodacc' ? 1 : 2;
  el.dataset.rank = rank;
  const wrap = $('#cards');
  const after = [...wrap.children].find(x => +x.dataset.rank > rank);
  if (after) wrap.insertBefore(el, after); else wrap.append(el);
}

function logLine(ev) {
  const ol = $('#log');
  ol.append(h('li', {}, h('span', { class: 't', text: '[' + hhmmss() + '] ' }), h('span', { class: 'm', text: (MODULE_LABEL[ev.module] || ev.module || '') + ' ' }), h('span', { class: ev.level || 'info', text: ev.msg })));
  $('#log-count').textContent = String(ol.children.length);
  ol.scrollTop = ol.scrollHeight;
}

function updateProgress(ev) {
  $('#progress').hidden = false;
  const pct = ev.total ? Math.min(100, Math.round((ev.done / ev.total) * 100)) : 0;
  $('#progress-fill').style.width = pct + '%';
  const mod = MODULE_LABEL[ev.module] || ev.module;
  $('#progress-text').replaceChildren(
    h('span', { text: `${mod} ${ev.done}/${ev.total} (${pct}%)` }),
    h('span', { text: `${ev.found || 0} trouvé(s)` }),
  );
}

function addHit(ev) {
  $('#hits').hidden = false;
  const url = SAFE_URL.test(ev.url || '') ? ev.url : null;
  $('#hits-list').prepend(h('li', {}, h('span', { class: 'site', text: ev.site }), url ? h('a', { href: url, target: '_blank', rel: 'noopener noreferrer', text: url.replace(/^https?:\/\//, '') }) : ''));
}

/* ------------------------------------------------------------- cartes */

function linkEl(l, cls = 'lnk') {
  if (!l || !SAFE_URL.test(l.url || '')) return null;
  return h('a', { class: cls, href: l.url, target: l.url.startsWith('http') ? '_blank' : null, rel: 'noopener noreferrer', text: l.label });
}

function pivotEl(p) {
  return h('button', { class: 'pivot', type: 'button', title: (KIND_LABEL[p.type] || p.type) + ' : ' + p.value, onclick: () => search(p.value, p.type) }, p.label || p.value);
}

function cardToText(c) {
  const lines = [`## ${c.title}`, c.subtitle ? `_${c.subtitle}_` : '', `Source : ${c.source}`];
  for (const [k, v] of c.fields || []) lines.push(`- **${k}** : ${v}`);
  for (const it of c.items || []) lines.push(`- ${it.label}${it.value ? ' — ' + it.value : ''}${it.links ? ' ' + it.links.map(l => l.url).join(' ') : ''}`);
  if (c.text) lines.push(c.text);
  for (const l of c.links || []) lines.push(`- [${l.label}](${l.url})`);
  return lines.filter(Boolean).join('\n');
}

function cardId(c) { return (c.module + '|' + c.title + '|' + (c.subtitle || '')).toLowerCase(); }

function renderCard(c, { inDossier = false } = {}) {
  const pinned = state.dossier.some(d => cardId(d) === cardId(c));
  const lvl = c.level || 'info';
  const badgeCls = { ok: 'badge-ok', warn: 'badge-warn', err: 'badge-err', dim: 'badge-dim' }[lvl] || '';
  const pinBtn = h('button', { type: 'button', class: pinned ? 'on' : '', title: 'Épingler au dossier', 'aria-label': 'Épingler', text: '📌' });
  pinBtn.addEventListener('click', () => { togglePin(c); pinBtn.classList.toggle('on'); });

  const el = h('article', { class: `card lv-${lvl}` + ((c.items && c.items.length > 6) || c.module === 'dorks' ? ' wide' : '') },
    h('div', { class: 'card-head' },
      h('span', { class: 'badge ' + badgeCls, text: MODULE_LABEL[c.module] || c.module }),
      h('span', { class: 'src', text: c.source }),
      h('span', { class: 'card-actions' },
        h('button', { type: 'button', title: 'Copier', 'aria-label': 'Copier', text: '⧉', onclick: () => copy(cardToText(c)) }),
        inDossier ? h('button', { type: 'button', title: 'Retirer', 'aria-label': 'Retirer', text: '✕', onclick: () => { togglePin(c); } }) : pinBtn,
      ),
    ),
  );
  if (c.image && /^https:/.test(c.image)) el.append(h('img', { class: 'avatar', src: c.image, alt: '', loading: 'lazy', referrerpolicy: 'no-referrer' }));
  el.append(h('h3', { text: c.title }));
  if (c.subtitle) el.append(h('div', { class: 'sub', text: c.subtitle }));
  if (c.tags?.length) {
    el.append(h('div', { class: 'tags' }, c.tags.map(t => {
      const bad = /FERMÉE|INVALIDE|JETABLE|DÉMARCHAGE|PROCÉDURE|SANS MX/.test(t);
      return h('span', { class: 'badge ' + (bad ? 'badge-warn' : 'badge-dim'), text: t });
    })));
  }
  if (c.text) el.append(h('p', { class: 'text', text: c.text }));
  if (c.fields?.length) {
    const dl = h('dl', { class: 'kv' });
    for (const [k, v] of c.fields) {
      dl.append(h('dt', { text: k }), h('dd', { text: v, title: 'Toucher pour copier', onclick: () => copy(v) }));
    }
    el.append(dl);
  }
  if (c.items?.length) {
    const ul = h('ul', { class: 'items' });
    for (const it of c.items) {
      const li = h('li', {});
      if (c.module === 'dorks') {
        li.append(h('span', { class: 'il', text: it.label }), h('br'), h('code', { text: it.value, onclick: () => copy(it.value) }));
      } else {
        li.append(h('span', { class: 'il', text: it.label }));
        if (it.value) li.append(h('span', { class: 'iv', text: ' — ' + it.value }));
      }
      const links = (it.links || []).map(l => linkEl(l)).filter(Boolean);
      if (it.pivot) links.push(pivotEl(it.pivot));
      if (links.length) li.append(h('span', { class: 'ilinks' }, links));
      ul.append(li);
    }
    el.append(ul);
  }
  if (c.pivots?.length) el.append(h('div', { class: 'pivots' }, c.pivots.map(pivotEl)));
  const links = (c.links || []).map(l => linkEl(l)).filter(Boolean);
  if (links.length) el.append(h('div', { class: 'links' }, links));
  return el;
}

/* ------------------------------------------------------------- dossier */

function togglePin(c) {
  const id = cardId(c);
  const i = state.dossier.findIndex(d => cardId(d) === id);
  if (i >= 0) { state.dossier.splice(i, 1); toast('Retiré du dossier'); }
  else { state.dossier.push({ ...c, pinnedAt: new Date().toISOString(), query: state.current?.q }); toast('Ajouté au dossier 📌'); }
  store.set('dossier', state.dossier);
  renderDossier();
}

function renderDossier() {
  const wrap = $('#dossier-cards');
  wrap.replaceChildren();
  for (const c of state.dossier) wrap.append(renderCard(c, { inDossier: true }));
  if (!state.dossier.length) wrap.append(h('p', { class: 'dim', text: 'Dossier vide.' }));
  const cnt = $('#dossier-count');
  cnt.hidden = !state.dossier.length;
  cnt.textContent = String(state.dossier.length);
}

function dossierMarkdown() {
  const head = `# Dossier OSINT//FR\n_Exporté le ${new Date().toLocaleString('fr-FR')}_\n`;
  return head + '\n' + state.dossier.map(c => cardToText(c) + (c.query ? `\n_Recherche : ${c.query}_` : '')).join('\n\n---\n\n');
}

function download(name, text, type) {
  const a = h('a', { href: URL.createObjectURL(new Blob([text], { type })), download: name });
  document.body.append(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}

/* ------------------------------------------------------------- historique */

function addHistory(q, kind, events) {
  if (kind === 'auto') kind = events.find(e => e.type === 'start')?.kind || kind;
  const cards = events.filter(e => e.type === 'card').length;
  const hits = events.filter(e => e.type === 'hit').length;
  state.history = state.history.filter(x => !(x.q.toLowerCase() === q.toLowerCase() && x.kind === kind));
  state.history.unshift({ q, kind, ts: Date.now(), cards, hits });
  state.history = state.history.slice(0, 80);
  store.set('history', state.history);
  renderHistory();
}

function renderHistory() {
  const ul = $('#history-list');
  ul.replaceChildren();
  if (!state.history.length) { ul.append(h('li', { class: 'dim' }, 'Aucune recherche.')); return; }
  for (const x of state.history) {
    const when = new Date(x.ts).toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
    ul.append(h('li', {},
      h('span', { class: 'badge', text: KIND_LABEL[x.kind] || x.kind }),
      h('button', { class: 'hq', type: 'button', onclick: () => search(x.q, x.kind, { force: true }) },
        h('b', { text: x.q }),
        h('span', { class: 'dim small', text: `${when} · ${x.cards} carte(s)` + (x.hits ? ` · ${x.hits} compte(s)` : '') })),
      h('button', { class: 'hdel', type: 'button', 'aria-label': 'Supprimer', text: '✕', onclick: () => { state.history = state.history.filter(y => y !== x); store.set('history', state.history); renderHistory(); } }),
    ));
  }
}

/* ------------------------------------------------------------- réglages */

function applySettings() {
  document.body.classList.toggle('no-scan', !state.settings.scan);
  $('#zone-label').textContent = state.settings.dep ? 'zone:FR-' + state.settings.dep : 'zone:FR';
  Matrix.toggle(state.settings.matrix);
}

function saveSettings() { store.set('settings', state.settings); applySettings(); }

function fillSettings() {
  const dep = $('#set-dep');
  dep.replaceChildren(h('option', { value: '', text: 'France entière' }), ...DEPARTEMENTS.map(d => {
    const code = d.split(' ')[0];
    return h('option', { value: code, text: d });
  }));
  dep.value = state.settings.dep;
  const scope = $('#set-scope');
  const scopes = state.status?.scopes || { 'fr+top': 'Sites français + 500 sites mondiaux' };
  scope.replaceChildren(...Object.entries(scopes).map(([k, v]) => h('option', { value: k, text: v })));
  scope.value = state.settings.scope in scopes ? state.settings.scope : (state.status?.default_scope || 'fr+top');
  $('#set-timeout').value = state.settings.timeout;
  $('#set-timeout-val').textContent = state.settings.timeout;
  $('#set-matrix').checked = state.settings.matrix;
  $('#set-scan').checked = state.settings.scan;
  $('#set-wake').checked = state.settings.wake;
}

/* ------------------------------------------------------------- vues */

function showView(name) {
  $$('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
  $$('.tab').forEach(t => t.classList.toggle('active', t.dataset.view === name));
}

function bindUI() {
  $('#search-form').addEventListener('submit', e => { e.preventDefault(); search($('#q').value, state.kind, { force: true }); });
  $('#q').addEventListener('input', onInput);
  $('#btn-clear').addEventListener('click', () => { $('#q').value = ''; onInput(); $('#q').focus(); });
  $('#btn-stop').addEventListener('click', () => state.running?.abort());
  $$('.tab').forEach(t => t.addEventListener('click', () => showView(t.dataset.view)));

  $('#set-dep').addEventListener('change', e => { state.settings.dep = e.target.value; saveSettings(); state.cache.clear(); });
  $('#set-scope').addEventListener('change', e => { state.settings.scope = e.target.value; saveSettings(); state.cache.clear(); });
  $('#set-timeout').addEventListener('input', e => { state.settings.timeout = +e.target.value; $('#set-timeout-val').textContent = e.target.value; saveSettings(); });
  $('#set-matrix').addEventListener('change', e => { state.settings.matrix = e.target.checked; saveSettings(); });
  $('#set-scan').addEventListener('change', e => { state.settings.scan = e.target.checked; saveSettings(); });
  $('#set-wake').addEventListener('change', e => { state.settings.wake = e.target.checked; saveSettings(); });
  $('#btn-logout').addEventListener('click', async () => { await fetch('api/logout', { method: 'POST', credentials: 'same-origin' }); showLogin(); });

  $('#history-clear').addEventListener('click', () => { if (confirm('Effacer tout l\'historique ?')) { state.history = []; store.set('history', []); renderHistory(); } });
  $('#dossier-clear').addEventListener('click', () => { if (confirm('Vider le dossier ?')) { state.dossier = []; store.set('dossier', []); renderDossier(); } });
  $('#dossier-md').addEventListener('click', () => copy(dossierMarkdown()));
  $('#dossier-json').addEventListener('click', () => download(`dossier-osint-${Date.now()}.json`, JSON.stringify(state.dossier, null, 2), 'application/json'));
  $('#dossier-share').addEventListener('click', async () => {
    const md = dossierMarkdown();
    const file = new File([md], 'dossier-osint.md', { type: 'text/markdown' });
    try {
      if (navigator.canShare?.({ files: [file] })) await navigator.share({ files: [file], title: 'Dossier OSINT//FR' });
      else if (navigator.share) await navigator.share({ title: 'Dossier OSINT//FR', text: md });
      else copy(md);
    } catch { /* annulé */ }
  });
}

/* ------------------------------------------------------------- pluie matricielle */

const Matrix = (() => {
  let cv, ctx, cols = [], fs = 14, raf = null, on = false, last = 0;
  const glyphs = 'アイウエオカキクケコサシスセソタチツテトナニヌネノ0123456789ABCDEF<>/\\|#$%&FR';
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    cv.width = innerWidth * dpr; cv.height = innerHeight * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    cols = Array(Math.ceil(innerWidth / fs)).fill(0).map(() => Math.random() * -50);
  }
  function frame(t) {
    raf = requestAnimationFrame(frame);
    if (t - last < 55) return; // ~18 i/s : économe en batterie
    last = t;
    ctx.fillStyle = 'rgba(0,0,0,0.12)';
    ctx.fillRect(0, 0, innerWidth, innerHeight);
    ctx.font = fs + 'px ui-monospace, Menlo, monospace';
    for (let i = 0; i < cols.length; i++) {
      const y = cols[i] * fs;
      ctx.fillStyle = Math.random() > 0.975 ? '#c8ffe4' : '#00ff9c';
      ctx.fillText(glyphs[(Math.random() * glyphs.length) | 0], i * fs, y);
      cols[i] = y > innerHeight && Math.random() > 0.975 ? 0 : cols[i] + 1;
    }
  }
  function start() { if (!raf && on && !reduce && !document.hidden) raf = requestAnimationFrame(frame); }
  function stop() { if (raf) cancelAnimationFrame(raf); raf = null; }
  return {
    init() {
      cv = $('#matrix'); ctx = cv.getContext('2d');
      resize();
      addEventListener('resize', resize);
      document.addEventListener('visibilitychange', () => (document.hidden ? stop() : start()));
      start();
    },
    toggle(v) {
      on = v;
      if (!cv) return;
      if (v) start(); else { stop(); ctx?.clearRect(0, 0, cv.width, cv.height); }
    },
  };
})();

/* ------------------------------------------------------------- démarrage */

$('#login-form').addEventListener('submit', async e => {
  e.preventDefault();
  const ok = await login($('#login-token').value.trim());
  if (!ok) { $('#login-error').textContent = '✕ jeton refusé'; return; }
  state.status = await fetch('api/status', { credentials: 'same-origin' }).then(r => r.json());
  state.mode = 'server';
  startApp();
});

if ('serviceWorker' in navigator && window.isSecureContext) {
  navigator.serviceWorker.register('sw.js').catch(() => {});
}

// Jeton collé dans l'URL d'une page déjà ouverte
window.addEventListener('hashchange', () => { if (/[#&]t=/.test(location.hash)) boot(); });

boot();
