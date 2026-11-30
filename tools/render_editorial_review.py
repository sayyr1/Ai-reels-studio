"""Render approved G14/G08/G09 review assets; retain editable SVG/HTML and source."""
from pathlib import Path
import json,subprocess,shutil,math
from playwright.sync_api import sync_playwright
import imageio_ffmpeg

ROOT=Path(__file__).resolve().parents[1]
PROJECT=ROOT/'.local/imported-videos/cdb8bc8529d54c4297bb0a75c1eb2200'
FOLDER=PROJECT/'edit/codex-editorial'
WORK=json.loads((FOLDER/'work-request.json').read_text(encoding='utf-8'))
OUT=FOLDER/'renders';OUT.mkdir(exist_ok=True)
LIB=ROOT/'.local/biblioteca-graficos-sirio'
for name in ['library.js','library.css','catalog.json']:shutil.copy2(LIB/name,OUT/name)
shutil.copytree(LIB/'assets/fonts',OUT/'assets/fonts',dirs_exist_ok=True)
catalog=json.loads((LIB/'catalog.json').read_text(encoding='utf-8'))
(OUT/'data.js').write_text('window.CATALOG='+json.dumps(catalog)+';window.PROPOSALS='+json.dumps(WORK['approvedProposals'])+';',encoding='utf-8')
(OUT/'review.html').write_text('''<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="library.css"><style>html,body{margin:0;width:1080px;height:1920px;background:transparent!important}#art{position:absolute;inset:0}svg{width:1080px;height:1920px}</style><div id="art"></div><script src="data.js"></script><script src="library.js"></script><script>
const ns='http://www.w3.org/2000/svg';let current;
function select(id){current=PROPOSALS.find(p=>p.id===id);const state=current.graphic==='G14'?2:1;document.querySelector('#art').innerHTML=graphicsLibrary.svg(current.graphic,current.parameters,{state});const svg=document.querySelector('svg');
if(current.graphic==='G14'){svg.querySelector('[data-role=heading]').remove();svg.querySelector('[data-role=caption]').remove();const object=svg.querySelector('[data-role=object]');object.setAttribute('transform','translate(245 1495) scale(.8)');}
if(current.graphic==='G08'){const g=document.createElementNS(ns,'g');g.setAttribute('transform','translate(0 190)');for(const e of [...svg.children])if(!['title','metadata','defs'].includes(e.tagName))g.append(e);svg.append(g);}
}
function renderAt(t){const svg=document.querySelector('svg'),duration=current.end-current.start;svg.style.opacity=Math.max(0,Math.min(1,t/.18,(duration-t)/.18));
if(current.graphic==='G14'){const g=svg.querySelector('[data-role=object]'),p=Math.max(0,Math.min(1,t/.45)),ease=1-Math.pow(1-p,3);g.setAttribute('transform',`translate(245 ${1495+45*(1-ease)}) scale(.8)`);}
if(current.graphic==='G08'){svg.querySelectorAll('[data-role=phrase]').forEach((g,i)=>{const p=Math.max(0,Math.min(1,(t-i*.65)/.35));g.style.opacity=p;g.style.transform=`translateY(${18*(1-p)}px)`;});}
if(current.graphic==='G09'){const p=Math.max(0,Math.min(1,t/.3));svg.style.clipPath=`inset(${(1-p)*100}% 0 0 0)`;}
}
graphicsLibrary.init(CATALOG).then(()=>window.ready=true);
</script>''',encoding='utf-8')
ff=imageio_ffmpeg.get_ffmpeg_exe();layers=[];status=[]
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True);page=browser.new_page(viewport={'width':1080,'height':1920},device_scale_factor=1)
 page.goto((OUT/'review.html').as_uri());page.wait_for_function('window.ready')
 for proposal in WORK['approvedProposals']:
  id=proposal['id'];page.evaluate('id=>select(id)',id);duration=proposal['end']-proposal['start']
  page.evaluate('t=>renderAt(t)',min(.9,duration/2))
  (OUT/f'{id}.svg').write_text(page.locator('svg').evaluate('e=>new XMLSerializer().serializeToString(e)'),encoding='utf-8')
  page.screenshot(path=str(OUT/f'{id}-proof.png'),omit_background=True)
  frames=OUT/f'frames-{id}';frames.mkdir(exist_ok=True)
  target=OUT/f'{id}.webm'
  if not target.exists():
   for i in range(math.ceil(duration*24)):
    page.evaluate('t=>renderAt(t)',i/24);page.screenshot(path=str(frames/f'{i:05d}.png'),omit_background=True)
   subprocess.run([ff,'-v','error','-framerate','24','-i',str(frames/'%05d.png'),'-c:v','libvpx-vp9','-pix_fmt','yuva420p','-b:v','0','-crf','28','-auto-alt-ref','0','-y',str(target)],check=True)
  subprocess.run([ff,'-v','error','-c:v','libvpx-vp9','-i',str(target),'-f','null','-'],check=True)
  if proposal['graphic']=='G09':status.append({'proposalId':id,'status':'blocked_for_timeline','reason':'Requires clean source without burned captions; standalone asset rendered for review.','asset':str(target)})
  else:
   layers.append({'proposalId':id,'file':f'renders/{id}.webm','type':'video','start':proposal['start'],'end':proposal['end']})
   status.append({'proposalId':id,'status':'rendered_review','note':'Placement reviewed from samples, needs contextual owner playback; not final approval.'})
  print('Finished '+id,flush=True)
 browser.close()
(FOLDER/'rendered-layers.json').write_text(json.dumps({'signature':WORK['signature'],'layers':layers},indent=2),encoding='utf-8')
(FOLDER/'work-result.json').write_text(json.dumps({'signature':WORK['signature'],'status':'PARTIAL_REVIEW_READY','proposals':status,'sourceModified':False,'audioModified':False,'finalExported':False},ensure_ascii=False,indent=2),encoding='utf-8')
print('Layers registered',flush=True)
