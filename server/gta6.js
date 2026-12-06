// Connaissances spécifiques à GTA VI et fonctions de transformation pures (testées dans test/).

export const GTA6 = {
  name: 'Grand Theft Auto VI',
  trophyTotal: 55,
  releaseDate: '2026-11-19',
  maxWanted: 6, // le HUD de GTA VI affiche 6 étoiles (5 dans GTA V)
};

const TROPHY_POINTS = { platinum: 300, gold: 90, silver: 30, bronze: 15 };

function normalize(name) {
  return String(name || '')
    .replace(/[®™©℠]/g, ' ') // avant NFKD, qui transformerait ™ en « TM »
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[®™©]/g, '')
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .trim();
}

/** Vrai pour "Grand Theft Auto VI", "GTA VI", "GTA 6"… mais pas pour "Grand Theft Auto V". */
export function isGta6Name(name) {
  const n = normalize(name);
  return /\bgrand theft auto\s*(vi|6)\b/.test(n) || /\bgta\s*(vi|6)\b/.test(n);
}

/** "PT228H56M33S" -> secondes. Le PSN ne dépasse jamais l'heure comme unité. */
export function parseIsoDuration(value) {
  if (!value || typeof value !== 'string') return 0;
  const m = value.match(/^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?$/);
  if (!m) return 0;
  const [, d = 0, h = 0, min = 0, s = 0] = m;
  return Math.round(Number(d) * 86400 + Number(h) * 3600 + Number(min) * 60 + Number(s));
}

/**
 * Classe un trophée d'histoire d'après sa description (anglais et français).
 * Retourne { kind: 'chapter', chapter: n } | { kind: 'final' } | null.
 */
export function classifyStoryTrophy(detail) {
  const d = normalize(detail);
  const chapter = d.match(/\b(?:complete|finish|termine[rz]?|achev\w*|finis\w*)\b[^.]*?\bchap(?:ter|itre)\s*(\d+)/)
    || d.match(/^chap(?:ter|itre)\s*(\d+)\b/);
  if (chapter) return { kind: 'chapter', chapter: Number(chapter[1]) };
  if (/\bfinal mission\b|\bmission finale\b|\bderniere mission\b/.test(d)) return { kind: 'final' };
  return null;
}

/**
 * Fusionne la liste des trophées du jeu (définitions) avec la progression du joueur.
 * defs : réponse /trophyGroups/all/trophies (trophies[]),
 * earned : réponse /users/me/.../trophyGroups/all/trophies (trophies[]).
 */
export function mergeTrophies(defs = [], earned = []) {
  const byId = new Map(earned.map((t) => [t.trophyId, t]));
  return defs.map((def) => {
    const mine = byId.get(def.trophyId) || {};
    const target = Number(def.trophyProgressTargetValue ?? mine.trophyProgressTargetValue) || null;
    const progressRaw = mine.progress ?? null;
    const progress = progressRaw === null || progressRaw === undefined ? null : Number(progressRaw);
    return {
      id: def.trophyId,
      name: def.trophyName || null,
      detail: def.trophyDetail || null,
      type: def.trophyType,
      hidden: Boolean(def.trophyHidden),
      iconUrl: def.trophyIconUrl || null,
      group: def.trophyGroupId || 'default',
      earned: Boolean(mine.earned),
      earnedAt: mine.earnedDateTime || null,
      earnedRate: mine.trophyEarnedRate !== undefined ? Number(mine.trophyEarnedRate) : null,
      rare: mine.trophyRare ?? null,
      target,
      progress: Number.isFinite(progress) ? progress : null,
      progressedAt: mine.progressedDateTime || null,
      story: classifyStoryTrophy(def.trophyDetail),
    };
  });
}

/** Comptes par grade, points PSN et pourcentage. */
export function summarizeTrophies(list) {
  const defined = { platinum: 0, gold: 0, silver: 0, bronze: 0 };
  const earned = { platinum: 0, gold: 0, silver: 0, bronze: 0 };
  let points = 0;
  let maxPoints = 0;
  for (const t of list) {
    if (!(t.type in defined)) continue;
    defined[t.type] += 1;
    maxPoints += TROPHY_POINTS[t.type];
    if (t.earned) {
      earned[t.type] += 1;
      points += TROPHY_POINTS[t.type];
    }
  }
  const total = Object.values(defined).reduce((a, b) => a + b, 0);
  const got = Object.values(earned).reduce((a, b) => a + b, 0);
  // Le PSN calcule le % sur les points, platine exclu.
  const nonPlatMax = maxPoints - defined.platinum * TROPHY_POINTS.platinum;
  const nonPlatPoints = points - earned.platinum * TROPHY_POINTS.platinum;
  return {
    defined,
    earned,
    total,
    got,
    points,
    percent: nonPlatMax ? Math.floor((nonPlatPoints / nonPlatMax) * 100) : 0,
  };
}

/**
 * Estimation de l'avancement de l'histoire à partir des trophées de chapitre.
 * Le vrai « % histoire » n'existe que dans le menu du jeu (lu par OCR ou saisi à la main).
 */
export function storyFromTrophies(list) {
  const steps = list
    .filter((t) => t.story)
    .map((t) => ({
      label: t.story.kind === 'final' ? 'Mission finale' : `Chapitre ${t.story.chapter}`,
      order: t.story.kind === 'final' ? 99 : t.story.chapter,
      earned: t.earned,
      earnedAt: t.earnedAt,
      trophyName: t.hidden && !t.earned ? null : t.name,
    }))
    .sort((a, b) => a.order - b.order);
  if (!steps.length) return null;
  const done = steps.filter((s) => s.earned).length;
  const lastDone = [...steps].reverse().find((s) => s.earned) || null;
  const next = steps.find((s) => !s.earned) || null;
  return {
    steps,
    done,
    total: steps.length,
    estimatePercent: Math.round((done / steps.length) * 100),
    current: next ? next.label : 'Histoire terminée',
    lastDone: lastDone ? lastDone.label : null,
  };
}

/** Diff entre deux listes fusionnées : nouveaux trophées gagnés et compteurs qui ont bougé. */
export function diffTrophies(before = [], after = []) {
  const prev = new Map(before.map((t) => [t.id, t]));
  const unlocked = [];
  const progressed = [];
  for (const t of after) {
    const p = prev.get(t.id);
    if (!p) continue;
    if (t.earned && !p.earned) unlocked.push(t);
    else if (!t.earned && t.progress !== null && p.progress !== null && t.progress > p.progress) {
      progressed.push({ trophy: t, from: p.progress, to: t.progress });
    }
  }
  return { unlocked, progressed };
}

/** Normalise la réponse GraphQL metGetActivities (Activités PS5). */
export function parseActivities(payload) {
  const list = payload?.data?.activities;
  if (!Array.isArray(list)) return null;
  return list.map((a) => ({
    id: a.activityId,
    name: a.name,
    status: a.ualType || a.availability || null,
    available: a.availability === 'AVAILABLE',
    completionRate: a.inGame?.completionRate ?? null,
    objectives: a.inGame?.objectives ?? null,
    remainingSec: Number(a.inGame?.remainingPlayTimeEstimate ?? a.overallPlaytimeEstimate) || null,
    tasks: (a.inGame?.tasks || []).map((t) => ({
      id: t.taskId,
      name: t.name,
      status: t.status,
      completionRate: t.completionRate ?? null,
    })),
  }));
}

/** Choisit l'entrée GTA VI dans la liste des jeux joués (gamelist v2). */
export function findGta6InGameList(titles = [], titleIdOverride = null) {
  return titles.find((t) => (titleIdOverride && t.titleId === titleIdOverride) || isGta6Name(t.name) || isGta6Name(t.localizedName)) || null;
}

/** Extrait la session GTA VI de la réponse basicPresences. */
export function readPresence(payload, titleIdOverride = null) {
  const bp = payload?.basicPresence || payload?.basicPresences?.[0] || payload || {};
  const platform = bp.primaryPlatformInfo || {};
  const games = bp.gameTitleInfoList || [];
  const gta = games.find((g) => (titleIdOverride && g.npTitleId === titleIdOverride) || isGta6Name(g.titleName)) || null;
  const current = gta || games[0] || null;
  return {
    online: (platform.onlineStatus || bp.onlineStatus) === 'online',
    platform: platform.platform || bp.platform || null,
    availability: bp.availability || null,
    lastOnline: platform.lastOnlineDate || bp.lastOnlineDate || bp.lastAvailableDate || null,
    playingGta6: Boolean(gta),
    titleId: current?.npTitleId || null,
    titleName: current?.titleName || null,
    gameStatus: current?.gameStatus || null,
    iconUrl: current?.conceptIconUrl || current?.npTitleIconUrl || null,
  };
}

/**
 * Temps de jeu « en direct » : le PSN ne met à jour playDuration que par paliers.
 * On repart de la dernière valeur PSN observée et on ajoute le temps écoulé de la session en cours.
 */
export function livePlaytime({ psnSeconds = 0, baselineAt = null, sessionStartedAt = null, now = Date.now() }) {
  if (!sessionStartedAt) return psnSeconds;
  const from = Math.max(Date.parse(sessionStartedAt), baselineAt ? Date.parse(baselineAt) : 0);
  return psnSeconds + Math.max(0, Math.round((now - from) / 1000));
}
