import fs from 'node:fs';
import path from 'node:path';
import { PsnAuth, PsnAuthError } from '../psn/auth.js';
import { PsnClient, PsnHttpError, PsnRateLimitError } from '../psn/client.js';
import { PollLoop } from './loop.js';
import { startSession, endSession } from '../session.js';
import {
  isGta6Name, parseIsoDuration, readPresence, findGta6InGameList,
  mergeTrophies, summarizeTrophies, storyFromTrophies, diffTrophies, parseActivities,
} from '../gta6.js';

/** « fetch failed » -> message lisible avec la cause réseau. */
function explain(err) {
  if (err?.message === 'fetch failed') {
    const c = err.cause || {};
    return `réseau : PlayStation Network injoignable (${c.code || c.message || 'connexion refusée'})`;
  }
  return err?.message || String(err);
}

const GRADE_FR = { platinum: 'Platine', gold: 'Or', silver: 'Argent', bronze: 'Bronze' };
const DEFS_TTL = 24 * 3600 * 1000;

/**
 * Collecte « en direct » depuis le PlayStation Network :
 * présence (session en cours + statut riche), temps de jeu, trophées (+ compteurs de progression),
 * Activités PS5 et captures envoyées dans le cloud.
 */
export class PsnCollector {
  constructor({ config, store, log = console }) {
    this.config = config;
    this.store = store;
    this.log = log;
    this.auth = new PsnAuth({ npsso: config.psn.npsso, dataDir: config.dataDir, log });
    this.client = new PsnClient(this.auth, { lang: config.psn.lang });
    this.accountId = null;
    this.missedPresence = 0;
    this.defsCacheFile = path.join(config.dataDir, `trophy-defs.${config.psn.lang}.json`);
    this.loops = {};
  }

  get playing() {
    return this.store.get().session.active;
  }

  async start() {
    await this.#bootstrapWithRetry();
    const p = this.config.poll;
    const mk = (name, run, interval) => {
      this.loops[name] = new PollLoop({
        name,
        run,
        interval,
        onError: (err) => this.#handleError(name, err),
        onSchedule: (at) => this.store.setSource(name, { nextAt: at.toISOString() }),
      });
    };
    mk('presence', () => this.#presence(), () => (this.playing ? p.presenceActive : p.presenceIdle));
    mk('playtime', () => this.#playtime(), () => (this.playing ? p.playtime : 15 * 60_000));
    mk('trophies', () => this.#trophies(), () => (this.playing ? p.trophiesActive : p.trophiesIdle));
    if (this.config.psn.enableActivities) {
      mk('activities', () => this.#activities(), () => (this.playing ? p.activities : 30 * 60_000));
    } else {
      this.store.setSource('activities', { status: 'disabled', message: 'désactivé (ENABLE_ACTIVITIES=0)' });
    }
    if (this.config.psn.enableCaptures) {
      mk('captures', () => this.#captures(), () => (this.playing ? p.captures : 3 * 60_000));
    } else {
      this.store.setSource('captures', { status: 'disabled', message: 'désactivé (ENABLE_CAPTURES=0)' });
    }
    // Démarrages échelonnés pour ne pas envoyer toutes les requêtes en même temps.
    const order = ['presence', 'playtime', 'trophies', 'activities', 'captures'];
    order.forEach((name, i) => this.loops[name]?.start(i * 2500));
  }

  stop() {
    Object.values(this.loops).forEach((l) => l.stop());
  }

  async #bootstrapWithRetry() {
    let delay = 15_000;
    for (;;) {
      try {
        await this.#bootstrap();
        return;
      } catch (err) {
        this.store.setSource('psnAuth', { status: 'error', message: explain(err) });
        this.log.error(`[psn] connexion impossible : ${explain(err)}`);
        if (err instanceof PsnAuthError && /NPSSO/.test(err.message)) delay = 5 * 60_000;
        await new Promise((r) => setTimeout(r, delay));
        delay = Math.min(delay * 2, 10 * 60_000);
      }
    }
  }

  async #bootstrap() {
    this.store.setSource('psnAuth', { status: 'pending', message: 'connexion au PlayStation Network…' });
    await this.auth.getAccessToken();
    const devices = await this.client.getAccountDevices();
    this.accountId = devices.accountId;
    const consoles = (devices.accountDevices || []).map((d) => d.deviceType).filter(Boolean);
    const [profile, summary] = await Promise.all([
      this.client.getProfile().catch(() => null),
      this.client.getTrophySummary().catch(() => null),
    ]);
    const avatars = profile?.avatars || [];
    this.store.update((st) => {
      st.profile = {
        onlineId: profile?.onlineId || null,
        avatarUrl: (avatars.find((a) => a.size === 'xl') || avatars[avatars.length - 1])?.url || null,
        isPlus: Boolean(profile?.isPlus),
        trophyLevel: summary?.trophyLevel ?? null,
        trophyTier: summary?.tier ?? null,
        consoles,
      };
      if (this.config.psn.titleIdOverride) st.game.titleId = this.config.psn.titleIdOverride;
      if (this.config.psn.npCommIdOverride) st.game.npCommunicationId = this.config.psn.npCommIdOverride;
    });
    this.store.setSource('psnAuth', {
      status: 'ok',
      message: `connecté${profile?.onlineId ? ` : ${profile.onlineId}` : ''}${consoles.includes('PS5') ? ' · PS5 liée' : ''}${this.auth.hasDuid ? '' : ' · sans duid'}`,
    });
  }

  #handleError(source, err) {
    this.log.warn(`[psn:${source}] ${explain(err)}`);
    if (err instanceof PsnRateLimitError) {
      this.store.setSource(source, { status: 'error', message: err.message });
      return err.retryAfterMs;
    }
    if (err instanceof PsnAuthError) {
      this.store.setSource('psnAuth', { status: 'error', message: err.message });
      this.store.setSource(source, { status: 'error', message: 'connexion PSN perdue' });
      return 5 * 60_000;
    }
    if (source === 'activities' && err instanceof PsnHttpError && (err.status === 403 || err.status === 404)) {
      this.store.setSource(source, {
        status: 'unavailable',
        message: this.auth.hasDuid
          ? 'refusé par le PSN (jeu non compatible Activités ou requête GraphQL modifiée par Sony)'
          : 'refusé : le jeton PSN n\'a pas de duid',
      });
      return 60 * 60_000;
    }
    this.store.setSource(source, { status: 'error', message: explain(err) });
    return null;
  }

  #meta() {
    this.store.update((st) => {
      st.meta.psnCalls15m = this.client.budget();
    });
  }

  // ─── Présence ──────────────────────────────────────────────────────────
  async #presence() {
    const raw = await this.client.getPresence(this.accountId || 'me');
    const p = readPresence(raw, this.store.get().game.titleId || this.config.psn.titleIdOverride);
    const before = this.store.get();
    const wasPlaying = before.session.active;
    const prevStatus = before.presence.gameStatus;

    this.store.update((st) => {
      st.presence = { ...p, checkedAt: new Date().toISOString() };
      if (p.playingGta6) {
        if (p.titleId) st.game.titleId = st.game.titleId || p.titleId;
        if (p.iconUrl && !st.game.imageUrl) st.game.imageUrl = p.iconUrl;
      }
    });

    if (p.playingGta6) {
      this.missedPresence = 0;
      if (!wasPlaying) {
        // Au tout premier relevé, la partie était déjà lancée : début approximatif.
        startSession(this.store, { approx: !before.presence.checkedAt });
        this.loops.trophies?.trigger(3000);
        this.loops.playtime?.trigger(6000);
        this.loops.activities?.trigger(9000);
      } else if (p.gameStatus && p.gameStatus !== prevStatus) {
        this.store.pushEvent('status', `Statut PSN : « ${p.gameStatus} »`);
      }
    } else if (wasPlaying) {
      // Hystérésis : on attend 2 relevés négatifs avant de clore la session.
      this.missedPresence += 1;
      if (this.missedPresence >= 2) {
        this.missedPresence = 0;
        endSession(this.store);
        this.loops.playtime?.trigger(60_000);
        this.loops.trophies?.trigger(5000);
        this.loops.captures?.trigger(90_000);
      }
    }

    const msg = !p.online
      ? 'hors ligne'
      : p.playingGta6
        ? `en jeu sur ${p.platform || 'PS5'}${p.gameStatus ? ` · « ${p.gameStatus} »` : ''}`
        : `en ligne${p.titleName ? ` · ${p.titleName}` : ' · menu PS5'}`;
    this.store.setSource('presence', { status: 'ok', message: msg });
    this.#meta();
  }

  // ─── Temps de jeu ──────────────────────────────────────────────────────
  async #playtime() {
    let found = null;
    for (let offset = 0; offset <= 600 && !found; offset += 200) {
      const res = await this.client.getPlayedGames({ limit: 200, offset });
      found = findGta6InGameList(res.titles || [], this.config.psn.titleIdOverride);
      if (!res.nextOffset || (res.titles || []).length < 200) break;
    }
    if (!found) {
      this.store.setSource('playtime', { status: 'waiting', message: 'GTA VI n\'apparaît pas encore dans tes jeux joués' });
      return;
    }
    const totalSec = parseIsoDuration(found.playDuration);
    const now = new Date().toISOString();
    this.store.update((st) => {
      const pt = st.playtime;
      if (pt.totalSec !== totalSec) pt.baselineAt = now;
      pt.totalSec = totalSec;
      pt.playCount = found.playCount ?? null;
      pt.firstPlayed = found.firstPlayedDateTime || null;
      pt.lastPlayed = found.lastPlayedDateTime || null;
      st.game.titleId = st.game.titleId || found.titleId;
      st.game.name = found.localizedName || found.name;
      const art = found.concept?.media?.images?.find((i) => /MASTER|GAMEHUB|FOUR_BY_THREE/.test(i.type));
      st.game.imageUrl = st.game.imageUrl || found.localizedImageUrl || found.imageUrl || art?.url || null;
      st.game.bannerUrl = art?.url || st.game.bannerUrl || null;
    });
    this.store.setSource('playtime', { status: 'ok', message: `${Math.floor(totalSec / 3600)} h au compteur PSN · ${found.playCount ?? '?'} lancements` });
    this.#meta();
  }

  // ─── Trophées ──────────────────────────────────────────────────────────
  async #resolveNpCommId() {
    const st = this.store.get();
    if (st.game.npCommunicationId) return st.game.npCommunicationId;
    let id = null;
    if (st.game.titleId) {
      const res = await this.client.getTrophyTitlesForTitleIds([st.game.titleId]).catch(() => null);
      id = res?.titles?.[0]?.trophyTitles?.[0]?.npCommunicationId || null;
    }
    for (let offset = 0; !id && offset < 500; offset += 100) {
      const res = await this.client.getTrophyTitles({ limit: 100, offset });
      const hit = (res.trophyTitles || []).find((t) => isGta6Name(t.trophyTitleName));
      if (hit) id = hit.npCommunicationId;
      if (!res.nextOffset) break;
    }
    if (id) this.store.update((s) => { s.game.npCommunicationId = id; });
    return id;
  }

  async #definitions(npCommId) {
    if (this.defs?.id === npCommId && Date.now() - this.defs.at < DEFS_TTL) return this.defs.trophies;
    try {
      const cached = JSON.parse(fs.readFileSync(this.defsCacheFile, 'utf8'));
      if (cached.id === npCommId && Date.now() - cached.at < DEFS_TTL) {
        this.defs = cached;
        return cached.trophies;
      }
    } catch { /* pas de cache */ }
    const res = await this.client.getTitleTrophies(npCommId);
    this.defs = { id: npCommId, at: Date.now(), trophies: res.trophies || [] };
    fs.writeFileSync(this.defsCacheFile, JSON.stringify(this.defs));
    return this.defs.trophies;
  }

  async #trophies() {
    const npCommId = await this.#resolveNpCommId();
    if (!npCommId) {
      this.store.setSource('trophies', { status: 'waiting', message: 'liste de trophées GTA VI introuvable (lance le jeu une fois)' });
      return;
    }
    const defs = await this.#definitions(npCommId);
    const earned = await this.client.getEarnedTrophies(npCommId);
    const list = mergeTrophies(defs, earned.trophies || []);
    const before = this.store.get().trophies.list;
    const { unlocked, progressed } = diffTrophies(before, list);
    const summary = summarizeTrophies(list);
    this.store.update((st) => {
      st.trophies = { list, summary, story: storyFromTrophies(list), lastUpdated: new Date().toISOString() };
    });
    for (const t of unlocked) {
      const rare = t.earnedRate !== null ? ` · ${t.earnedRate} % des joueurs` : '';
      this.store.pushEvent('trophy', `Trophée ${GRADE_FR[t.type] || ''} débloqué : ${t.name}${rare}`, { trophyId: t.id, grade: t.type });
    }
    for (const p of progressed.slice(0, 5)) {
      this.store.pushEvent('progress', `${p.trophy.name} : ${p.to}/${p.trophy.target}`, { trophyId: p.trophy.id });
    }
    this.store.setSource('trophies', { status: 'ok', message: `${summary.got}/${summary.total} trophées · ${summary.percent} %` });
    this.#meta();
  }

  // ─── Activités PS5 ─────────────────────────────────────────────────────
  async #activities() {
    const titleId = this.store.get().game.titleId;
    if (!titleId) {
      this.store.setSource('activities', { status: 'waiting', message: 'en attente de l\'identifiant du jeu (PPSA…)' });
      return;
    }
    const items = parseActivities(await this.client.getActivities(titleId)) || [];
    const before = new Map(this.store.get().activities.items.map((a) => [a.id, a]));
    this.store.update((st) => {
      st.activities = { items, checkedAt: new Date().toISOString() };
    });
    for (const a of items) {
      const prev = before.get(a.id);
      if (prev && prev.status !== 'COMPLETED' && a.status === 'COMPLETED') this.store.pushEvent('activity', `Activité terminée : ${a.name}`);
    }
    this.store.setSource('activities', {
      status: items.length ? 'ok' : 'unavailable',
      message: items.length ? `${items.length} activité(s) suivie(s)` : 'le jeu n\'expose aucune Activité PS5 pour ce compte',
    });
    this.#meta();
  }

  // ─── Captures cloud ───────────────────────────────────────────────────
  async #captures() {
    const { items, cookies } = await this.client.getCaptures({ limit: 30 });
    const known = new Set(this.store.get().captures.map((c) => c.id));
    const fresh = items
      .filter((i) => isGta6Name(i.sceTitleName) && !known.has(String(i.id)))
      .slice(0, 6);
    let added = 0;
    for (const item of fresh.reverse()) {
      const id = String(item.id);
      const safe = id.replace(/[^a-zA-Z0-9_-]/g, '').slice(0, 80);
      const isShot = Number(item.ugcType) === 1;
      const src = isShot ? (item.screenshotUrl || item.downloadUrl) : item.largePreviewImage;
      if (!src || !safe) continue;
      const file = path.join(this.config.dataDir, 'captures', `${safe}.jpg`);
      try {
        await this.client.download(PsnClient.signCloudFront(src, cookies), file);
      } catch (err) {
        this.log.warn(`[psn:captures] ${id} : ${err.message}`);
        continue;
      }
      const ok = this.store.addCapture({
        id,
        kind: isShot ? 'screenshot' : 'video',
        file: `/captures/${safe}.jpg`,
        uploadedAt: item.uploadDate || new Date().toISOString(),
        durationSec: item.videoDuration ?? null,
        ocr: isShot ? 'pending' : null,
      });
      if (ok) {
        added += 1;
        this.store.pushEvent('capture', isShot ? 'Nouvelle capture d\'écran GTA VI récupérée' : 'Nouveau clip GTA VI dans le cloud');
      }
    }
    const total = items.filter((i) => isGta6Name(i.sceTitleName)).length;
    this.store.setSource('captures', {
      status: 'ok',
      message: `${total} capture(s) GTA VI dans le cloud${added ? ` · ${added} nouvelle(s)` : ''}`,
    });
    this.#meta();
  }
}
