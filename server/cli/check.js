// Diagnostic : teste chaque source PSN une par une et affiche ce qui fonctionne.
// Usage : npm run check
import { loadConfig } from '../config.js';
import { PsnAuth } from '../psn/auth.js';
import { PsnClient } from '../psn/client.js';
import { isGta6Name, readPresence, findGta6InGameList, parseIsoDuration, parseActivities } from '../gta6.js';

const config = loadConfig([]);
if (!config.psn.npsso) {
  console.error('PSN_NPSSO manquant dans .env (voir .env.example).');
  process.exit(1);
}
const auth = new PsnAuth({ npsso: config.psn.npsso, dataDir: config.dataDir });
const client = new PsnClient(auth, { lang: config.psn.lang });
const ctx = {};

async function step(label, fn) {
  try {
    const out = await fn();
    console.log(`✔ ${label}${out ? ` : ${out}` : ''}`);
  } catch (err) {
    console.log(`✘ ${label} : ${err.message}`);
  }
}

await step('Connexion (NPSSO → jetons)', async () => { await auth.getAccessToken(); return auth.hasDuid ? 'duid obtenu' : 'sans duid'; });
await step('Compte & consoles', async () => {
  const d = await client.getAccountDevices();
  ctx.accountId = d.accountId;
  return (d.accountDevices || []).map((x) => x.deviceType).join(', ') || 'aucune console';
});
await step('Présence', async () => {
  const p = readPresence(await client.getPresence(ctx.accountId || 'me'));
  ctx.titleId = p.playingGta6 ? p.titleId : null;
  return `${p.online ? 'en ligne' : 'hors ligne'}${p.titleName ? ` · ${p.titleName}` : ''}${p.gameStatus ? ` · « ${p.gameStatus} »` : ''}`;
});
await step('Temps de jeu GTA VI', async () => {
  const g = findGta6InGameList((await client.getPlayedGames()).titles || []);
  if (!g) return 'GTA VI absent des jeux joués';
  ctx.titleId = ctx.titleId || g.titleId;
  return `${g.titleId} · ${(parseIsoDuration(g.playDuration) / 3600).toFixed(1)} h · ${g.playCount} lancements`;
});
await step('Trophées GTA VI', async () => {
  const t = (await client.getTrophyTitles({ limit: 100 })).trophyTitles?.find((x) => isGta6Name(x.trophyTitleName));
  if (!t) return 'liste introuvable';
  const e = t.earnedTrophies;
  return `${t.npCommunicationId} · ${t.progress} % · P${e.platinum} O${e.gold} A${e.silver} B${e.bronze}`;
});
await step('Activités PS5', async () => {
  if (!ctx.titleId) return 'ignoré (titleId inconnu)';
  const a = parseActivities(await client.getActivities(ctx.titleId)) || [];
  return `${a.length} activité(s)`;
});
await step('Captures cloud', async () => {
  const { items } = await client.getCaptures({ limit: 30 });
  return `${items.length} capture(s), dont ${items.filter((i) => isGta6Name(i.sceTitleName)).length} de GTA VI`;
});
console.log(`\nRequêtes PSN utilisées : ${client.budget()}`);
