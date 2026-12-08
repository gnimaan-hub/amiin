// Aperçus web (PNG x1.5) pour la version en ligne du dossier.
const fs=require('fs'),path=require('path');const {chromium}=require('playwright');
const dir=__dirname,logo=fs.readFileSync(path.join(dir,'logo.svg.txt'),'utf8').trim();
(async()=>{const b=await chromium.launch();
for(const f of fs.readdirSync(dir).filter(f=>/^\d\d_.*\.html$/.test(f)).sort()){
 const tmp=path.join(dir,'.r_'+f);fs.writeFileSync(tmp,fs.readFileSync(path.join(dir,f),'utf8').replaceAll('{{LOGO}}',logo).replaceAll('{{ICON}}','<img src="assets/icon.png" alt="">'));
 const p=await b.newPage({deviceScaleFactor:1.5});await p.goto('file://'+tmp);await p.waitForTimeout(300);
 const el=await p.$('.poster, .page');await el.screenshot({path:path.join(dir,'web',f.replace('.html','.jpg')),type:'jpeg',quality:86});
 fs.unlinkSync(tmp);await p.close();}
await b.close();})();
