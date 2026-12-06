import fs from 'node:fs';
import { pipeline } from 'node:stream/promises';
import { Readable } from 'node:stream';

const NP = 'https://m.np.playstation.com/api';
const DMS = 'https://dms.api.playstation.com/api';

// Requête persistée de l'app PlayStation pour les Activités PS5 (cartes d'activité / Aide au jeu).
// Sony peut changer ce hash : il est surchargeable via PSN_ACTIVITIES_HASH.
const ACTIVITIES_HASH = process.env.PSN_ACTIVITIES_HASH || 'a4957cb760b6e61419dcc683e9f08285226df1a0653c503afacef233dc497bdb';

export class PsnHttpError extends Error {
  constructor(status, url, body) {
    super(`HTTP ${status} sur ${new URL(url).pathname}${body?.error?.message ? ` : ${body.error.message}` : ''}`);
    this.status = status;
    this.body = body;
  }
}

export class PsnRateLimitError extends PsnHttpError {
  constructor(url, retryAfterSec) {
    super(429, url, null);
    this.message = `limite de requêtes PSN atteinte, pause de ${retryAfterSec} s`;
    this.retryAfterMs = retryAfterSec * 1000;
  }
}

/** Client minimal de l'API (non officielle) du PlayStation Network. */
export class PsnClient {
  constructor(auth, { lang = 'fr-FR' } = {}) {
    this.auth = auth;
    this.lang = lang;
    this.calls = []; // horodatage des appels, pour afficher le budget de requêtes
  }

  budget() {
    const since = Date.now() - 15 * 60 * 1000;
    this.calls = this.calls.filter((t) => t > since);
    return this.calls.length;
  }

  async request(url, { method = 'GET', headers = {}, body, raw = false, retry = true } = {}) {
    const token = await this.auth.getAccessToken();
    this.calls.push(Date.now());
    const res = await fetch(url, {
      method,
      headers: {
        Authorization: `Bearer ${token}`,
        'Accept-Language': this.lang,
        'Content-Type': 'application/json',
        ...headers,
      },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (res.status === 401 && retry) {
      await this.auth.getAccessToken({ force: true });
      return this.request(url, { method, headers, body, raw, retry: false });
    }
    if (res.status === 429) {
      throw new PsnRateLimitError(url, Number(res.headers.get('retry-after')) || 120);
    }
    if (raw) return res;
    const json = await res.json().catch(() => null);
    if (!res.ok) throw new PsnHttpError(res.status, url, json);
    if (json?.error) throw new PsnHttpError(res.status, url, json);
    return json;
  }

  // ─── Compte ──────────────────────────────────────────────────────────
  async getAccountDevices() {
    return this.request(`${DMS}/v1/devices/accounts/me?includeFields=device,systemData&platform=PS5,PS4,PS3,PSVita`);
  }

  async getProfile() {
    return this.request(`${NP}/userProfile/v1/internal/users/me/profiles`);
  }

  async getTrophySummary() {
    return this.request(`${NP}/trophy/v1/users/me/trophySummary`);
  }

  // ─── Présence (« en train de jouer à… ») ────────────────────────────
  async getPresence(accountId) {
    // withOwnGameTitleInfo=true est nécessaire pour voir son propre jeu en cours.
    return this.request(`${NP}/userProfile/v1/internal/users/${accountId}/basicPresences?type=primary&withOwnGameTitleInfo=true`);
  }

  // ─── Temps de jeu ────────────────────────────────────────────────────
  async getPlayedGames({ limit = 200, offset = 0 } = {}) {
    const q = new URLSearchParams({ categories: 'ps4_game,ps5_native_game', limit, offset });
    return this.request(`${NP}/gamelist/v2/users/me/titles?${q}`);
  }

  // ─── Trophées ────────────────────────────────────────────────────────
  async getTrophyTitles({ limit = 100, offset = 0 } = {}) {
    return this.request(`${NP}/trophy/v1/users/me/trophyTitles?limit=${limit}&offset=${offset}`);
  }

  async getTrophyTitlesForTitleIds(titleIds) {
    const q = new URLSearchParams({ npTitleIds: titleIds.join(','), includeNotEarnedTrophyIds: 'true' });
    return this.request(`${NP}/trophy/v1/users/me/titles/trophyTitles?${q}`);
  }

  async getTitleTrophies(npCommunicationId) {
    return this.request(`${NP}/trophy/v1/npCommunicationIds/${npCommunicationId}/trophyGroups/all/trophies`);
  }

  async getEarnedTrophies(npCommunicationId) {
    return this.request(`${NP}/trophy/v1/users/me/npCommunicationIds/${npCommunicationId}/trophyGroups/all/trophies`);
  }

  // ─── Activités PS5 (progression de missions exposée par le jeu, si supportée) ─
  async getActivities(npTitleId) {
    const variables = { hasHelpOnly: false, npTitleId, taskLimit: 6, subtaskLimit: 6, shouldFetchConcept: false };
    const extensions = { persistedQuery: { version: 1, sha256Hash: ACTIVITIES_HASH } };
    const q = new URLSearchParams({
      operationName: 'metGetActivities',
      variables: JSON.stringify(variables),
      extensions: JSON.stringify(extensions),
    });
    const json = await this.request(`${NP}/graphql/v1/op?${q}`);
    if (json?.errors?.length) {
      const e = json.errors[0];
      const status = e.extensions?.statusCode || 500;
      throw new PsnHttpError(status, `${NP}/graphql/v1/op`, { error: { message: e.message } });
    }
    return json;
  }

  // ─── Captures envoyées automatiquement par la PS5 dans le cloud (14 jours) ──
  async getCaptures({ limit = 30 } = {}) {
    const res = await this.request(`${NP}/gameMediaService/v2/c2s/category/cloudMediaGallery/ugcType/all?limit=${limit}`, { raw: true });
    if (res.status === 429) throw new PsnRateLimitError(res.url, 120);
    const json = await res.json().catch(() => null);
    if (!res.ok) throw new PsnHttpError(res.status, res.url, json);
    // Les fichiers sont servis par CloudFront : l'API renvoie des cookies signés
    // qu'il faut recopier en paramètres d'URL pour télécharger.
    const cookies = {};
    for (const c of res.headers.getSetCookie?.() || []) {
      const [pair] = c.split(';');
      const i = pair.indexOf('=');
      cookies[pair.slice(0, i).trim()] = pair.slice(i + 1).trim();
    }
    return { items: json?.ugcDocument || [], cookies };
  }

  static signCloudFront(url, cookies) {
    const k = cookies['CloudFront-Key-Pair-Id'];
    const s = cookies['CloudFront-Signature'];
    const p = cookies['CloudFront-Policy'];
    if (!url || !k || !s || !p) return url;
    const sep = url.includes('?') ? '&' : '?';
    return `${url}${sep}Key-Pair-Id=${encodeURIComponent(k)}&Signature=${encodeURIComponent(s)}&Policy=${encodeURIComponent(p)}`;
  }

  async download(url, dest) {
    const res = await fetch(url);
    if (!res.ok || !res.body) throw new Error(`téléchargement refusé (HTTP ${res.status})`);
    await pipeline(Readable.fromWeb(res.body), fs.createWriteStream(dest));
  }
}
