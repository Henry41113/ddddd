/* OSINT//FR — moteur autonome (sans serveur).
 *
 * Exécuté directement dans Safari : interroge les API publiques françaises qui autorisent
 * les appels depuis un navigateur (CORS) et produit les mêmes événements que le serveur
 * (log / card / progress / hit / start / done), affichés par app.js.
 * Non disponible sans serveur : scan maigret (milliers de sites) et holehe.
 */
'use strict';
(() => {
  const RE_API = 'https://recherche-entreprises.api.gouv.fr';
  const BODACC = 'https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/records';
  const GEOCODE = 'https://data.geopf.fr/geocodage/search';
  const GEO_API = 'https://geo.api.gouv.fr';
  const CADASTRE = 'https://apicarto.ign.fr/api/cadastre/parcelle';
  const DOH = 'https://dns.google/resolve';
  const SRC_RE = "Recherche d'entreprises (INSEE SIRENE / RNE)";
  const SRC_BODACC = 'BODACC (annonces légales)';

  /* ------------------------------------------------------------ détection */
  const TYPES = { email: 'E-mail', phone: 'Téléphone', siren: 'SIREN / SIRET', company: 'Entreprise', person: 'Personne (dirigeant)', address: 'Adresse', domain: 'Domaine', ip: 'Adresse IP', username: 'Pseudo' };
  const EMAIL_RE = /^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$/;
  const DOMAIN_RE = /^(?=.{4,253}$)(?!-)(?:[a-z0-9-]{1,63}\.)+(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})$/i;
  const PHONE_FR_RE = /^(?:\+33|0033|0)[1-9]\d{8}$/;
  const PHONE_INTL_RE = /^(?:\+|00)[1-9]\d{6,14}$/;
  const USERNAME_RE = /^@?[\w.\-]{2,40}$/;
  const NAME_WORD_RE = /^[A-Za-zÀ-ÖØ-öø-ÿ'’\-]{2,}$/;
  const POSTCODE_RE = /\b(?:0[1-9]|[1-8]\d|9[0-8]|2[AB])\d{3}\b/i;
  const STREET_RE = /(^|[\s,])(rue|r\.|avenue|av\.?|bd|boulevard|bld|chemin|ch\.|place|pl\.|all[ée]e|impasse|imp\.|route|rte|quai|cours|chauss[ée]e|faubourg|fbg|square|sq\.?|lieu[- ]dit|lotissement|r[ée]sidence|hameau|passage|sentier|voie|esplanade|parvis|cit[ée])(?=$|[\s,])/i;
  const BUSINESS_RE = /(^|\s)(sas|sasu|sarl|eurl|sci|sa|snc|scop|gie|association|asso|soci[ée]t[ée]|ets|[ée]tablissements?|boulangerie|p[âa]tisserie|boucherie|pharmacie|garage|restaurant|brasserie|caf[ée]|h[ôo]tel|cabinet|agence|groupe|holding|immobili[eè]re?|transports?|b[âa]timent|btp|conseil|consulting|services?|cr[èe]che|[ée]cole|clinique|mairie|commune|syndicat|club|fondation|mutuelle|banque|assurances?|auto|taxi|ambulances?|coiffure|institut|studio|atelier|ferme|domaine|ch[âa]teau|camping|bar|tabac|pizzeria|traiteur|plomberie|[ée]lectricit[ée]|menuiserie|ma[çc]onnerie)(?=$|\s)/i;
  const IPV4_RE = /^(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}$/;
  const IPV6_RE = /^(?=.*:)[0-9a-f:.]{2,45}$/i;

  function detect(query) {
    const q = (query || '').trim();
    if (!q) return { type: 'username', also: [], value: q };
    if (/^https?:\/\//i.test(q)) {
      try { return { type: 'domain', also: [], value: new URL(q).hostname.toLowerCase().replace(/^www\./, '') }; } catch { /* */ }
    }
    if (EMAIL_RE.test(q)) return { type: 'email', also: [], value: q.toLowerCase() };
    if (IPV4_RE.test(q) || (IPV6_RE.test(q) && q.split(':').length > 2)) return { type: 'ip', also: [], value: q };
    const compact = q.replace(/[\s.\-()/]/g, '');
    if (PHONE_FR_RE.test(compact)) return { type: 'phone', also: [], value: compact };
    const d = q.replace(/\D/g, '');
    if (/^[\d\s.]+$/.test(q) && (d.length === 9 || d.length === 14)) return { type: 'siren', also: [], value: d };
    if (PHONE_INTL_RE.test(compact)) return { type: 'phone', also: [], value: compact };
    if (!q.includes(' ') && DOMAIN_RE.test(q)) return { type: 'domain', also: [], value: q.toLowerCase().replace(/^www\./, '') };
    const words = q.split(/\s+/);
    const hasPost = POSTCODE_RE.test(q), hasStreet = STREET_RE.test(q), startsNum = /^\d{1,4}\s?(bis|ter|b|t)?\b/i.test(q);
    if ((hasStreet && (startsNum || hasPost)) || (hasPost && words.length >= 2)) return { type: 'address', also: [], value: q };
    if (words.length === 1 && USERNAME_RE.test(q)) return { type: 'username', also: ['company'], value: q.replace(/^@/, '') };
    if (words.length >= 2 && words.length <= 4 && words.every(w => NAME_WORD_RE.test(w)) && !BUSINESS_RE.test(q)) return { type: 'person', also: ['company'], value: q };
    return { type: 'company', also: [], value: q };
  }

  /* ------------------------------------------------------------ outils */
  const log = (module, msg, level = 'info') => ({ type: 'log', module, level, msg });
  const link = (label, url) => ({ label, url });
  const pivot = (type, value, label) => ({ type, value: String(value), label: label || String(value) });
  const progress = (module, done, total, found = 0) => ({ type: 'progress', module, done, total, found });

  function card(module, source, title, o = {}) {
    const fields = [];
    for (const [k, v0] of o.fields || []) {
      let v = v0;
      if (v === null || v === undefined || v === '' || (Array.isArray(v) && !v.length)) continue;
      if (Array.isArray(v)) v = v.filter(x => x !== null && x !== '').join(', ');
      fields.push([k, String(v)]);
    }
    const c = { type: 'card', module, source, title, level: o.level || 'info', fields };
    for (const k of ['subtitle', 'links', 'tags', 'geo', 'items', 'text', 'image']) if (o[k] && (!Array.isArray(o[k]) || o[k].length)) c[k] = o[k];
    if (o.pivots?.length) {
      const seen = new Set();
      c.pivots = o.pivots.filter(p => { const key = p.type + '|' + p.value.toLowerCase(); if (!p.value || seen.has(key)) return false; seen.add(key); return true; });
    }
    return c;
  }

  class SourceError extends Error {}

  async function getJSON(url, params, { retries = 2, timeout = 15000, ok404 = false } = {}) {
    const u = new URL(url);
    for (const [k, v] of Object.entries(params || {})) if (v !== undefined && v !== '') u.searchParams.set(k, v);
    let last;
    for (let i = 0; i <= retries; i++) {
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), timeout);
      try {
        const r = await fetch(u, { signal: ctrl.signal, headers: { Accept: 'application/json' } });
        if (r.status === 404 && ok404) return null;
        if (r.status === 429 || r.status >= 500) last = new SourceError('HTTP ' + r.status);
        else if (!r.ok) throw new SourceError('HTTP ' + r.status);
        else return await r.json();
      } catch (e) {
        if (e instanceof SourceError && !/HTTP (429|5\d\d)/.test(e.message)) throw e;
        last = e.name === 'AbortError' ? new SourceError('délai dépassé') : e;
      } finally { clearTimeout(t); }
      if (i < retries) await new Promise(r => setTimeout(r, 600 * (i + 1)));
    }
    throw last instanceof SourceError ? last : new SourceError(last?.message || 'réseau');
  }

  const euros = v => (Number.isFinite(+v) && v !== null ? Math.round(+v).toLocaleString('fr-FR') + ' €' : null);
  const gq = encodeURIComponent;

  /* ------------------------------------------------------------ dorks
     Mêmes requêtes que app/sources/dorks.py (parité vérifiée par tests/test_dorks.py). */
  const SRC_DORKS = 'Dorks (moteurs de recherche, zone FR)';
  const ENGINES = {
    Google: q => `https://www.google.com/search?q=${gq(q)}&gl=fr&hl=fr&cr=countryFR`,
    Bing: q => `https://www.bing.com/search?q=${gq(q)}&cc=FR&setlang=fr`,
    DDG: q => `https://duckduckgo.com/?q=${gq(q)}&kl=fr-fr`,
    Qwant: q => `https://www.qwant.com/?q=${gq(q)}&l=fr&locale=fr_FR`,
  };
  const ALL_ENGINES = Object.keys(ENGINES);
  const dclean = s => String(s ?? '').replace(/"/g, ' ').replace(/\s+/g, ' ').trim();
  const quoted = s => `"${dclean(s)}"`;
  const anyOf = values => { const v = [...new Set(values.filter(x => dclean(x)).map(quoted))]; return v.length === 1 ? v[0] : `(${v.join(' OR ')})`; };
  const sites = (...d) => `(${d.map(x => `site:${x}`).join(' OR ')})`;
  const PASTES = sites('pastebin.com', 'rentry.co', 'justpaste.it', 'controlc.com');
  const PRESSE = sites('ouest-france.fr', 'sudouest.fr', 'ladepeche.fr', 'leparisien.fr', 'lavoixdunord.fr', 'leprogres.fr', 'ledauphine.com', 'letelegramme.fr', 'nicematin.com', 'dna.fr');
  const REGISTRES = sites('societe.com', 'pappers.fr', 'infogreffe.fr', 'verif.com', 'annuaire-entreprises.data.gouv.fr');
  const WEBMAILS_FR = '("@gmail.com" OR "@hotmail.fr" OR "@outlook.fr" OR "@orange.fr" OR "@free.fr" OR "@yahoo.fr")';
  const DEPARTEMENTS = { "01": "Ain", "02": "Aisne", "03": "Allier", "04": "Alpes-de-Haute-Provence", "05": "Hautes-Alpes", "06": "Alpes-Maritimes", "07": "Ardèche", "08": "Ardennes", "09": "Ariège", "10": "Aube", "11": "Aude", "12": "Aveyron", "13": "Bouches-du-Rhône", "14": "Calvados", "15": "Cantal", "16": "Charente", "17": "Charente-Maritime", "18": "Cher", "19": "Corrèze", "2A": "Corse-du-Sud", "2B": "Haute-Corse", "21": "Côte-d'Or", "22": "Côtes-d'Armor", "23": "Creuse", "24": "Dordogne", "25": "Doubs", "26": "Drôme", "27": "Eure", "28": "Eure-et-Loir", "29": "Finistère", "30": "Gard", "31": "Haute-Garonne", "32": "Gers", "33": "Gironde", "34": "Hérault", "35": "Ille-et-Vilaine", "36": "Indre", "37": "Indre-et-Loire", "38": "Isère", "39": "Jura", "40": "Landes", "41": "Loir-et-Cher", "42": "Loire", "43": "Haute-Loire", "44": "Loire-Atlantique", "45": "Loiret", "46": "Lot", "47": "Lot-et-Garonne", "48": "Lozère", "49": "Maine-et-Loire", "50": "Manche", "51": "Marne", "52": "Haute-Marne", "53": "Mayenne", "54": "Meurthe-et-Moselle", "55": "Meuse", "56": "Morbihan", "57": "Moselle", "58": "Nièvre", "59": "Nord", "60": "Oise", "61": "Orne", "62": "Pas-de-Calais", "63": "Puy-de-Dôme", "64": "Pyrénées-Atlantiques", "65": "Hautes-Pyrénées", "66": "Pyrénées-Orientales", "67": "Bas-Rhin", "68": "Haut-Rhin", "69": "Rhône", "70": "Haute-Saône", "71": "Saône-et-Loire", "72": "Sarthe", "73": "Savoie", "74": "Haute-Savoie", "75": "Paris", "76": "Seine-Maritime", "77": "Seine-et-Marne", "78": "Yvelines", "79": "Deux-Sèvres", "80": "Somme", "81": "Tarn", "82": "Tarn-et-Garonne", "83": "Var", "84": "Vaucluse", "85": "Vendée", "86": "Vienne", "87": "Haute-Vienne", "88": "Vosges", "89": "Yonne", "90": "Territoire de Belfort", "91": "Essonne", "92": "Hauts-de-Seine", "93": "Seine-Saint-Denis", "94": "Val-de-Marne", "95": "Val-d'Oise", "971": "Guadeloupe", "972": "Martinique", "973": "Guyane", "974": "La Réunion", "976": "Mayotte" };
  const dork = (label, q, engines = ALL_ENGINES) => ({ label, value: q, links: engines.map(e => link(e, ENGINES[e](q))) });
  const dorkCard = (title, items) => card('dorks', SRC_DORKS, title, { level: 'dim', items });
  const zoneDork = (target, dep) => { const code = dclean(dep).toUpperCase(), nom = DEPARTEMENTS[code]; return nom ? [dork(`Zone : ${nom} (${code})`, `${target} "${nom}"`)] : []; };
  const swapName = n => { const w = dclean(n).split(' '); return w.length >= 2 ? [w[w.length - 1], ...w.slice(0, -1)].join(' ') : dclean(n); };
  const tvaNumber = siren => `FR${String((12 + 3 * (Number(BigInt(siren) % 97n))) % 97).padStart(2, '0')}${siren}`;
  const DORKS = {
    username: raw => {
      const u = dclean(raw).replace(/^@+/, ''), U = quoted(u);
      return dorkCard(`Recherches web : ${u}`, [
        dork('Mention exacte', U),
        dork('Profils sur les réseaux sociaux', `${U} ` + sites('instagram.com', 'tiktok.com', 'x.com', 'facebook.com', 'youtube.com', 'twitch.tv', 'snapchat.com')),
        dork("Pseudo dans l'adresse d'une page", `inurl:"${u}"`),
        dork('Forums et communautés FR', `${U} ` + sites('jeuxvideo.com', 'forum.hardware.fr', 'reddit.com', 'commentcamarche.net', 'doctissimo.fr')),
        dork('Jeux vidéo', `${U} ` + sites('steamcommunity.com', 'chess.com', 'lichess.org', 'speedrun.com')),
        dork('Code et technique', `${U} ` + sites('github.com', 'gitlab.com', 'stackoverflow.com', 'npmjs.com')),
        dork('Pastes publics', `${U} ${PASTES}`),
        dork('Adresse e-mail associée', `${U} ${WEBMAILS_FR}`),
      ]);
    },
    email: (raw, webmail = true) => {
      const e = dclean(raw).toLowerCase(), at = e.indexOf('@');
      const local = at >= 0 ? e.slice(0, at) : e, domain = at >= 0 ? e.slice(at + 1) : '';
      const dot = domain.lastIndexOf('.'), host = dot >= 0 ? domain.slice(0, dot) : '', tld = dot >= 0 ? domain.slice(dot + 1) : domain;
      const E = quoted(e);
      const items = [
        dork('Mention exacte', E),
        dork('Écritures masquées (anti-spam)', anyOf([`${local} at ${domain}`, `${local} [at] ${domain}`, `${local} at ${host} dot ${tld}`])),
        dork('Documents (PDF, Word, Excel)', `${E} (filetype:pdf OR filetype:doc OR filetype:docx OR filetype:xls OR filetype:xlsx OR filetype:csv)`),
        dork('Profils et réseaux', `${E} ` + sites('linkedin.com', 'facebook.com', 'x.com', 'github.com')),
        dork('Sites français', `${E} site:.fr`),
        dork('Pastes publics', `${E} ${PASTES}`),
      ];
      if (local.length >= 4) items.push(dork('Même identifiant ailleurs', `"${local}" -"${domain}"`));
      if (!webmail) {
        items.push(dork('Identifiant sur le site du domaine', `site:${domain} "${local}"`));
        items.push(dork('Autres adresses du domaine', `"@${domain}" -${E}`));
      }
      return dorkCard(`Recherches web : ${e}`, items);
    },
    phone: n => {
      const v = phoneVariants(n), every = anyOf(v);
      // 3 écritures les plus courantes : les requêtes combinées restent sous la limite de 32 mots de Google
      const core = anyOf(v.length > 2 ? [v[1], v[0], v[2]] : v);
      return dorkCard(`Recherches web : ${v.length > 1 ? v[1] : n}`, [
        dork('Toutes écritures', every),
        dork('Annuaires', `${core} ` + sites('pagesjaunes.fr', '118712.fr', 'annuaire.118000.fr', 'annu.com')),
        dork('Signalements spam / arnaque', `${core} (site:tellows.fr OR site:doisjerepondre.fr OR site:numeroinconnu.fr OR arnaque OR démarchage)`),
        dork('Petites annonces', `${core} ` + sites('leboncoin.fr', 'paruvendu.fr', 'lacentrale.fr', 'pap.fr')),
        dork('Sites professionnels', `${core} ("mentions légales" OR "nous contacter" OR siret)`),
        dork('Réseaux sociaux', `${core} ` + sites('facebook.com', 'instagram.com', 'x.com', 'linkedin.com')),
        dork('Documents (PDF, Excel)', `${core} (filetype:pdf OR filetype:xls OR filetype:xlsx)`),
      ]);
    },
    phoneIntl: e164 => {
      const digits = e164.replace(/^\++/, ''), every = anyOf([`+${digits}`, `00${digits}`, digits]);
      return dorkCard(`Recherches web : +${digits}`, [
        dork('Toutes écritures', every),
        dork('Signalements spam / arnaque', `${every} (spam OR scam OR arnaque OR site:tellows.fr)`),
        dork('Réseaux sociaux', `${every} ` + sites('facebook.com', 'instagram.com', 'x.com', 'linkedin.com')),
        dork('Documents (PDF)', `${every} filetype:pdf`),
      ]);
    },
    person: (raw, dep) => {
      const name = dclean(raw), N = anyOf([name, swapName(name)]);
      return dorkCard(`Recherches web : ${name}`, [
        dork('Mention exacte (deux ordres)', N),
        dork('LinkedIn', `${N} site:linkedin.com/in`),
        dork('Réseaux sociaux', `${N} ` + sites('facebook.com', 'instagram.com', 'x.com', 'tiktok.com')),
        dork("Anciens élèves (Copains d'avant)", `${N} site:copainsdavant.linternaute.com`),
        dork('Registres et entreprises', `${N} ${REGISTRES}`),
        dork('Presse régionale', `${N} ${PRESSE}`),
        dork('Journal officiel et annonces', `${N} ` + sites('journal-officiel.gouv.fr', 'bodacc.fr', 'legifrance.gouv.fr')),
        dork('Généalogie et avis de décès', `${N} ` + sites('geneanet.org', 'libramemoria.com', 'avis-de-deces.net')),
        dork('Documents (PDF)', `${N} filetype:pdf`),
        ...zoneDork(N, dep),
      ]);
    },
    company: (raw, dep) => {
      const name = dclean(raw), N = quoted(name);
      return dorkCard(`Recherches web : ${name}`, [
        dork('Fiches entreprise', `${N} ${REGISTRES}`),
        dork('Site officiel et mentions légales', `${N} ("mentions légales" OR RCS OR SIRET)`),
        dork('Avis clients', `${N} (site:trustpilot.com OR site:avis-verifies.com OR site:pagesjaunes.fr OR avis)`),
        dork('Litiges et signalements', `${N} (arnaque OR escroquerie OR litige OR "mise en demeure" OR plainte)`),
        dork('Procédures collectives', `${N} ("redressement judiciaire" OR "liquidation judiciaire" OR "procédure de sauvegarde")`),
        dork('Marchés publics', `${N} ` + sites('boamp.fr', 'marches-publics.gouv.fr', 'francemarches.com')),
        dork('Réseaux et recrutement', `${N} ` + sites('linkedin.com/company', 'welcometothejungle.com', 'indeed.fr')),
        dork('Presse économique', `${N} ` + sites('lesechos.fr', 'latribune.fr', 'challenges.fr', 'usine-digitale.fr', 'journaldunet.com', 'bfmtv.com')),
        dork('Documents (PDF, présentations)', `${N} (filetype:pdf OR filetype:ppt OR filetype:pptx)`),
        ...zoneDork(N, dep),
      ]);
    },
    siren: value => {
      const digits = String(value).replace(/\D/g, ''), siren = digits.slice(0, 9);
      const spaced = `${siren.slice(0, 3)} ${siren.slice(3, 6)} ${siren.slice(6)}`;
      const S = anyOf([siren, spaced, ...(digits.length === 14 ? [digits] : [])]), tva = tvaNumber(siren);
      return dorkCard(`Recherches web : SIREN ${spaced}`, [
        dork('Numéro dans les pages', S),
        dork(`TVA intracommunautaire (${tva})`, quoted(tva)),
        dork('Mentions légales, factures, CGV', `${S} ("mentions légales" OR facture OR devis OR CGV)`),
        dork('Marchés publics', `${S} ` + sites('boamp.fr', 'marches-publics.gouv.fr', 'data.gouv.fr')),
        dork('Annonces et décisions officielles', `${S} ` + sites('bodacc.fr', 'journal-officiel.gouv.fr', 'legifrance.gouv.fr')),
        dork('Documents (PDF)', `${S} filetype:pdf`),
      ]);
    },
    address: (rawStreet, rawCity, postcode = '') => {
      const street = dclean(rawStreet), city = dclean(rawCity);
      if (!street || !city || street.toLowerCase() === city.toLowerCase()) return null;
      const A = `${quoted(street)} ${quoted(city)}`;
      return dorkCard(`Recherches web : ${street}, ${city}`, [
        dork('Adresse exacte', `${quoted(street)} ${postcode ? anyOf([postcode, city]) : quoted(city)}`),
        dork('Annonces immobilières', `${A} ` + sites('leboncoin.fr', 'seloger.com', 'pap.fr', 'bienici.com', 'logic-immo.com')),
        dork('Entreprises à cette adresse', `${A} ` + sites('societe.com', 'pappers.fr', 'verif.com', 'pagesjaunes.fr')),
        dork('Urbanisme et délibérations (PDF)', `${A} (permis OR "conseil municipal" OR arrêté) filetype:pdf`),
        dork('Presse locale', `${A} ${PRESSE}`),
      ]);
    },
    ip: ip => {
      const I = quoted(ip);
      return dorkCard(`Recherches web : ${ip}`, [
        dork('Mention exacte', I),
        dork('Sites hébergés sur cette IP (Bing)', `ip:${ip}`, ['Bing']),
        dork('Listes noires et signalements', `${I} (site:abuseipdb.com OR site:talosintelligence.com OR site:spamhaus.org OR spam OR abuse)`),
        dork('Journaux et pastes', `${I} (site:pastebin.com OR site:github.com OR filetype:log OR filetype:txt)`),
      ]);
    },
    domain: raw => {
      const d = dclean(raw).toLowerCase(), D = quoted(d);
      return dorkCard(`Recherches web : ${d}`, [
        dork('Pages indexées', `site:${d}`),
        dork('Sous-domaines', `site:*.${d} -site:www.${d}`),
        dork('Documents publiés', `site:${d} (filetype:pdf OR filetype:doc OR filetype:docx OR filetype:xls OR filetype:xlsx OR filetype:csv OR filetype:ppt)`),
        dork('Pages de connexion', `site:${d} (inurl:login OR inurl:admin OR inurl:connexion OR intitle:connexion)`),
        dork('Répertoires ouverts', `site:${d} intitle:"index of"`),
        dork('Adresses e-mail du domaine', `"@${d}" -site:${d}`),
        dork('Mentions externes', `${D} -site:${d}`),
        dork('Avis et signalements', `${D} (arnaque OR escroquerie OR avis OR phishing)`),
        dork('Code et dépôts', `${D} ` + sites('github.com', 'gitlab.com', 'bitbucket.org')),
        dork('Pastes publics', `${D} ${PASTES}`),
      ]);
    },
  };

  /* ------------------------------------------------------------ entreprises */
  const NATURE = { 1000: 'Entrepreneur individuel', 5202: 'SNC', 5306: 'SCS', 5410: 'SARL nationale', 5498: 'EURL', 5499: 'SARL', 5510: "SA à conseil d'administration", 5599: "SA à conseil d'administration", 5699: 'SA à directoire', 5710: 'SAS', 5720: 'SASU', 5785: "Société d'exercice libéral par actions simplifiée", 6533: 'GAEC', 6540: 'SCI', 6599: 'Société civile', 7210: 'Commune', 7220: 'Département', 9210: 'Association non déclarée', 9220: 'Association déclarée', 9230: "Association reconnue d'utilité publique", 9300: 'Fondation' };
  const EFFECTIFS = { NN: 'non employeur', '00': '0 salarié', '01': '1-2', '02': '3-5', '03': '6-9', 11: '10-19', 12: '20-49', 21: '50-99', 22: '100-199', 31: '200-249', 32: '250-499', 41: '500-999', 42: '1 000-1 999', 51: '2 000-4 999', 52: '5 000-9 999', 53: '10 000+' };
  const title = s => (s || '').toLowerCase().replace(/(^|[\s\-'])\p{L}/gu, m => m.toUpperCase());

  function dirigeantName(d) {
    if (d.type_dirigeant === 'personne morale') return d.denomination || d.siren || '?';
    return `${title((d.prenoms || '').split(' ')[0])} ${title((d.nom || '').split(' (')[0])}`.trim();
  }

  function companyCard(r, module = 'company') {
    const siren = r.siren || '', siege = r.siege || {}, actif = r.etat_administratif === 'A';
    const fin = r.finances || {}, years = Object.keys(fin).sort(), last = years[years.length - 1];
    const items = [], pivots = [];
    for (const d of (r.dirigeants || []).slice(0, 15)) {
      const name = dirigeantName(d);
      const extra = [d.qualite, d.annee_de_naissance && `né(e) en ${d.annee_de_naissance}`].filter(Boolean);
      items.push({ label: name, value: extra.join(' · ') });
      if (d.type_dirigeant === 'personne physique' && name) pivots.push(pivot('person', name, `👤 ${name}`));
      else if (d.siren) pivots.push(pivot('siren', d.siren, `🏢 ${name}`));
    }
    let geo = null;
    if (siege.latitude && siege.longitude) geo = { lat: +siege.latitude, lon: +siege.longitude, label: siege.adresse };
    if (siege.adresse) pivots.push(pivot('address', siege.adresse, '📍 Adresse du siège'));
    const comp = r.complements || {};
    const tags = [actif ? 'ACTIVE' : 'FERMÉE'];
    for (const [k, l] of [['est_association', 'ASSOCIATION'], ['est_entrepreneur_individuel', 'EI'], ['est_ess', 'ESS'], ['est_service_public', 'SERVICE PUBLIC'], ['est_qualiopi', 'QUALIOPI'], ['est_rge', 'RGE']]) if (comp[k]) tags.push(l);
    if (r.categorie_entreprise) tags.push(r.categorie_entreprise);
    const fields = [
      ['SIREN', siren], ['SIRET siège', siege.siret], ['Forme', NATURE[r.nature_juridique] || r.nature_juridique],
      ['Activité (NAF)', r.activite_principale], ['Création', r.date_creation], ['Fermeture', r.date_fermeture],
      ['Siège', siege.adresse], ['Nom commercial', siege.nom_commercial], ['Enseignes', siege.liste_enseignes],
      ['Effectif', EFFECTIFS[r.tranche_effectif_salarie] || r.tranche_effectif_salarie],
      ['Établissements', `${r.nombre_etablissements_ouverts ?? '?'} ouverts / ${r.nombre_etablissements ?? '?'}`],
      ['TVA intracom.', r.tva],
    ];
    if (last) { fields.push([`CA ${last}`, euros(fin[last].ca)], [`Résultat ${last}`, euros(fin[last].resultat_net)]); }
    if (comp.identifiant_association) fields.push(['RNA', comp.identifiant_association]);
    const links = [
      link('Annuaire Entreprises', `https://annuaire-entreprises.data.gouv.fr/entreprise/${siren}`),
      link('Pappers', `https://www.pappers.fr/entreprise/${siren}`),
      link('Societe.com', `https://www.societe.com/cgi-bin/search?champs=${siren}`),
      link('BODACC', `https://www.bodacc.fr/pages/annonces-commerciales/?q.registre=${siren}`),
      link('Infogreffe', `https://www.infogreffe.fr/recherche-entreprise-dirigeants/resultats-entreprise-dirigeants?phrase=${siren}`),
    ];
    if (geo) links.push(link('Plans', `https://maps.apple.com/?ll=${geo.lat},${geo.lon}&q=${siren}`));
    return card(module, SRC_RE, r.nom_complet || siren, { subtitle: `SIREN ${siren}` + (r.sigle ? ` · ${r.sigle}` : ''), fields, links, pivots, tags, geo, items, level: actif ? 'ok' : 'warn' });
  }

  const zone = opts => (opts.dep ? { departement: opts.dep.toUpperCase() } : {});

  async function searchCompany(q, opts, emit, limit = 8) {
    emit(log('company', `SIRENE ← « ${q} »`));
    const data = await getJSON(`${RE_API}/search`, { q, per_page: limit, page: 1, ...zone(opts) }, { retries: 3 });
    const results = data.results || [], total = data.total_results ?? results.length;
    emit(log('company', `SIRENE → ${total} résultat(s)`, total ? 'ok' : 'warn'));
    if (!results.length) emit(card('company', SRC_RE, 'Aucune entreprise trouvée', { text: `Requête : ${q}`, level: 'dim' }));
    results.forEach(r => emit(companyCard(r)));
    if (total > results.length) emit(card('company', SRC_RE, `${total - results.length} autre(s) résultat(s)`, { level: 'dim', links: [link('Voir tout sur Annuaire Entreprises', `https://annuaire-entreprises.data.gouv.fr/rechercher?terme=${gq(q)}`)] }));
  }

  function bodaccItem(r) {
    let desc = '';
    for (const k of ['jugement', 'acte', 'modificationsgenerales', 'radiationaurcs', 'depot']) {
      let v = r[k];
      if (typeof v === 'string') { try { v = JSON.parse(v); } catch { /* */ } }
      if (v && typeof v === 'object') {
        desc = v.complementJugement || v.nature || v.descriptif || v.dateCloture || '';
        if (typeof desc !== 'string') desc = '';
        if (desc) break;
      }
    }
    const item = { label: `${r.dateparution || ''} · ${r.familleavis_lib || r.familleavis || ''}`, value: `${r.commercant || ''} — ${r.ville || ''}` + (desc ? ` — ${desc.slice(0, 180)}` : '') };
    if (r.url_complete) item.links = [link('Annonce', r.url_complete)];
    return item;
  }

  async function bodaccSiren(siren, emit) {
    emit(log('bodacc', `BODACC ← registre ${siren}`));
    let data;
    try { data = await getJSON(BODACC, { limit: 12, refine: `registre:${siren}`, order_by: 'dateparution desc' }, { timeout: 30000 }); }
    catch (e) { emit(log('bodacc', `BODACC indisponible (${e.message})`, 'err')); return; }
    const results = data.results || [], total = data.total_count ?? results.length;
    emit(log('bodacc', `BODACC → ${total} annonce(s)`, total ? 'ok' : 'warn'));
    if (!results.length) return;
    const proc = results.some(r => ['collective', 'radiation'].includes(r.familleavis));
    emit(card('bodacc', SRC_BODACC, `${total} annonce(s) légale(s)`, {
      subtitle: 'Ventes, modifications, dépôts de comptes, procédures collectives',
      items: results.map(bodaccItem), tags: proc ? ['PROCÉDURE / RADIATION'] : null, level: proc ? 'warn' : 'info',
      links: [link('Tout voir sur bodacc.fr', `https://www.bodacc.fr/pages/annonces-commerciales/?q.registre=${siren}`)],
    }));
  }

  async function bodaccText(q, emit, module = 'bodacc') {
    emit(log(module, `BODACC ← plein texte « ${q} »`));
    let data;
    try { data = await getJSON(BODACC, { limit: 8, where: `search("${q.replace(/"/g, ' ')}")`, order_by: 'dateparution desc' }, { timeout: 30000 }); }
    catch (e) { emit(log(module, `BODACC indisponible (${e.message})`, 'err')); return; }
    const results = data.results || [], total = data.total_count ?? results.length;
    emit(log(module, `BODACC → ${total} annonce(s)`, total ? 'ok' : 'warn'));
    if (results.length) emit(card(module, SRC_BODACC, `BODACC : ${total} annonce(s) mentionnant « ${q} »`, { items: results.map(bodaccItem) }));
  }

  async function lookupSiren(value, opts, emit) {
    const siren = value.slice(0, 9);
    emit(log('company', `SIRENE ← SIREN ${siren}` + (value.length === 14 ? ` (SIRET ${value})` : '')));
    const data = await getJSON(`${RE_API}/search`, { q: siren, per_page: 1 }, { retries: 3 });
    const r = (data.results || []).find(x => x.siren === siren);
    if (!r) { emit(card('company', SRC_RE, `SIREN ${siren} introuvable`, { text: 'Entreprise non diffusible, radiée ancienne ou numéro invalide.', level: 'warn' })); return; }
    emit(companyCard(r));
    if (value.length === 14) {
      const e = (r.matching_etablissements || []).find(x => x.siret === value);
      if (e) emit(card('company', SRC_RE, `Établissement ${value}`, {
        fields: [['Adresse', e.adresse], ['Siège', e.est_siege ? 'oui' : 'non'], ['État', e.etat_administratif === 'A' ? 'actif' : 'fermé'], ['Création', e.date_creation], ['NAF', e.activite_principale]],
        pivots: e.adresse ? [pivot('address', e.adresse, '📍 Adresse')] : null,
      }));
    }
    await bodaccSiren(siren, emit);
  }

  async function searchPerson(name, opts, emit) {
    const parts = name.split(/\s+/);
    const upper = parts.filter(p => p === p.toUpperCase() && p.length > 1 && /\p{L}/u.test(p));
    let nom, prenoms;
    if (upper.length && upper.length < parts.length) { nom = upper.join(' '); prenoms = parts.filter(p => !upper.includes(p)).join(' '); }
    else { prenoms = parts[0]; nom = parts.slice(1).join(' '); }
    emit(log('person', `RNE ← dirigeant nom=${nom} prénom=${prenoms}`));
    const data = await getJSON(`${RE_API}/search`, { nom_personne: nom, prenoms_personne: prenoms, per_page: 10, ...zone(opts) }, { retries: 3 });
    const results = data.results || [], total = data.total_results ?? results.length;
    emit(log('person', `RNE → ${total} société(s) liée(s)`, total ? 'ok' : 'warn'));
    if (!results.length) { emit(card('person', SRC_RE, `Aucun mandat trouvé pour ${name}`, { text: "Essaie l'ordre inverse (Nom Prénom) ou sans accent.", level: 'dim' })); return; }
    const rows = [], births = new Set(), P = prenoms.toUpperCase().split(' ')[0];
    for (const r of results) for (const d of r.dirigeants || []) {
      if ((d.nom || '').toUpperCase().startsWith(nom.toUpperCase()) && (d.prenoms || '').toUpperCase().includes(P)) {
        rows.push({ label: r.nom_complet || r.siren, value: `${d.qualite || '?'} · SIREN ${r.siren}` + (r.etat_administratif === 'A' ? '' : ' · fermée'), pivot: pivot('siren', r.siren) });
        if (d.date_de_naissance) births.add(d.date_de_naissance);
      }
    }
    emit(card('person', SRC_RE, `Mandats de ${name}`, { subtitle: `${total} société(s) · homonymes possibles`, fields: [['Naissance (mois)', [...births].sort()]], items: rows.slice(0, 25), level: 'ok' }));
    results.slice(0, 5).forEach(r => emit(companyCard(r, 'person')));
  }

  async function nearPoint(lat, lon, emit, radius = 0.05) {
    emit(log('address', `SIRENE ← entreprises dans un rayon de ${radius * 1000} m`));
    const data = await getJSON(`${RE_API}/near_point`, { lat, long: lon, radius, per_page: 15 }, { retries: 3 });
    const results = data.results || [];
    emit(log('address', `SIRENE → ${data.total_results ?? results.length} entreprise(s) à proximité`));
    if (!results.length) return;
    emit(card('address', SRC_RE, `Entreprises à ≤ ${radius * 1000} m`, {
      items: results.map(r => { const e = (r.matching_etablissements || [{}])[0]; return { label: r.nom_complet || r.siren, value: `${e.adresse || ''} · NAF ${r.activite_principale || '?'}` + (r.etat_administratif === 'A' ? '' : ' · fermée'), pivot: pivot('siren', r.siren) }; }),
    }));
  }

  /* ------------------------------------------------------------ adresses */
  const mapLinks = (lat, lon, label = '') => [
    link('Plans (Apple)', `https://maps.apple.com/?ll=${lat},${lon}&q=${gq(label || 'cible')}`),
    link('Google Maps', `https://www.google.com/maps/search/?api=1&query=${lat},${lon}`),
    link('Street View', `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${lat},${lon}`),
    link('Géoportail (photo aérienne)', `https://www.geoportail.gouv.fr/carte?c=${lon},${lat}&z=19&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes`),
    link('Ventes immobilières (DVF)', `https://explore.data.gouv.fr/fr/immobilier?onglet=carte&filtre=tous&lat=${lat}&lng=${lon}&zoom=18`),
    link('OpenStreetMap', `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=19/${lat}/${lon}`),
  ];

  async function commune(code, emit) {
    let c;
    try { c = await getJSON(`${GEO_API}/communes/${code}`, { fields: 'nom,code,codesPostaux,population,departement,region,surface,epci' }, { retries: 3, ok404: true }); }
    catch (e) { emit(log('address', `geo.api.gouv.fr indisponible (${e.message})`, 'warn')); return; }
    if (!c) return;
    emit(card('address', 'Découpage administratif (geo.api.gouv.fr)', `Commune : ${c.nom}`, {
      subtitle: `INSEE ${c.code}`, level: 'dim',
      fields: [['Codes postaux', c.codesPostaux], ['Population', c.population?.toLocaleString('fr-FR')], ['Superficie', c.surface ? (c.surface / 100).toFixed(1) + ' km²' : null], ['Département', c.departement ? `${c.departement.nom} (${c.departement.code})` : null], ['Région', c.region?.nom], ['Intercommunalité', c.epci?.nom]],
      links: [link('Fiche INSEE', `https://www.insee.fr/fr/statistiques/zones/1405599?geo=COM-${c.code}`)],
    }));
  }

  async function cadastre(lat, lon, emit) {
    let data;
    try { data = await getJSON(CADASTRE, { geom: JSON.stringify({ type: 'Point', coordinates: [lon, lat] }) }, { retries: 1, timeout: 12000 }); }
    catch (e) { emit(log('address', `Cadastre (API Carto) indisponible (${e.message})`, 'warn')); return; }
    const f = (data?.features || [])[0];
    if (!f) { emit(log('address', 'Cadastre → aucune parcelle au point exact', 'warn')); return; }
    const p = f.properties || {}, idu = p.idu || '';
    emit(card('address', 'Cadastre (IGN API Carto)', `Parcelle ${p.section || ''} ${p.numero || ''}`, {
      subtitle: p.nom_com,
      fields: [['Identifiant', idu], ['Section / n°', `${p.section} ${p.numero}`], ['Contenance', p.contenance ? `${p.contenance} m²` : null], ['Commune (INSEE)', `${p.code_dep || ''}${p.code_com || ''}`]],
      links: idu ? [link('Voir la parcelle', `https://cadastre.data.gouv.fr/map?style=ortho&parcelleId=${idu}`)] : null,
    }));
  }

  async function address(q, opts, emit) {
    emit(log('address', `BAN/IGN ← « ${q} »`));
    const data = await getJSON(GEOCODE, { q, limit: 8 }, { retries: 3 });
    let feats = data.features || [];
    if (opts.dep) { const z = feats.filter(f => (f.properties?.depcode || '').toUpperCase() === opts.dep.toUpperCase()); if (z.length) feats = z; }
    if (!feats.length) { emit(card('address', 'Base Adresse Nationale (IGN)', 'Adresse introuvable', { text: q, level: 'warn' })); return; }
    const p = feats[0].properties, [lon, lat] = feats[0].geometry.coordinates, score = p.score || 0;
    emit(log('address', `BAN → ${p.label} (score ${score.toFixed(2)})`, score > 0.6 ? 'ok' : 'warn'));
    emit(card('address', 'Base Adresse Nationale (IGN Géoplateforme)', p.label || q, {
      subtitle: p.context,
      fields: [['Type', p.type], ['Score', score.toFixed(2)], ['Code postal', p.postcode], ['Commune (INSEE)', `${p.city} (${p.citycode})`], ['GPS', `${lat.toFixed(6)}, ${lon.toFixed(6)}`], ['Identifiant BAN', p.banId || p.id]],
      geo: { lat, lon, label: p.label }, links: mapLinks(lat, lon, p.label),
      items: feats.slice(1, 5).map(f => ({ label: f.properties.label, value: `score ${(f.properties.score || 0).toFixed(2)}`, pivot: pivot('address', f.properties.label) })),
      level: score > 0.6 ? 'ok' : 'warn',
    }));
    await Promise.allSettled([p.citycode ? commune(p.citycode, emit) : null, cadastre(lat, lon, emit), nearPoint(lat, lon, emit).catch(e => emit(log('address', e.message, 'err')))]);
    if (p.type === 'housenumber' || p.type === 'street') { const dk = DORKS.address(p.name || '', p.city || '', p.postcode || ''); if (dk) emit(dk); }
  }

  /* ------------------------------------------------------------ domaines & IP */
  const RR = { A: 1, NS: 2, CNAME: 5, SOA: 6, MX: 15, TXT: 16, AAAA: 28, CAA: 257, PTR: 12 };
  async function doh(name, type) {
    const d = await getJSON(DOH, { name, type }, { retries: 1, timeout: 8000 });
    return (d.Answer || []).filter(a => a.type === RR[type]).map(a => a.data || '');
  }

  function vcard(ent) {
    const out = {}, arr = ent.vcardArray || [null, []];
    for (const it of arr[1] || []) {
      const [k, prm, , val] = it;
      if (['fn', 'org', 'email', 'tel', 'url'].includes(k)) out[k] ??= String(val).replace('tel:', '');
      else if (k === 'adr' && Array.isArray(val)) out.adr = val.flat().filter(Boolean).join(', ') + (prm?.cc ? ` (${prm.cc})` : '');
    }
    return out;
  }

  async function rdapDomain(domain, emit) {
    const tld = domain.split('.').pop();
    const fr = ['fr', 're', 'pm', 'tf', 'wf', 'yt'].includes(tld);
    const labels = domain.split('.');
    const reg = labels.length > 2 && !['co', 'com', 'gouv', 'asso', 'nom', 'tm'].includes(labels[labels.length - 2]) ? labels.slice(-2).join('.') : domain;
    emit(log('domain', `RDAP ← ${reg} (${fr ? 'AFNIC' : 'rdap.org'})`));
    let d;
    try { d = await getJSON(`${fr ? 'https://rdap.nic.fr' : 'https://rdap.org'}/domain/${reg}`, null, { ok404: true }); }
    catch (e) { emit(log('domain', `RDAP indisponible (${e.message})`, 'err')); return; }
    if (!d) { emit(card('domain', 'RDAP / WHOIS', `${reg} : non enregistré ou introuvable`, { level: 'warn' })); return; }
    const ev = Object.fromEntries((d.events || []).map(e => [e.eventAction, (e.eventDate || '').slice(0, 10)]));
    const items = [], pivots = [];
    for (const ent of d.entities || []) {
      const v = vcard(ent), roles = (ent.roles || []).join(', ');
      const desc = [v.org || v.fn, v.adr, v.email, v.tel].filter(Boolean).join(' · ');
      if (desc) items.push({ label: roles || 'contact', value: desc });
      if (v.email?.includes('@') && !/o-w-o\.info|anonymi[sz]ed/.test(v.email)) pivots.push(pivot('email', v.email));
      const org = v.org || v.fn;
      if ((ent.roles || []).includes('registrant') && org && org.length > 2) pivots.push(pivot('company', org, `🏢 ${org}`));
    }
    emit(log('domain', `RDAP → créé ${ev.registration || '?'}`, 'ok'));
    emit(card('domain', fr ? 'RDAP (AFNIC)' : 'RDAP', reg, {
      subtitle: "Données d'enregistrement (WHOIS)",
      fields: [['Statut', d.status], ['Création', ev.registration], ['Expiration', ev.expiration], ['Modifié', ev['last changed']], ['Serveurs DNS', (d.nameservers || []).map(n => n.ldhName)]],
      items, pivots,
      links: [fr ? link('WHOIS AFNIC', `https://www.afnic.fr/noms-de-domaine/tout-savoir/whois-trouver-un-nom-de-domaine/?domain=${reg}`) : link('who.is', `https://who.is/whois/${reg}`), link('Archive (Wayback)', `https://web.archive.org/web/*/${reg}`)],
    }));
  }

  async function dnsRecords(domain, emit) {
    const types = ['A', 'AAAA', 'MX', 'NS', 'TXT', 'CNAME', 'SOA', 'CAA'];
    const res = await Promise.all(types.map(t => doh(domain, t).catch(() => [])));
    const found = Object.fromEntries(types.map((t, i) => [t, res[i]]).filter(([, v]) => v.length));
    const n = Object.values(found).reduce((a, v) => a + v.length, 0);
    emit(log('domain', `DNS → ${n} enregistrement(s)`, n ? 'ok' : 'warn'));
    if (!n) { emit(card('domain', 'DNS (DNS-over-HTTPS)', `Aucun enregistrement DNS pour ${domain}`, { level: 'warn' })); return; }
    const mx = (found.MX || []).join(' ').toLowerCase();
    const mail = [['google', 'Google Workspace'], ['outlook', 'Microsoft 365'], ['ovh', 'OVHcloud'], ['gandi', 'Gandi'], ['ionos', 'IONOS'], ['orange', 'Orange'], ['free.fr', 'Free'], ['sfr', 'SFR'], ['protonmail', 'Proton Mail'], ['o2switch', 'o2switch'], ['infomaniak', 'Infomaniak']].find(([k]) => mx.includes(k))?.[1];
    const txt = found.TXT || [];
    let dmarc = null;
    try { dmarc = (await doh(`_dmarc.${domain}`, 'TXT')).find(t => t.includes('DMARC')) || null; } catch { /* */ }
    const fields = Object.entries(found).filter(([k]) => k !== 'TXT').map(([k, v]) => [k, v.join('\n')]);
    fields.push(['Messagerie', mail], ['SPF', txt.find(t => t.includes('v=spf1'))], ['DMARC', dmarc || 'absent'], ['Vérifications', txt.filter(t => /verification/i.test(t)).map(t => t.split('=')[0].replace(/"/g, ''))]);
    emit(card('domain', 'DNS (DNS-over-HTTPS Google)', `DNS ${domain}`, {
      fields, items: txt.slice(0, 12).map(t => ({ label: 'TXT', value: t })),
      pivots: [...(found.A || []), ...(found.AAAA || [])].slice(0, 6).map(ip => pivot('ip', ip)),
      links: [link('SecurityTrails', `https://securitytrails.com/domain/${domain}/dns`), link('ViewDNS (reverse IP)', `https://viewdns.info/reverseip/?host=${domain}&t=1`)],
    }));
  }

  async function crtsh(domain, emit) {
    emit(log('domain', `crt.sh ← certificats %.${domain}`));
    let rows;
    try { rows = await getJSON('https://crt.sh/', { q: `%.${domain}`, output: 'json' }, { retries: 1, timeout: 35000 }); }
    catch (e) { emit(log('domain', `crt.sh lent ou indisponible (${e.message})`, 'warn')); return; }
    const subs = new Set();
    for (const r of rows || []) for (let n of String(r.name_value || '').split('\n')) { n = n.trim().toLowerCase().replace(/^\*\./, ''); if (n.endsWith(domain) && n !== domain) subs.add(n); }
    emit(log('domain', `crt.sh → ${subs.size} sous-domaine(s)`, subs.size ? 'ok' : 'warn'));
    if (subs.size) emit(card('domain', 'Certificate Transparency (crt.sh)', `${subs.size} sous-domaine(s)`, { items: [...subs].sort().slice(0, 80).map(s => ({ label: s, value: '', pivot: pivot('domain', s) })), links: [link('crt.sh', `https://crt.sh/?q=%25.${domain}`)] }));
  }

  async function domainRun(domain, opts, emit) {
    domain = domain.toLowerCase().replace(/\.$/, '');
    await Promise.allSettled([rdapDomain(domain, emit), dnsRecords(domain, emit), crtsh(domain, emit)]);
    emit(card('domain', 'Raccourcis', `Analyse web : ${domain}`, { level: 'dim', links: [link('Site', `https://${domain}`), link('URLScan', `https://urlscan.io/search/#domain:${domain}`), link('VirusTotal', `https://www.virustotal.com/gui/domain/${domain}`), link('BuiltWith', `https://builtwith.com/${domain}`), link('Wayback Machine', `https://web.archive.org/web/*/${domain}/*`), link('Shodan', `https://www.shodan.io/search?query=hostname%3A${domain}`)] }));
    emit(DORKS.domain(domain));
  }

  function ptrName(ip) {
    if (ip.includes('.')) return ip.split('.').reverse().join('.') + '.in-addr.arpa';
    const parts = ip.split('::'), head = parts[0] ? parts[0].split(':') : [], tail = parts[1] ? parts[1].split(':') : [];
    const full = [...head, ...Array(8 - head.length - tail.length).fill('0'), ...tail].map(h => h.padStart(4, '0')).join('');
    return full.split('').reverse().join('.') + '.ip6.arpa';
  }

  function isPrivateIp(ip) {
    return /^(10\.|127\.|0\.|169\.254\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.)/.test(ip) || /^(::1$|fe80:|fc|fd)/i.test(ip);
  }

  async function ipRun(ip, opts, emit) {
    if (isPrivateIp(ip)) { emit(card('ip', 'Analyse locale', `${ip} : adresse privée / réservée`, { text: 'Non routable sur Internet : aucune donnée publique.', level: 'warn' })); return; }
    const geo = async () => {
      emit(log('ip', `ipwho.is ← ${ip}`));
      const d = await getJSON(`https://ipwho.is/${ip}`, { lang: 'fr' });
      if (d.success === false) { emit(log('ip', `ipwho.is : ${d.message}`, 'warn')); return; }
      const c = d.connection || {}, lat = d.latitude, lon = d.longitude;
      emit(card('ip', 'Géolocalisation IP (ipwho.is)', `${ip} · ${d.city || ''} ${d.flag?.emoji || ''}`, {
        subtitle: `${d.region || ''}, ${d.country || ''}`,
        fields: [['Type', d.type], ['Pays', `${d.country} (${d.country_code})`], ['Région', d.region], ['Ville', d.city], ['Code postal', d.postal], ['ASN', c.asn ? `AS${c.asn}` : null], ['Organisation', c.org], ['FAI', c.isp], ['Fuseau', d.timezone?.id]],
        geo: lat && lon ? { lat, lon, label: ip } : null,
        links: [link('Plans', `https://maps.apple.com/?ll=${lat},${lon}&q=${ip}`), link('Shodan', `https://www.shodan.io/host/${ip}`), link('AbuseIPDB', `https://www.abuseipdb.com/check/${ip}`), link('GreyNoise', `https://viz.greynoise.io/ip/${ip}`), link('BGP (bgp.tools)', `https://bgp.tools/prefix/${ip}`)],
        pivots: c.domain ? [pivot('domain', c.domain)] : null,
        text: "Géolocalisation IP approximative (ville du FAI, rarement l'adresse réelle).",
      }));
    };
    const rdap = async () => {
      emit(log('ip', `RDAP ← ${ip}`));
      const d = await getJSON(`https://rdap.db.ripe.net/ip/${ip}`, null, { retries: 1 }).catch(() => getJSON(`https://rdap.org/ip/${ip}`, null, { retries: 1 }));
      const items = (d.entities || []).map(e => { const v = vcard(e); const desc = [v.fn, v.adr, v.email].filter(Boolean).join(' · '); return desc ? { label: (e.roles || []).join(', ') || e.handle || '', value: desc } : null; }).filter(Boolean);
      emit(card('ip', 'RDAP (RIPE NCC / RIR)', d.name || d.handle || ip, { subtitle: `${d.startAddress || ''} – ${d.endAddress || ''}`, fields: [['Pays', d.country], ['Type', d.type], ['Handle', d.handle]], items: items.slice(0, 8) }));
    };
    const ptr = async () => {
      const names = (await doh(ptrName(ip), 'PTR')).map(n => n.replace(/\.$/, ''));
      if (names.length) { emit(log('ip', `PTR → ${names.join(', ')}`, 'ok')); emit(card('ip', 'DNS inverse (PTR)', names[0], { pivots: names.map(n => pivot('domain', n)) })); }
      else emit(log('ip', 'PTR → aucun nom inverse', 'warn'));
    };
    const res = await Promise.allSettled([geo(), rdap(), ptr()]);
    for (const r of res) if (r.status === 'rejected') emit(log('ip', String(r.reason?.message || r.reason), 'err'));
    if (res.every(r => r.status === 'rejected')) emit(card('ip', 'Erreur', 'Sources IP injoignables', { text: 'Vérifie la connexion puis relance.', level: 'err' }));
    emit(DORKS.ip(ip));
  }

  /* ------------------------------------------------------------ e-mail */
  const PROVIDERS = { 'gmail.com': 'Google Gmail', 'googlemail.com': 'Google Gmail', 'outlook.fr': 'Microsoft Outlook', 'outlook.com': 'Microsoft Outlook', 'hotmail.fr': 'Microsoft Hotmail', 'hotmail.com': 'Microsoft Hotmail', 'live.fr': 'Microsoft Live', 'live.com': 'Microsoft Live', 'msn.com': 'Microsoft MSN', 'yahoo.fr': 'Yahoo', 'yahoo.com': 'Yahoo', 'icloud.com': 'Apple iCloud', 'me.com': 'Apple iCloud', 'mac.com': 'Apple iCloud', 'orange.fr': 'Orange (FAI français)', 'wanadoo.fr': 'Orange / Wanadoo (FAI français, ancienne adresse)', 'free.fr': 'Free (FAI français)', 'sfr.fr': 'SFR (FAI français)', 'neuf.fr': 'SFR / Neuf (FAI français, ancienne adresse)', 'club-internet.fr': 'SFR / Club Internet (ancienne adresse)', 'bbox.fr': 'Bouygues Telecom (FAI français)', 'laposte.net': 'La Poste (webmail français)', 'aliceadsl.fr': 'Alice / Free (ancienne adresse)', 'numericable.fr': 'Numericable / SFR (ancienne adresse)', 'gmx.fr': 'GMX', 'gmx.com': 'GMX', 'protonmail.com': 'Proton Mail (chiffré)', 'proton.me': 'Proton Mail (chiffré)', 'pm.me': 'Proton Mail (chiffré)', 'tutanota.com': 'Tuta (chiffré)', 'aol.com': 'AOL', 'yandex.ru': 'Yandex', 'mail.ru': 'Mail.ru' };
  const DISPOSABLE = new Set(['yopmail.com', 'yopmail.fr', 'yopmail.net', 'jetable.org', 'mailinator.com', 'guerrillamail.com', '10minutemail.com', 'trashmail.com', 'temp-mail.org', 'tempmail.com', 'throwawaymail.com', 'getnada.com', 'maildrop.cc', 'sharklasers.com', 'dispostable.com', 'mail-temporaire.fr', 'spamgourmet.com', 'mohmal.com', 'emailondeck.com', 'fakeinbox.com', 'mailnesia.com']);

  async function sha256(s) {
    const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
    return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
  }

  async function gravatar(email, emit) {
    let d;
    try { d = await getJSON(`https://api.gravatar.com/v3/profiles/${await sha256(email)}`, null, { retries: 1, ok404: true, timeout: 8000 }); }
    catch (e) { emit(log('email', `Gravatar : ${e.message}`, 'warn')); return; }
    if (!d) { emit(log('email', 'Gravatar → aucun profil public', 'warn')); return; }
    emit(log('email', 'Gravatar → profil public trouvé', 'ok'));
    const slug = d.profile_url ? d.profile_url.replace(/\/$/, '').split('/').pop() : '';
    const c = card('email', 'Gravatar', d.display_name || 'Profil Gravatar', {
      subtitle: d.location,
      fields: [['Nom', d.display_name], ['Lieu', d.location], ['Poste', d.job_title], ['Société', d.company], ['Bio', d.description], ['Pronoms', d.pronouns]],
      items: (d.verified_accounts || []).map(a => ({ label: a.service_label || a.service_type, value: a.url || '', links: a.url ? [link('Ouvrir', a.url)] : null })),
      pivots: slug ? [pivot('username', slug, `👤 ${slug}`)] : null,
      links: d.profile_url ? [link('Profil', d.profile_url)] : null,
    });
    if (d.avatar_url) c.image = d.avatar_url;
    emit(c);
  }

  async function emailRun(email, opts, emit) {
    email = email.trim().toLowerCase();
    const [local, domain] = email.split('@');
    const provider = PROVIDERS[domain], disposable = DISPOSABLE.has(domain);
    let mx = [];
    try { mx = await doh(domain, 'MX'); } catch { /* */ }
    emit(log('email', `MX ${domain} → ${mx.length} serveur(s)`, mx.length ? 'ok' : 'err'));
    const tags = [disposable && 'JETABLE', !mx.length && 'DOMAINE SANS MX', provider && 'WEBMAIL'].filter(Boolean);
    const pivots = [];
    if (/^[a-z0-9._\-]{3,30}$/.test(local) && !/^\d+$/.test(local)) {
      pivots.push(pivot('username', local, `👤 pseudo « ${local} »`));
      const cleaned = local.replace(/[._\-]?\d+$/, '');
      if (cleaned !== local && cleaned.length >= 3) pivots.push(pivot('username', cleaned, `👤 pseudo « ${cleaned} »`));
      const np = local.replace(/\d+/g, '').split(/[._\-]/).filter(p => p.length > 1);
      if (np.length === 2) { const full = np.map(title).join(' '); pivots.push(pivot('person', full, `🪪 ${full}`)); }
    }
    if (!provider && !disposable) pivots.push(pivot('domain', domain, `🌐 ${domain}`));
    emit(card('email', "Analyse de l'adresse", email, {
      subtitle: provider || (disposable ? 'Adresse jetable' : `Domaine privé : ${domain}`),
      fields: [['Identifiant', local], ['Domaine', domain], ['Fournisseur', provider || (disposable ? 'jetable' : 'domaine personnel / entreprise')], ['Serveurs MX', mx]],
      tags, pivots, level: disposable || !mx.length ? 'warn' : 'ok',
      links: [link('Have I Been Pwned', 'https://haveibeenpwned.com/'), link('Epieos', `https://epieos.com/?q=${gq(email)}&t=email`), link('IntelX', `https://intelx.io/?s=${gq(email)}`), link('Écrire', `mailto:${email}`)],
    }));
    await gravatar(email, emit);
    emit(card('email', 'holehe', 'Scan des inscriptions : mode serveur requis', { level: 'dim', text: "La vérification d'inscription sur plus de 110 sites (holehe) ne peut pas tourner dans un navigateur. Elle est disponible dans le mode complet (serveur Render ou PC)." }));
    emit(DORKS.email(email, !!(provider || disposable)));
  }

  /* ------------------------------------------------------------ téléphone */
  const ZONES = { 1: 'Île-de-France', 2: 'Nord-Ouest (Bretagne, Normandie, Pays de la Loire, Centre) / La Réunion, Mayotte', 3: 'Nord-Est (Hauts-de-France, Grand Est, Bourgogne-Franche-Comté)', 4: 'Sud-Est (Auvergne-Rhône-Alpes, PACA, Occitanie Est, Corse)', 5: 'Sud-Ouest (Nouvelle-Aquitaine, Occitanie Ouest) / Antilles, Guyane', 6: 'Mobile', 7: 'Mobile', 8: 'Numéro spécial (services, gratuit ou surtaxé)', 9: 'Non géographique (box internet / VoIP)' };
  const DEMARCHAGE = ['0162', '0163', '0270', '0271', '0377', '0378', '0424', '0425', '0568', '0569', '0948', '0949'];
  const OUTREMER = { '0262': 'La Réunion', '0263': 'La Réunion', '0269': 'Mayotte', '0590': 'Guadeloupe', '0594': 'Guyane', '0596': 'Martinique', '0639': 'Mayotte (mobile)', '0690': 'Guadeloupe (mobile)', '0691': 'Guadeloupe (mobile)', '0694': 'Guyane (mobile)', '0696': 'Martinique (mobile)', '0697': 'Martinique (mobile)', '0692': 'La Réunion (mobile)', '0693': 'La Réunion (mobile)' };
  const CC = { 1: 'États-Unis / Canada', 7: 'Russie', 32: 'Belgique', 33: 'France', 34: 'Espagne', 39: 'Italie', 41: 'Suisse', 44: 'Royaume-Uni', 49: 'Allemagne', 31: 'Pays-Bas', 351: 'Portugal', 352: 'Luxembourg', 377: 'Monaco', 212: 'Maroc', 213: 'Algérie', 216: 'Tunisie', 221: 'Sénégal', 225: "Côte d'Ivoire", 237: 'Cameroun', 90: 'Turquie', 48: 'Pologne', 40: 'Roumanie', 86: 'Chine', 91: 'Inde', 55: 'Brésil', 61: 'Australie', 81: 'Japon', 971: 'Émirats arabes unis', 972: 'Israël', 380: 'Ukraine', 30: 'Grèce', 353: 'Irlande', 43: 'Autriche', 45: 'Danemark', 46: 'Suède', 47: 'Norvège', 358: 'Finlande' };

  function phoneVariants(n) {
    if (n.length !== 10) return [n];
    const pairs = n.match(/../g);
    return [n, pairs.join(' '), pairs.join('.'), '+33' + n.slice(1), `+33 ${n[1]} ${pairs.slice(1).join(' ')}`];
  }

  function special08(n) {
    const p = n.slice(0, 4);
    if (['0800', '0801', '0802', '0803', '0804', '0805'].includes(p)) return 'Appel gratuit (0800-0805)';
    if (p.startsWith('081')) return 'Service à tarif modéré (081x)';
    if (p.startsWith('082')) return 'Service à tarif majoré (082x)';
    if (p.startsWith('089')) return 'Service surtaxé (089x)';
    return null;
  }

  async function phoneRun(value, opts, emit) {
    const s = value.replace(/[\s.\-()/]/g, '');
    let national = null;
    if (/^(\+33|0033)\d{9}$/.test(s)) national = '0' + s.replace(/^(\+33|0033)/, '');
    else if (/^0\d{9}$/.test(s)) national = s;
    emit(log('phone', `analyse ← ${value}`));
    if (!national) {
      const digits = s.replace(/^(\+|00)/, '');
      const cc = [3, 2, 1].map(l => digits.slice(0, l)).find(c => CC[c]);
      const e164 = '+' + digits;
      emit(card('phone', 'Analyse du numéro', e164, {
        subtitle: cc ? CC[cc] : 'Pays inconnu', tags: ['ÉTRANGER'],
        fields: [['Format E.164', e164], ['Indicatif', cc ? `+${cc} (${CC[cc]})` : '?'], ['Numéro national', cc ? digits.slice(cc.length) : digits]],
        links: [link('WhatsApp', `https://wa.me/${digits}`), link('Telegram', `https://t.me/${e164}`), link('Appeler', `tel:${e164}`)],
        text: "L'opérateur n'est pas disponible en mode autonome.",
      }));
      emit(DORKS.phoneIntl(e164));
      return;
    }
    const valid = /^0[1-9]\d{8}$/.test(national), d1 = national[1];
    const type = d1 === '6' || d1 === '7' ? 'Mobile' : '12345'.includes(d1) ? 'Fixe' : d1 === '8' ? 'Numéro spécial' : 'VoIP / box internet';
    const pairs = national.match(/../g), e164 = '+33' + national.slice(1);
    const intl = `+33 ${national[1]} ${pairs.slice(1).join(' ')}`;
    const tags = [valid ? 'VALIDE' : 'INVALIDE', type.toUpperCase()];
    const om = OUTREMER[national.slice(0, 4)];
    let level = valid ? 'ok' : 'warn';
    const notes = [];
    if (DEMARCHAGE.some(p => national.startsWith(p))) { tags.push('DÉMARCHAGE'); level = 'warn'; notes.push('Plage réservée au démarchage commercial (ARCEP).'); }
    if (om) tags.push('OUTRE-MER');
    emit(log('phone', `→ ${type} · ${om || ZONES[d1]}`, valid ? 'ok' : 'warn'));
    emit(card('phone', 'Plan de numérotation français (ARCEP)', intl, {
      subtitle: om || 'France', tags, level, text: notes.join(' ') || null,
      fields: [['Format E.164', e164], ['International', intl], ['National', pairs.join(' ')], ['Pays', 'FR (+33)'], ['Type', type], ['Zone FR', om || ZONES[d1]], ['Tarification', d1 === '8' ? special08(national) : null]],
      links: [link('Annuaire inversé (PagesJaunes)', `https://www.pagesjaunes.fr/annuaireinverse/recherche?quoiqui=${national}`), link('Tellows (avis spam)', `https://www.tellows.fr/num/${national}`), link('Dois-je répondre ?', `https://www.doisjerepondre.fr/numero-de-telephone/${national}`), link('WhatsApp', `https://wa.me/${e164.slice(1)}`), link('Telegram', `https://t.me/${e164}`), link('Signal', `https://signal.me/#p/${e164}`), link('Appeler', `tel:${e164}`)],
    }));
    emit(DORKS.phone(national));
  }

  /* ------------------------------------------------------------ pseudo (léger) */
  // Vérifications réelles possibles depuis un navigateur (API publiques avec CORS)
  const LIVE = [
    { n: 'GitHub', api: u => `https://api.github.com/users/${u}`, ok: (r, j) => r.ok && j?.login, url: u => `https://github.com/${u}`, ids: j => ({ fullname: j.name, location: j.location, bio: j.bio, created_at: j.created_at?.slice(0, 10), blog: j.blog }) },
    { n: 'GitLab', api: u => `https://gitlab.com/api/v4/users?username=${u}`, ok: (r, j) => r.ok && Array.isArray(j) && j.length, url: u => `https://gitlab.com/${u}`, ids: j => ({ fullname: j[0]?.name }) },
    { n: 'Mastodon (mamot.fr)', api: u => `https://mamot.fr/api/v1/accounts/lookup?acct=${u}`, ok: r => r.ok, url: u => `https://mamot.fr/@${u}`, ids: j => ({ fullname: j.display_name, created_at: j.created_at?.slice(0, 10) }) },
    { n: 'Mastodon (piaille.fr)', api: u => `https://piaille.fr/api/v1/accounts/lookup?acct=${u}`, ok: r => r.ok, url: u => `https://piaille.fr/@${u}`, ids: j => ({ fullname: j.display_name }) },
    { n: 'Mastodon (framapiaf.org)', api: u => `https://framapiaf.org/api/v1/accounts/lookup?acct=${u}`, ok: r => r.ok, url: u => `https://framapiaf.org/@${u}`, ids: j => ({ fullname: j.display_name }) },
    { n: 'Mastodon (mastodon.social)', api: u => `https://mastodon.social/api/v1/accounts/lookup?acct=${u}`, ok: r => r.ok, url: u => `https://mastodon.social/@${u}`, ids: j => ({ fullname: j.display_name }) },
    { n: 'Bluesky', api: u => `https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor=${u.includes('.') ? u : u + '.bsky.social'}`, ok: (r, j) => r.ok && j?.did, url: u => `https://bsky.app/profile/${u.includes('.') ? u : u + '.bsky.social'}`, ids: j => ({ fullname: j.displayName, bio: j.description }) },
    { n: 'Lichess', api: u => `https://lichess.org/api/user/${u}`, ok: (r, j) => r.ok && j?.id && !j.disabled, url: u => `https://lichess.org/@/${u}`, ids: j => ({ location: j.profile?.location, fullname: j.profile?.realName }) },
    { n: 'Chess.com', api: u => `https://api.chess.com/pub/player/${u.toLowerCase()}`, ok: (r, j) => r.ok && j?.username, url: u => `https://www.chess.com/member/${u}`, ids: j => ({ fullname: j.name, location: j.location }) },
    { n: 'Hacker News', api: u => `https://hacker-news.firebaseio.com/v0/user/${u}.json`, ok: (r, j) => r.ok && j && j.id, url: u => `https://news.ycombinator.com/user?id=${u}`, ids: () => ({}) },
    { n: 'Codeberg', api: u => `https://codeberg.org/api/v1/users/${u}`, ok: (r, j) => r.ok && j?.login, url: u => `https://codeberg.org/${u}`, ids: j => ({ fullname: j.full_name, location: j.location }) },
  ];
  const MAJORS = [
    ['Instagram', 'https://www.instagram.com/{username}/'], ['TikTok', 'https://www.tiktok.com/@{username}'], ['X (Twitter)', 'https://x.com/{username}'],
    ['Facebook', 'https://www.facebook.com/{username}'], ['YouTube', 'https://www.youtube.com/@{username}'], ['Snapchat', 'https://www.snapchat.com/add/{username}'],
    ['Threads', 'https://www.threads.net/@{username}'], ['Twitch', 'https://www.twitch.tv/{username}'], ['Pinterest', 'https://www.pinterest.fr/{username}/'],
    ['LinkedIn', 'https://www.linkedin.com/in/{username}'], ['Telegram', 'https://t.me/{username}'], ['Reddit', 'https://www.reddit.com/user/{username}'],
    ['Steam', 'https://steamcommunity.com/id/{username}'], ['Vinted', 'https://www.vinted.fr/member/general/search?search_text={username}'], ['Leboncoin', 'https://www.google.com/search?q=site%3Aleboncoin.fr+%22{username}%22'],
  ];
  let sitesCache = null;
  async function loadSites() {
    if (sitesCache) return sitesCache;
    try { sitesCache = await fetch(new URL('static/sites.json', document.baseURI)).then(r => r.json()); } catch { sitesCache = []; }
    return sitesCache;
  }

  async function usernameRun(u, opts, emit) {
    u = u.trim().replace(/^@/, '');
    const safe = encodeURIComponent(u);
    emit(log('username', `vérification directe ← « ${u} » sur ${LIVE.length} services (mode autonome)`));
    let done = 0;
    const found = [];
    emit(progress('username', 0, LIVE.length, 0));
    await Promise.all(LIVE.map(async s => {
      const ctrl = new AbortController(), t = setTimeout(() => ctrl.abort(), 9000);
      try {
        const r = await fetch(s.api(safe), { signal: ctrl.signal, headers: { Accept: 'application/json' } });
        let j = null;
        try { j = await r.json(); } catch { /* */ }
        if (s.ok(r, j)) {
          const ids = Object.fromEntries(Object.entries(s.ids(j) || {}).filter(([, v]) => v));
          const hit = { site: s.n, url: s.url(safe), tags: [], ids };
          found.push(hit);
          emit({ type: 'hit', module: 'username', ...hit });
        }
      } catch { /* service injoignable : ni présent ni absent */ }
      finally { clearTimeout(t); done++; emit(progress('username', done, LIVE.length, found.length)); }
    }));
    emit(log('username', `→ ${found.length} compte(s) confirmé(s)`, found.length ? 'ok' : 'warn'));
    const pivots = [];
    for (const h of found) for (const [k, v] of Object.entries(h.ids)) if (k === 'fullname' && String(v).length > 3) pivots.push(pivot('person', String(v), `🪪 ${v}`));
    emit(card('username', 'Vérification directe (API publiques)', `« ${u} » confirmé sur ${found.length} service(s)`, {
      subtitle: `${LIVE.length} services vérifiés en direct depuis l'iPhone`,
      items: found.map(h => ({ label: h.site, value: Object.entries(h.ids).map(([k, v]) => `${k}: ${v}`).join(' · '), links: [link('Profil', h.url)] })),
      pivots, level: found.length ? 'ok' : 'dim',
      text: 'Le scan maigret (plus de 3 000 sites) nécessite le mode serveur. Ci-dessous : liens directs à ouvrir.',
    }));
    const sites = await loadSites();
    const mk = tpl => tpl.replace('{username}', safe);
    emit(card('username', 'Liens directs (réseaux majeurs)', 'Réseaux sociaux à vérifier', { items: MAJORS.map(([n, t]) => ({ label: n, value: '', links: [link('Ouvrir', mk(t))] })) }));
    if (sites.length) {
      emit(card('username', 'Liens directs (base maigret)', `${sites.filter(s => s.fr).length} sites français à vérifier`, { level: 'dim', items: sites.filter(s => s.fr).map(s => ({ label: s.n, value: '', links: [link('Ouvrir', mk(s.u))] })) }));
      emit(card('username', 'Liens directs (base maigret)', `${sites.filter(s => !s.fr).length} sites mondiaux à vérifier`, { level: 'dim', items: sites.filter(s => !s.fr).map(s => ({ label: s.n, value: '', links: [link('Ouvrir', mk(s.u))] })) }));
    }
    emit(DORKS.username(u));
  }

  /* ------------------------------------------------------------ orchestrateur */
  const RUNNERS = {
    email: emailRun, phone: phoneRun, address, domain: domainRun, ip: ipRun, username: usernameRun,
    siren: async (q, o, e) => { e(DORKS.siren(q)); await lookupSiren(q, o, e); },
    company: async (q, o, e) => { e(DORKS.company(q, o.dep)); await searchCompany(q, o, e); },
    // dorks d'abord : hors réseau, ils restent disponibles si l'API publique ne répond pas
    person: async (q, o, e) => { e(DORKS.person(q, o.dep)); await searchPerson(q, o, e); await bodaccText(q, e, 'person'); },
  };
  const SECONDARY = { company: (q, o, e) => searchCompany(q, o, e, 3) };

  async function guarded(name, fn, value, opts, emit) {
    try { await fn(value, opts, emit); }
    catch (e) {
      emit(log(name, `source indisponible : ${e.message}`, 'err'));
      emit(card(name, 'Erreur', `Module ${TYPES[name] || name} : source indisponible`, { text: e.message, level: 'err' }));
    }
  }

  async function run(query, forced, opts, emit) {
    const t0 = performance.now();
    const det = detect(query);
    const kind = RUNNERS[forced] ? forced : det.type;
    let value = kind === det.type ? det.value : query.trim();
    if (kind === 'phone') value = value.replace(/[^\d+]/g, '');
    if (kind === 'siren') value = value.replace(/\D/g, '');
    const secondary = kind === det.type ? det.also.filter(s => SECONDARY[s]) : [];
    emit({ type: 'start', query, kind, kind_label: TYPES[kind], detected: det.type, secondary });
    emit(log('core', `cible : ${value} · type : ${TYPES[kind]}` + (secondary.length ? ` (+ ${secondary.map(s => TYPES[s]).join(', ')})` : '') + ' · mode autonome'));
    await Promise.all([guarded(kind, RUNNERS[kind], value, opts, emit), ...secondary.map(s => guarded(s, SECONDARY[s], value, opts, emit))]);
    emit({ type: 'done', elapsed: +((performance.now() - t0) / 1000).toFixed(1) });
  }

  window.OsintEngine = { detect, run, TYPES, dorks: DORKS, version: '1.2.0' };
})();
