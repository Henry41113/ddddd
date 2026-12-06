import fs from 'node:fs';
import path from 'node:path';
import { EventEmitter } from 'node:events';

const MAX_EVENTS = 120;
const MAX_SESSIONS = 60;
const MAX_CASH_POINTS = 600;
const MAX_CAPTURES = 24;

export const SOURCE_IDS = ['psnAuth', 'presence', 'playtime', 'trophies', 'activities', 'captures', 'vision', 'manual'];

const SOURCE_LABELS = {
  psnAuth: 'Connexion PSN',
  presence: 'Présence PSN',
  playtime: 'Temps de jeu PSN',
  trophies: 'Trophées PSN',
  activities: 'Activités PS5',
  captures: 'Captures cloud PS5',
  vision: 'Agent vision (HUD en direct)',
  manual: 'Saisie manuelle',
};

function emptyState(mode) {
  const sources = {};
  for (const id of SOURCE_IDS) {
    sources[id] = { id, label: SOURCE_LABELS[id], status: 'idle', message: null, lastOk: null, lastError: null, nextAt: null };
  }
  return {
    meta: { mode, startedAt: new Date().toISOString(), demoReason: null },
    sources,
    profile: null,
    game: { titleId: null, npCommunicationId: null, imageUrl: null },
    presence: { online: false, platform: null, playingGta6: false, titleName: null, gameStatus: null, lastOnline: null, checkedAt: null },
    session: { active: false, startedAt: null },
    sessions: [],
    playtime: { totalSec: null, playCount: null, firstPlayed: null, lastPlayed: null, baselineAt: null },
    trophies: { list: [], summary: null, story: null, lastUpdated: null },
    activities: { items: [], checkedAt: null },
    captures: [],
    hud: { cash: null, wanted: null, health: null, armor: null, character: null, updatedAt: null, fps: null },
    cashHistory: [],
    gameStats: { fields: {}, updatedAt: null, source: null },
    events: [],
  };
}

/**
 * État central de l'application. Toutes les sources écrivent ici ;
 * le serveur diffuse l'état complet (limité à 4 fois par seconde) aux navigateurs.
 */
export class Store extends EventEmitter {
  constructor({ dataDir, mode }) {
    super();
    this.file = path.join(dataDir, `state.${mode}.json`);
    this.state = emptyState(mode);
    this.#load();
    this.saveTimer = null;
  }

  #load() {
    if (!fs.existsSync(this.file)) return;
    try {
      const saved = JSON.parse(fs.readFileSync(this.file, 'utf8'));
      // On ne restaure que l'historique durable ; le « direct » repart de zéro.
      for (const key of ['profile', 'game', 'sessions', 'playtime', 'trophies', 'captures', 'cashHistory', 'gameStats', 'events', 'activities']) {
        if (saved[key] !== undefined) this.state[key] = saved[key];
      }
      if (saved.hud) this.state.hud = { ...this.state.hud, cash: saved.hud.cash ?? null };
    } catch (err) {
      console.warn(`[store] impossible de relire ${this.file} : ${err.message}`);
    }
  }

  get() {
    return this.state;
  }

  /** Applique une mutation puis notifie. */
  update(mutator) {
    mutator(this.state);
    this.#changed();
  }

  setSource(id, patch) {
    const src = this.state.sources[id];
    if (!src) return;
    Object.assign(src, patch);
    if (patch.status === 'ok') {
      src.lastOk = new Date().toISOString();
      src.lastError = null;
    }
    if (patch.status === 'error') src.lastError = new Date().toISOString();
    this.#changed();
  }

  pushEvent(type, text, extra = {}) {
    const event = { t: new Date().toISOString(), type, text, ...extra };
    this.state.events.unshift(event);
    this.state.events.length = Math.min(this.state.events.length, MAX_EVENTS);
    this.emit('event', event);
    this.#changed();
    return event;
  }

  pushSession(session) {
    this.state.sessions.unshift(session);
    this.state.sessions.length = Math.min(this.state.sessions.length, MAX_SESSIONS);
    this.#changed();
  }

  pushCash(value, t = new Date().toISOString()) {
    const hist = this.state.cashHistory;
    const last = hist[hist.length - 1];
    if (last && last[1] === value) return;
    hist.push([t, value]);
    if (hist.length > MAX_CASH_POINTS) hist.splice(0, hist.length - MAX_CASH_POINTS);
  }

  addCapture(capture) {
    if (this.state.captures.some((c) => c.id === capture.id)) return false;
    this.state.captures.unshift(capture);
    this.state.captures.length = Math.min(this.state.captures.length, MAX_CAPTURES);
    this.#changed();
    return true;
  }

  #changed() {
    this.emit('change');
    if (this.saveTimer) return;
    this.saveTimer = setTimeout(() => {
      this.saveTimer = null;
      this.saveNow();
    }, 5000);
  }

  saveNow() {
    try {
      fs.writeFileSync(this.file + '.tmp', JSON.stringify(this.state));
      fs.renameSync(this.file + '.tmp', this.file);
    } catch (err) {
      console.warn(`[store] sauvegarde impossible : ${err.message}`);
    }
  }
}
