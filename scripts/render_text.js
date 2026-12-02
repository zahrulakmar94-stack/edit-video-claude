// Render text layers for non-Latin languages with headless Chromium.
// Usage: node scripts/render_text.js jobs.json
// jobs.json: {lang, fonts:[css families], cards:[...], banners:[...], end:{...}}
// Cards and banners are transparent overlays; the end card is a full frame.
// Layout mirrors scripts/build_video.py (Pillow path) pixel for pixel where possible.
const { chromium } = require('playwright');
const fs = require('fs');

const C = { bg: '#f6f5f2', ink: '#111114', gray: '#6e6e76', line: '#dcdad5', dark: '#3c3c44',
  red: [229, 72, 77], green: [48, 164, 108], blue: [62, 99, 221], amber: [232, 155, 20] };
const rgb = c => `rgb(${c.join(',')})`;
const tint = (c, a = 0.14) => `rgb(${c.map(v => Math.round(255 * (1 - a) + v * a)).join(',')})`;
const SYM = { check: '✓', cross: '✗', bang: '!' };
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');

function css(job) {
  const fam = ['Inter', ...job.fonts].map(f => `"${f}"`).join(',');
  return `
  @font-face{font-family:"SymBold";src:url("file:///usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf");}
  *{margin:0;padding:0;box-sizing:border-box}
  html,body{width:1920px;height:1080px;overflow:hidden;background:transparent;font-family:${fam};
    -webkit-font-smoothing:antialiased;line-break:strict;overflow-wrap:anywhere}
  .abs{position:absolute}
  .mid{position:absolute;height:0;display:flex;align-items:center;white-space:nowrap}
  .pill{display:inline-flex;align-items:center;height:62px;border-radius:31px;padding:0 26px;white-space:nowrap}
  .sym{width:36px;height:36px;border-radius:18px;display:flex;align-items:center;justify-content:center;
    color:#fff;font:22px "SymBold";margin-right:8px}
  .dot{width:16px;height:16px;border-radius:8px;margin-right:14px}
  .lab{font-size:28px;font-weight:700}
  .body,#why{text-wrap:pretty}
  .body{color:${C.ink};font-weight:400}
  `;
}

function pillHTML(color, label, sym) {
  const c = C[color];
  const s = sym ? `<div class="sym" style="background:${rgb(c)}">${SYM[sym]}</div>` : `<div class="dot" style="background:${rgb(c)}"></div>`;
  return `<div class="pill" style="background:${tint(c)}">${s}<span class="lab" style="color:${rgb(c)}">${esc(label)}</span></div>`;
}

function cardHTML(job, k) {
  return `<div class="mid" style="left:90px;top:92px;font-size:26px;font-weight:600;color:${C.gray};font-family:Inter">${String(k.idx).padStart(2, '0')} / ${String(k.total).padStart(2, '0')}</div>
  <div id="title" class="mid" style="left:90px;top:${150 + (62 - (job.title_size || 62)) / 2 + (job.title_dy || 0)}px;max-width:1060px;font-size:${job.title_size || 62}px;font-weight:700;color:${C.ink}">${esc(k.title)}</div>
  <div id="A" class="abs" style="left:1260px;top:214px;width:570px">${pillHTML(k.a.color, k.a.label, k.a.sym)}
    <div id="Ab" class="body" data-max="4" style="margin-top:22px">${esc(k.a.body)}</div></div>
  <div id="hl" class="abs" style="left:1260px;width:570px;height:2px;background:${C.line}"></div>
  <div id="B" class="abs" style="left:1260px;width:570px">${pillHTML(k.b.color, k.b.label, k.b.sym)}
    <div id="Bb" class="body" data-max="4" style="margin-top:22px">${esc(k.b.body)}</div></div>
  <div class="mid" style="left:124px;top:874px;font-size:24px;font-weight:700;color:${rgb(C.amber)}">${esc(job.why_label)}</div>
  <div id="why" class="abs" style="left:124px;top:900px;width:1030px;color:${C.dark}">${esc(k.why)}</div>`;
}

function bannerHTML(b) {
  const c = rgb(C[b.color]);
  return `<div id="pill" class="abs" style="left:70px;bottom:70px;height:96px;border-radius:48px;background:rgba(255,255,255,.92);
    box-shadow:0 8px 22px rgba(0,0,0,.28);display:flex;align-items:center;padding:0 44px 0 34px;white-space:nowrap">
    <div style="width:22px;height:22px;border-radius:11px;background:${c};margin-right:18px;flex:none"></div>
    <span style="font-size:30px;font-weight:700;color:${c};margin-right:26px">${esc(b.tag)}</span>
    <span id="cap" style="font-size:40px;font-weight:600;color:${C.ink}">${esc(b.text)}</span></div>`;
}

function endHTML(e) {
  let rows = '';
  e.items.forEach((it, i) => {
    const y = 360 + i * 120;
    rows += `<div class="mid" style="left:150px;top:${y + 40}px;font-family:Inter;font-size:54px;font-weight:700;color:${rgb(C[it.color])}">${String(i + 1).padStart(2, '0')}</div>
    <div class="mid row" style="left:290px;top:${y + 40}px;max-width:1480px;font-size:44px;font-weight:500;color:${C.ink}">${esc(it.text)}</div>
    <div class="abs" style="left:150px;top:${y + 97}px;width:1620px;height:2px;background:${C.line}"></div>`;
  });
  return `<div style="position:absolute;inset:0;background:${C.bg}"></div>
  <div class="mid" style="left:150px;top:150px;font-size:30px;font-weight:600;color:${C.gray}">${esc(e.label)}</div>
  <div id="et" class="mid" style="left:150px;top:230px;max-width:1620px;font-size:84px;font-weight:700;color:${C.ink}">${esc(e.title)}</div>${rows}`;
}

// In-page fitting helpers. Each returns a list of problems.
const FIT = `
function fitLines(el,size,min,maxLines,lh){let s=size;for(;;){el.style.fontSize=s+'px';el.style.lineHeight=Math.round(s*lh)+'px';
  const lines=Math.round(el.scrollHeight/Math.round(s*lh));if(lines<=maxLines||s<=min)return lines<=maxLines?null:'lines '+lines+'>'+maxLines;s--;}}
function fitWidth(el,size,min,maxW){let s=size;for(;;){el.style.fontSize=s+'px';if(el.scrollWidth<=maxW||s<=min)return el.scrollWidth<=maxW?null:'width '+el.scrollWidth+'>'+maxW;s--;}}
`;

(async () => {
  const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const problems = [];
  async function shot(html, file, fitScript, transparent) {
    await page.setContent(`<!doctype html><html lang="${job.lang}"><head><meta charset="utf-8"><style>${css(job)}</style></head><body>${html}</body></html>`);
    await page.evaluate(() => document.fonts.ready);
    const p = await page.evaluate(`(()=>{${FIT}; return ${fitScript};})()`);
    (p || []).forEach(x => problems.push(file + ': ' + x));
    await page.screenshot({ path: file, omitBackground: transparent });
  }
  const LH = job.lh || 1.39, TS = job.title_size || 62;
  for (const k of job.cards) {
    await shot(cardHTML(job, k), k.file, `(()=>{const P=[];const q=s=>document.getElementById(s);
      let r=fitWidth(q('title'),${TS},44,1060);if(r)P.push('title '+r);
      r=fitLines(q('Ab'),36,30,4,${LH});if(r)P.push('A '+r);
      const aBottom=q('A').getBoundingClientRect().bottom;const ly=Math.max(aBottom+34,520);
      q('hl').style.top=ly+'px';q('B').style.top=(ly+34)+'px';
      r=fitLines(q('Bb'),36,30,4,${LH});if(r)P.push('B '+r);
      let s=parseInt(q('Bb').style.fontSize);while(q('B').getBoundingClientRect().bottom>975&&s>30){s--;fitLines(q('Bb'),s,s,99,${LH});}
      if(q('B').getBoundingClientRect().bottom>975)P.push('B bottom '+q('B').getBoundingClientRect().bottom);
      r=fitLines(q('why'),33,28,3,${LH});if(r)P.push('why '+r);
      if(q('why').getBoundingClientRect().bottom>1050)P.push('why bottom');return P;})()`, true);
  }
  for (const b of job.banners) {
    await shot(bannerHTML(b), b.file, `(()=>{const P=[];const cap=document.getElementById('cap');const pill=document.getElementById('pill');
      let s=40;while(pill.getBoundingClientRect().width>1780&&s>30){s--;cap.style.fontSize=s+'px';}
      if(pill.getBoundingClientRect().width>1780)P.push('banner width');return P;})()`, true);
  }
  if (job.end) {
    await shot(endHTML(job.end), job.end.file, `(()=>{const P=[];let r=fitWidth(document.getElementById('et'),84,56,1620);if(r)P.push('end title '+r);
      document.querySelectorAll('.row').forEach((el,i)=>{const r=fitWidth(el,44,30,1480);if(r)P.push('row'+i+' '+r);});return P;})()`, false);
  }
  await browser.close();
  if (problems.length) { console.error('OVERFLOW\n' + problems.join('\n')); process.exit(2); }
  console.log('ok', job.cards.length, 'cards', job.banners.length, 'banners');
})();
