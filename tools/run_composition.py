"""Local production entry: validated semantic decisions -> editable layers -> MP4.

Requires an explicit pinned HyperFrames release and installed skill launcher.
If decisions are absent, writes a bounded editorial request, never fake analysis.
"""
import argparse,json,os,shutil,subprocess,sys
from pathlib import Path
from compose_reel import ROOT,read,write,digest,compile_project,compose,verify_manifest,layer_sequence,probe_media,render_native_layers
from qa_composition import qa

def frames_digest(folder):
 import hashlib
 h=hashlib.sha256()
 for file in sorted(Path(folder).glob('*.png')):h.update(file.name.encode());h.update(bytes.fromhex(digest(file)))
 return h.hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--srt',required=True);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--media');g.add_argument('--source');p.add_argument('--ffprobe');p.add_argument('--source-captions',choices=['present','absent','unknown'],default='unknown');p.add_argument('--policies',required=True);p.add_argument('--decisions');p.add_argument('--job',required=True)
 p.add_argument('--renderer',choices=['native','hyperframes'],default='native');p.add_argument('--hyperframes-launcher');p.add_argument('--hyperframes-version');p.add_argument('--resume',action='store_true')
 a=p.parse_args();job=Path(a.job).resolve()
 if a.renderer=='hyperframes' and (not a.hyperframes_launcher or not a.hyperframes_version):raise ValueError('HyperFrames backend requires an explicit launcher and exact version')
 if job.exists() and not a.resume:raise ValueError('Job exists; use --resume or a fresh folder; manual edits are never overwritten')
 job.mkdir(parents=True,exist_ok=True)
 if a.source:
  generated=probe_media(a.source,a.ffprobe,a.source_captions);a.media=str(job/'media.json')
  if Path(a.media).exists() and read(a.media)!=generated:raise ValueError('Media probe changed; use a fresh job')
  if not Path(a.media).exists():write(a.media,generated)
 media=read(a.media)
 if digest(media['path'])!=media['sha256']:raise ValueError('Source changed')
 inputs={str(Path(f).resolve()):digest(f) for f in [a.srt,a.media,a.policies]+([a.decisions] if a.decisions else [])}
 if not a.decisions:
  script="const fs=require('fs');console.log(JSON.stringify(require('./tools/composition.cjs').parseSrt(fs.readFileSync(process.argv[1],'utf8'))))"
  cues=json.loads(subprocess.check_output(['node','-e',script,str(Path(a.srt).resolve())],cwd=ROOT,text=True))
  write(job/'editorial-request.json',{'status':'EDITORIAL_REQUIRED','source':media,'cues':cues,'policies':read(a.policies),'catalog':str(ROOT/'reels-educativo/catalog.json'),'editorial_resources':read(ROOT/'compositions/editorial/reference-resources.json'),'response_contract':{'main_idea':'string','supporting_arguments':['string'],'discourse':[{'cue_ids':['srt-1'],'kind':'argument / metric / explanation / example / comparison / conclusion','idea':'meaning of the passage'}],'opportunities':[{'cue_ids':['srt-1'],'composition_mode':'one of tools/composition.cjs MODES','variant':'native / compact-sirio / sirio-editorial','board_id':'actual catalog or registered editorial resource ID','graphic_box':'x/y/width/height matching resource geometry','start_time':'exact seconds','end_time':'exact seconds','data_bindings':'registered parameters','motion_events':[{'role':'registered resource role','profile':'registered motion profile','cue_id':'literal source cue ID','duration':'positive seconds, max 1.5'}],'reason':'editorial rationale','visual_objective':'what the viewer understands','confidence':'0..1'}]},'rule':'Cover every cue, include camera-only opportunities, no arbitrary board quota, no invented numbers. Transparent overlays require reviewed protected camera regions; missing evidence uses separate regions or camera only. Re-run with --decisions and --resume.'})
  print(json.dumps({'status':'EDITORIAL_REQUIRED','request':str(job/'editorial-request.json')}));return
 signature={'inputs':inputs,'renderer':a.renderer,'version':a.hyperframes_version,'compiler':digest(ROOT/'tools/compose_reel.py'),'contract':digest(ROOT/'tools/composition.cjs'),'variant_css':digest(ROOT/'compositions/editorial/compact.css'),'editorial_motion':digest(ROOT/'tools/editorial_motion.py'),'editorial_registry':digest(ROOT/'compositions/editorial/reference-resources.json'),'editorial_css':digest(ROOT/'compositions/editorial/reference.css'),'editorial_runtime':digest(ROOT/'compositions/editorial/reference-runtime.js')}
 statefile=job/'state.json'
 if statefile.exists() and read(statefile)['signature']!=signature:raise ValueError('Inputs or engine changed; use a new job to preserve manual work')
 state=read(statefile) if statefile.exists() else {'signature':signature,'layers':{}}
 manifest=job/'composition.json';project=job/('editable' if a.renderer=='native' else 'hyperframes');output=job/'review.candidate.mp4'
 if not manifest.exists():
  subprocess.run(['node',str(ROOT/'tools/composition.cjs'),str(Path(a.srt).resolve()),str(Path(a.decisions).resolve()),str(Path(a.media).resolve()),str(Path(a.policies).resolve()),str(manifest)],cwd=ROOT,stdout=sys.stderr,check=True)
 m=verify_manifest(manifest)
 if not project.exists():compile_project(manifest,project,a.renderer)
 env={**os.environ,'HYPERFRAMES_NO_TELEMETRY':'1'}
 for e in m['events']:
  if not e['board_id']:continue
  layer=project/'layers'/e['id'];htmlsha=digest(layer/'index.html');saved=state['layers'].get(e['id'])
  if saved and saved['html_sha256']==htmlsha and saved['frames_sha256']==frames_digest(layer/'frames'):continue
  if (layer/'frames').exists():raise ValueError('Unverified frames exist; retain them and use a fresh job')
  if a.renderer=='native':render_native_layers(manifest,project,event_ids=[e['id']])
  else:
   args=['node',str(Path(a.hyperframes_launcher).resolve()),'--cli-version',a.hyperframes_version]
   subprocess.run(args+['check',str(layer),'--json'],env=env,stdout=(layer/'check.json').open('w',encoding='utf-8'),check=True)
   with (layer/'render.log').open('w',encoding='utf-8') as log:subprocess.run(args+['render',str(layer),'--format','png-sequence','--fps',m['fps'],'--workers','1','-o',str(layer/'frames')],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
  _,_,count=layer_sequence(project,e)
  import math
  if count<math.ceil((e['end_time']-e['start_time'])*float(m['fps'])-1e-7):raise ValueError('Incomplete HyperFrames layer')
  state['layers'][e['id']]={'html_sha256':htmlsha,'frames_sha256':frames_digest(layer/'frames'),'frames':count};write(statefile,state)
 if output.exists():
  if state.get('output_sha256')!=digest(output):raise ValueError('Unverified output exists; use a fresh job')
 else:compose(manifest,project,output);state['output_sha256']=digest(output);write(statefile,state)
 report=qa(manifest,project,output)
 print(json.dumps({'status':report['status'],'output':str(output),'report':str(project/'qa/REPORT.md'),'approval':'Owner audiovisual review pending; publication not authorized'}))

if __name__=='__main__':main()
