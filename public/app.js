// Tableau de bord : reçoit l'état complet par WebSocket et redessine.
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const NS = 'http://www.w3.org/2000/svg';

let state = null;
let clockSkew = 0;
let filter = 'all';
const GRADES = { platinum: 'Platine', gold: 'Or', silver: 'Argent', bronze: 'Bronze' };
const EVENT_ICONS = { trophy: '🏆', session: '🎮', wanted: '🚨', cash: '💵', capture: '📸', stats: '📊', progress: '📈', status: '💬', activity: '✅' };

// ─── Formats ───────────────────────────────────────────────────────────
const now = () => Date.now() + clockSkew;
function hms(sec) {
  if (sec === null || sec === undefined) return '—';
  sec = Math.max(0, Math.floor(sec));
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}
function hm(sec) {
  if (sec === null || sec === undefined) return '—';
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60);
  return h ? `${h} h ${String(m).padStart(2, '0')}` : `${m} min`;
}
const money = (v) => (v === null || v === undefined ? '—' : `${v < 0 ? '−' : ''}$${Math.abs(v).toLocaleString('en-US')}`);
function compactMoney(v, step = Math.abs(v)) {
  const a = Math.abs(v);
  const unit = a >= 1e6 ? 1e6 : a >= 1e3 ? 1e3 : 1;
  const digits = unit === 1 ? 0 : Math.min(2, Math.max(0, Math.ceil(-Math.log10(step / unit))));
  const s = `${(a / unit).toFixed(digits)}${unit === 1e6 ? 'M' : unit === 1e3 ? 'K' : ''}`;
  return `${v < 0 ? '−' : ''}$${s}`;
}
const time = (iso) => (iso ? new Date(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }) : '');
const date = (iso) => (iso ? new Date(iso).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' }) : '');
function ago(iso) {
  if (!iso) return 'jamais';
  const s = Math.round((now() - Date.parse(iso)) / 1000);
  if (s < 60) return `il y a ${Math.max(0, s)} s`;
  if (s < 3600) return `il y a ${Math.round(s / 60)} min`;
  if (s < 86400) return `il y a ${Math.round(s / 3600)} h`;
  return `le ${date(iso)}`;
}

// ─── Connexion temps réel ──────────────────────────────────────────────
let ws = null;
let retryTimer = null;
function connect() {
  clearTimeout(retryTimer);
  if (ws && ws.readyState <= 1) return;
  ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
  ws.onmessage = (e) => {
    const msg = JSON.parse(e.data);
    if (msg.type === 'state') {
      state = msg.data;
      clockSkew = Date.parse(state.now) - Date.now();
      render();
    } else if (msg.type === 'event') {
      toast(msg.data);
    }
  };
  ws.onopen = () => setLive(true);
  ws.onclose = () => { setLive(false); retryTimer = setTimeout(connect, 2000); };
}
// L'iPhone coupe la connexion quand l'app passe en arrière-plan : on la rouvre dès le retour.
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') connect(); });
addEventListener('pageshow', () => connect());
addEventListener('online', () => connect());
function setLive(on) {
  $('liveBadge').className = `live ${on ? 'on' : 'off'}`;
  $('liveText').textContent = on ? 'En direct' : 'Reconnexion…';
}
function toast(ev) {
  if (!['trophy', 'session', 'wanted', 'capture', 'activity'].includes(ev.type)) return;
  notice(`${EVENT_ICONS[ev.type] || '•'} ${ev.text}`);
}
function notice(text) {
  const el = document.createElement('div');
  el.className = 'toast';
  el.textContent = text;
  $('toasts').append(el);
  setTimeout(() => el.remove(), 6000);
}

// ─── Rendu ─────────────────────────────────────────────────────────────
function render() {
  if (!state) return;
  const s = state;
  $('playerName').textContent = s.profile?.onlineId || 'Joueur';
  $('trophyLevel').textContent = s.profile?.trophyLevel ? `niveau de trophées ${s.profile.trophyLevel}` : '';
  const banner = $('demoBanner');
  banner.hidden = s.meta.mode !== 'demo';
  if (!banner.hidden) banner.textContent = `Mode démo (${s.meta.demoReason || 'données simulées'}) : renseigne PSN_NPSSO dans .env puis relance « npm start » pour voir tes vraies données.`;

  renderPresence(s);
  renderTicking();
  renderHud(s);
  renderTrophies(s);
  renderStory(s);
  renderSessions(s);
  renderStats(s);
  renderActivities(s);
  renderCaptures(s);
  renderEvents(s);
  renderSources(s);
}

function renderPresence(s) {
  const p = s.presence;
  $('presenceTitle').textContent = p.playingGta6 ? 'En jeu · GTA VI' : p.online ? 'En ligne' : 'Hors ligne';
  $('presenceDetail').textContent = p.playingGta6
    ? (p.gameStatus ? `« ${p.gameStatus} »` : `Sur ${p.platform || 'PS5'}`)
    : p.online ? (p.titleName ? `Joue à ${p.titleName}` : 'Menu de la PS5') : (p.lastOnline ? `Vu ${ago(p.lastOnline)}` : '');
}

// Mis à jour chaque seconde, sans attendre le serveur.
function renderTicking() {
  if (!state) return;
  const s = state;
  const active = s.session.active;
  const elapsed = active ? (now() - Date.parse(s.session.startedAt)) / 1000 : null;
  $('sessionTimer').textContent = active ? hms(elapsed) : '—';
  $('sessionHint').textContent = active
    ? `depuis ${time(s.session.startedAt)}${s.session.approx ? ' (début approximatif)' : ''}`
    : (s.sessions[0] ? `dernière : ${hm(s.sessions[0].durationSec)} le ${date(s.sessions[0].endedAt)}` : 'aucune session');
  const pt = s.playtime;
  if (pt.totalSec !== null) {
    let total = pt.totalSec;
    if (active) {
      const from = Math.max(Date.parse(s.session.startedAt), pt.baselineAt ? Date.parse(pt.baselineAt) : 0);
      total += Math.max(0, (now() - from) / 1000);
    }
    $('totalTime').textContent = hms(total);
    $('totalHint').textContent = `${pt.playCount ?? '?'} lancements · compteur PSN ${hm(pt.totalSec)}`;
  }
}

function renderHud(s) {
  const h = s.hud;
  $('hudCash').textContent = money(h.cash);
  const start = s.session.cashStart;
  const delta = h.cash !== null && start !== null && start !== undefined ? h.cash - start : null;
  $('hudCashDelta').textContent = delta === null ? '' : `${delta >= 0 ? '▲' : '▼'} ${money(delta)} cette session`;
  const wanted = h.wanted ?? 0;
  $('hudWanted').innerHTML = Array.from({ length: 6 }, (_, i) => `<span class="${i < wanted ? 'on' : 'off'}">★</span>`).join('');
  $('hudWanted').setAttribute('aria-label', `Niveau de recherche ${wanted} sur 6`);
  for (const [k, id] of [['health', 'hudHealth'], ['armor', 'hudArmor']]) {
    const v = h[k];
    $(id).style.width = `${v ?? 0}%`;
    $(id).classList.toggle('low', k === 'health' && v !== null && v < 30);
    $(`${id}Txt`).textContent = v === null || v === undefined ? '—' : `${Math.round(v)} %`;
  }
  $('hudSource').textContent = s.sources.vision.status === 'ok' ? `agent vision · ${ago(h.updatedAt)}` : 'agent vision inactif';
  const sinceSession = s.session.active ? s.cashHistory.filter(([t]) => Date.parse(t) >= Date.parse(s.session.startedAt)) : s.cashHistory.slice(-120);
  drawLine($('cashChart'), sinceSession);
}

const CUP = (grade) => `<svg class="cup" viewBox="0 0 24 24" aria-hidden="true"><path fill="var(--${grade})" d="M6 3h12v2h3v3a5 5 0 0 1-4.6 5A6 6 0 0 1 13 16.9V19h3v2H8v-2h3v-2.1A6 6 0 0 1 7.6 13 5 5 0 0 1 3 8V5h3V3zm0 4H5v1a3 3 0 0 0 1.2 2.4A6 6 0 0 1 6 9V7zm12 0v2a6 6 0 0 1-.2 1.4A3 3 0 0 0 19 8V7h-1z"/></svg>`;

function renderTrophies(s) {
  const t = s.trophies;
  const sum = t.summary;
  if (sum) {
    $('trophyCount').textContent = `${sum.got}/${sum.total}`;
    $('trophyHint').textContent = `${sum.percent} % · ${sum.points} pts`;
    $('grades').innerHTML = Object.keys(GRADES).map((g) =>
      `<div class="grade">${CUP(g)}<div><b>${sum.earned[g]}</b><span class="muted">/${sum.defined[g]}</span><div class="muted">${GRADES[g]}</div></div></div>`).join('');
  }
  const spoilers = $('spoilers').checked;
  const counters = t.list.filter((x) => x.target && !x.earned && x.progress !== null && (!x.hidden || spoilers));
  $('counters').innerHTML = counters.length
    ? counters.sort((a, b) => b.progress / b.target - a.progress / a.target).map((x) => {
      const pct = Math.min(100, (x.progress / x.target) * 100);
      return `<div class="counter"><div class="row"><span>${esc(x.name)}</span><span class="mono">${x.progress.toLocaleString('fr-FR')} / ${x.target.toLocaleString('fr-FR')}</span></div>
        <div class="bar" title="${pct.toFixed(1)} %"><span style="width:${pct}%"></span></div></div>`;
    }).join('')
    : '<p class="empty-text">Aucun compteur en cours (ou trophées pas encore synchronisés).</p>';

  const list = t.list
    .filter((x) => filter === 'all' || (filter === 'earned' ? x.earned : !x.earned))
    .sort((a, b) => (b.earned - a.earned) || (Date.parse(b.earnedAt || 0) - Date.parse(a.earnedAt || 0)) || a.id - b.id);
  $('trophyList').innerHTML = list.map((x) => {
    const masked = x.hidden && !x.earned && !spoilers;
    const meta = x.earned
      ? `${date(x.earnedAt)}${x.earnedRate !== null ? `<br>${x.earnedRate} % des joueurs` : ''}`
      : x.target && x.progress !== null ? `${x.progress}/${x.target}` : (x.earnedRate !== null ? `${x.earnedRate} %` : '');
    return `<li class="${x.earned ? 'earned' : 'locked'}">${CUP(x.type)}
      <div><div class="t-name">${masked ? 'Trophée caché' : esc(x.name)}</div><div class="t-detail">${masked ? 'Coche « Afficher les trophées cachés » pour le voir' : esc(x.detail)}</div></div>
      <div class="t-meta">${meta}</div></li>`;
  }).join('') || '<li class="empty-text">Trophées en cours de synchronisation…</li>';
}

function renderStory(s) {
  const st = s.trophies.story;
  const official = Object.entries(s.gameStats.fields || {}).find(([k, v]) => /story|histoire/i.test(k) && /%/.test(v));
  if (official) {
    $('storyValue').textContent = official[1].replace(/\s/g, '');
    $('storyHint').textContent = `menu du jeu · ${st ? st.current : ''}`;
  } else if (st) {
    $('storyValue').textContent = `~${st.estimatePercent} %`;
    $('storyHint').textContent = `estimé via trophées · ${st.current}`;
  }
  if (!st) {
    $('storySteps').innerHTML = '<li>En attente des trophées d\'histoire…</li>';
    return;
  }
  let currentMarked = false;
  $('storySteps').innerHTML = st.steps.map((step) => {
    let cls = step.earned ? 'done' : '';
    if (!step.earned && !currentMarked) { cls = 'current'; currentMarked = true; }
    return `<li class="${cls}">${esc(step.label)}<small>${step.earned ? `terminé le ${date(step.earnedAt)}` : cls ? 'en cours' : 'à venir'}</small></li>`;
  }).join('');
  $('storyNote').textContent = 'Les étapes viennent des trophées de chapitre. Le pourcentage exact (« Story Completion ») est lu dans le menu Stats du jeu quand il est disponible.';
}

function renderSessions(s) {
  const list = s.sessions.slice(0, 14).reverse();
  const total = s.sessions.reduce((a, x) => a + x.durationSec, 0);
  $('sessionsSummary').textContent = s.sessions.length ? `${s.sessions.length} sessions · ${hm(total)} · moyenne ${hm(total / s.sessions.length)}` : '';
  drawBars($('sessionChart'), list);
  $('sessionTable').innerHTML = `<thead><tr><th>Date</th><th>Durée</th><th>Argent</th><th>Trophées</th><th>Recherché max</th></tr></thead><tbody>${
    s.sessions.map((x) => `<tr><td>${date(x.startedAt)} ${time(x.startedAt)}</td><td>${hm(x.durationSec)}</td><td>${x.cashDelta === null ? '—' : money(x.cashDelta)}</td><td>${x.trophies ?? '—'}</td><td>${x.maxWanted ? '★'.repeat(x.maxWanted) : '—'}</td></tr>`).join('')}</tbody>`;
}

function renderStats(s) {
  const f = s.gameStats.fields || {};
  const keys = Object.keys(f);
  $('statsSource').textContent = s.gameStats.updatedAt ? `${s.gameStats.source === 'manual' ? 'saisie manuelle' : 'OCR'} · ${ago(s.gameStats.updatedAt)}` : 'aucune donnée';
  $('statsList').innerHTML = keys.length
    ? keys.map((k) => `<div><dt>${esc(k)}</dt><dd>${esc(f[k])}</dd></div>`).join('')
    : '<p class="empty-text">Rien pour l\'instant. Prends une capture du menu Stats (bouton Créer) : elle sera récupérée depuis le cloud et lue par l\'agent vision.</p>';
}

function renderActivities(s) {
  const items = s.activities.items || [];
  const src = s.sources.activities;
  $('activityList').innerHTML = items.length
    ? items.map((a) => `<li><b>${esc(a.name)}</b> <span class="muted">${esc(a.status || '')}${a.completionRate !== null ? ` · ${a.completionRate} %` : ''}${a.remainingSec ? ` · ~${hm(a.remainingSec)} restantes` : ''}</span>
        ${a.tasks.length ? `<div class="muted">${a.tasks.map((t) => `${t.status === 'COMPLETED' ? '✔' : '○'} ${esc(t.name)}`).join(' · ')}</div>` : ''}</li>`).join('')
    : `<li class="empty-text">${esc(src.message || 'Pas encore interrogé.')}</li>`;
}

function renderCaptures(s) {
  $('captureGrid').innerHTML = s.captures.length
    ? s.captures.slice(0, 12).map((c) => `<a href="${esc(c.file)}" target="_blank" rel="noopener"><img src="${esc(c.file)}" alt="Capture GTA VI du ${date(c.uploadedAt)}" loading="lazy"><span>${c.kind === 'video' ? '▶ clip' : c.ocr === 'done' ? 'lue par OCR' : 'capture'} · ${date(c.uploadedAt)}</span></a>`).join('')
    : '<p class="empty-text">Aucune capture GTA VI dans le cloud. Active PS5 → Paramètres → Captures → Envoi automatique.</p>';
}

function renderEvents(s) {
  $('eventList').innerHTML = s.events.slice(0, 60).map((e) =>
    `<li><time>${time(e.t)}</time><span class="ico" aria-hidden="true">${EVENT_ICONS[e.type] || '•'}</span><span>${esc(e.text)}</span></li>`).join('')
    || '<li class="empty-text">Le journal se remplira pendant que tu joues.</li>';
}

const STATUS_FR = { ok: 'OK', error: 'erreur', pending: 'connexion', waiting: 'en attente', unavailable: 'indisponible', disabled: 'désactivé', idle: 'inactif' };
function renderSources(s) {
  $('budget').textContent = s.meta.psnCalls15m !== undefined ? `${s.meta.psnCalls15m} requêtes PSN / 15 min` : '';
  $('sourceList').innerHTML = Object.values(s.sources).map((src) =>
    `<li><span class="st ${src.status}" aria-hidden="true"></span><span><b>${esc(src.label)}</b> · ${STATUS_FR[src.status] || src.status}${src.lastOk ? ` · ${ago(src.lastOk)}` : ''}</span>
      <span class="msg">${esc(src.message || '')}</span></li>`).join('');
}

// ─── Graphiques SVG (une série chacun, survol avec info-bulle) ──────────
const tip = $('tooltip');
function showTip(e, html) {
  tip.innerHTML = html;
  tip.hidden = false;
  const x = Math.min(e.clientX + 12, innerWidth - tip.offsetWidth - 8);
  tip.style.left = `${x}px`;
  tip.style.top = `${e.clientY - tip.offsetHeight - 10}px`;
}
const hideTip = () => { tip.hidden = true; };
function el(name, attrs = {}, parent) {
  const node = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  parent?.append(node);
  return node;
}
function niceMax(v) {
  if (v <= 0) return 1;
  const p = 10 ** Math.floor(Math.log10(v));
  return Math.ceil(v / p) * p;
}

function drawLine(box, points) {
  if (points.length < 2) {
    box.innerHTML = '<div class="empty">La courbe d\'argent apparaît quand l\'agent vision lit le HUD (Remote Play ou carte d\'acquisition).</div>';
    $('cashRange').textContent = '';
    return;
  }
  const W = box.clientWidth || 600, H = box.clientHeight || 150, L = 52, R = 8, T = 8, B = 20;
  const ts = points.map(([t]) => Date.parse(t));
  const vs = points.map(([, v]) => v);
  let min = Math.min(...vs), max = Math.max(...vs);
  if (min === max) { min -= 1000; max += 1000; }
  const pad = (max - min) * 0.1;
  min -= pad; max += pad;
  const x = (t) => L + ((t - ts[0]) / Math.max(1, ts[ts.length - 1] - ts[0])) * (W - L - R);
  const y = (v) => T + (1 - (v - min) / (max - min)) * (H - T - B);
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `Argent de ${money(vs[0])} à ${money(vs[vs.length - 1])}` });
  const grid = el('g', { class: 'grid' }, svg);
  const axis = el('g', { class: 'axis' }, svg);
  for (let i = 0; i <= 3; i++) {
    const v = min + ((max - min) * i) / 3;
    el('line', { x1: L, x2: W - R, y1: y(v), y2: y(v) }, grid);
    el('text', { x: L - 6, y: y(v) + 3, 'text-anchor': 'end' }, axis).textContent = compactMoney(Math.round(v), (max - min) / 3);
  }
  el('text', { x: L, y: H - 4 }, axis).textContent = time(points[0][0]);
  el('text', { x: W - R, y: H - 4, 'text-anchor': 'end' }, axis).textContent = time(points[points.length - 1][0]);
  // Escalier : l'argent change par sauts.
  let d = `M${x(ts[0])},${y(vs[0])}`;
  for (let i = 1; i < ts.length; i++) d += `H${x(ts[i])}V${y(vs[i])}`;
  el('path', { d, fill: 'none', stroke: 'var(--series-2)', 'stroke-width': 2, 'stroke-linejoin': 'round' }, svg);
  const last = el('circle', { cx: x(ts[ts.length - 1]), cy: y(vs[vs.length - 1]), r: 4, fill: 'var(--series-2)', stroke: 'var(--surface-1)', 'stroke-width': 2 }, svg);
  last.setAttribute('aria-hidden', 'true');
  const cross = el('line', { y1: T, y2: H - B, stroke: 'var(--text-secondary)', 'stroke-dasharray': '3 3', opacity: 0 }, svg);
  const dot = el('circle', { r: 4, fill: 'var(--series-2)', stroke: 'var(--surface-1)', 'stroke-width': 2, opacity: 0 }, svg);
  const hit = el('rect', { x: L, y: T, width: W - L - R, height: H - T - B, fill: 'transparent' }, svg);
  hit.addEventListener('mousemove', (e) => {
    const rect = svg.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * W;
    let i = 0;
    while (i < ts.length - 1 && x(ts[i + 1]) <= px) i++;
    cross.setAttribute('x1', px); cross.setAttribute('x2', px); cross.setAttribute('opacity', 1);
    dot.setAttribute('cx', px); dot.setAttribute('cy', y(vs[i])); dot.setAttribute('opacity', 1);
    showTip(e, `<b>${money(vs[i])}</b> · ${time(points[i][0])}`);
  });
  hit.addEventListener('mouseleave', () => { cross.setAttribute('opacity', 0); dot.setAttribute('opacity', 0); hideTip(); });
  box.replaceChildren(svg);
  $('cashRange').textContent = `· ${money(vs[0])} → ${money(vs[vs.length - 1])}`;
}

function drawBars(box, sessions) {
  if (!sessions.length) {
    box.innerHTML = '<div class="empty">Les sessions apparaîtront ici après ta première partie suivie.</div>';
    return;
  }
  const W = box.clientWidth || 600, H = box.clientHeight || 150, L = 40, R = 8, T = 8, B = 20;
  const maxH = niceMax(Math.max(...sessions.map((s) => s.durationSec)) / 3600);
  const slot = (W - L - R) / sessions.length;
  const bw = Math.min(24, slot - 2);
  const y = (h) => T + (1 - h / maxH) * (H - T - B);
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Durée des sessions récentes en heures' });
  const grid = el('g', { class: 'grid' }, svg);
  const axis = el('g', { class: 'axis' }, svg);
  for (let i = 0; i <= 3; i++) {
    const v = (maxH * i) / 3;
    el('line', { x1: L, x2: W - R, y1: y(v), y2: y(v) }, grid);
    el('text', { x: L - 6, y: y(v) + 3, 'text-anchor': 'end' }, axis).textContent = `${Number.isInteger(v) ? v : v.toFixed(1)} h`;
  }
  sessions.forEach((s, i) => {
    const h = s.durationSec / 3600;
    const cx = L + slot * i + slot / 2;
    const top = y(h), base = y(0), r = Math.min(4, bw / 2, base - top);
    // Coins arrondis seulement en haut, base droite sur l'axe.
    const d = `M${cx - bw / 2},${base}V${top + r}Q${cx - bw / 2},${top} ${cx - bw / 2 + r},${top}H${cx + bw / 2 - r}Q${cx + bw / 2},${top} ${cx + bw / 2},${top + r}V${base}Z`;
    el('path', { d, fill: 'var(--series-1)' }, svg);
    if (i === 0 || i === sessions.length - 1 || sessions.length <= 8) {
      el('text', { x: cx, y: H - 4, 'text-anchor': 'middle' }, axis).textContent = date(s.startedAt);
    }
    const hit = el('rect', { x: cx - slot / 2, y: T, width: slot, height: H - T - B, fill: 'transparent' }, svg);
    hit.addEventListener('mousemove', (e) => showTip(e, `<b>${hm(s.durationSec)}</b> · ${date(s.startedAt)} ${time(s.startedAt)}${s.cashDelta !== null ? `<br>${money(s.cashDelta)}` : ''}${s.trophies ? `<br>${s.trophies} trophée(s)` : ''}`));
    hit.addEventListener('mouseleave', hideTip);
  });
  box.replaceChildren(svg);
}

// ─── Interactions ──────────────────────────────────────────────────────
document.querySelectorAll('.filters button').forEach((b) => b.addEventListener('click', () => {
  filter = b.dataset.filter;
  document.querySelectorAll('.filters button').forEach((x) => x.classList.toggle('on', x === b));
  render();
}));
$('spoilers').addEventListener('change', render);
$('manualForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const form = new FormData(e.target);
  const res = await fetch('/api/manual/stats', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ fields: { [form.get('key')]: form.get('value') } }),
  });
  if (res.ok) e.target.reset();
  else notice(`⚠ ${(await res.json().catch(() => ({}))).error || `erreur ${res.status}`}`);
});

// ─── Ouvrir sur l'iPhone (bouton visible seulement sur le PC du serveur) ──
let phoneInfo = null;
function phoneHtml(info) {
  const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  if (!info.listening) {
    return `<p class="phone-warn">Le serveur n'écoute que sur ce PC. Mets <code>HOST=0.0.0.0</code> dans le fichier <code>.env</code>, puis relance <code>npm start</code>.</p>`;
  }
  if (!info.links.length) {
    return `<p class="phone-warn">Aucune adresse Wi-Fi ou Ethernet trouvée sur ce PC. Branche-le au même réseau que ton iPhone, puis rouvre cette fenêtre.</p>`;
  }
  const [main, ...others] = info.links;
  return `<div class="qr" role="img" aria-label="QR code vers ${esc(main.url)}">${main.svg}</div>
    <span class="phone-url">${esc(main.url)}</span>
    <ol class="phone-steps">
      <li>Mets l'iPhone sur le même Wi-Fi que ce PC.</li>
      <li>Vise ce QR code avec l'appareil photo, puis touche le lien.</li>
      <li>Dans Safari : bouton Partager, puis « Sur l'écran d'accueil ». Le tableau de bord s'ouvre ensuite comme une app, en plein écran.</li>
    </ol>
    ${others.length ? `<p class="phone-alt">Autres adresses de ce PC : ${others.map((l) => `<a href="${esc(l.url)}">${esc(l.ip)}</a>${l.kind === 'tailscale' ? ' (Tailscale)' : ''}`).join(', ')}</p>` : ''}
    ${info.keyEnabled ? '<p class="phone-alt">Le lien contient ta clé d\'accès : ne le partage pas.</p>' : ''}`;
}
$('phoneBtn').addEventListener('click', async () => {
  try {
    phoneInfo = await (await fetch('/api/connect')).json();
  } catch { /* on garde la dernière réponse */ }
  if (!phoneInfo) return;
  $('phoneBody').innerHTML = phoneHtml(phoneInfo);
  $('phoneDialog').showModal();
});
$('phoneDialog').addEventListener('click', (e) => { if (e.target === $('phoneDialog')) $('phoneDialog').close(); });
fetch('/api/connect').then((r) => (r.ok ? r.json() : null)).then((info) => {
  phoneInfo = info && info.available !== false ? info : null;
  $('phoneBtn').hidden = !phoneInfo;
}).catch(() => {});
addEventListener('resize', () => render());

setInterval(renderTicking, 1000);
fetch('/api/state').then((r) => r.json()).then((s) => { state = s; clockSkew = Date.parse(s.now) - Date.now(); render(); }).catch(() => {});
connect();
