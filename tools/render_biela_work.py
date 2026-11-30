"""Render approved biela review, with explicit spatial adaptation and camera gaps."""
from pathlib import Path
import json,math,subprocess,shutil
from playwright.sync_api import sync_playwright
import imageio_ffmpeg
ROOT=Path(__file__).resolve().parents[1]
F=ROOT/'.local/imported-videos/b0e65452d5af4d33bc308a1a380bb08e/edit/codex-editorial'
work=json.loads((F/'work-request.json').read_text(encoding='utf-8'));OUT=F/'renders';OUT.mkdir(exist_ok=True)
LIB=ROOT/'.local/biblioteca-graficos-sirio';shutil.copy2(LIB/'library.css',OUT/'library.css');shutil.copytree(LIB/'assets/fonts',OUT/'assets/fonts',dirs_exist_ok=True)
(OUT/'work-data.js').write_text('window.WORK='+json.dumps(work)+';',encoding='utf-8')
(OUT/'biela-review.html').write_text('''<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="library.css"><style>html,body{margin:0;width:1080px;height:1920px;background:transparent!important}svg{width:1080px;height:1920px;display:block}text{font-family:LibrarySerif,Georgia,serif;fill:#211d19}</style><div id="art"></div><script src="work-data.js"></script><script>
const ns='http://www.w3.org/2000/svg',clamp=v=>Math.max(0,Math.min(1,v)),ease=v=>1-Math.pow(1-clamp(v),3);let kind;
function select(k){kind=k;document.getElementById('art').innerHTML=k==='question'?`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920"><rect width="1080" height="1920" fill="#faf8f1"/><text x="92" y="340" font-size="38" fill="#a54f4a">La pregunta del relato</text><g id="title"><text x="92" y="710" font-size="98">¿Un préstamo</text><text x="92" y="830" font-size="98">para unas</text><text x="92" y="950" font-size="98" font-style="italic">bielas?</text></g><path id="mark" d="M94 1020 Q450 1040 782 1018" fill="none" stroke="#f4de32" stroke-width="9"/><text x="92" y="1320" font-size="42" font-style="italic">Una pregunta. El giro viene después.</text></svg>`:`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920"><rect width="1080" height="1920" fill="#faf8f1"/><text x="92" y="340" font-size="38" fill="#a54f4a">El recorrido del relato</text><g id="enjoy"><text x="94" y="700" font-size="88" font-style="italic">Disfrutar</text></g><path id="link1" d="M165 760 V850 L152 832 M165 850 L178 832" stroke="#a54f4a" stroke-width="3" fill="none"/><g id="work"><text x="94" y="965" font-size="88">Trabajar</text></g><path id="link2" d="M165 1025 V1115 L152 1097 M165 1115 L178 1097" stroke="#a54f4a" stroke-width="3" fill="none"/><g id="pay"><rect x="86" y="1160" width="650" height="125" fill="#f4de32"/><text x="94" y="1250" font-size="105" font-style="italic">Pagar.</text></g><text x="92" y="1500" font-size="38" font-style="italic">Síntesis editorial de la anécdota.</text></svg>`;}
function drawPath(id,p){const e=document.getElementById(id),len=e.getTotalLength();e.style.strokeDasharray=len;e.style.strokeDashoffset=len*(1-clamp(p));}
function seek(t){if(kind==='question'){document.getElementById('title').style.opacity=ease(t/.35);drawPath('mark',ease((t-.45)/.65));}
else{document.getElementById('enjoy').style.opacity=t>=4.94?.48:ease(t/.35);document.getElementById('work').style.opacity=t>=4.94?.48:ease((t-2.32)/.4);drawPath('link1',ease((t-2.32)/.5));document.getElementById('pay').style.opacity=ease((t-4.94)/.35);drawPath('link2',ease((t-4.94)/.5));}}
document.fonts.ready.then(()=>window.ready=true);
</script>''',encoding='utf-8')
# Camera remains visible between the actual graphic beats. This is a review
# adaptation of lower-third intent, not claimed to be the original placement.
clips=[('question','1',0,2.8,0),('relation-build','2',8.8,11.4,2.32),('relation-pay','2',11.42,14.2,4.94)]
ff=imageio_ffmpeg.get_ffmpeg_exe();layers=[];proofs=[]
with sync_playwright() as p:
 b=p.chromium.launch(headless=True);page=b.new_page(viewport={'width':1080,'height':1920},device_scale_factor=1);page.goto((OUT/'biela-review.html').as_uri());page.wait_for_function('window.ready');page.evaluate("Promise.all([document.fonts.load('400 98px LibrarySerif'),document.fonts.load('italic 98px LibrarySerif')])")
 for name,pid,start,end,offset in clips:
  kind='question' if pid=='1' else 'relation';page.evaluate('k=>select(k)',kind);page.evaluate('t=>seek(t)',offset+.9)
  page.screenshot(path=str(OUT/(name+'-proof.png')),omit_background=True)
  (OUT/(name+'.svg')).write_text(page.locator('svg').evaluate('e=>new XMLSerializer().serializeToString(e)'),encoding='utf-8')
  frames=OUT/(name+'-frames');frames.mkdir(exist_ok=True)
  for i in range(math.ceil((end-start)*24)):
   page.evaluate('t=>seek(t)',offset+i/24);page.screenshot(path=str(frames/f'{i:05d}.png'),omit_background=True)
  target=OUT/(name+'.webm');subprocess.run([ff,'-v','error','-framerate','24','-i',str(frames/'%05d.png'),'-c:v','libvpx-vp9','-pix_fmt','yuva420p','-b:v','0','-crf','25','-auto-alt-ref','0','-y',str(target)],check=True)
  subprocess.run([ff,'-v','error','-i',str(target),'-f','null','-'],check=True)
  layers.append({'proposalId':pid,'file':'renders/'+target.name,'type':'video','start':start,'end':end});print('Rendered '+name,flush=True)
 b.close()
(F/'rendered-layers.json').write_text(json.dumps({'signature':work['signature'],'layers':layers},indent=2),encoding='utf-8')
(F/'work-result.json').write_text(json.dumps({'status':'REVIEW_READY','signature':work['signature'],'layers':layers,'adaptation':'Lower placement was unsafe due to burned captions. Graphic beats are full-screen editorial cards, interleaved with unchanged camera. Needs owner review of this adaptation.','cameraOnlyIntervals':[[2.8,8.8],[11.4,11.42],[14.2,14.396]],'sourceModified':False,'voiceModified':False,'finalExported':False},ensure_ascii=False,indent=2),encoding='utf-8')
print('Registered three clips for two approved sequences.',flush=True)
