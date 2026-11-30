"""Complete the explicitly requested land-project graphics review, retaining camera/audio."""
from pathlib import Path
import json,math,subprocess
from playwright.sync_api import sync_playwright
import imageio_ffmpeg

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'.local/imported-videos/24faee3dec9b4e15a21b65af543c37e0/edit/codex-editorial'
OUT=FOLDER/'renders';work=json.loads((FOLDER/'work-request.json').read_text(encoding='utf-8'))
html=(OUT/'land-review.html').read_text(encoding='utf-8')
html=html.replace('Importes pendientes de verificación auditiva.','Ejemplo del relato · no es una oferta comercial.')
html=html.replace('`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920"><text x="486" y="1210"', '`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920"><rect width="1080" height="1920" fill="#faf8f1"/><text x="486" y="850"')
html=html.replace('y="1350" text-anchor="middle" font-size="88" class="white"','y="990" text-anchor="middle" font-size="88" class="ink"').replace('y="850" text-anchor="middle" font-size="50" class="white"','y="850" text-anchor="middle" font-size="50" class="ink"').replace('M225 1410 Q485 1430 745 1408','M225 1050 Q485 1070 745 1048')
html=html.replace("document.fonts.ready.then",'''const originalRenderAt=renderAt;
renderAt=function(t){originalRenderAt(t);const svg=document.querySelector('svg');
if(kind==='payment'){
 const total=document.querySelectorAll('text')[5];const bar=document.querySelector('#bar');
 if(bar)bar.style.clipPath=`inset(0 ${(1-ease((t-.45)/.8))*100}% 0 0)`;
 const texts=[...svg.querySelectorAll('text')];
 for(const e of texts){if(e.textContent.includes('1.900.000')||e.textContent.includes('Saldo al terminar'))e.style.opacity=ease((t-3.42)/.35);}
 const mark=[...svg.querySelectorAll('rect')].find(e=>e.getAttribute('y')==='1350');if(mark)mark.style.clipPath=`inset(0 ${(1-ease((t-3.42)/.5))*100}% 0 0)`;
}
if(kind==='closing'){const texts=[...svg.querySelectorAll('text')];texts.forEach(e=>e.style.opacity=ease(t/.22));const marker=svg.querySelector('path');const len=marker.getTotalLength();marker.style.strokeDasharray=len;marker.style.strokeDashoffset=len*(1-ease((t-.25)/.45));}
};
document.fonts.ready.then''')
(OUT/'land-complete.html').write_text(html,encoding='utf-8')
ff=imageio_ffmpeg.get_ffmpeg_exe();layers=[{'proposalId':'1','file':'renders/relation.webm','type':'video','start':9.5,'end':15.58}]
with sync_playwright() as p:
 b=p.chromium.launch(headless=True);page=b.new_page(viewport={'width':1080,'height':1920},device_scale_factor=1)
 page.goto((OUT/'land-complete.html').as_uri());page.wait_for_function('window.ready');page.evaluate("document.fonts.load('400 50px LibrarySerif')");page.evaluate("document.fonts.load('italic 50px LibrarySerif')")
 for kind,identifier,start,end in [('payment','2',26.48,32.42),('closing','3',43.62,45.76)]:
  page.evaluate('k=>select(k)',kind);duration=end-start;page.evaluate('t=>renderAt(t)',min(duration-.2,4.2));page.screenshot(path=str(OUT/(kind+'-complete-proof.png')),omit_background=True)
  (OUT/(kind+'-complete.svg')).write_text(page.locator('svg').evaluate('e=>new XMLSerializer().serializeToString(e)'),encoding='utf-8')
  frames=OUT/(kind+'-complete-frames');frames.mkdir(exist_ok=True)
  for i in range(math.ceil(duration*24)):
   page.evaluate('t=>renderAt(t)',i/24);page.screenshot(path=str(frames/f'{i:05d}.png'),omit_background=True)
  target=OUT/(kind+'-complete.webm')
  subprocess.run([ff,'-v','error','-framerate','24','-i',str(frames/'%05d.png'),'-c:v','libvpx-vp9','-pix_fmt','yuva420p','-b:v','0','-crf','24','-auto-alt-ref','0','-y',str(target)],check=True)
  subprocess.run([ff,'-v','error','-c:v','libvpx-vp9','-i',str(target),'-f','null','-'],check=True)
  layers.append({'proposalId':identifier,'file':'renders/'+target.name,'type':'video','start':start,'end':end});print('Completed '+kind,flush=True)
 b.close()
(FOLDER/'rendered-layers.json').write_text(json.dumps({'signature':work['signature'],'layers':layers},indent=2),encoding='utf-8')
(FOLDER/'work-result.json').write_text(json.dumps({'status':'REVIEW_READY','signature':work['signature'],'layers':layers,'sourceModified':False,'audioModified':False,'notes':['Propietario solicita completar. Página con importes del SRT corregido y saldo derivado, sin afirmar verificación auditiva independiente.','Cierre adaptado a tarjeta editorial completa para evitar duplicar subtítulos de fuente.','Pendiente revisión audiovisual del propietario; no publicación ni aprobación automática.']},ensure_ascii=False,indent=2),encoding='utf-8')
print('Three layers registered.',flush=True)
