const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 390, height: 693 }, deviceScaleFactor: 4, isMobile: true, hasTouch: true, userAgent: 'Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0 Mobile Safari/537.36' });
  await p.goto('https://www.anthropic.com/news/joint-statement-cryptography', { waitUntil: 'networkidle', timeout: 60000 });
  await p.waitForTimeout(2500);
  const phrases = {
    found: "researchers at Anthropic and OpenAI separately found weaknesses in some of the cryptography that protects the internet",
    maths: "The weaknesses are in the underlying mathematics",
    nist: "These findings do not affect NIST", threat: "an immediate threat to the public",
    notpub: "not publishing our methods or exact discovery timelines",
    newstd: "the new standards rely on different math principles that do not share the same weaknesses",
  };
  const rects = await p.evaluate((phrases) => {
    const out = {};
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const nodes = []; let n; while ((n = walker.nextNode())) nodes.push(n);
    const full = nodes.map(x => x.textContent).join('');
    const norm = s => s.replace(/[’]/g, "'");
    for (const [k, ph] of Object.entries(phrases)) {
      const i = norm(full).indexOf(ph);
      if (i < 0) { out[k] = null; continue; }
      let acc = 0, sN, sO, eN, eO;
      for (const x of nodes) {
        const L = x.textContent.length;
        if (sN === undefined && i < acc + L) { sN = x; sO = i - acc; }
        if (sN !== undefined && i + ph.length <= acc + L) { eN = x; eO = i + ph.length - acc; break; }
        acc += L;
      }
      const r = document.createRange(); r.setStart(sN, sO); r.setEnd(eN, eO);
      out[k] = Array.from(r.getClientRects()).filter(q => q.width > 2).map(q => [q.left + scrollX, q.top + scrollY, q.width, q.height]);
    }
    return out;
  }, phrases);
  fs.writeFileSync('caps/anth_mobile_rects.json', JSON.stringify(rects, null, 1));
  await p.screenshot({ path: 'caps/anth_mobile.png', fullPage: true });
  console.log(JSON.stringify(rects));
  await b.close();
})();
