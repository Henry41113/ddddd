import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  isGta6Name, parseIsoDuration, classifyStoryTrophy, mergeTrophies, summarizeTrophies,
  storyFromTrophies, diffTrophies, readPresence, livePlaytime, parseActivities, findGta6InGameList,
} from '../server/gta6.js';
import { PsnClient } from '../server/psn/client.js';

test('reconnaît GTA VI mais pas GTA V', () => {
  assert.ok(isGta6Name('Grand Theft Auto VI'));
  assert.ok(isGta6Name('Grand Theft Auto VI™'));
  assert.ok(isGta6Name('GTA 6'));
  assert.ok(!isGta6Name('Grand Theft Auto V'));
  assert.ok(!isGta6Name('Grand Theft Auto V (PlayStation®5)'));
  assert.ok(!isGta6Name(null));
});

test('durées PSN ISO 8601', () => {
  assert.equal(parseIsoDuration('PT228H56M33S'), 228 * 3600 + 56 * 60 + 33);
  assert.equal(parseIsoDuration('PT21M18S'), 21 * 60 + 18);
  assert.equal(parseIsoDuration('PT18H'), 18 * 3600);
  assert.equal(parseIsoDuration('garbage'), 0);
});

test('trophées d\'histoire (anglais / français)', () => {
  assert.deepEqual(classifyStoryTrophy('Complete Chapter 2.'), { kind: 'chapter', chapter: 2 });
  assert.deepEqual(classifyStoryTrophy('Terminez le chapitre 3.'), { kind: 'chapter', chapter: 3 });
  assert.deepEqual(classifyStoryTrophy('Complete the final mission.'), { kind: 'final' });
  assert.equal(classifyStoryTrophy('Complete 250 Stunts.'), null);
});

const defs = [
  { trophyId: 0, trophyName: 'Plat', trophyType: 'platinum', trophyDetail: 'All' },
  { trophyId: 1, trophyName: 'Ch1', trophyType: 'bronze', trophyDetail: 'Complete Chapter 1.' },
  { trophyId: 2, trophyName: 'Ch2', trophyType: 'bronze', trophyDetail: 'Complete Chapter 2.', trophyHidden: true },
  { trophyId: 3, trophyName: 'Whip It Good', trophyType: 'bronze', trophyDetail: 'Discover 100 vehicles.', trophyProgressTargetValue: '100' },
  { trophyId: 4, trophyName: 'End', trophyType: 'gold', trophyDetail: 'Complete the final mission.' },
];

test('fusion, résumé, histoire, diff', () => {
  const before = mergeTrophies(defs, [
    { trophyId: 1, earned: true, earnedDateTime: '2026-11-20T10:00:00Z', trophyEarnedRate: '76.8' },
    { trophyId: 3, earned: false, progress: '37' },
  ]);
  assert.equal(before[3].progress, 37);
  assert.equal(before[3].target, 100);
  const sum = summarizeTrophies(before);
  assert.equal(sum.total, 5);
  assert.equal(sum.got, 1);
  assert.equal(sum.earned.bronze, 1);
  const story = storyFromTrophies(before);
  assert.equal(story.total, 3);
  assert.equal(story.current, 'Chapitre 2');
  assert.equal(story.steps[1].trophyName, null, 'nom caché tant que non obtenu');

  const after = mergeTrophies(defs, [
    { trophyId: 1, earned: true },
    { trophyId: 2, earned: true },
    { trophyId: 3, earned: false, progress: '41' },
  ]);
  const diff = diffTrophies(before, after);
  assert.deepEqual(diff.unlocked.map((t) => t.id), [2]);
  assert.equal(diff.progressed[0].to, 41);
});

test('présence : session GTA VI et statut riche', () => {
  const p = readPresence({
    basicPresence: {
      availability: 'availableToPlay',
      primaryPlatformInfo: { onlineStatus: 'online', platform: 'PS5' },
      gameTitleInfoList: [{ npTitleId: 'PPSA99999_00', titleName: 'Grand Theft Auto VI', format: 'PS5', gameStatus: 'Vice City' }],
    },
  });
  assert.equal(p.playingGta6, true);
  assert.equal(p.titleId, 'PPSA99999_00');
  assert.equal(p.gameStatus, 'Vice City');
  const off = readPresence({ basicPresence: { primaryPlatformInfo: { onlineStatus: 'offline', platform: 'PS5', lastOnlineDate: 'x' } } });
  assert.equal(off.online, false);
  assert.equal(off.playingGta6, false);
});

test('temps de jeu en direct', () => {
  const now = Date.parse('2026-12-06T12:00:00Z');
  assert.equal(livePlaytime({ psnSeconds: 100, now }), 100);
  assert.equal(livePlaytime({ psnSeconds: 100, sessionStartedAt: '2026-12-06T11:00:00Z', now }), 3700);
  // Le PSN a mis à jour son compteur à 11 h 30 : on ne recompte pas la première demi-heure.
  assert.equal(livePlaytime({ psnSeconds: 100, baselineAt: '2026-12-06T11:30:00Z', sessionStartedAt: '2026-12-06T11:00:00Z', now }), 1900);
});

test('activités et liste des jeux', () => {
  const a = parseActivities({ data: { activities: [{ activityId: 'm1', name: 'Mission', availability: 'AVAILABLE', ualType: 'IN_PROGRESS', inGame: { completionRate: 50, tasks: [{ taskId: 't', name: 'x', status: 'IN_PROGRESS' }] } }] } });
  assert.equal(a[0].completionRate, 50);
  assert.equal(parseActivities({ data: { activities: null } }), null);
  assert.equal(findGta6InGameList([{ name: 'Grand Theft Auto V', titleId: 'a' }, { name: 'Grand Theft Auto VI', titleId: 'b' }]).titleId, 'b');
});

test('signature CloudFront des captures', () => {
  const url = PsnClient.signCloudFront('https://cdn/x.jpg', { 'CloudFront-Key-Pair-Id': 'K', 'CloudFront-Signature': 'a+b', 'CloudFront-Policy': 'p=' });
  assert.equal(url, 'https://cdn/x.jpg?Key-Pair-Id=K&Signature=a%2Bb&Policy=p%3D');
  assert.equal(PsnClient.signCloudFront('https://cdn/x.jpg', {}), 'https://cdn/x.jpg');
});
