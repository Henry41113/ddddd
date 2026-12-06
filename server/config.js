import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

function loadDotEnv() {
  const file = path.join(ROOT, '.env');
  if (!fs.existsSync(file)) return;
  try {
    process.loadEnvFile(file);
  } catch (err) {
    console.warn(`[config] .env illisible : ${err.message}`);
  }
}

function num(name, fallback) {
  const raw = process.env[name];
  if (raw === undefined || raw === '') return fallback;
  const value = Number(raw);
  return Number.isFinite(value) && value > 0 ? value : fallback;
}

function bool(name, fallback) {
  const raw = process.env[name];
  if (raw === undefined || raw === '') return fallback;
  return !['0', 'false', 'no', 'non', 'off'].includes(raw.trim().toLowerCase());
}

function ingestToken(dataDir) {
  if (process.env.INGEST_TOKEN) return process.env.INGEST_TOKEN.trim();
  const file = path.join(dataDir, 'ingest-token.txt');
  if (fs.existsSync(file)) return fs.readFileSync(file, 'utf8').trim();
  const token = crypto.randomBytes(24).toString('base64url');
  fs.writeFileSync(file, token + '\n', { mode: 0o600 });
  return token;
}

function accessKey(dataDir) {
  const raw = (process.env.ACCESS_KEY || '').trim();
  if (['off', '0', 'non', 'no', 'false'].includes(raw.toLowerCase())) return null;
  if (raw) return raw;
  const file = path.join(dataDir, 'access-key.txt');
  if (fs.existsSync(file)) return fs.readFileSync(file, 'utf8').trim();
  const key = crypto.randomBytes(9).toString('base64url'); // 12 caractères, assez court pour une URL
  fs.writeFileSync(file, key + '\n', { mode: 0o600 });
  return key;
}

export function loadConfig(argv = process.argv.slice(2)) {
  loadDotEnv();
  const dataDir = path.resolve(ROOT, process.env.DATA_DIR || 'data');
  fs.mkdirSync(path.join(dataDir, 'captures'), { recursive: true });

  const npsso = (process.env.PSN_NPSSO || '').trim();
  const demoRequested = argv.includes('--demo') || bool('DEMO', false);

  return {
    root: ROOT,
    dataDir,
    publicDir: path.join(ROOT, 'public'),
    port: num('PORT', 8686),
    host: process.env.HOST || '0.0.0.0',
    demo: demoRequested || !npsso,
    demoReason: demoRequested ? 'demandé' : (!npsso ? 'PSN_NPSSO absent du fichier .env' : null),
    ingestToken: ingestToken(dataDir),
    accessKey: accessKey(dataDir),
    // Hébergement cloud (Render…) : adresse publique, et ping pour éviter la mise en veille.
    publicUrl: (process.env.PUBLIC_URL || process.env.RENDER_EXTERNAL_URL || '').trim().replace(/\/+$/, '') || null,
    keepAlive: bool('KEEP_ALIVE', Boolean(process.env.RENDER_EXTERNAL_URL)),
    psn: {
      npsso,
      lang: process.env.PSN_LANG || 'fr-FR',
      titleIdOverride: (process.env.GTA6_TITLE_ID || '').trim() || null,
      npCommIdOverride: (process.env.GTA6_NP_COMM_ID || '').trim() || null,
      enableActivities: bool('ENABLE_ACTIVITIES', true),
      enableCaptures: bool('ENABLE_CAPTURES', true),
    },
    poll: {
      presenceActive: num('POLL_PRESENCE_ACTIVE', 15) * 1000,
      presenceIdle: num('POLL_PRESENCE_IDLE', 60) * 1000,
      trophiesActive: num('POLL_TROPHIES_ACTIVE', 45) * 1000,
      trophiesIdle: 10 * 60 * 1000,
      playtime: num('POLL_PLAYTIME', 120) * 1000,
      activities: num('POLL_ACTIVITIES', 120) * 1000,
      captures: num('POLL_CAPTURES', 60) * 1000,
    },
  };
}
