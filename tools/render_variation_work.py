"""Reusable local renderer for approved type-margin and type-phrase-chain studies."""
import argparse,json,math,subprocess,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
import imageio_ffmpeg

def render(project, work_file=None):
 root=Path(__file__).resolve().parents[1];folder=project.resolve()/'edit/codex-editorial';work=json.loads((work_file or folder/'work-request.json').read_text(encoding='utf-8'))
 proposals=work['approvedProposals'];supported={'type-margin','type-phrase-chain'}
 if any(p.get('variationId') not in supported for p in proposals):raise ValueError('Este ejecutor necesita otro adaptador para alguna variación.')
 out=folder/'renders';out.mkdir(exist_ok=True);lib=root/'.local/biblioteca-graficos-sirio';shutil.copy2(lib/'library.css',out/'library.css');shutil.copytree(lib/'assets/fonts',out/'assets/fonts',dirs_exist_ok=True)
 (out/'variation-data.js').write_text('window.PROPOSALS='+json.dumps(proposals)+';',encoding='utf-8')
 (out/'variations.html').write_text('''<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="library.css"><style>html,body{margin:0;width:1080px;height:1920px;background:transparent!important}svg{width:1080px;height:1920px;display:block}text{font-family:LibrarySerif,Georgia,serif;fill:#faf8f1}</style><div id="art"></div><script src="variation-data.js"></script><script>
const ns='http://www.w3.org/2000/svg',clamp=v=>Math.max(0,Math.min(1,v)),ease=v=>1-Math.pow(1-clamp(v),3);let p;
function node(tag,attrs,parent){const n=document.createElementNS(ns,tag);for(const [key,value]of Object.entries(attrs))n.setAttribute(key,value);parent.append(n);return n;}
function text(parent,value,x,y,size,extra={}){const n=node('text',{x,y,'font-size':size,...extra},parent);n.textContent=value;return n;}
function select(id){p=PROPOSALS.find(p=>p.id===id);document.getElementById('art').replaceChildren();const svg=node('svg',{viewBox:'0 0 1080 1920'},document.getElementById('art'));const defs=node('defs',{},svg),gradient=node('linearGradient',{id:'shade',x2:0,y2:1},defs);node('stop',{offset:0,'stop-color':'#141414','stop-opacity':0},gradient);const bg=p.execution?.background||{mode:'local',opacity:.65};node('stop',{offset:.3,'stop-color':'#141414','stop-opacity':bg.mode==='none'?0:bg.opacity},gradient);node('stop',{offset:1,'stop-color':'#141414','stop-opacity':bg.mode==='none'?0:bg.opacity},gradient);if(bg.mode==='left'){gradient.setAttribute('x1',1);gradient.setAttribute('x2',0);gradient.setAttribute('y2',0);}const group=node('g',{id:'whole'},svg);const area=bg.mode==='veil'?{x:0,y:0,width:1080,height:1920}:bg.mode==='left'?{x:0,y:0,width:650,height:1920}:bg.mode==='lower'?{x:0,y:1030,width:1080,height:890}:{x:72,y:1325,width:828,height:275};node('rect',{...area,fill:bg.mode==='veil'?'#141414':'url(#shade)','fill-opacity':bg.mode==='veil'?bg.opacity:1},group);
if(p.variationId==='type-margin'){text(group,p.parameters.headline,94,1445,61,{id:'headline'});text(group,p.parameters.support,94,1540,43,{'font-style':'italic',id:'support'});node('path',{id:'marker',d:'M94 1475 Q435 1486 795 1472',fill:'none',stroke:'#f4de32','stroke-width':5},group);}
else{p.parameters.items.forEach((value,i)=>{const g=node('g',{id:'phrase'+i},group);node('rect',{x:94,y:1370+i*110,width:720,height:87,rx:42,fill:'none',stroke:'#faf8f1','stroke-width':2},g);text(g,value,128,1430+i*110,48,{'font-style':'italic'});});}}
function seek(t){const absolute=p.start+t,group=document.getElementById('whole');group.style.opacity=Math.min(clamp(t/.2),clamp((p.end-absolute)/.2));
if(p.variationId==='type-margin'){const headline=document.getElementById('headline');headline.style.opacity=ease(t/.35);headline.style.transform=`translateX(${-22*(1-ease(t/.35))}px)`;document.getElementById('support').style.opacity=ease((t-.25)/.4);const mark=document.getElementById('marker'),len=mark.getTotalLength();mark.style.strokeDasharray=len;mark.style.strokeDashoffset=len*(1-ease((t-.4)/.6));const exit=p.stages.find(s=>s.motionEvents.some(e=>e.phase==='exit'));if(exit)group.style.opacity=Math.min(Number(group.style.opacity),1-ease((absolute-exit.start)/.45));}
else{const focus=p.stages.find(s=>s.motionEvents.some(e=>e.phase==='focus'));document.getElementById('phrase0').style.opacity=focus&&absolute>=focus.start?.5:ease(t/.3);document.getElementById('phrase1').style.opacity=ease((absolute-(focus?focus.start:p.start+.5))/.3);}}
document.fonts.ready.then(()=>window.ready=true);
</script>''',encoding='utf-8')
 layers=[];ff=imageio_ffmpeg.get_ffmpeg_exe()
 with sync_playwright() as pw:
  browser=pw.chromium.launch(headless=True);page=browser.new_page(viewport={'width':1080,'height':1920},device_scale_factor=1);page.goto((out/'variations.html').as_uri());page.wait_for_function('window.ready');page.evaluate("Promise.all([document.fonts.load('400 61px LibrarySerif'),document.fonts.load('italic 48px LibrarySerif')])")
  for p in proposals:
   page.evaluate('id=>select(id)',p['id']);page.evaluate('seek(1)');bad=page.evaluate('''()=>[...document.querySelectorAll('text')].filter(e=>{const b=e.getBBox();return b.x<72||b.x+b.width>900||b.y+b.height>1600;}).map(e=>e.textContent)''')
   if bad:raise ValueError('Texto fuera de límites: '+str(bad))
   name=p['id']+'-'+p['variationId'];page.screenshot(path=str(out/(name+'-proof.png')),omit_background=True);(out/(name+'.svg')).write_text(page.locator('svg').evaluate('e=>new XMLSerializer().serializeToString(e)'),encoding='utf-8')
   frames=out/(name+'-frames');frames.mkdir(exist_ok=True)
   for i in range(math.ceil((p['end']-p['start'])*24)):
    page.evaluate('t=>seek(t)',i/24);page.screenshot(path=str(frames/f'{i:05d}.png'),omit_background=True)
   target=out/(name+'.webm');subprocess.run([ff,'-v','error','-framerate','24','-i',str(frames/'%05d.png'),'-c:v','libvpx-vp9','-pix_fmt','yuva420p','-b:v','0','-crf','25','-auto-alt-ref','0','-y',str(target)],check=True);subprocess.run([ff,'-v','error','-i',str(target),'-f','null','-'],check=True)
   layers.append({'proposalId':p['id'],'file':'renders/'+target.name,'type':'video','start':p['start'],'end':p['end']});print('Rendered '+name,flush=True)
  browser.close()
 existing=json.loads((folder/'rendered-layers.json').read_text(encoding='utf-8')) if (folder/'rendered-layers.json').exists() else {}
 if existing.get('signature')==work['signature']:
  ids={p['proposalId'] for p in layers};layers=[p for p in existing.get('layers',[]) if p['proposalId'] not in ids]+layers
 import os
 temporary=folder/'rendered-layers.pending.json';temporary.write_text(json.dumps({'signature':work['signature'],'layers':layers},indent=2),encoding='utf-8');os.replace(temporary,folder/'rendered-layers.json')
 (folder/'work-result.json').write_text(json.dumps({'status':'REVIEW_READY','layers':layers,'sourceModified':False,'voiceModified':False,'timingNote':'Cue-internal times follow approved provisional visual pacing, not verified word alignment. Owner contextual review required.','finalExported':False},indent=2),encoding='utf-8')
 print('Layers registered',flush=True)
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('project',type=Path);parser.add_argument('--work',type=Path);args=parser.parse_args();render(args.project,args.work)
