// Accès depuis un autre appareil (iPhone, tablette) : clé d'accès et adresses du réseau local.
import os from 'node:os';
import crypto from 'node:crypto';

export const KEY_COOKIE = 'gta6_key';

export function isLoopbackAddress(addr = '') {
  return addr === '127.0.0.1' || addr === '::1' || addr === '::ffff:127.0.0.1';
}

export function parseCookies(header = '') {
  const out = {};
  for (const part of String(header).split(';')) {
    const i = part.indexOf('=');
    if (i < 1) continue;
    const name = part.slice(0, i).trim();
    try {
      out[name] = decodeURIComponent(part.slice(i + 1).trim());
    } catch {
      out[name] = part.slice(i + 1).trim();
    }
  }
  return out;
}

export function safeEqual(a, b) {
  const x = Buffer.from(String(a ?? ''));
  const y = Buffer.from(String(b ?? ''));
  return x.length === y.length && x.length > 0 && crypto.timingSafeEqual(x, y);
}

/**
 * Clé présentée par la requête : paramètre ?key=, en-tête X-Access-Key ou cookie.
 * Retourne { key, fromQuery } (key vide si aucune).
 */
export function presentedKey(req, url) {
  const q = url?.searchParams.get('key');
  if (q) return { key: q, fromQuery: true };
  const h = req.headers['x-access-key'];
  if (h) return { key: String(h), fromQuery: false };
  return { key: parseCookies(req.headers.cookie)[KEY_COOKIE] || '', fromQuery: false };
}

/**
 * Le PC qui fait tourner le serveur a toujours accès. Les autres appareils doivent présenter
 * la clé d'accès, sauf si elle est désactivée (ACCESS_KEY=off).
 */
export function hasAccess(req, url, accessKey) {
  if (isLoopbackAddress(req.socket?.remoteAddress)) return true;
  if (!accessKey) return true;
  return safeEqual(presentedKey(req, url).key, accessKey);
}

export function keyCookie(accessKey, secure = false) {
  return `${KEY_COOKIE}=${encodeURIComponent(accessKey)}; Path=/; Max-Age=31536000; SameSite=Lax; HttpOnly${secure ? '; Secure' : ''}`;
}

/** Adresses IPv4 privées de ce PC (celles que l'iPhone peut joindre sur le même Wi-Fi). */
export function lanAddresses(interfaces = os.networkInterfaces()) {
  const out = [];
  for (const [name, list] of Object.entries(interfaces)) {
    for (const a of list || []) {
      const v4 = a.family === 'IPv4' || a.family === 4;
      if (!v4 || a.internal) continue;
      const ip = a.address;
      const priv = /^10\./.test(ip) || /^192\.168\./.test(ip) || /^172\.(1[6-9]|2\d|3[01])\./.test(ip);
      const tailscale = /^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\./.test(ip); // 100.64.0.0/10
      if (!priv && !tailscale) continue;
      if (/^(docker|br-|veth|vmnet|vboxnet|virbr)/i.test(name)) continue;
      out.push({ name, ip, kind: tailscale ? 'tailscale' : 'lan' });
    }
  }
  // Wi-Fi / Ethernet d'abord, Tailscale ensuite, 172.x (souvent des VM) en dernier.
  const rank = (a) => (a.kind === 'tailscale' ? 2 : /^172\./.test(a.ip) ? 3 : /^192\.168\./.test(a.ip) ? 0 : 1);
  return out.sort((a, b) => rank(a) - rank(b));
}

export function listensOnNetwork(host) {
  return !['127.0.0.1', 'localhost', '::1'].includes(host);
}

/** Liens à ouvrir sur l'iPhone, clé incluse. */
export function phoneLinks({ host, port, accessKey, interfaces }) {
  if (!listensOnNetwork(host)) return [];
  const addrs = host === '0.0.0.0' || host === '::'
    ? lanAddresses(interfaces)
    : [{ name: 'HOST', ip: host, kind: 'lan' }];
  const suffix = accessKey ? `/?key=${encodeURIComponent(accessKey)}` : '/';
  return addrs.map((a) => ({ ...a, url: `http://${a.ip}:${port}${suffix}` }));
}
