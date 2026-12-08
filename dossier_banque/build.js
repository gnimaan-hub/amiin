// Génère les PDF (et des aperçus PNG) du dossier à partir des pages HTML.
// Usage : node build.js [fichier.html ...]
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const dir = __dirname, out = path.join(dir, 'pdf');
const logo = fs.readFileSync(path.join(dir, 'logo.svg.txt'), 'utf8').trim();
const pages = process.argv.slice(2).length ? process.argv.slice(2)
  : fs.readdirSync(dir).filter(f => /^\d\d_.*\.html$/.test(f)).sort();
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  for (const f of pages) {
    const html = fs.readFileSync(path.join(dir, f), 'utf8').replaceAll('{{LOGO}}', logo);
    const tmp = path.join(dir, '.render_' + f); fs.writeFileSync(tmp, html);
    const p = await b.newPage({ deviceScaleFactor: 1 });
    await p.goto('file://' + tmp); await p.waitForTimeout(300);
    const base = f.replace('.html', '');
    await p.pdf({ path: path.join(out, base + '.pdf'), preferCSSPageSize: true, printBackground: true });

    
    fs.unlinkSync(tmp); await p.close(); console.log('ok', base);
  }
  await b.close();
})();
