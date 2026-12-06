// Sessions de jeu et ingestion des données « vision » (HUD) et des stats du menu du jeu.
import { GTA6 } from './gta6.js';

export function formatDuration(sec) {
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  return h ? `${h} h ${String(m).padStart(2, '0')}` : `${m} min`;
}

const money = (v) => `${v < 0 ? '−' : '+'}$${Math.abs(v).toLocaleString('en-US')}`;

export function startSession(store, { at = new Date(), approx = false } = {}) {
  const s = store.get();
  if (s.session.active) return;
  store.update((st) => {
    st.session = {
      active: true,
      startedAt: at.toISOString(),
      approx,
      cashStart: st.hud.cash,
      trophiesAtStart: st.trophies.summary?.got ?? null,
      maxWanted: 0,
    };
  });
  store.pushEvent('session', approx ? 'Partie de GTA VI détectée (déjà en cours au démarrage)' : 'Session GTA VI démarrée');
}

export function endSession(store, { at = new Date() } = {}) {
  const s = store.get();
  if (!s.session.active) return null;
  const durationSec = Math.max(0, Math.round((at - Date.parse(s.session.startedAt)) / 1000));
  const got = s.trophies.summary?.got ?? null;
  const record = {
    startedAt: s.session.startedAt,
    endedAt: at.toISOString(),
    durationSec,
    approx: Boolean(s.session.approx),
    cashDelta: s.hud.cash !== null && s.session.cashStart !== null && s.session.cashStart !== undefined ? s.hud.cash - s.session.cashStart : null,
    trophies: got !== null && s.session.trophiesAtStart !== null ? got - s.session.trophiesAtStart : null,
    maxWanted: s.session.maxWanted || 0,
  };
  store.pushSession(record);
  store.update((st) => {
    st.session = { active: false, startedAt: null };
  });
  store.pushEvent('session', `Session terminée : ${formatDuration(durationSec)}`);
  return record;
}

function clampNumber(value, min, max, integer = false) {
  if (value === null || value === undefined || value === '') return undefined;
  const n = Number(value);
  if (!Number.isFinite(n) || n < min || n > max) return undefined;
  return integer ? Math.round(n) : Math.round(n * 10) / 10;
}

/** Lecture du HUD envoyée par l'agent vision (OCR du flux Remote Play / carte d'acquisition). */
export function ingestHud(store, body = {}) {
  const clean = {
    cash: clampNumber(body.cash, -1e10, 1e12, true),
    wanted: clampNumber(body.wanted, 0, GTA6.maxWanted, true),
    health: clampNumber(body.health, 0, 100),
    armor: clampNumber(body.armor, 0, 100),
    fps: clampNumber(body.fps, 0, 240),
  };
  if (typeof body.character === 'string' && body.character.length <= 24) clean.character = body.character;
  for (const k of Object.keys(clean)) if (clean[k] === undefined) delete clean[k];
  if (!Object.keys(clean).length) return { accepted: 0 };

  const before = { ...store.get().hud };
  const now = new Date().toISOString();
  store.update((st) => {
    Object.assign(st.hud, clean, { updatedAt: now });
    if (clean.cash !== undefined) store.pushCash(clean.cash, now);
    if (st.session.active && clean.wanted !== undefined) st.session.maxWanted = Math.max(st.session.maxWanted || 0, clean.wanted);
    if (st.session.active && (st.session.cashStart === null || st.session.cashStart === undefined) && clean.cash !== undefined) {
      st.session.cashStart = clean.cash;
    }
  });

  if (clean.wanted !== undefined && before.wanted !== null && clean.wanted > before.wanted && clean.wanted >= 2) {
    store.pushEvent('wanted', `Niveau de recherche ${'★'.repeat(clean.wanted)} (${clean.wanted}/${GTA6.maxWanted})`);
  }
  if (clean.wanted === 0 && before.wanted >= 2) store.pushEvent('wanted', 'Police semée, plus recherché');
  if (clean.cash !== undefined && before.cash !== null && Math.abs(clean.cash - before.cash) >= 5000) {
    store.pushEvent('cash', `Argent ${money(clean.cash - before.cash)} → $${clean.cash.toLocaleString('en-US')}`);
  }
  store.setSource('vision', {
    status: 'ok',
    message: `${clean.fps ? `${clean.fps} lectures/s · ` : ''}${body.source || 'agent'}`,
  });
  return { accepted: Object.keys(clean).length };
}

/** Valeurs lues dans PAUSE > PROGRESSION > STATS (OCR) ou saisies à la main. */
export function ingestStats(store, fields = {}, source = 'ocr') {
  const clean = {};
  for (const [k, v] of Object.entries(fields).slice(0, 250)) {
    const key = String(k).replace(/\s+/g, ' ').trim().slice(0, 60);
    const value = String(v ?? '').replace(/\s+/g, ' ').trim().slice(0, 40);
    if (key && value) clean[key] = value;
  }
  const n = Object.keys(clean).length;
  if (!n) return { accepted: 0 };
  store.update((st) => {
    st.gameStats.fields = { ...st.gameStats.fields, ...clean };
    st.gameStats.updatedAt = new Date().toISOString();
    st.gameStats.source = source;
  });
  const sourceId = source === 'manual' ? 'manual' : 'vision';
  store.setSource(sourceId, { status: 'ok', message: `${n} valeur(s) du menu Stats reçue(s)` });
  store.pushEvent('stats', `Stats du jeu mises à jour : ${n} valeur(s) (${source === 'manual' ? 'saisie manuelle' : 'OCR'})`);
  return { accepted: n };
}
