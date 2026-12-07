// Renders the UI pieces of the ia_cadenas v3 video (phone-screen documentary) to PNG.
const { chromium } = require('playwright');
const fs = require('fs'); const path = require('path');
const out = process.argv[2];
(async () => {
  const b = await chromium.launch();
  const url = 'file://' + path.resolve(__dirname, 'ui.html');
  const rects = {};
  async function shot(scene, dsf, name, setup) {
    const p = await b.newPage({ viewport: { width: 390, height: 693 }, deviceScaleFactor: dsf });
    await p.goto(url); await p.evaluate(s => document.body.dataset.s = s, scene);
    if (setup) await p.evaluate(setup);
    const el = await p.$('#' + scene);
    await el.screenshot({ path: `${out}/${name}.png`, omitBackground: true });
    rects[name] = await p.evaluate((sc) => {
      const base = document.getElementById(sc).getBoundingClientRect(); const r = {};
      for (const id of ['lock', 'mlkem', 'acc', 'date', 'pw', 'kx']) {
        const e = document.getElementById(id); if (!e) continue; if (!e.getClientRects().length || !e.getBoundingClientRect().width) continue;
        r[id] = Array.from(e.getClientRects()).map(q => [q.left - base.left, q.top - base.top, q.width, q.height]);
      }
      return r;
    }, scene);
    await p.close();
  }
  await shot('bar', 4, 'bar_login');
  await shot('bar', 12, 'bar_login_hi');
  await shot('bar', 4, 'bar_anth', () => { document.getElementById('dom').textContent = 'anthropic.com'; document.getElementById('path').textContent = '/news/joint-statement…'; });
  for (const n of [0, 3, 6, 9, 12]) await shot('login', 4, `login_${n}`, new Function(`document.getElementById('pw').textContent='•'.repeat(${n})`));
  await shot('pop', 4, 'pop');
  await shot('quote', 4, 'quote');
  fs.writeFileSync(`${out}/ui_rects.json`, JSON.stringify(rects, null, 1));
  await b.close(); console.log('ok');
})();
