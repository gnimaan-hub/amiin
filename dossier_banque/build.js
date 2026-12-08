// Génère les PDF du dossier à partir des pages HTML (+ aperçus PNG avec --png).
// Usage : node build.js [--png] [fichier.html ...]
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const dir = __dirname, out = path.join(dir, 'pdf');
const args = process.argv.slice(2), png = args.includes('--png');
const logo = fs.readFileSync(path.join(dir, 'logo.svg.txt'), 'utf8').trim();
const icon = '<img src="assets/icon.png" alt="">';
const list = args.filter(a => a.endsWith('.html'));
const pages = list.length ? list : fs.readdirSync(dir).filter(f => /^\d\d_.*\.html$/.test(f)).sort();
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  for (const f of pages) {
    const html = fs.readFileSync(path.join(dir, f), 'utf8').replaceAll('{{LOGO}}', logo).replaceAll('{{ICON}}', icon);
    const tmp = path.join(dir, '.render_' + f); fs.writeFileSync(tmp, html);
    const p = await b.newPage();
    await p.goto('file://' + tmp); await p.waitForTimeout(300);
    const base = f.replace('.html', '');
    await p.pdf({ path: path.join(out, base + '.pdf'), preferCSSPageSize: true, printBackground: true });
    if (png) await (await p.$('.poster, .page')).screenshot({ path: path.join(dir, '.preview_' + base + '.png') });
    fs.unlinkSync(tmp); await p.close(); console.log('ok', base);
  }
  await b.close();
})();
