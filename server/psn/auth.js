import fs from 'node:fs';
import path from 'node:path';

// Paramètres OAuth de l'application mobile PlayStation, tels qu'utilisés par les
// bibliothèques communautaires (psn-api, PSNAWP). Ce ne sont pas des secrets personnels.
const OAUTH = 'https://ca.account.sony.com/api/authz/v3/oauth';
const CLIENT_ID = '09515159-7237-4370-9b40-3806e67c0891';
const BASIC = 'Basic MDk1MTUxNTktNzIzNy00MzcwLTliNDAtMzgwNmU2N2MwODkxOnVjUGprYTV0bnRCMktxc1A=';
const REDIRECT = 'com.scee.psxandroid.scecompcall://redirect';
const SCOPE = 'psn:mobile.v2.core psn:clientapp';
// Renvoie (302) un "duid" d'appareil : certains endpoints (Activités GraphQL) le demandent.
const DUID_URL = 'https://web.np.playstation.com/api/session/v1/signin?redirect_uri=https://store.playstation.com&smcid=web:store';

export class PsnAuthError extends Error {}

/**
 * NPSSO -> code d'autorisation -> jetons (accès 1 h, rafraîchissement ~60 jours).
 * Les jetons sont mis en cache dans data/psn-tokens.json (fichier ignoré par git).
 */
export class PsnAuth {
  constructor({ npsso, dataDir, log = console }) {
    this.npsso = npsso;
    this.file = path.join(dataDir, 'psn-tokens.json');
    this.log = log;
    this.tokens = this.#read();
    this.pending = null;
  }

  #read() {
    try {
      const t = JSON.parse(fs.readFileSync(this.file, 'utf8'));
      // Jetons d'un autre compte (NPSSO changé) : on les jette.
      if (t.npssoHint && t.npssoHint !== this.#hint()) return null;
      return t;
    } catch {
      return null;
    }
  }

  #hint() {
    return this.npsso ? this.npsso.slice(-6) : null;
  }

  #write() {
    fs.writeFileSync(this.file, JSON.stringify({ ...this.tokens, npssoHint: this.#hint() }, null, 2), { mode: 0o600 });
  }

  get hasDuid() {
    return Boolean(this.tokens?.duid);
  }

  /** Jeton d'accès valide (rafraîchi ou renouvelé si nécessaire). */
  async getAccessToken({ force = false } = {}) {
    if (this.pending) return this.pending;
    const now = Date.now();
    const t = this.tokens;
    if (!force && t?.accessToken && t.accessExpiresAt - now > 60_000) return t.accessToken;
    this.pending = (async () => {
      try {
        if (t?.refreshToken && t.refreshExpiresAt - now > 60_000) {
          try {
            await this.#refresh();
            return this.tokens.accessToken;
          } catch (err) {
            this.log.warn(`[psn] rafraîchissement refusé (${err.message}), nouvelle connexion avec le NPSSO`);
          }
        }
        await this.login();
        return this.tokens.accessToken;
      } finally {
        this.pending = null;
      }
    })();
    return this.pending;
  }

  async #fetchDuid() {
    try {
      const res = await fetch(DUID_URL, { redirect: 'manual' });
      const location = res.headers.get('location');
      if (!location) return null;
      return new URL(location).searchParams.get('duid');
    } catch {
      return null;
    }
  }

  async #authorize(duid) {
    const params = new URLSearchParams({
      access_type: 'offline',
      client_id: CLIENT_ID,
      redirect_uri: REDIRECT,
      response_type: 'code',
      scope: SCOPE,
    });
    if (duid) params.set('duid', duid);
    const res = await fetch(`${OAUTH}/authorize?${params}`, {
      headers: { Cookie: `npsso=${this.npsso}` },
      redirect: 'manual',
    });
    const location = res.headers.get('location') || '';
    const query = location.includes('?') ? location.slice(location.indexOf('?') + 1) : '';
    const code = new URLSearchParams(query).get('code');
    if (!code) {
      const reason = new URLSearchParams(query).get('error_description') || `HTTP ${res.status}`;
      throw new PsnAuthError(`NPSSO refusé (${reason}). Récupère-en un nouveau sur https://ca.account.sony.com/api/v1/ssocookie`);
    }
    return code;
  }

  async #token(body) {
    const res = await fetch(`${OAUTH}/token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded', Authorization: BASIC },
      body: new URLSearchParams(body).toString(),
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || !json.access_token) {
      throw new PsnAuthError(json.error_description || json.error || `échange de jeton refusé (HTTP ${res.status})`);
    }
    const now = Date.now();
    this.tokens = {
      ...this.tokens,
      accessToken: json.access_token,
      refreshToken: json.refresh_token || this.tokens?.refreshToken,
      accessExpiresAt: now + (json.expires_in || 3600) * 1000,
      refreshExpiresAt: json.refresh_token_expires_in ? now + json.refresh_token_expires_in * 1000 : this.tokens?.refreshExpiresAt,
    };
    this.#write();
  }

  async login() {
    if (!this.npsso) throw new PsnAuthError('PSN_NPSSO manquant dans .env');
    let duid = await this.#fetchDuid();
    let code;
    try {
      code = await this.#authorize(duid);
    } catch (err) {
      if (!duid) throw err;
      duid = null; // certains comptes refusent le duid : on retente sans
      code = await this.#authorize(null);
    }
    this.tokens = { ...this.tokens, duid };
    await this.#token({ code, redirect_uri: REDIRECT, grant_type: 'authorization_code', token_format: 'jwt' });
    this.log.info(`[psn] connecté (duid ${duid ? 'obtenu' : 'absent'})`);
  }

  async #refresh() {
    await this.#token({ refresh_token: this.tokens.refreshToken, grant_type: 'refresh_token', token_format: 'jwt', scope: SCOPE });
  }
}
