import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { WebSocketServer } from 'ws';
import { loadConfig } from './config.js';
import { Store } from './store.js';
import { PsnCollector } from './collectors/psn.js';
import { DemoCollector } from './collectors/demo.js';
import { ingestHud, ingestStats } from './session.js';

const config = loadConfig();
const store = new Store({ dataDir: config.dataDir, mode: config.demo ? 'demo' : 'live' });
store.update((s) => { s.meta.demoReason = config.demoReason; });

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.json': 'application/json', '.ico': 'image/x-icon',
};

function isLoopback(req) {
  const a = req.socket.remoteAddress || '';
  return a === '127.0.0.1' || a === '::1' || a === '::ffff:127.0.0.1';
}

function authorized(req, { allowLoopback = false } = {}) {
  if (allowLoopback && isLoopback(req)) return true;
  const header = req.headers.authorization || '';
  const token = header.startsWith('Bearer ') ? header.slice(7) : '';
  const a = Buffer.from(token);
  const b = Buffer.from(config.ingestToken);
  return a.length === b.length && crypto.timingSafeEqual(a, b);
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

function serveFile(res, baseDir, rel) {
  const file = path.resolve(baseDir, '.' + path.posix.normalize('/' + rel));
  if (!file.startsWith(baseDir + path.sep) && file !== baseDir) return send(res, 403, { error: 'interdit' });
  fs.stat(file, (err, st) => {
    if (err || !st.isFile()) return send(res, 404, { error: 'introuvable' });
    res.writeHead(200, { 'Content-Type': MIME[path.extname(file).toLowerCase()] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
    fs.createReadStream(file).pipe(res);
  });
}

/** État envoyé aux navigateurs (sans secrets). */
function publicState() {
  const s = store.get();
  return { ...s, now: new Date().toISOString() };
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  try {
    if (req.method === 'GET' && url.pathname === '/api/state') return send(res, 200, publicState());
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
    if (req.method === 'POST' && url.pathname === '/api/manual/stats') {
      if (!authorized(req, { allowLoopback: true })) return send(res, 401, { error: 'jeton requis hors de ce PC' });
      const body = await readJson(req);
      return send(res, 200, ingestStats(store, body.fields, 'manual'));
    }
    if (req.method === 'DELETE' && url.pathname === '/api/manual/stats') {
      if (!authorized(req, { allowLoopback: true })) return send(res, 401, { error: 'jeton requis hors de ce PC' });
      store.update((s) => { s.gameStats = { fields: {}, updatedAt: null, source: null }; });
      return send(res, 200, { ok: true });
    }
    if (req.method === 'GET' && url.pathname.startsWith('/captures/')) {
      return serveFile(res, path.join(config.dataDir, 'captures'), url.pathname.slice('/captures/'.length));
    }
    if (req.method === 'GET') {
      return serveFile(res, config.publicDir, url.pathname === '/' ? 'index.html' : url.pathname.slice(1));
    }
    return send(res, 405, { error: 'méthode non autorisée' });
  } catch (err) {
    return send(res, err.status || 500, { error: err.message });
  }
});

// ─── Diffusion temps réel ────────────────────────────────────────────────
const wss = new WebSocketServer({ server, path: '/ws' });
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

server.listen(config.port, config.host, () => {
  const where = config.host === '0.0.0.0' ? 'localhost' : config.host;
  console.log(`\n  GTA VI · Stats en direct  →  http://${where}:${config.port}`);
  console.log(`  Mode : ${config.demo ? `DÉMO (${config.demoReason})` : 'PSN réel'}`);
  console.log(`  Jeton de l'agent vision : ${config.ingestToken}\n`);
  Promise.resolve(collector.start()).catch((err) => console.error(err));
});

function shutdown() {
  collector.stop();
  store.saveNow();
  process.exit(0);
}
process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);
