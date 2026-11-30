"""Build approved land-project review assets; keep requirements explicit."""
from pathlib import Path
import json,shutil,subprocess,math
from playwright.sync_api import sync_playwright
import imageio_ffmpeg

ROOT=Path(__file__).resolve().parents[1]
PROJECT=ROOT/'.local/imported-videos/24faee3dec9b4e15a21b65af543c37e0'
FOLDER=PROJECT/'edit/codex-editorial';OUT=FOLDER/'renders';OUT.mkdir(exist_ok=True)
WORK=json.loads((FOLDER/'work-request.json').read_text(encoding='utf-8'))
LIB=ROOT/'.local/biblioteca-graficos-sirio'
shutil.copytree(LIB/'assets/fonts',OUT/'assets/fonts',dirs_exist_ok=True)
shutil.copy2(LIB/'library.css',OUT/'library.css')
(OUT/'land-review.html').write_text('''<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="library.css"><style>html,body{margin:0;width:1080px;height:1920px;background:transparent!important}svg{width:1080px;height:1920px;display:block}text{font-family:LibrarySerif,Georgia,serif}.ink{fill:#211d19}.paper{fill:#faf8f1}.white{fill:#f9f7f0}.muted{fill:#c4bcad}.red{fill:#a54f4a}.accent{fill:#f4de32}</style><div id="art"></div><script>
let kind='relation';const clamp=v=>Math.max(0,Math.min(1,v)),ease=v=>1-Math.pow(1-clamp(v),3);
function select(k){kind=k;const root=document.getElementById('art');root.innerHTML=k==='relation'?`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920"><defs><linearGradient id="shade" x2="0" y2="1"><stop stop-color="#151712" stop-opacity="0"/><stop offset=".35" stop-color="#151712" stop-opacity=".72"/><stop offset="1" stop-color="#151712" stop-opacity=".8"/></linearGradient></defs><g id="whole"><rect x="65" y="1330" width="860" height="300" fill="url(#shade)"/><text x="95" y="1400" font-size="48" class="white" font-style="italic">Dos aportes al negocio</text><g id="capital"><text x="95" y="1495" font-size="51" class="white">Capital</text></g><g id="knowledge"><text x="430" y="1495" font-size="51" class="white">Conocimiento</text></g><path id="link" d="M230 1518 V1535 H610 V1518 M420 1535 V1553" fill="none" stroke="#f4de32" stroke-width="2"/><text id="destination" x="420" y="1580" text-anchor="middle" font-size="42" class="accent">Negociación</text></g></svg>`:k==='payment'?`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920"><rect width="1080" height="1920" class="paper"/><text x="86" y="200" font-size="36" class="red" font-style="italic">El ejemplo del relato · síntesis editorial</text><path d="M86 235 H880" stroke="#bdb4a4"/><text x="86" y="355" font-size="91" class="ink">No todo se paga</text><text x="86" y="458" font-size="91" class="ink">al principio.</text><text x="86" y="580" font-size="43" class="ink" font-style="italic">Un terreno de cinco hectáreas.</text><text x="86" y="710" font-size="39" class="ink">Valor mencionado</text><text x="86" y="825" font-size="102" class="ink">$2.000.000</text><g id="bar"><rect x="90" y="920" width="39" height="125" fill="#a54f4a"/><rect x="129" y="920" width="741" height="125" fill="#e3dccb"/><rect x="90" y="920" width="780" height="125" fill="none" stroke="#211d19" stroke-width="2"/></g><path d="M109 1045 V1095 H90 M500 1045 V1095 H520" fill="none" stroke="#8c8375" stroke-width="2"/><text x="90" y="1160" font-size="40" class="red">Anticipo</text><text x="90" y="1232" font-size="53" class="ink">$100.000</text><text x="520" y="1160" font-size="40" class="ink">Saldo al terminar</text><text x="520" y="1232" font-size="53" class="ink">$1.900.000</text><rect x="86" y="1350" width="790" height="70" class="accent"/><text x="94" y="1400" font-size="42" class="ink">«Cuando termine el proyecto»</text><text x="90" y="1510" font-size="36" class="red" font-style="italic">Saldo calculado: 2.000.000 − 100.000.</text><text x="90" y="1570" font-size="36" class="ink">Importes pendientes de verificación auditiva.</text></svg>`:`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920"><text x="486" y="1210" text-anchor="middle" font-size="50" class="white" font-style="italic">Todo se puede resolver</text><text x="486" y="1350" text-anchor="middle" font-size="88" class="white" font-style="italic">negociando.</text><path d="M225 1410 Q485 1430 745 1408" fill="none" stroke="#f4de32" stroke-width="6"/></svg>`;}
function renderAt(t){const svg=document.querySelector('svg');svg.style.opacity=kind==='relation'?Math.min(clamp(t/.22),clamp((6.08-t)/.22)):1;if(kind==='relation'){document.getElementById('capital').style.opacity=ease(t/.4);document.getElementById('knowledge').style.opacity=ease((t-.35)/.45);const link=document.getElementById('link'),len=link.getTotalLength();link.style.strokeDasharray=len;link.style.strokeDashoffset=len*(1-ease((t-.65)/.7));document.getElementById('destination').style.opacity=ease((t-1)/.4);}}
document.fonts.ready.then(()=>window.ready=true);
</script>''',encoding='utf-8')
ff=imageio_ffmpeg.get_ffmpeg_exe()
with sync_playwright() as p:
 b=p.chromium.launch(headless=True);page=b.new_page(viewport={'width':1080,'height':1920},device_scale_factor=1);page.goto((OUT/'land-review.html').as_uri());page.wait_for_function('window.ready');page.evaluate("document.fonts.load('400 50px LibrarySerif')");page.evaluate("document.fonts.load('italic 50px LibrarySerif')")
 for kind in ['relation','payment','closing']:
  page.evaluate('k=>select(k)',kind);page.evaluate('renderAt(2)')
  (OUT/(kind+'.svg')).write_text(page.locator('svg').evaluate('e=>new XMLSerializer().serializeToString(e)'),encoding='utf-8')
  page.screenshot(path=str(OUT/(kind+'-proof.png')),omit_background=True)
  if kind=='relation':
   frames=OUT/'relation-frames';frames.mkdir(exist_ok=True)
   for i in range(math.ceil(6.08*24)):
    page.evaluate('t=>renderAt(t)',i/24);page.screenshot(path=str(frames/f'{i:05d}.png'),omit_background=True)
   subprocess.run([ff,'-v','error','-framerate','24','-i',str(frames/'%05d.png'),'-c:v','libvpx-vp9','-pix_fmt','yuva420p','-b:v','0','-crf','28','-auto-alt-ref','0','-y',str(OUT/'relation.webm')],check=True)
 b.close()
subprocess.run([ff,'-v','error','-c:v','libvpx-vp9','-i',str(OUT/'relation.webm'),'-f','null','-'],check=True)
manifest={'signature':WORK['signature'],'layers':[{'proposalId':'1','file':'renders/relation.webm','type':'video','start':9.5,'end':15.58}]}
(FOLDER/'rendered-layers.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
(FOLDER/'work-result.json').write_text(json.dumps({'status':'PARTIAL_REVIEW_READY','signature':WORK['signature'],'proposals':[{'id':'1','status':'rendered_review','interval':[9.5,15.58],'note':'Relación como aporte conjunto, sin flecha causal; comprobar en contexto.'},{'id':'2','status':'static_design_ready','file':'renders/payment-proof.png','pending':['Verificación auditiva de importes','Revisión del diseño nuevo de página antes de animación','Integración de página completa y retorno a cámara']},{'id':'3','status':'static_design_ready','file':'renders/closing-proof.png','pending':['Fuente limpia sin subtítulos incrustados o conservar cámara']}],'sourceModified':False,'audioModified':False,'finalVideoExported':False},ensure_ascii=False,indent=2),encoding='utf-8')
print('Relation rendered; payment/closing editable static proofs ready; manifest saved.',flush=True)
