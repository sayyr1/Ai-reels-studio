"""Animate approved static spatial boards, retaining editable SVG and source media."""
import argparse,json,math,subprocess,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
import imageio_ffmpeg

def render(project):
 folder=project.resolve()/'edit/codex-editorial';work=json.loads((folder/'work-request.json').read_text(encoding='utf-8'))
 out=folder/'renders';out.mkdir(exist_ok=True);design=folder/'design-review'
 if not design.is_dir():raise ValueError('Faltan diseños estáticos revisados.')
 root=Path(__file__).resolve().parents[1];lib=root/'.local/biblioteca-graficos-sirio'
 shutil.copy2(lib/'library.css',out/'library.css');shutil.copytree(lib/'assets/fonts',out/'assets/fonts',dirs_exist_ok=True)
 sources={p['id']:(design/(p['id']+'.svg')).read_text(encoding='utf-8') for p in work['approvedProposals']}
 (out/'spatial-data.js').write_text('window.SOURCES='+json.dumps(sources)+';',encoding='utf-8')
 (out/'spatial.html').write_text('''<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="library.css"><style>html,body{margin:0;width:1080px;height:1920px;background:transparent!important}svg{width:1080px;height:1920px;display:block}svg text{font-family:LibrarySerif,Georgia,serif}</style><div id="art"></div><script src="spatial-data.js"></script><script>
const clamp=v=>Math.max(0,Math.min(1,v)),ease=v=>1-Math.pow(1-clamp(v),3);let id,duration;
function select(n,d){id=n;duration=d;document.getElementById('art').innerHTML=SOURCES[n];const svg=document.querySelector('svg');svg.querySelector('rect').remove();svg.querySelector('[stroke-dasharray]')?.remove();[...svg.querySelectorAll('text')].filter(e=>e.textContent.includes('Reserva ilustrativa')).forEach(e=>e.remove());}
function reveal(e,p){e.style.opacity=clamp(p);e.style.transform=`translateY(${14*(1-ease(p))}px)`;}
function draw(e,p){if(!e.getTotalLength)return;const l=e.getTotalLength();e.style.strokeDasharray=l;e.style.strokeDashoffset=l*(1-ease(p));}
function seek(t){const svg=document.querySelector('svg'),texts=[...svg.querySelectorAll('text')],paths=[...svg.querySelectorAll('path')];svg.style.opacity=Math.min(clamp(t/.2),clamp((duration-t)/.2));svg.querySelectorAll('text,path').forEach(e=>e.removeAttribute('style'));
if(id==='1'){texts.forEach((e,i)=>reveal(e,(t-i*.12)/.35));paths.forEach(e=>draw(e,(t-.4)/.6));}
if(id==='2'){texts.forEach((e,i)=>reveal(e,(t-(i<3?i*.2:i===3?4.26:4.45))/.4));paths.forEach((e,i)=>draw(e,(t-(i<2?.45:4.26))/.55));}
if(id==='3'){texts.forEach((e,i)=>reveal(e,(t-(i<3?.15:i<5?4.86:5.1))/.4));paths.forEach((e,i)=>draw(e,(t-(i?4.86:.5))/.7));}}
document.fonts.ready.then(()=>window.ready=true);
</script>''',encoding='utf-8')
 layers=[];ff=imageio_ffmpeg.get_ffmpeg_exe()
 with sync_playwright() as pw:
  b=pw.chromium.launch(headless=True);page=b.new_page(viewport={'width':1080,'height':1920},device_scale_factor=1);page.goto((out/'spatial.html').as_uri());page.wait_for_function('window.ready');page.evaluate("Promise.all([document.fonts.load('400 65px LibrarySerif'),document.fonts.load('italic 49px LibrarySerif')])")
  for proposal in work['approvedProposals']:
   intervals=[(s['start'],s['end']) for s in proposal['stages'] if s['compositionMode']!='CAMERA_ONLY']
   start,end=intervals[0][0],intervals[-1][1];duration=end-start;id=proposal['id'];page.evaluate('a=>select(a[0],a[1])',[id,duration]);page.evaluate('t=>seek(t)',duration-.5);page.screenshot(path=str(out/(id+'-spatial-proof.png')),omit_background=True)
   (out/(id+'-spatial.svg')).write_text(page.locator('svg').evaluate('e=>new XMLSerializer().serializeToString(e)'),encoding='utf-8')
   frames=out/(id+'-spatial-frames');frames.mkdir(exist_ok=True)
   for i in range(math.ceil(duration*24)):
    page.evaluate('t=>seek(t)',i/24);page.screenshot(path=str(frames/f'{i:05d}.png'),omit_background=True)
   target=out/(id+'-spatial.webm');subprocess.run([ff,'-v','error','-framerate','24','-i',str(frames/'%05d.png'),'-c:v','libvpx-vp9','-pix_fmt','yuva420p','-b:v','0','-crf','25','-auto-alt-ref','0','-y',str(target)],check=True)
   subprocess.run([ff,'-v','error','-i',str(target),'-f','null','-'],check=True);layers.append({'proposalId':id,'file':'renders/'+target.name,'type':'video','start':start,'end':end});print('Rendered '+id,flush=True)
  b.close()
 (folder/'rendered-layers.json').write_text(json.dumps({'signature':work['signature'],'layers':layers},indent=2),encoding='utf-8')
 (folder/'work-result.json').write_text(json.dumps({'status':'REVIEW_READY','layers':layers,'sourceModified':False,'voiceModified':False,'geography':'Conceptual relations only, not map/area/population data.','finalExported':False},indent=2),encoding='utf-8');print('Three spatial layers registered',flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('project',type=Path);render(p.parse_args().project)
