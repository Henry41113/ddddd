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

/** Icône Lucide depuis le sprite static/icons.svg. */
const SVGNS = 'http://www.w3.org/2000/svg';
function ic(name, cls = 'ic') {
  const s = document.createElementNS(SVGNS, 'svg');
  s.setAttribute('class', cls);
  s.setAttribute('aria-hidden', 'true');
  const u = document.createElementNS(SVGNS, 'use');
  u.setAttribute('href', 'static/icons.svg#i-' + name);
  s.append(u);
  return s;
}

const SAFE_URL = /^(https?:|tel:|mailto:)/i;
const store = {
  get(k, d) { try { const v = localStorage.getItem('osintfr.' + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem('osintfr.' + k, JSON.stringify(v)); } catch { /* quota */ } },
};

const KINDS = [
  ['auto', 'Auto', 'scan-search'], ['username', 'Pseudo', 'at-sign'], ['email', 'E-mail', 'mail'], ['phone', 'Téléphone', 'phone'],
  ['company', 'Entreprise', 'building-2'], ['siren', 'SIREN', 'hash'], ['person', 'Personne', 'user'],
  ['address', 'Adresse', 'map-pin'], ['domain', 'Domaine', 'globe'], ['ip', 'IP', 'server'],
];
const KIND_LABEL = Object.fromEntries(KINDS.map(k => [k[0], k[1]]));
const KIND_ICON = Object.fromEntries(KINDS.map(k => [k[0], k[2]]));
const MODULE_LABEL = {
  username: 'Pseudo', email: 'E-mail', phone: 'Téléphone', company: 'Entreprise', siren: 'Entreprise', person: 'Personne',
  address: 'Adresse', domain: 'Domaine', ip: 'Adresse IP', bodacc: 'Annonces légales', dorks: 'Recherches web', core: 'Moteur',
};

/* Catégories d'affichage des résultats (ordre par défaut ; le module principal passe en tête). */
const CATS = {
  company: ['Entreprise', 'building-2'],
  person: ['Personne et mandats', 'user'],
  bodacc: ['Annonces légales', 'scale'],
  address: ['Adresse et territoire', 'map-pin'],
  domain: ['Domaine et DNS', 'globe'],
  ip: ['Adresse IP et réseau', 'server'],
  email: ['Adresse e-mail', 'mail'],
  phone: ['Téléphone', 'phone'],
  username: ['Comptes en ligne', 'at-sign'],
  errors: ['Incidents de collecte', 'triangle-alert'],
  leads: ['Pistes à vérifier', 'scan-search'],
};
const CAT_ORDER = Object.keys(CATS);
const PRIMARY_MODULE = { siren: 'company' };

/* ------------------------------------------------------------- provenance */

/* Statut de vérification : affiché sur chaque fiche, expliqué au toucher. */
const STATUS = {
  off: ['Source officielle', 'Donnée publiée par un registre ou une administration, reprise telle quelle.'],
  con: ['Constaté', 'Observé directement lors de la recherche (réponse technique ou profil public).'],
  pro: ['Probable', 'Détection automatique sur des sites tiers : faux positifs possibles, à ouvrir pour confirmer.'],
  est: ['Approximatif', "Estimation d'un service tiers (géolocalisation IP) : peut être imprécise."],
  ded: ['Déduit', 'Calculé localement à partir de règles publiques (format, plan de numérotation) ; une portabilité ou un changement peut l\'invalider.'],
  inc: ['À confirmer', 'Correspondance par nom dans un registre officiel : des homonymes sont possibles.'],
  pis: ['Non vérifié', "Liens et requêtes à consulter : aucune donnée n'a été collectée ici."],
  inf: ['Information', 'Message du moteur, sans donnée collectée.'],
  err: ['Erreur', "La source n'a pas répondu ou a renvoyé une erreur."],
};

/* Nom de source -> organisme, page officielle, statut. Rien n'est inventé :
   on qualifie seulement les sources déjà nommées par le moteur. */
const PROVENANCE = [
  [/Dorks|Recherches web|Liens directs|Raccourcis/i, null, null, 'pis'],
  [/Recherche d'entreprises|SIRENE|RNE/i, 'Annuaire des Entreprises (INSEE, INPI)', 'https://annuaire-entreprises.data.gouv.fr', 'off'],
  [/BODACC/i, 'BODACC (DILA)', 'https://www.bodacc.fr', 'off'],
  [/Base Adresse|Géoplateforme/i, 'Base Adresse Nationale (IGN)', 'https://adresse.data.gouv.fr', 'off'],
  [/Cadastre/i, 'Cadastre (IGN API Carto)', 'https://cadastre.data.gouv.fr', 'off'],
  [/geo\.api|Découpage/i, 'Découpage administratif (geo.api.gouv.fr)', 'https://geo.api.gouv.fr', 'off'],
  [/AFNIC/i, 'RDAP AFNIC', 'https://www.afnic.fr', 'off'],
  [/RIPE/i, 'RDAP RIPE NCC', 'https://www.ripe.net', 'off'],
  [/RDAP|WHOIS/i, 'RDAP (registre du domaine)', 'https://about.rdap.org', 'off'],
  [/Plan de numérotation|ARCEP/i, 'Plan de numérotation (ARCEP)', 'https://www.arcep.fr', 'ded'],
  [/libphonenumber|Analyse du numéro/i, 'Analyse du numéro (libphonenumber)', 'https://github.com/google/libphonenumber', 'ded'],
  [/crt\.sh|Certificate Transparency/i, 'Certificate Transparency (crt.sh)', 'https://crt.sh', 'con'],
  [/DNS inverse|PTR/i, 'DNS inverse (PTR)', null, 'con'],
  [/DNS/i, 'DNS-over-HTTPS (Google)', 'https://dns.google', 'con'],
  [/ipwho/i, 'ipwho.is', 'https://ipwho.is', 'est'],
  [/Gravatar/i, 'Gravatar', 'https://gravatar.com', 'con'],
  [/Vérification directe/i, 'API publiques des services', null, 'con'],
  [/holehe/i, 'holehe', 'https://github.com/megadose/holehe', 'pro'],
  [/maigret/i, 'maigret', 'https://github.com/soxoj/maigret', 'pro'],
  [/Analyse de l'adresse|Analyse locale/i, 'Analyse locale', null, 'ded'],
];

function provenance(c) {
  const src = c.source || '';
  let org = src, url = null, st = 'ded';
  const hit = PROVENANCE.find(p => p[0].test(src));
  if (hit) { org = hit[1] || src; url = hit[2]; st = hit[3]; }
  if (c.level === 'err' || /^Erreur/.test(src)) st = 'err';
  else if (st !== 'pis' && c.level === 'dim' && !(c.fields?.length) && !(c.items?.length)) st = 'inf';
  else if (/homonymes/i.test(c.subtitle || '')) st = 'inc';
  return { org, url, st, label: STATUS[st][0], help: STATUS[st][1] };
}

function catOf(c) {
  const p = provenance(c);
  if (p.st === 'err') return 'errors';
  if (p.st === 'pis' || c.module === 'dorks') return 'leads';
  if (c.module === 'siren') return 'company';
  return CATS[c.module] ? c.module : 'leads';
}

/* ------------------------------------------------------------- état */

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

function loadSettings() {
  const s = Object.assign({ scope: 'fr+top', timeout: 8, dep: '', matrix: false, scan: false, wake: true }, store.get('settings', {}));
  // Nouvelle interface : effets rétro désactivés par défaut (toujours disponibles dans Réglages)
  if (!(s.v >= 2)) { s.matrix = false; s.scan = false; s.v = 2; }
  return s;
}

const state = {
  kind: 'auto',
  detected: null,
  running: null,          // AbortController
  current: null,          // {q, kind, events: []}
  trail: [],              // [{q, kind}]
  cache: new Map(),       // clé -> events
  status: null,
  mode: 'server',         // 'server' (API Python) ou 'static' (moteur autonome)
  settings: loadSettings(),
  history: store.get('history', []),
  dossier: store.get('dossier', []),
  wakeLock: null,
  t0: 0,
  timer: null,
  primary: null,
  netError: null,
  mods: new Map(),        // module -> {cards, leads, errs, sources:Set, done, stopped, progress}
};

/* ------------------------------------------------------------- utilitaires */

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove('show'), 2200);
}

async function copy(text) {
  try { await navigator.clipboard.writeText(text); toast('Copié dans le presse-papiers'); }
  catch { toast('Copie impossible'); }
}

function hhmmss(d = new Date()) { return d.toTimeString().slice(0, 8); }
const fmtTime = ts => new Date(ts).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
const fmtDate = ts => new Date(ts).toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric' });
const fmtDateTime = ts => fmtDate(ts) + ' à ' + fmtTime(ts);
function fmtAgo(ts) {
  const s = (Date.now() - ts) / 1000;
  if (s < 60) return "à l'instant";
  if (s < 3600) return `il y a ${Math.floor(s / 60)} min`;
  if (s < 86400) return `il y a ${Math.floor(s / 3600)} h`;
  if (s < 86400 * 7) return `il y a ${Math.floor(s / 86400)} j`;
  return fmtDate(ts);
}
const plural = (n, one, many) => `${n} ${n > 1 ? many : one}`;
const valStr = v => (Array.isArray(v) ? v.join(', ') : v === null || v === undefined ? '' : String(v));
const hostOf = u => { try { return new URL(u).host.replace(/^www\./, ''); } catch { return u; } };
const norm = s => String(s || '').trim().toLowerCase();
/* Les libellés du moteur commencent parfois par un emoji : l'interface utilise ses propres icônes. */
const clean = s => String(s ?? '').replace(/^(?:\p{Extended_Pictographic}|\p{Regional_Indicator}|\uFE0F|\u200D|\s)+/u, '');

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
    // Pas de serveur (Vercel, GitHub Pages, fichier statique…) : moteur autonome dans le navigateur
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
  $('#hits-src').textContent = state.mode === 'static' ? 'Comptes confirmés (vérification directe)' : 'Comptes détectés (maigret)';
  fillSettings();
  renderChips();
  renderDetect();
  renderHistory();
  renderRecent();
  renderDossier();
  $('#about-version').textContent = 'v' + (state.status?.version || '?') + (state.mode === 'static' ? ' · mode autonome' : ' · mode serveur');
  if (!startApp.done) {
    bindUI();
    startApp.done = true;
  }
}

/* ------------------------------------------------------------- en-tête */

function startClock() {
  const tick = () => { $('#clock').textContent = hhmmss().slice(0, 5); };
  tick();
  setInterval(tick, 10000);
}

function setNet(ok, busy) {
  $('#net-dot').className = 'dot ' + (busy ? 'busy' : ok ? 'on' : 'off');
  $('#net-label').textContent = busy ? 'Recherche…' : !ok ? 'Hors ligne' : state.mode === 'static' ? 'Autonome' : 'Connecté';
}
window.addEventListener('online', () => setNet(true));
window.addEventListener('offline', () => setNet(false));

/* ------------------------------------------------------------- types / détection */

function renderChips() {
  const wrap = $('#chips');
  wrap.replaceChildren();
  for (const [k, label, icon] of KINDS) {
    const active = state.kind === k;
    wrap.append(h('button', {
      class: 'chip', type: 'button', role: 'radio', 'aria-checked': String(active),
      onclick: () => { state.kind = k; renderChips(); renderDetect(); },
    }, ic(icon), label));
  }
}

function renderDetect() {
  const el = $('#detect');
  const q = $('#q').value.trim();
  el.replaceChildren();
  if (state.kind !== 'auto') {
    el.append(ic(KIND_ICON[state.kind], 'ic ic-xs'), 'Type forcé : ', h('b', { text: KIND_LABEL[state.kind] }));
  } else if (q && state.detected) {
    el.append(ic(KIND_ICON[state.detected] || 'scan-search', 'ic ic-xs'), 'Type détecté : ', h('b', { text: KIND_LABEL[state.detected] || state.detected }));
  } else {
    el.append('Le type de cible est détecté automatiquement.');
  }
}

let detectTimer = null;
function onInput() {
  const q = $('#q').value.trim();
  $('#btn-clear').hidden = !q;
  clearTimeout(detectTimer);
  if (!q) { state.detected = null; renderDetect(); return; }
  detectTimer = setTimeout(async () => {
    try {
      const d = state.mode === 'static' ? OsintEngine.detect(q) : await api('api/detect?q=' + encodeURIComponent(q));
      if ($('#q').value.trim() === q) { state.detected = d.type; renderDetect(); }
    } catch { /* ignore */ }
  }, 180);
}

/* ------------------------------------------------------------- accueil */

function showHome() {
  if (state.running) return;
  $('#welcome').hidden = false;
  for (const id of ['run-head', 'sources-panel', 'hits', 'log-box']) $('#' + id).hidden = true;
  $('#cards').replaceChildren();
  state.current = null;
  renderTrail();
  renderRecent();
}

function renderRecent() {
  const wrap = $('#recent-list');
  wrap.replaceChildren();
  const list = state.history.slice(0, 6);
  $('#recent-all').hidden = state.history.length <= list.length;
  if (!list.length) {
    wrap.append(h('div', { class: 'empty' }, ic('history'), 'Aucune recherche pour le moment. Les recherches récentes apparaîtront ici.'));
    return;
  }
  for (const x of list) wrap.append(historyRow(x, { compact: true }));
}

function historyRow(x, { compact = false } = {}) {
  const meta = [fmtAgo(x.ts), plural(x.cards || 0, 'fiche', 'fiches')];
  if (x.hits) meta.push(plural(x.hits, 'compte', 'comptes'));
  const row = h('div', { class: 'li' },
    h('span', { class: 'kind', title: KIND_LABEL[x.kind] || x.kind }, ic(KIND_ICON[x.kind] || 'search')),
    h('button', { class: 'main', type: 'button', style: 'text-align:left', title: 'Relancer « ' + x.q + ' »', onclick: () => search(x.q, x.kind, { force: !compact }) },
      h('div', { class: 't', text: x.q }),
      h('div', { class: 's', text: (KIND_LABEL[x.kind] || x.kind) + ' · ' + meta.join(' · ') })),
  );
  if (compact) row.append(h('span', { class: 'end' }, ic('chevron-right', 'ic ic-sm')));
  else row.append(h('button', { class: 'del', type: 'button', 'aria-label': 'Supprimer de l\'historique', onclick: () => { state.history = state.history.filter(y => y !== x); store.set('history', state.history); renderHistory(); } }, ic('x', 'ic ic-sm')));
  return row;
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
  $('#log-box').open = false;
  $('#hits').hidden = true;
  $('#hits-list').replaceChildren();
  $('#hits-count').textContent = '';
  $('#cards').replaceChildren();
  $('#sources-panel').hidden = true;
  $('#sources-list').replaceChildren();
  state.mods = new Map();
  state.netError = null;
}

function setRunning(on) {
  const run = $('#btn-run');
  run.classList.toggle('busy', on);
  run.replaceChildren(on ? ic('loader-circle', 'ic spin') : ic('arrow-right'));
  run.setAttribute('aria-label', on ? 'Recherche en cours' : 'Lancer la recherche');
  $('#btn-stop').hidden = !on;
  setNet(true, on);
  clearInterval(state.timer);
  if (on) {
    state.t0 = performance.now();
    $('#run-time').textContent = '0 s';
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
  nav.hidden = state.trail.length < 2 || !state.current;
  state.trail.forEach((t, i) => {
    if (i) nav.append(h('span', { class: 'sep' }, ic('chevron-right', 'ic ic-xs')));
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
  $('#adv').open = false;

  const key = cacheKey(q, kind);
  resetResults();
  $('#run-query').textContent = q;
  setRunKind(kind);
  const cur = state.current = { q, kind, events: [] };
  pushTrail(q, kind);
  $('#view-search').scrollTop = 0;

  // Résultats déjà en mémoire (navigation dans la piste) : affichage instantané
  if (!force && state.cache.has(key)) {
    cur.events = state.cache.get(key);
    for (const ev of cur.events) handleEvent(ev, true);
    finishRun(true);
    renderTrail();
    return;
  }

  const ctrl = new AbortController();
  state.running = ctrl;
  setRunning(true);
  showSkeleton(true);

  const params = new URLSearchParams({ q, type: kind, scope: state.settings.scope, timeout: state.settings.timeout, dep: state.settings.dep });
  let gotDone = false;
  const take = ev => {
    if (state.running !== ctrl) return; // recherche annulée ou remplacée
    ev._ts = ev._ts || Date.now();      // date de collecte, notée à la réception
    cur.events.push(ev);
    handleEvent(ev, false);
    if (ev.type === 'done') gotDone = true;
  };
  const end = () => {
    const mine = state.running === ctrl;
    if (mine) { state.running = null; setRunning(false); finishRun(false, !gotDone); }
    if (gotDone) state.cache.set(key, cur.events);
    addHistory(q, kind, cur.events);
    if (!fromTrail) renderTrail();
  };

  if (state.mode === 'static') {
    ctrl.signal.addEventListener('abort', () => logLine({ module: 'core', level: 'warn', msg: 'recherche interrompue' }));
    try { await OsintEngine.run(q, kind === 'auto' ? null : kind, { dep: state.settings.dep }, take); }
    catch (e) { logLine({ module: 'core', level: 'err', msg: e.message }); state.netError = e.message; }
    finally { end(); }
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
          take(ev);
        }
      }
    }
  } catch (e) {
    if (e.name === 'AbortError') logLine({ module: 'core', level: 'warn', msg: 'recherche interrompue' });
    else { logLine({ module: 'core', level: 'err', msg: 'connexion perdue : ' + e.message }); state.netError = e.message; }
  } finally {
    end();
  }
}

function setRunKind(kind) {
  $('#run-kind').replaceChildren(ic(KIND_ICON[kind] || 'scan-search'), KIND_LABEL[kind] || kind,
    h('span', { class: 'faint', text: ' · ' + (state.settings.dep ? 'Département ' + state.settings.dep : 'France entière') }));
}

function showSkeleton(on) {
  $('#cards .sk-wrap')?.remove();
  if (on) $('#cards').append(h('div', { class: 'sk-wrap recs', style: 'margin-top:24px', 'aria-label': 'Chargement' }, h('div', { class: 'sk' }, h('i'), h('i'), h('i')), h('div', { class: 'sk' }, h('i'), h('i'), h('i'))));
}

function handleEvent(ev, replay) {
  switch (ev.type) {
    case 'start':
      setRunKind(ev.kind);
      state.primary = PRIMARY_MODULE[ev.kind] || ev.kind;
      state.detected = ev.detected;
      renderDetect();
      break;
    case 'log':
      logLine(ev);
      trackModule(ev.module, m => { if (ev.level === 'err') m.errs++; });
      break;
    case 'card': {
      showSkeleton(false);
      insertRecord(renderRecord(ev), ev);
      const p = provenance(ev);
      trackModule(ev.module, m => {
        if (p.st === 'err') m.errs++;
        else if (p.st === 'pis' || p.st === 'inf') m.leads++;
        else m.cards++;
        if (!['err', 'pis', 'inf'].includes(p.st) && p.org) m.sources.add(p.org);
      });
      break;
    }
    case 'progress':
      updateProgress(ev);
      trackModule(ev.module, m => { m.progress = ev; });
      break;
    case 'hit':
      addHit(ev);
      break;
    case 'done':
      $('#run-time').textContent = (ev.elapsed ?? 0) + ' s';
      for (const m of state.mods.values()) m.done = true;
      renderSources();
      if (!replay) toast('Recherche terminée · ' + plural($$('#cards .rec').length, 'fiche', 'fiches'));
      break;
  }
}

/** Fin de recherche (normale, interrompue ou en échec) : états vides et erreurs explicites. */
function finishRun(replay, interrupted = false) {
  showSkeleton(false);
  if (interrupted) for (const m of state.mods.values()) if (!m.done) m.stopped = true;
  renderSources();
  $('#cards .run-empty')?.remove();
  if ($$('#cards .rec').length) return;
  const err = !!state.netError && !replay;
  const msg = err ? "Les sources n'ont pas pu être interrogées. Vérifie la connexion puis relance la recherche."
    : interrupted ? 'Recherche interrompue avant les premiers résultats.'
      : 'Aucune donnée trouvée pour cette cible. Essaie un autre type de cible ou une autre zone (recherche avancée).';
  $('#cards').append(h('div', { class: 'list run-empty', style: 'margin-top:24px' },
    h('div', { class: 'empty' }, ic(err ? 'wifi-off' : interrupted ? 'circle-minus' : 'circle-dashed'), msg)));
}

/* --- sources interrogées : état déduit des événements réellement reçus */

function trackModule(mod, fn) {
  if (!mod || mod === 'core') return;
  if (!state.mods.has(mod)) state.mods.set(mod, { cards: 0, leads: 0, errs: 0, sources: new Set(), done: false, stopped: false, progress: null });
  fn(state.mods.get(mod));
  renderSources();
}

function renderSources() {
  const wrap = $('#sources-list');
  if (!state.mods.size) { $('#sources-panel').hidden = true; return; }
  $('#sources-panel').hidden = false;
  wrap.replaceChildren();
  let finished = 0;
  for (const [mod, m] of state.mods) {
    let cls, icon, end;
    if (!m.done && !m.stopped) {
      cls = 'run'; icon = ic('loader-circle', 'ic spin');
      end = m.progress ? `${m.progress.done}/${m.progress.total}` : 'en cours';
    } else if (!m.done) {
      cls = 'wait'; icon = ic('circle-minus'); end = 'interrompu';
    } else if (m.errs && !m.cards) {
      cls = 'err'; icon = ic('circle-x'); end = 'erreur';
    } else if (m.cards) {
      cls = 'ok'; icon = ic('check'); end = plural(m.cards, 'fiche', 'fiches') + (m.errs ? ' · ' + plural(m.errs, 'erreur', 'erreurs') : '');
    } else {
      cls = 'empty-r'; icon = ic('circle-dashed'); end = m.leads ? 'pistes seules' : 'aucun résultat';
    }
    if (m.done || m.stopped) finished++;
    const srcs = [...m.sources].join(', ');
    wrap.append(h('div', { class: 'li ' + cls },
      h('span', { class: 'st-ic' }, icon),
      h('div', { class: 'main' }, h('div', { class: 't', text: MODULE_LABEL[mod] || mod }), srcs ? h('div', { class: 's', text: srcs }) : null),
      h('span', { class: 'end', text: end })));
  }
  $('#sources-count').textContent = `${finished}/${state.mods.size} terminé${finished > 1 ? 's' : ''}`;
}

function logLine(ev) {
  const ol = $('#log');
  ol.append(h('li', {}, h('span', { class: 't', text: hhmmss(ev._ts ? new Date(ev._ts) : new Date()) + ' ' }), h('span', { class: 'm', text: (MODULE_LABEL[ev.module] || ev.module || '') + ' ' }), h('span', { class: ev.level || 'info', text: ev.msg })));
  $('#log-count').textContent = String(ol.children.length);
  ol.scrollTop = ol.scrollHeight;
}

function updateProgress(ev) {
  $('#progress').hidden = false;
  const pct = ev.total ? Math.min(100, Math.round((ev.done / ev.total) * 100)) : 0;
  $('#progress-fill').style.width = pct + '%';
  $('#progress-text').replaceChildren(
    h('span', { text: `${MODULE_LABEL[ev.module] || ev.module} · ${ev.done}/${ev.total} sites (${pct} %)` }),
    h('span', { text: plural(ev.found || 0, 'trouvé', 'trouvés') }),
  );
}

function addHit(ev) {
  $('#hits').hidden = false;
  const url = SAFE_URL.test(ev.url || '') ? ev.url : null;
  $('#hits-list').prepend(h('li', {},
    h('span', { style: 'color:var(--ac-tx);display:flex' }, ic('check', 'ic ic-sm')),
    h('span', { class: 'site', text: ev.site }),
    url ? h('a', { href: url, target: '_blank', rel: 'noopener noreferrer', text: url.replace(/^https?:\/\//, '') }) : ''));
  $('#hits-count').textContent = String($('#hits-list').children.length);
}

/* ------------------------------------------------------------- fiches */

function linkEl(l, cls = 'mini') {
  if (!l || !SAFE_URL.test(l.url || '')) return null;
  return h('a', { class: cls, href: l.url, target: l.url.startsWith('http') ? '_blank' : null, rel: 'noopener noreferrer' }, h('span', { text: clean(l.label) }), ic('external-link', 'ic ic-xs'));
}

function pivotEl(p) {
  return h('button', { class: 'pv', type: 'button', title: 'Nouvelle recherche ' + (KIND_LABEL[p.type] || p.type) + ' : ' + p.value, onclick: () => search(p.value, p.type) },
    ic(KIND_ICON[p.type] || 'search'), h('span', { text: clean(p.label || p.value) }));
}

/** Texte Markdown d'une fiche, provenance comprise. */
function cardToText(c, { level = 2 } = {}) {
  const p = provenance(c);
  const lines = [`${'#'.repeat(level)} ${c.title}`];
  if (c.subtitle) lines.push(`_${c.subtitle}_`);
  lines.push('', `- Statut : ${p.label}`, `- Source : ${c.source}${p.url ? ` (${p.url})` : ''}`);
  if (c._ts) lines.push(`- Collecté le : ${fmtDateTime(c._ts)}`);
  if (c.pinnedAt) lines.push(`- Épinglé le : ${fmtDateTime(c.pinnedAt)}`);
  if (c.query) lines.push(`- Recherche : ${c.query}${c.queryKind ? ` (${KIND_LABEL[c.queryKind] || c.queryKind})` : ''}`);
  if (c.tags?.length) lines.push(`- Mentions : ${c.tags.join(', ')}`);
  if (c.fields?.length) { lines.push(''); for (const [k, v] of c.fields) lines.push(`- **${k}** : ${valStr(v)}`); }
  if (c.items?.length) { lines.push(''); for (const it of c.items) lines.push(`- ${it.label}${it.value ? ' — ' + it.value : ''}${it.links?.length ? ' ' + it.links.map(l => l.url).join(' ') : ''}`); }
  if (c.text) lines.push('', c.text);
  if (c.links?.length) { lines.push('', 'Liens :'); for (const l of c.links) lines.push(`- [${l.label}](${l.url})`); }
  return lines.join('\n');
}

function cardId(c) { return (c.module + '|' + c.title + '|' + (c.subtitle || '')).toLowerCase(); }

const WARN_TAG = /FERMÉE|INVALIDE|JETABLE|DÉMARCHAGE|PROCÉDURE|SANS MX|CESS|RADI/i;
const MONO_KEY = /siren|siret|tva|naf|ape|rcs|\bip\b|asn|handle|\bmx\b|\bns\b|e\.?164|code|iban|n°|numéro|dns|insee|plage|préfixe/i;
const ITEMS_PREVIEW = 10;

function renderRecord(c, { inDossier = false } = {}) {
  const p = provenance(c);
  const pinned = state.dossier.some(d => cardId(d) === cardId(c));
  const pinBtn = h('button', { type: 'button', class: pinned ? 'on' : '', title: pinned ? 'Retirer du dossier' : 'Épingler au dossier', 'aria-label': 'Épingler au dossier', 'aria-pressed': String(pinned) }, ic(pinned ? 'pin-off' : 'pin', 'ic ic-sm'));
  pinBtn.addEventListener('click', () => {
    const on = togglePin(c);
    pinBtn.classList.toggle('on', on);
    pinBtn.setAttribute('aria-pressed', String(on));
    pinBtn.title = on ? 'Retirer du dossier' : 'Épingler au dossier';
    pinBtn.replaceChildren(ic(on ? 'pin-off' : 'pin', 'ic ic-sm'));
  });

  const el = h('article', { class: 'rec', dataset: { st: p.st } });
  const head = h('div', { class: 'rec-h' });
  if (c.image && /^https:/.test(c.image)) head.append(h('img', { class: 'avatar', src: c.image, alt: '', loading: 'lazy', referrerpolicy: 'no-referrer' }));
  head.append(
    h('div', { class: 'main' }, h('h3', { text: c.title }), c.subtitle ? h('div', { class: 'sub', text: c.subtitle }) : null),
    h('div', { class: 'actions' },
      h('button', { type: 'button', title: 'Copier la fiche (Markdown)', 'aria-label': 'Copier la fiche', onclick: () => copy(cardToText(c)) }, ic('copy', 'ic ic-sm')),
      inDossier ? h('button', { type: 'button', title: 'Retirer du dossier', 'aria-label': 'Retirer du dossier', onclick: () => togglePin(c) }, ic('x', 'ic ic-sm')) : pinBtn,
    ),
  );
  el.append(head);

  // Provenance : statut · source · date de collecte
  const prov = h('div', { class: 'prov' },
    h('button', { class: 'st st-' + p.st, type: 'button', title: p.help, onclick: () => toast(p.label + ' : ' + p.help) }, p.label));
  if (p.org) {
    prov.append(h('span', { class: 'sep', text: '·' }));
    prov.append(p.url
      ? h('a', { href: p.url, target: '_blank', rel: 'noopener noreferrer', title: c.source }, h('span', { text: p.org }), ic('external-link'))
      : h('span', { text: p.org, title: c.source }));
  }
  const ts = c._ts || (c.pinnedAt && Date.parse(c.pinnedAt));
  if (ts) {
    const full = inDossier || Date.now() - ts > 86400000;
    prov.append(h('span', { class: 'sep', text: '·' }),
      h('span', { title: fmtDateTime(ts), text: (c._ts ? 'Consulté ' : 'Épinglé ') + (full ? 'le ' + fmtDateTime(ts) : 'à ' + fmtTime(ts)) }));
  }
  el.append(prov);

  if (c.tags?.length) el.append(h('div', { class: 'tags' }, c.tags.map(t => h('span', { class: 'tag' + (WARN_TAG.test(t) ? ' warn' : ''), text: t }))));
  if (c.text) el.append(h('p', { class: 'text', text: c.text }));

  if (c.fields?.length) {
    const dl = h('dl', { class: 'kv' });
    for (const [k, v] of c.fields) {
      const s = valStr(v);
      const mono = MONO_KEY.test(k) || /^[\d\s.+:/-]{6,}$/.test(s);
      dl.append(h('div', {}, h('dt', { text: k }), h('dd', { class: mono ? 'mono' : null, text: s, title: 'Toucher pour copier', onclick: () => copy(s) })));
    }
    el.append(dl);
  }

  if (c.items?.length) {
    const ul = h('ul', { class: 'items' });
    const rows = c.items.map(it => {
      const li = h('li', { class: c.module === 'dorks' ? 'dork' : null });
      if (c.module === 'dorks') {
        li.append(h('span', { class: 'il', text: it.label }), h('code', { text: it.value, title: 'Toucher pour copier', onclick: () => copy(it.value) }));
      } else {
        li.append(h('span', { class: 'il', text: clean(it.label) }));
        if (it.value) li.append(h('span', { class: 'iv', text: it.value }));
      }
      const acts = (it.links || []).map(l => linkEl(l)).filter(Boolean);
      if (it.pivot) acts.push(h('button', { class: 'mini', type: 'button', title: 'Pivoter : ' + it.pivot.value, onclick: () => search(it.pivot.value, it.pivot.type) }, ic(KIND_ICON[it.pivot.type] || 'search', 'ic ic-xs'), h('span', { text: 'Pivoter' })));
      if (acts.length) li.append(h('span', { class: 'ia' }, acts));
      return li;
    });
    const extra = rows.length - ITEMS_PREVIEW;
    if (extra > 2 && !inDossier) {
      ul.append(...rows.slice(0, ITEMS_PREVIEW));
      const more = h('li', {}, h('button', { class: 'mini', type: 'button', onclick: () => { more.remove(); ul.append(...rows.slice(ITEMS_PREVIEW)); } }, ic('chevron-down', 'ic ic-xs'), h('span', { text: `Afficher les ${extra} autres` })));
      ul.append(more);
    } else ul.append(...rows);
    el.append(ul);
  }

  const foot = h('div', { class: 'rec-f' });
  if (c.pivots?.length) foot.append(h('div', {}, h('div', { class: 'lbl', text: 'Pivoter vers' }), h('div', { class: 'pivots' }, c.pivots.map(pivotEl))));
  const links = (c.links || []).filter(l => SAFE_URL.test(l.url || ''));
  if (links.length) {
    foot.append(h('div', {}, h('div', { class: 'lbl', text: 'Liens et sources originales' }),
      h('div', { class: 'srcs' }, links.map(l => h('a', { href: l.url, target: l.url.startsWith('http') ? '_blank' : null, rel: 'noopener noreferrer' },
        ic('link'), h('span', { text: clean(l.label) }), l.url.startsWith('http') ? h('span', { class: 'faint', text: hostOf(l.url) }) : null)))));
  }
  if (inDossier && c.query) foot.append(h('div', { class: 'small faint' }, "Recherche d'origine : ", h('span', { class: 'muted', text: c.query + (c.queryKind ? ` (${KIND_LABEL[c.queryKind] || c.queryKind})` : '') })));
  if (foot.children.length) el.append(foot);
  return el;
}

/** Range la fiche dans sa catégorie (celle du module principal en tête). */
function insertRecord(el, c) {
  const cat = catOf(c);
  const primaryCat = PRIMARY_MODULE[state.primary] || state.primary;
  const order = k => (k === primaryCat && k !== 'errors' && k !== 'leads' ? -1 : CAT_ORDER.indexOf(k));
  const wrap = $('#cards');
  let sec = wrap.querySelector(`.cat[data-cat="${cat}"]`);
  if (!sec) {
    const [title, icon] = CATS[cat];
    sec = h('section', { class: 'cat', dataset: { cat, order: order(cat) } },
      h('div', { class: 'sh' }, h('h2', { style: 'display:flex;align-items:center;gap:7px' }, ic(icon, 'ic ic-sm'), title), h('span', { class: 'count' })),
      h('div', { class: 'recs' }));
    const after = [...wrap.querySelectorAll('.cat')].find(x => +x.dataset.order > order(cat));
    if (after) wrap.insertBefore(sec, after); else wrap.append(sec);
  }
  $('.recs', sec).append(el);
  $('.count', sec).textContent = plural($('.recs', sec).children.length, 'fiche', 'fiches');
}

/* ------------------------------------------------------------- dossier */

/** Ajoute ou retire une fiche du dossier ; renvoie true si elle est désormais épinglée. */
function togglePin(c) {
  const id = cardId(c);
  const i = state.dossier.findIndex(d => cardId(d) === id);
  let on;
  if (i >= 0) { state.dossier.splice(i, 1); toast('Retiré du dossier'); on = false; }
  else {
    const startKind = state.current?.events?.find(e => e.type === 'start')?.kind;
    state.dossier.push({ ...c, pinnedAt: new Date().toISOString(), query: c.query || state.current?.q, queryKind: c.queryKind || startKind || state.current?.kind });
    toast('Ajouté au dossier');
    on = true;
  }
  store.set('dossier', state.dossier);
  renderDossier();
  return on;
}

/** Relations établies par les données : une fiche épinglée lors de la recherche A
    propose un pivot dont la valeur est une autre recherche B du dossier. */
function dossierRelations() {
  const queries = new Map();
  for (const c of state.dossier) if (c.query && !queries.has(norm(c.query))) queries.set(norm(c.query), { q: c.query, kind: c.queryKind });
  const edges = [];
  const seen = new Set();
  for (const c of state.dossier) {
    if (!c.query) continue;
    const pivots = [...(c.pivots || []), ...(c.items || []).map(i => i.pivot).filter(Boolean)];
    for (const p of pivots) {
      const to = norm(p.value);
      const key = norm(c.query) + '>' + to;
      if (to === norm(c.query) || !queries.has(to) || seen.has(key)) continue;
      seen.add(key);
      edges.push({ from: queries.get(norm(c.query)), to: queries.get(to), via: c.title, source: c.source });
    }
  }
  return { nodes: [...queries.values()], edges };
}

function relationGraph(nodes, edges) {
  const W = 340, BW = 124, BH = 36;
  const H = nodes.length <= 2 ? 120 : 270, cx = W / 2, cy = H / 2;
  const pos = new Map();
  nodes.forEach((n, i) => {
    let xy;
    if (nodes.length === 1) xy = [cx, cy];
    else if (nodes.length === 2) xy = [i ? W - BW / 2 - 8 : BW / 2 + 8, cy];
    else { const a = -Math.PI / 2 + (i * 2 * Math.PI) / nodes.length; xy = [cx + 100 * Math.cos(a), cy + 100 * Math.sin(a)]; }
    pos.set(norm(n.q), xy);
  });
  const el = (tag, attrs, text) => { const e = document.createElementNS(SVGNS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); if (text) e.textContent = text; return e; };
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Graphe des relations entre recherches' });
  const mk = el('marker', { id: 'arr', viewBox: '0 0 10 10', refX: '9', refY: '5', markerWidth: '7', markerHeight: '7', orient: 'auto-start-reverse' });
  mk.append(el('path', { d: 'M0,0 L10,5 L0,10 z', fill: '#6f747d' }));
  svg.append(el('defs', {})); svg.firstChild.append(mk);
  // part du trait masquée par une boîte (intersection rayon / rectangle)
  const clip = (dx, dy) => Math.min((BW / 2 + 3) / (Math.abs(dx) || 1e-6), (BH / 2 + 3) / (Math.abs(dy) || 1e-6), 0.45);
  for (const e of edges) {
    const [x1, y1] = pos.get(norm(e.from.q)), [x2, y2] = pos.get(norm(e.to.q));
    const dx = x2 - x1, dy = y2 - y1, t = clip(dx, dy);
    svg.append(el('line', { class: 'g-edge', x1: x1 + dx * t, y1: y1 + dy * t, x2: x2 - dx * t, y2: y2 - dy * t, 'marker-end': 'url(#arr)' }));
  }
  for (const n of nodes) {
    const [x, y] = pos.get(norm(n.q));
    const g = el('g', { class: 'g-node' });
    g.append(el('title', {}, n.q));
    g.append(el('rect', { x: x - BW / 2, y: y - BH / 2, width: BW, height: BH, rx: 4 }));
    g.append(el('text', { x: x - BW / 2 + 8, y: y - 3, class: 'k' }, KIND_LABEL[n.kind] || 'Recherche'));
    g.append(el('text', { x: x - BW / 2 + 8, y: y + 12 }, n.q.length > 17 ? n.q.slice(0, 16) + '…' : n.q));
    svg.append(g);
  }
  return h('div', { class: 'graph' }, svg);
}

function renderDossier() {
  const items = state.dossier;
  const cnt = $('#dossier-count');
  cnt.hidden = !items.length;
  cnt.textContent = String(items.length);
  $('#dossier-empty').hidden = !!items.length;
  $('#dossier-body').hidden = !items.length;
  $$('#dossier-tools button').forEach(b => { b.disabled = !items.length; b.style.opacity = items.length ? '' : '.45'; });
  const wrap = $('#dossier-cards');
  wrap.replaceChildren();
  if (!items.length) return;

  // Synthèse
  const sources = new Set(items.map(c => provenance(c).org || c.source));
  const queries = new Set(items.map(c => norm(c.query)).filter(Boolean));
  const times = items.map(c => Date.parse(c.pinnedAt)).filter(Boolean).sort((a, b) => a - b);
  const days = times.length ? Math.round((times[times.length - 1] - times[0]) / 86400000) + 1 : 0;
  $('#dossier-stats').replaceChildren(
    h('div', {}, h('b', { text: items.length }), h('span', { text: items.length > 1 ? 'éléments' : 'élément' })),
    h('div', {}, h('b', { text: sources.size }), h('span', { text: sources.size > 1 ? 'sources' : 'source' })),
    h('div', {}, h('b', { text: queries.size }), h('span', { text: queries.size > 1 ? 'recherches' : 'recherche' })),
    h('div', {}, h('b', { text: days ? days + ' j' : '—' }), h('span', { text: 'période' })),
  );

  // Relations
  const { nodes, edges } = dossierRelations();
  const g = $('#dossier-graph');
  g.replaceChildren();
  $('#dossier-rel-count').textContent = edges.length ? plural(edges.length, 'lien', 'liens') : '';
  if (!edges.length) {
    g.append(h('div', { class: 'empty' }, ic('network'), 'Aucune relation établie. Une relation apparaît quand une fiche épinglée renvoie (pivot) vers une autre recherche de ce dossier.'));
  } else {
    const linked = nodes.filter(n => edges.some(e => e.from === n || e.to === n));
    if (linked.length <= 8) g.append(relationGraph(linked, edges));
    g.append(h('ul', { class: 'rel' }, edges.map(e => h('li', {},
      h('b', { text: e.from.q }), ic('arrow-right'), h('b', { text: e.to.q }),
      h('span', { class: 'via', text: `via « ${e.via} » · ${provenance(e).org || e.source}` })))));
  }

  // Chronologie : recherches (historique) et épinglages
  const evs = [];
  for (const c of items) if (c.pinnedAt) evs.push({ ts: Date.parse(c.pinnedAt), q: false, title: c.title, sub: `Épinglé · ${provenance(c).org || c.source}` + (c.query ? ` · « ${c.query} »` : '') });
  for (const x of state.history) if (queries.has(norm(x.q))) evs.push({ ts: x.ts, q: true, title: `Recherche « ${x.q} »`, sub: `${KIND_LABEL[x.kind] || x.kind} · ${plural(x.cards || 0, 'fiche', 'fiches')}` + (x.hits ? ` · ${plural(x.hits, 'compte', 'comptes')}` : '') });
  evs.sort((a, b) => a.ts - b.ts);
  const tl = h('ol', { class: 'tl' });
  let day = '';
  for (const e of evs) {
    const d = fmtDate(e.ts);
    if (d !== day) { day = d; tl.append(h('span', { class: 'day', text: d })); }
    tl.append(h('li', {}, h('span', { class: 'time', text: fmtTime(e.ts) }), h('span', { class: 'node' }, h('i', { class: e.q ? 'q' : null })),
      h('div', { class: 'what' }, h('div', { text: e.title }), h('div', { class: 's', text: e.sub }))));
  }
  $('#dossier-timeline').replaceChildren(tl);

  // Éléments et preuves (ordre d'épinglage)
  $('#dossier-items-count').textContent = plural(items.length, 'élément', 'éléments');
  for (const c of items) wrap.append(renderRecord(c, { inDossier: true }));
  $('#print-head').textContent = `Exporté le ${fmtDateTime(Date.now())} · ${plural(items.length, 'élément', 'éléments')} · ${plural(sources.size, 'source', 'sources')}`;
}

function dossierMarkdown() {
  const items = state.dossier;
  const { edges } = dossierRelations();
  const queries = [...new Map(items.filter(c => c.query).map(c => [norm(c.query), c])).values()];
  const out = ['# Dossier OSINT//FR', '', `Exporté le ${fmtDateTime(Date.now())} · ${plural(items.length, 'élément', 'éléments')}`, ''];
  out.push('Statuts : Source officielle = registre public ; Constaté = observé lors de la recherche ; Probable = détection automatique à confirmer ; Déduit = calcul local ; Approximatif = estimation d\'un service tiers ; À confirmer = homonymes possibles ; Non vérifié = piste sans donnée collectée.', '');
  if (queries.length) { out.push('## Recherches', ''); for (const c of queries) out.push(`- ${c.query}${c.queryKind ? ` (${KIND_LABEL[c.queryKind] || c.queryKind})` : ''}`); out.push(''); }
  if (edges.length) { out.push('## Relations', ''); for (const e of edges) out.push(`- ${e.from.q} → ${e.to.q} (via « ${e.via} », ${e.source})`); out.push(''); }
  out.push('## Éléments', '', items.map(c => cardToText(c, { level: 3 })).join('\n\n---\n\n'));
  return out.join('\n');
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
  const wrap = $('#history-list');
  wrap.replaceChildren();
  const f = norm($('#history-filter').value);
  const list = f ? state.history.filter(x => norm(x.q).includes(f) || norm(KIND_LABEL[x.kind]).includes(f)) : state.history;
  if (!list.length) wrap.append(h('div', { class: 'empty' }, ic(f ? 'list-filter' : 'history'), f ? 'Aucune recherche ne correspond au filtre.' : 'Aucune recherche enregistrée.'));
  for (const x of list) wrap.append(historyRow(x));
  $('#history-clear').disabled = !state.history.length;
  if (!$('#welcome').hidden) renderRecent();
}

/* ------------------------------------------------------------- réglages */

function depLabel() { return state.settings.dep ? (DEPARTEMENTS.find(d => d.split(' ')[0] === state.settings.dep) || state.settings.dep) : 'France entière'; }

function applySettings() {
  document.body.classList.toggle('no-scan', !state.settings.scan);
  $('#zone-label').textContent = depLabel();
  Matrix.toggle(state.settings.matrix);
}

function saveSettings() { store.set('settings', state.settings); applySettings(); }

function fillSettings() {
  const depOpts = () => [h('option', { value: '', text: 'France entière' }), ...DEPARTEMENTS.map(d => h('option', { value: d.split(' ')[0], text: d }))];
  for (const id of ['#set-dep', '#adv-dep']) { $(id).replaceChildren(...depOpts()); $(id).value = state.settings.dep; }
  const scopes = state.status?.scopes || { 'fr+top': 'Sites français + 500 sites mondiaux' };
  const val = state.settings.scope in scopes ? state.settings.scope : (state.status?.default_scope || 'fr+top');
  for (const id of ['#set-scope', '#adv-scope']) { $(id).replaceChildren(...Object.entries(scopes).map(([k, v]) => h('option', { value: k, text: v }))); $(id).value = val; }
  $('#set-timeout').value = state.settings.timeout;
  $('#set-timeout-val').textContent = state.settings.timeout;
  $('#set-matrix').checked = state.settings.matrix;
  $('#set-scan').checked = state.settings.scan;
  $('#set-wake').checked = state.settings.wake;
}

/* ------------------------------------------------------------- vues */

function showView(name) {
  $$('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
  $$('.tab').forEach(t => { const on = t.dataset.view === name; t.classList.toggle('active', on); if (on) t.setAttribute('aria-current', 'page'); else t.removeAttribute('aria-current'); });
}

function bindUI() {
  $('#search-form').addEventListener('submit', e => { e.preventDefault(); search($('#q').value, state.kind, { force: true }); });
  $('#q').addEventListener('input', onInput);
  $('#btn-clear').addEventListener('click', () => { $('#q').value = ''; onInput(); showHome(); $('#q').focus(); });
  $('#btn-stop').addEventListener('click', () => state.running?.abort());
  $$('.tab').forEach(t => t.addEventListener('click', () => {
    // « Recherche » touché depuis l'écran de résultats : retour à l'accueil
    if (t.dataset.view === 'search' && $('#view-search').classList.contains('active') && !state.running && state.current) { $('#q').value = ''; onInput(); showHome(); }
    showView(t.dataset.view);
  }));
  $('#recent-all').addEventListener('click', () => showView('history'));
  $('#history-filter').addEventListener('input', renderHistory);

  const setDep = v => { state.settings.dep = v; saveSettings(); state.cache.clear(); $('#set-dep').value = v; $('#adv-dep').value = v; };
  const setScope = v => { state.settings.scope = v; saveSettings(); state.cache.clear(); $('#set-scope').value = v; $('#adv-scope').value = v; };
  $('#set-dep').addEventListener('change', e => setDep(e.target.value));
  $('#adv-dep').addEventListener('change', e => setDep(e.target.value));
  $('#set-scope').addEventListener('change', e => setScope(e.target.value));
  $('#adv-scope').addEventListener('change', e => setScope(e.target.value));
  $('#set-timeout').addEventListener('input', e => { state.settings.timeout = +e.target.value; $('#set-timeout-val').textContent = e.target.value; saveSettings(); });
  $('#set-matrix').addEventListener('change', e => { state.settings.matrix = e.target.checked; saveSettings(); });
  $('#set-scan').addEventListener('change', e => { state.settings.scan = e.target.checked; saveSettings(); });
  $('#set-wake').addEventListener('change', e => { state.settings.wake = e.target.checked; saveSettings(); });
  $('#btn-logout').addEventListener('click', async () => { await fetch('api/logout', { method: 'POST', credentials: 'same-origin' }); showLogin(); });

  $('#history-clear').addEventListener('click', () => { if (confirm("Effacer tout l'historique ?")) { state.history = []; store.set('history', []); renderHistory(); renderDossier(); } });
  $('#dossier-clear').addEventListener('click', () => { if (confirm('Vider le dossier ? Les éléments épinglés seront supprimés de cet appareil.')) { state.dossier = []; store.set('dossier', []); renderDossier(); } });
  $('#dossier-md').addEventListener('click', () => copy(dossierMarkdown()));
  $('#dossier-json').addEventListener('click', () => download(`dossier-osint-${Date.now()}.json`, JSON.stringify(state.dossier, null, 2), 'application/json'));
  $('#dossier-print').addEventListener('click', () => {
    renderDossier();
    try { window.print(); } catch { toast('Impression indisponible : utilise Partager'); }
  });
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

/* ------------------------------------------------------------- pluie matricielle (option) */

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
    ctx.fillStyle = 'rgba(12,13,15,0.14)';
    ctx.fillRect(0, 0, innerWidth, innerHeight);
    ctx.font = fs + 'px ui-monospace, Menlo, monospace';
    ctx.fillStyle = '#10b981';
    for (let i = 0; i < cols.length; i++) {
      const y = cols[i] * fs;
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
      cv.hidden = !v;
      if (v) start(); else { stop(); ctx?.clearRect(0, 0, cv.width, cv.height); }
    },
  };
})();

/* ------------------------------------------------------------- démarrage */

$('#login-form').addEventListener('submit', async e => {
  e.preventDefault();
  const btn = $('#login-form button');
  btn.disabled = true;
  btn.textContent = 'Vérification…';
  $('#login-error').textContent = '';
  let ok = false;
  try { ok = await login($('#login-token').value.trim()); } catch { $('#login-error').textContent = 'Serveur injoignable.'; }
  btn.disabled = false;
  btn.textContent = 'Se connecter';
  if (!ok) { if (!$('#login-error').textContent) $('#login-error').textContent = 'Jeton refusé.'; return; }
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
