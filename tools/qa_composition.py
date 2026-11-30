"""Technical evidence, exhaustive animated text bounds and decoded MP4 contacts.
Does not approve a cut or impersonate an owner's audiovisual review.
"""
import argparse,hashlib,json,math,re,subprocess
from pathlib import Path
from compose_reel import ROOT,read,write,digest,ffmpeg,verify_manifest,layer_sequence

MEASURE=r'''() => {
 const root=document.getElementById('root'), out=[];
 function intersect(a,b){const x=Math.max(a.x,b.x),y=Math.max(a.y,b.y),r=Math.min(a.x+a.width,b.x+b.width),d=Math.min(a.y+a.height,b.y+b.height);return {x,y,width:Math.max(0,r-x),height:Math.max(0,d-y)};}
 const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
 while(walker.nextNode()){
  const n=walker.currentNode,e=n.parentElement;if(!n.textContent.trim()||['SCRIPT','STYLE'].includes(e.tagName))continue;
  let visible=true,clips=[],p=e;
  while(p&&p!==document.body){const s=getComputedStyle(p);if(s.display==='none'||s.visibility==='hidden'||Number(s.opacity)<.02)visible=false;if(['hidden','clip','scroll','auto'].includes(s.overflow)||['hidden','clip'].includes(s.overflowX)||['hidden','clip'].includes(s.overflowY))clips.push(p.getBoundingClientRect());p=p.parentElement;}
  if(!visible)continue;
  const range=document.createRange();range.selectNodeContents(n);
  for(const r of range.getClientRects()){
   let v={x:r.x,y:r.y,width:r.width,height:r.height};for(const c of clips)v=intersect(v,c);
   if(v.width>.5&&v.height>.5)out.push({text:n.textContent.trim(),box:v,fontSize:parseFloat(getComputedStyle(e).fontSize),selector:e.className,unclipped:{x:r.x,y:r.y,width:r.width,height:r.height}});
  }
 }
 return out;
}'''

def check_layers(m,folder,qa):
 from playwright.sync_api import sync_playwright
 results=[];screens=[]
 with sync_playwright() as pw:
  browser=pw.chromium.launch(headless=True)
  for e in m['events']:
   if not e['board_id']:continue
   page=browser.new_page(viewport={'width':round(e['width']),'height':round(e['height'])},device_scale_factor=1)
   page.goto((folder/'layers'/e['id']/'index.html').as_uri());page.evaluate('document.fonts.ready')
   duration=e['end_time']-e['start_time'];fps=float(m['fps']);violations=[];small=[];readable=0
   for frame in range(math.ceil(duration*fps-1e-7)):
    t=frame/fps;page.evaluate('t=>window.renderAt(t)',t)
    nodes=page.evaluate(MEASURE)
    for node in nodes:
     b=node['box'];x=e['position']['x']+b['x']*e['scale'];y=e['position']['y']+b['y']*e['scale'];r=x+b['width']*e['scale'];bottom=y+b['height']*e['scale']
     if x<71.5 or r>900.5 or y<149.5 or bottom>1600.5:violations.append({'frame':frame,'time':t,'text':node['text'],'visible_box':[x,y,r,bottom]})
     if node['fontSize']*e['scale']<28:small.append({'frame':frame,'text':node['text'],'size':node['fontSize']*e['scale']})
    if nodes:readable+=1
   # Determinism through out-of-order seeking, not merely monotonically forward.
   t=min(3,duration/2);page.evaluate('t=>window.renderAt(t)',t);one=hashlib.sha256(page.screenshot()).hexdigest()
   page.evaluate('t=>window.renderAt(t)',duration-.04);page.evaluate('t=>window.renderAt(t)',t);two=hashlib.sha256(page.screenshot()).hexdigest()
   for i,t in enumerate([.3,min(2,duration/3),duration/2,max(.1,duration-1),duration-1/30]):
    page.evaluate('t=>window.renderAt(t)',t);file=qa/f'{e["id"]}-{i}.png';page.screenshot(path=str(file),omit_background=True);screens.append(str(file))
   results.append({'id':e['id'],'frames_checked':math.ceil(duration*fps-1e-7),'readable_frames':readable,'safe_area_violations':violations[:40],'safe_area_violation_count':len(violations),'small_type_count':len(small),'seek_deterministic':one==two,'checks_scope':'Actual visible text clipped by ancestor masks; every output-frame local time. Background/decorative motion may bleed.'})
   page.close()
  browser.close()
 write(qa/'layer-qa.json',results)
 return results

def audio_hash(file):
 p=subprocess.run([ffmpeg(),'-v','error','-i',str(file),'-map','0:a:0','-c:a','copy','-f','hash','-hash','sha256','-'],capture_output=True,text=True,check=True)
 return p.stdout.strip()
def probe_ffmpeg(file):
 r=subprocess.run([ffmpeg(),'-hide_banner','-i',str(file)],capture_output=True,text=True).stderr
 duration=re.search(r'Duration: (\d+):(\d+):([\d.]+)',r);canvas=re.search(r'Video:.*?, (\d{2,5})x(\d{2,5}).*? ([\d.]+) fps',r)
 return {'duration':sum(float(v)*n for v,n in zip(duration.groups(),[3600,60,1])) if duration else None,'width':int(canvas[1]) if canvas else None,'height':int(canvas[2]) if canvas else None,'fps':float(canvas[3]) if canvas else None,'raw':r}

def decoded_contacts(m,output,qa):
 times=set([0,30,60,130,185,211])
 for e in m['events']:
  a,b=e['start_time'],e['end_time']
  times.update([max(0,a-1/30),a+.5,a+2,(a+b)/2,b-.5,b+1/30])
 times=sorted(t for t in times if t<m['duration']);frames=qa/'decoded';frames.mkdir(exist_ok=True)
 for i,t in enumerate(times):
  subprocess.run([ffmpeg(),'-v','error','-ss',str(t),'-i',str(output),'-frames:v','1','-vf',f"scale=270:480,drawtext=fontfile='C\\:/Windows/Fonts/arial.ttf':text='{t:.3f}s':fontcolor=white:fontsize=16:box=1:boxcolor=black@0.8:x=8:y=450",'-y',str(frames/f'{i:03d}.png')],check=True)
 for sheet,start in enumerate(range(0,len(times),12)):
  count=min(12,len(times)-start);subprocess.run([ffmpeg(),'-v','error','-start_number',str(start),'-i',str(frames/'%03d.png'),'-frames:v','1','-vf',f'tile=4x3:nb_frames={count}:padding=8:margin=8:color=0x222222','-y',str(qa/f'contact-{sheet+1}.png')],check=True)
 write(qa/'decoded-times.json',times)
 return [str(p) for p in sorted(qa.glob('contact-*.png'))]

def qa(manifest,folder,output):
 m=verify_manifest(manifest);folder=Path(folder).resolve();output=Path(output).resolve();dest=folder/'qa';dest.mkdir(exist_ok=True)
 layers=check_layers(m,folder,dest)
 cmd=[ffmpeg(),'-v','error','-progress','pipe:1','-i',str(output),'-map','0:v:0','-map','0:a:0','-f','null','-']
 decoded=subprocess.run(cmd,capture_output=True,text=True,check=True);(dest/'decode.log').write_text(decoded.stdout+decoded.stderr,encoding='utf-8')
 matches=re.findall(r'^frame=(\d+)',decoded.stdout,re.M);frames=int(matches[-1]) if matches else None
 before=read(folder/'compile-receipt.json')['source_files'];protected_ok=all(digest(p)==h for p,h in before.items())
 source_audio=audio_hash(m['source']);output_audio=audio_hash(output);probe=probe_ffmpeg(output)
 contacts=decoded_contacts(m,output,dest)
 technical=protected_ok and source_audio==output_audio and probe['width']==1080 and probe['height']==1920 and probe['fps']==float(m['fps']) and all(r['readable_frames']>r['frames_checked']*.5 and r['safe_area_violation_count']==0 and r['small_type_count']==0 and r['seek_deterministic'] for r in layers)
 report={'status':'TECHNICAL_PASS' if technical else 'FIX_REQUIRED','output':str(output),'output_sha256':digest(output),'manifest_sha256':digest(manifest),'probe':probe,'decoded_frames':frames,'full_decode_errors':decoded.stderr.strip(),'source_audio_payload_sha256':source_audio,'output_audio_payload_sha256':output_audio,'audio_payload_identical':source_audio==output_audio,'protected_sources_unchanged':protected_ok,'layers':layers,'contact_sheets':contacts,'owner_audiovisual_approval':False,'limits':m['limitations'],'visual_review':'Pending explicit inspection of decoded contacts; technical pass alone is not visual approval.'}
 write(dest/'report.json',report)
 md=f'''# Revisión técnica del candidato

Estado: {report['status']}. Pendiente revisión visual del agente y aprobación audiovisual del propietario.

- MP4: 1080 × 1920, {probe['fps']} FPS; {frames} fotogramas decodificados.
- Audio original AAC copiado; payload idéntico: {source_audio==output_audio}.
- Originales protegidos intactos: {protected_ok}.
- {sum(r['frames_checked'] for r in layers)} estados de animación medidos; {sum(r['safe_area_violation_count'] for r in layers)} violaciones de texto visible y {sum(r['small_type_count'] for r in layers)} textos pequeños.
- Búsqueda hacia atrás determinista: {all(r['seek_deterministic'] for r in layers)}.
- {len(m['events'])} apoyos, {len(set(p['composition_mode'] for p in m['coverage']))} modos usados incluida cámara sola. Los overlays exigen una región de cámara protegida y revisada.
- Sin subtítulos nuevos, música, SFX ni modificación de voz.

Límite editorial: cifras y reconocimiento inciertos del testimonio, en particular srt-74 (184.561..187.120 s). No se corrigió la voz ni se avala su aritmética. No se considera aprobado para publicación.
'''
 (dest/'REPORT.md').write_text(md,encoding='utf-8')
 print(json.dumps({'status':report['status'],'report':str(dest/'REPORT.md'),'contacts':contacts}))
 return report
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('manifest');p.add_argument('folder');p.add_argument('output');a=p.parse_args();qa(a.manifest,a.folder,a.output)
