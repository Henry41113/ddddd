// Mode démo : simule toutes les sources pour tester l'interface sans compte PSN.
import { startSession, ingestHud, ingestStats } from '../session.js';
import { mergeTrophies, summarizeTrophies, storyFromTrophies, diffTrophies } from '../gta6.js';

// Trophées non cachés (publics). Les 28 trophées cachés restent anonymes dans la démo.
const PUBLIC = [
  ['Vice Got a Price!', 'Congratulations! You\'re a Leonida Legend.', 'platinum'],
  ['A Long Road', 'Attain 100% Completion.', 'gold'],
  ['Cunning Stunts', 'Complete 250 Stunts.', 'silver', 250],
  ['Master of None', 'Try each type of activity once.', 'bronze', 9],
  ['The Shootist', 'Earn a gold medal in all Shooting Range challenges.', 'silver'],
  ['Top Fun', 'Win a Top Fun Drone Race at every location.', 'bronze'],
  ['Earn Cash, Not Kudos', 'Win 20 different races.', 'bronze', 20],
  ['Baited My Tackle', 'Beat Cal in a fishing challenge.', 'bronze'],
  ['Stick Fiddler', 'Complete an arcade game.', 'bronze'],
  ['Strangers and Freaks', 'Complete 8 mission strands for strangers across the state of Leonida.', 'silver', 8],
  ['Positive Mental Attitude', 'Meditate at every spot across Leonida.', 'bronze'],
  ['Don\'t Touch My Deck', 'Complete 3 Collectible Card sets.', 'silver', 3],
  ['You WAiNKer!', 'WAiNK It at 100 locations.', 'silver', 100],
  ['One Last Thing', 'Complete 50 Challenges.', 'bronze', 50],
  ['Hot Together', 'Lose a 4 star Wanted Level with your partner and escape the heat.', 'bronze'],
  ['Retail Therapy', 'Rob 3 shops back-to-back with your partner without losing your Wanted Level.', 'bronze'],
  ['Whip It Good', 'Discover 100 vehicles.', 'bronze', 100],
  ['Gunslinger', 'Take down 5 enemies in a single use of Combat Focus.', 'bronze'],
  ['Sneakthief', 'Rob a jewelry store without being detected.', 'bronze'],
  ['Maximum Withdrawal', 'Rob 5 Bank Vaults and escape.', 'silver', 5],
  ['A Classic Blitz Play', 'Rob an Armored Truck and escape.', 'bronze'],
  ['The Goodtime State', 'Explore all of Leonida.', 'bronze'],
  ['Pest Control', 'Rob an Illegal Operation belonging to each gang.', 'bronze'],
  ['Dime on the Dollar', 'Earn $250,000 laundering Marked Bills through your contacts.', 'bronze', 250000],
  ['Treat Yo Self', 'Spend $100,000 across all shops.', 'bronze', 100000],
  ['Little Boxes', 'Purchase all garage properties.', 'bronze'],
  ['On the Spot', 'Register 10 vehicles to the Scooter Bros app.', 'bronze', 10],
];
const STORY = ['Complete Chapter 1.', 'Complete Chapter 2.', 'Complete Chapter 3.', 'Complete Chapter 4.', 'Complete the final mission.'];

function buildDefs() {
  const defs = PUBLIC.map(([name, detail, type, target], i) => ({
    trophyId: i, trophyName: name, trophyDetail: detail, trophyType: type, trophyHidden: false,
    trophyProgressTargetValue: target ? String(target) : undefined,
  }));
  let id = defs.length;
  STORY.forEach((detail, i) => defs.push({
    trophyId: id++, trophyName: `Trophée d'histoire ${i + 1}`, trophyDetail: detail,
    trophyType: i === 4 ? 'gold' : 'bronze', trophyHidden: true,
  }));
  while (defs.length < 55) defs.push({ trophyId: id++, trophyName: 'Trophée caché', trophyDetail: 'Trophée secret', trophyType: 'bronze', trophyHidden: true });
  return defs;
}

const rand = (a, b) => a + Math.random() * (b - a);
const STATUSES = ['Mode Histoire · Vice City', 'Explore les Keys de Leonida', 'Mode Histoire · Port Gellhorn', 'Braquage en préparation'];

export class DemoCollector {
  constructor({ store }) {
    this.store = store;
    this.timers = [];
  }

  start() {
    const s = this.store;
    this.defs = buildDefs();
    const earned = this.defs.map((d) => {
      const target = Number(d.trophyProgressTargetValue) || 0;
      const isEarly = [0, 1].includes(STORY.indexOf(d.trophyDetail)) || [7, 8, 16, 17, 20].includes(d.trophyId);
      return {
        trophyId: d.trophyId,
        earned: isEarly,
        earnedDateTime: isEarly ? new Date(Date.now() - rand(1, 14) * 86400e3).toISOString() : undefined,
        trophyEarnedRate: String(Math.round(rand(2, 80) * 10) / 10),
        progress: target ? String(Math.floor(target * rand(0.15, 0.7))) : undefined,
      };
    });
    this.earned = earned;
    s.update((st) => {
      st.meta.demoReason = st.meta.demoReason || 'démo';
      st.profile = { onlineId: 'Joueur_Demo', avatarUrl: null, isPlus: true, trophyLevel: 312, consoles: ['PS5'] };
      st.game = { titleId: 'PPSA00000_00', npCommunicationId: 'NPWR00000_00', name: 'Grand Theft Auto VI', imageUrl: null };
      st.presence = { online: true, platform: 'PS5', playingGta6: true, titleName: 'Grand Theft Auto VI', gameStatus: STATUSES[0], checkedAt: new Date().toISOString() };
      st.playtime = { totalSec: 41 * 3600 + 17 * 60, playCount: 23, firstPlayed: '2026-11-19T00:04:00Z', lastPlayed: new Date().toISOString(), baselineAt: new Date(Date.now() - 37 * 60e3).toISOString() };
      if (!st.sessions.length) {
        for (let i = 1; i <= 10; i++) {
          const end = Date.now() - i * 86400e3 * rand(0.6, 1.2);
          const dur = Math.round(rand(0.4, 4.5) * 3600);
          st.sessions.push({ startedAt: new Date(end - dur * 1000).toISOString(), endedAt: new Date(end).toISOString(), durationSec: dur, cashDelta: Math.round(rand(-20000, 90000)), trophies: Math.floor(rand(0, 3)), maxWanted: Math.floor(rand(0, 6)) });
        }
      }
      st.hud.cash = st.hud.cash ?? 184250;
    });
    this.#applyTrophies(false);
    for (const id of ['psnAuth', 'presence', 'playtime', 'trophies']) s.setSource(id, { status: 'ok', message: 'simulé (mode démo)' });
    s.setSource('activities', { status: 'unavailable', message: 'non simulé : dépend du support du jeu' });
    s.setSource('captures', { status: 'ok', message: 'simulé : aucune capture' });
    s.setSource('manual', { status: 'idle', message: 'saisis tes stats depuis le menu du jeu' });
    startSession(s, { at: new Date(Date.now() - 37 * 60e3) });
    ingestStats(s, {
      'Story Completion': '23.6%', 'Time Played as Jason': '22h 41m', 'Time Played as Lucia': '18h 36m',
      'Standout Vehicles Found': '47 / 281', 'Unique Weapon Variants Found': '19 / 130', 'Gym Memberships Purchased': '2 / 8',
      'Total Earned': '$1,284,300', 'Total Spent': '$1,100,050', 'Vehicles Stolen': '312', 'Times Wasted': '41', 'Times Busted': '9',
    }, 'ocr');

    let cash = s.get().hud.cash;
    let wanted = 0;
    let health = 100;
    this.timers.push(setInterval(() => {
      cash = Math.max(0, cash + Math.round(rand(-900, 1300)) + (Math.random() < 0.04 ? Math.round(rand(6000, 25000)) : 0));
      if (Math.random() < 0.05) wanted = Math.min(6, wanted + 1 + Math.floor(Math.random() * 2));
      else if (wanted && Math.random() < 0.12) wanted -= 1;
      health = Math.max(15, Math.min(100, health + (wanted ? -rand(0, 6) : rand(0, 4))));
      ingestHud(s, { cash, wanted, health, armor: wanted ? 40 : 75, fps: 4, source: 'démo (HUD simulé)' });
    }, 2000));
    this.timers.push(setInterval(() => {
      s.update((st) => { st.presence.gameStatus = STATUSES[Math.floor(Math.random() * STATUSES.length)]; });
    }, 45000));
    this.timers.push(setInterval(() => {
      for (const e of this.earned) {
        const target = Number(this.defs[e.trophyId].trophyProgressTargetValue) || 0;
        if (target && !e.earned && Math.random() < 0.3) e.progress = String(Math.min(target, Number(e.progress) + Math.ceil(target / 50)));
        if (target && Number(e.progress) >= target) { e.earned = true; e.earnedDateTime = new Date().toISOString(); }
      }
      if (Math.random() < 0.35) {
        const locked = this.earned.filter((e) => !e.earned && this.defs[e.trophyId].trophyType !== 'platinum' && !this.defs[e.trophyId].trophyHidden);
        const pick = locked[Math.floor(Math.random() * locked.length)];
        if (pick) { pick.earned = true; pick.earnedDateTime = new Date().toISOString(); }
      }
      this.#applyTrophies(true);
    }, 30000));
  }

  #applyTrophies(withEvents) {
    const list = mergeTrophies(this.defs, this.earned);
    const before = this.store.get().trophies.list;
    this.store.update((st) => {
      st.trophies = { list, summary: summarizeTrophies(list), story: storyFromTrophies(list), lastUpdated: new Date().toISOString() };
    });
    if (!withEvents) return;
    for (const t of diffTrophies(before, list).unlocked) {
      this.store.pushEvent('trophy', `Trophée débloqué : ${t.name}`, { trophyId: t.id, grade: t.type });
    }
  }

  stop() {
    this.timers.forEach(clearInterval);
  }
}
