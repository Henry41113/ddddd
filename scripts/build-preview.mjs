// Construit un aperçu 100 % statique du tableau de bord (données simulées dans le navigateur),
// à ouvrir sur un iPhone sans serveur : node scripts/build-preview.mjs → dist/preview/
import fs from 'node:fs';
import path from 'node:path';
import { ROOT } from '../server/config.js';

const out = path.join(ROOT, 'dist', 'preview');
fs.rmSync(out, { recursive: true, force: true });
const copy = (from, to = from) => {
  fs.mkdirSync(path.dirname(path.join(out, to)), { recursive: true });
  fs.copyFileSync(path.join(ROOT, from), path.join(out, to));
};

copy('public/styles.css', 'styles.css');
copy('public/app.js', 'app.js');
for (const f of fs.readdirSync(path.join(ROOT, 'public/icons'))) copy(`public/icons/${f}`, `icons/${f}`);
// La simulation du serveur tourne telle quelle dans le navigateur.
for (const f of ['server/store.js', 'server/session.js', 'server/gta6.js', 'server/collectors/demo.js']) copy(f);

const shims = {
  'shims/fs.js': `export function existsSync() { return false; }
export function readFileSync() { return ''; }
export function writeFileSync() {}
export function renameSync() {}
export function mkdirSync() {}
export default { existsSync, readFileSync, writeFileSync, renameSync, mkdirSync };`,
  'shims/path.js': `export function join(...p) { return p.join('/').replace(/\\/+/g, '/'); }
export default { join };`,
  'shims/events.js': `export class EventEmitter {
  #h = new Map();
  on(e, f) { (this.#h.get(e) || this.#h.set(e, []).get(e)).push(f); return this; }
  off(e, f) { this.#h.set(e, (this.#h.get(e) || []).filter((x) => x !== f)); return this; }
  emit(e, ...a) { for (const f of this.#h.get(e) || []) f(...a); return true; }
}
export default { EventEmitter };`,
  // Remplace le WebSocket et l'API du serveur par la simulation locale.
  'preview.js': `import { Store } from './server/store.js';
import { DemoCollector } from './server/collectors/demo.js';
import { ingestStats } from './server/session.js';

const store = new Store({ dataDir: '.', mode: 'demo' });
store.update((s) => { s.meta.demoReason = 'aperçu'; });
const snapshot = () => ({ ...store.get(), now: new Date().toISOString() });

const sockets = new Set();
let pending = null;
store.on('change', () => {
  if (pending) return;
  pending = setTimeout(() => { pending = null; for (const w of sockets) w._push({ type: 'state', data: snapshot() }); }, 250);
});
store.on('event', (ev) => { for (const w of sockets) w._push({ type: 'event', data: ev }); });

class LocalSocket {
  constructor() {
    this.readyState = 0;
    sockets.add(this);
    setTimeout(() => { this.readyState = 1; this.onopen?.(); this._push({ type: 'state', data: snapshot() }); }, 50);
  }
  _push(msg) { if (this.readyState === 1) this.onmessage?.({ data: JSON.stringify(msg) }); }
  send() {}
  close() { this.readyState = 3; sockets.delete(this); this.onclose?.(); }
}
window.WebSocket = LocalSocket;

const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const realFetch = window.fetch.bind(window);
window.fetch = async (input, init = {}) => {
  const url = new URL(typeof input === 'string' ? input : input.url, location.href);
  const method = (init.method || 'GET').toUpperCase();
  if (url.pathname.endsWith('/api/state')) return json(snapshot());
  if (url.pathname.endsWith('/api/connect')) return json({ available: false });
  if (url.pathname.endsWith('/api/manual/stats')) {
    if (method === 'DELETE') {
      store.update((s) => { s.gameStats = { fields: {}, updatedAt: null, source: null }; });
      return json({ ok: true });
    }
    return json(ingestStats(store, JSON.parse(init.body || '{}').fields, 'manual'));
  }
  return realFetch(input, init);
};

new DemoCollector({ store }).start();`,
};
for (const [file, body] of Object.entries(shims)) {
  fs.mkdirSync(path.dirname(path.join(out, file)), { recursive: true });
  fs.writeFileSync(path.join(out, file), body + '\n');
}

let html = fs.readFileSync(path.join(ROOT, 'public/index.html'), 'utf8');
html = html
  .replace(/\s*<link rel="manifest"[^>]*>/, '')
  .replace('<title>GTA VI · Stats en direct</title>', '<title>GTA VI · Aperçu</title>')
  .replace('<script type="module" src="app.js"></script>', `<script type="importmap">{"imports":{"node:fs":"./shims/fs.js","node:path":"./shims/path.js","node:events":"./shims/events.js"}}</script>
  <script type="module" src="preview.js"></script>
  <script type="module" src="app.js"></script>`);
if (!html.includes('preview.js')) throw new Error('index.html : balise app.js introuvable');
fs.writeFileSync(path.join(out, 'index.html'), html);
console.log(`Aperçu statique écrit dans ${path.relative(ROOT, out)}/`);
