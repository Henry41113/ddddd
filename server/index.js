import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { WebSocketServer } from 'ws';
import QRCode from 'qrcode';
import { loadConfig } from './config.js';
import { Store } from './store.js';
import { PsnCollector } from './collectors/psn.js';
import { DemoCollector } from './collectors/demo.js';
import { ingestHud, ingestStats } from './session.js';
import { hasAccess, isLoopbackAddress, presentedKey, safeEqual, keyCookie, phoneLinks, listensOnNetwork } from './access.js';

const config = loadConfig();
const store = new Store({ dataDir: config.dataDir, mode: config.demo ? 'demo' : 'live' });
store.update((s) => { s.meta.demoReason = config.demoReason; });

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.json': 'application/json', '.ico': 'image/x-icon',
  '.webmanifest': 'application/manifest+json; charset=utf-8',
};

function isLoopback(req) {
  return isLoopbackAddress(req.socket.remoteAddress);
}

/** Jeton de l'agent vision (en-tête Authorization: Bearer). */
function authorized(req) {
  const header = req.headers.authorization || '';
  return header.startsWith('Bearer ') && safeEqual(header.slice(7), config.ingestToken);
}

function send(res, status, body, headers = {}) {
  const data = typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body);
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...headers });
  res.end(data);
}

async function readJson(req, limit = 256 * 1024) {
  let size = 0;
  const chunks = [];
  for await (const chunk of req) {
    size += chunk.length;
    if (size > limit) throw Object.assign(new Error('corps trop volumineux'), { status: 413 });
    chunks.push(chunk);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString('utf8') || '{}');
  } catch {
    throw Object.assign(new Error('JSON invalide'), { status: 400 });
  }
}

function serveFile(res, baseDir, rel, { status = 200, headers = {} } = {}) {
  const file = path.resolve(baseDir, '.' + path.posix.normalize('/' + rel));
  if (!file.startsWith(baseDir + path.sep) && file !== baseDir) return send(res, 403, { error: 'interdit' });
  fs.stat(file, (err, st) => {
    if (err || !st.isFile()) return send(res, 404, { error: 'introuvable' });
    res.writeHead(status, { 'Content-Type': MIME[path.extname(file).toLowerCase()] || 'application/octet-stream', 'Cache-Control': 'no-cache', ...headers });
    fs.createReadStream(file).pipe(res);
  });
}

/** État envoyé aux navigateurs (sans secrets). */
function publicState() {
  const s = store.get();
  return { ...s, now: new Date().toISOString() };
}

/** Manifeste de l'app installée sur l'écran d'accueil : l'iPhone garde la clé dans l'URL de départ. */
function manifest(req, url) {
  const { key } = presentedKey(req, url);
  const withKey = config.accessKey && !isLoopback(req) && safeEqual(key, config.accessKey);
  return {
    name: 'GTA VI · Stats en direct',
    short_name: 'GTA VI Stats',
    lang: 'fr',
    start_url: withKey ? `/?key=${encodeURIComponent(config.accessKey)}` : '/',
    scope: '/',
    display: 'standalone',
    orientation: 'any',
    background_color: '#0e0b19',
    theme_color: '#0e0b19',
    icons: [
      { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png' },
      { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png' },
      { src: '/icons/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
    ],
  };
}

/** Liens et QR codes pour ouvrir le tableau de bord sur l'iPhone (réservé au PC du serveur). */
async function connectInfo() {
  const links = phoneLinks({ host: config.host, port: config.port, accessKey: config.accessKey });
  return {
    listening: listensOnNetwork(config.host),
    host: config.host,
    port: config.port,
    keyEnabled: Boolean(config.accessKey),
    links: await Promise.all(links.map(async (l) => ({
      ...l,
      svg: await QRCode.toString(l.url, { type: 'svg', margin: 1, errorCorrectionLevel: 'M', color: { dark: '#0e0b19', light: '#ffffff' } }),
    }))),
  };
}

// Fichiers accessibles sans clé : rien de personnel dedans.
const PUBLIC_ASSETS = /^\/(styles\.css|app\.js|locked\.html|icons\/[\w.-]+\.png)$/;

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  const access = hasAccess(req, url, config.accessKey) || authorized(req);
  // Lien ouvert avec ?key= valide : on mémorise la clé dans un cookie.
  const extra = {};
  if (access && config.accessKey && !isLoopback(req) && presentedKey(req, url).fromQuery) extra['Set-Cookie'] = keyCookie(config.accessKey, req.headers['x-forwarded-proto'] === 'https');
  try {
    if (req.method === 'GET' && url.pathname === '/api/health') return send(res, 200, { ok: true, mode: store.get().meta.mode });
    if (req.method === 'GET' && url.pathname === '/manifest.webmanifest') {
      return send(res, 200, manifest(req, url), { 'Content-Type': 'application/manifest+json; charset=utf-8', 'Cache-Control': 'no-cache', ...extra });
    }
    if (req.method === 'GET' && url.pathname === '/api/connect') {
      if (!isLoopback(req)) return send(res, 200, { available: false }); // réservé au PC du serveur
      return send(res, 200, await connectInfo());
    }
    if (req.method === 'GET' && PUBLIC_ASSETS.test(url.pathname)) return serveFile(res, config.publicDir, url.pathname.slice(1), { headers: extra });

    if (!access) {
      if (req.method === 'GET' && (url.pathname === '/' || url.pathname === '/index.html')) {
        return serveFile(res, config.publicDir, 'locked.html', { status: 401 });
      }
      return send(res, 401, { error: 'clé d\'accès requise : ouvre le lien affiché par le serveur' });
    }

    if (req.method === 'GET' && url.pathname === '/api/state') return send(res, 200, publicState(), extra);
    if (req.method === 'GET' && url.pathname === '/api/health') return send(res, 200, { ok: true, mode: store.get().meta.mode });

    if (req.method === 'POST' && url.pathname === '/api/ingest/hud') {
      if (!authorized(req)) return send(res, 401, { error: 'jeton invalide' });
      return send(res, 200, ingestHud(store, await readJson(req)));
    }
    if (req.method === 'POST' && url.pathname === '/api/ingest/stats') {
      if (!authorized(req)) return send(res, 401, { error: 'jeton invalide' });
      const body = await readJson(req);
      const result = ingestStats(store, body.fields, 'ocr');
      if (body.captureId) {
        store.update((s) => {
          const c = s.captures.find((x) => x.id === String(body.captureId) || x.file.endsWith(`/${body.captureId}.jpg`));
          if (c) c.ocr = result.accepted ? 'done' : 'empty';
        });
      }
      return send(res, 200, result);
    }
    // Saisie manuelle : le PC, ou un appareil qui a la clé d'accès (iPhone), ou l'agent.
    if (req.method === 'POST' && url.pathname === '/api/manual/stats') {
      const body = await readJson(req);
      return send(res, 200, ingestStats(store, body.fields, 'manual'));
    }
    if (req.method === 'DELETE' && url.pathname === '/api/manual/stats') {
      store.update((s) => { s.gameStats = { fields: {}, updatedAt: null, source: null }; });
      return send(res, 200, { ok: true });
    }
    if (req.method === 'GET' && url.pathname.startsWith('/captures/')) {
      return serveFile(res, path.join(config.dataDir, 'captures'), url.pathname.slice('/captures/'.length), { headers: extra });
    }
    if (req.method === 'GET') {
      return serveFile(res, config.publicDir, url.pathname === '/' ? 'index.html' : url.pathname.slice(1), { headers: extra });
    }
    return send(res, 405, { error: 'méthode non autorisée' });
  } catch (err) {
    return send(res, err.status || 500, { error: err.message });
  }
});

// ─── Diffusion temps réel ────────────────────────────────────────────────
const wss = new WebSocketServer({
  server,
  path: '/ws',
  verifyClient: ({ req }) => hasAccess(req, new URL(req.url, 'http://localhost'), config.accessKey),
});
let pending = null;
function broadcast(msg) {
  const data = JSON.stringify(msg);
  for (const client of wss.clients) if (client.readyState === 1) client.send(data);
}
store.on('change', () => {
  if (pending) return;
  pending = setTimeout(() => {
    pending = null;
    broadcast({ type: 'state', data: publicState() });
  }, 250);
});
store.on('event', (event) => broadcast({ type: 'event', data: event }));
wss.on('connection', (ws) => ws.send(JSON.stringify({ type: 'state', data: publicState() })));

// Agent vision silencieux depuis 30 s : on le signale.
setInterval(() => {
  const s = store.get();
  const src = s.sources.vision;
  if (src.status === 'ok' && s.hud.updatedAt && Date.now() - Date.parse(s.hud.updatedAt) > 30_000) {
    store.setSource('vision', { status: 'idle', message: 'plus de lecture depuis 30 s (agent arrêté ou jeu en pause)' });
  }
}, 10_000);

// ─── Démarrage ───────────────────────────────────────────────────────────
const collector = config.demo ? new DemoCollector({ store }) : new PsnCollector({ config, store });
if (!config.demo) {
  store.setSource('vision', { status: 'idle', message: 'lance vision/agent.py pour lire le HUD en direct' });
  store.setSource('manual', { status: 'idle', message: 'optionnel : recopie le menu Stats du jeu' });
}

server.listen(config.port, config.host, async () => {
  const local = listensOnNetwork(config.host) && config.host !== '0.0.0.0' ? config.host : 'localhost';
  console.log(`\n  GTA VI · Stats en direct  →  http://${local}:${config.port}`);
  console.log(`  Mode : ${config.demo ? `DÉMO (${config.demoReason})` : 'PSN réel'}`);
  console.log(`  Jeton de l'agent vision : ${config.ingestToken}`);
  const links = phoneLinks({ host: config.host, port: config.port, accessKey: config.accessKey });
  if (config.publicUrl) {
    const link = `${config.publicUrl}/${config.accessKey ? `?key=${encodeURIComponent(config.accessKey)}` : ''}`;
    console.log(`\n  Hébergé en ligne. Sur ton iPhone, ouvre : ${link}`);
    console.log('  Puis Safari → Partager → « Sur l\'écran d\'accueil ».');
    if (!config.accessKey) console.log('  ⚠ ACCESS_KEY=off : n\'importe qui avec l\'adresse voit tes stats.');
  } else if (links.length) {
    console.log('\n  Sur ton iPhone (même Wi-Fi) : scanne ce QR code avec l\'appareil photo, ou ouvre dans Safari :');
    for (const l of links) console.log(`    ${l.url}${l.kind === 'tailscale' ? '   (Tailscale, depuis n\'importe où)' : ''}`);
    try {
      console.log('\n' + (await QRCode.toString(links[0].url, { type: 'terminal', small: true })).replace(/^/gm, '    '));
    } catch { /* terminal sans QR : les liens suffisent */ }
    console.log('  Puis Safari → Partager → « Sur l\'écran d\'accueil » pour l\'avoir comme une app.');
  } else if (!listensOnNetwork(config.host)) {
    console.log('  (HOST=127.0.0.1 : invisible depuis ton iPhone. Mets HOST=0.0.0.0 dans .env.)');
  } else {
    console.log('  (Aucune adresse Wi-Fi/Ethernet privée détectée : branche ce PC au même réseau que ton iPhone.)');
  }
  console.log('');
  Promise.resolve(collector.start()).catch((err) => console.error(err));
  // Les offres gratuites (Render) endorment le serveur après 15 min sans visite : il se visite lui-même.
  if (config.keepAlive && config.publicUrl) {
    setInterval(() => {
      fetch(`${config.publicUrl}/api/health`).catch((err) => console.warn(`[keep-alive] ${err.message}`));
    }, 10 * 60 * 1000);
    console.log('  Maintien en éveil : ping toutes les 10 min.');
  }
});

function shutdown() {
  collector.stop();
  store.saveNow();
  process.exit(0);
}
process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);
