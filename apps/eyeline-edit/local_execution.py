"""Run registered local recipes; return only concrete exceptions to Codex."""
import hashlib,json,subprocess,sys,threading
from pathlib import Path
import project as P

RECIPES={
 'margin-title-v1':{'variation':'type-margin','graphic':'G01','maxHeadline':32,'maxSupport':45,'placement':'lower'},
 'phrase-chain-v1':{'variation':'type-phrase-chain','graphic':'G08','maxItems':2,'maxItemLength':26,'placement':'lower'}
}
_lock=threading.Lock();_active=set()
ROOT=Path(__file__).resolve().parents[2]

def recipe_catalog():
 return [{'id':id,**spec,'backgroundModes':['none','local','lower','left','veil'],
          'runtime':'local Playwright + FFmpeg','policy':'Owner approves composition in proposal. No missing assets, unresolved timing or other dependencies; explicit execution contract required.'} for id,spec in RECIPES.items()]

def classify(proposal):
 execution=proposal.get('execution') or {};recipe=RECIPES.get(execution.get('recipeId'))
 if not recipe:return 'Falta receta registrada o contrato de ejecución.'
 if proposal.get('variationId')!=recipe['variation'] or proposal.get('graphic')!=recipe['graphic']:return 'Receta incompatible con variación o gráfico.'
 if execution.get('dependencies')!=[]:return 'Hay dependencias pendientes; resolver solo esta propuesta.'
 if execution.get('compositionReviewed') is not True:return 'Falta revisión de la composición propuesta.'
 if proposal.get('placement')!='lower':return 'Esta receta requiere colocación inferior.'
 if any(s.get('compositionMode') not in ('GRAPHIC_OVERLAY','LOWER_THIRD') for s in proposal.get('stages',[])):return 'La receta no implementa los modos de esta secuencia.'
 bg=execution.get('background',{'mode':'local','opacity':.65})
 if not isinstance(bg,dict) or bg.get('mode') not in ('none','local','lower','left','veil') or type(bg.get('opacity')) not in (float,int) or not 0<=bg['opacity']<=.85:return 'Fondo inválido: modo o intensidad fuera de límites.'
 d=proposal['parameters']
 if recipe['graphic']=='G01' and (len(d['headline'])>recipe['maxHeadline'] or '\n' in d['headline'] or len(d['support'])>recipe['maxSupport']):return 'El contenido necesita variante de geometría; no se reduce texto automáticamente.'
 if recipe['graphic']=='G08' and (len(d['items'])>2 or any(len(v)>26 for v in d['items'])):return 'La cadena requiere otra geometría.'
 return None

def status(proj):
 state=P.read_json(proj.edit/'codex-editorial/local-execution.json',{'status':'idle'})
 if state.get('status')=='running' and str(proj.path) not in _active:
  return {**state,'status':'error','error':'La ejecución se interrumpió al reiniciar el servidor. Puedes reintentar.'}
 return state

def is_active(proj):
 with _lock:return str(proj.path) in _active

def start(proj,work):
 key=str(proj.path)
 with _lock:
  if key in _active:raise ValueError('Ya hay una ejecución local activa.')
  _active.add(key)
 folder=proj.edit/'codex-editorial'
 P.write_json(folder/'local-execution.json',{'status':'running','modelCalls':0,'signature':work['signature']})
 threading.Thread(target=_run,args=(proj,work),daemon=True).start()
 return {'status':'LOCAL_EXECUTION_STARTED','workPath':str(folder/'work-request.json')}

def _run(proj,work):
 folder=proj.edit/'codex-editorial';path=folder/'local-execution.json';exceptions=[];eligible=[]
 try:
  from editorial import rendered_layers,context
  current=rendered_layers(proj);completed={r['proposalId'] for r in current['layers']}
  for proposal in work['approvedProposals']:
   if proposal['id'] in completed:continue
   reason=classify(proposal)
   if reason:exceptions.append({'proposalId':proposal['id'],'reason':reason})
   else:eligible.append(proposal)
  if eligible:
   subset={**work,'approvedProposals':eligible};auto=folder/'work-auto.json';P.write_json(auto,subset)
   with (folder/'local-render.log').open('w',encoding='utf-8') as log:
    subprocess.run([sys.executable,str(ROOT/'tools/render_variation_work.py'),str(proj.path),'--work',str(auto)],stdout=log,stderr=subprocess.STDOUT,check=True,cwd=ROOT)
   if context(proj)[1]!=work['signature']:raise ValueError('El proyecto cambió durante el render; capas no vigentes hasta revisión.')
  if exceptions:
   ids={p['proposalId'] for p in exceptions}
   P.write_json(folder/'exceptions-work.json',{**work,'approvedProposals':[p for p in work['approvedProposals'] if p['id'] in ids],
       'exceptions':exceptions,'policy':'Resolver solo estas excepciones. No repetir análisis, render ni QA de las capas ya disponibles; no modificar corte/voz ni publicar.'})
  P.write_json(path,{'status':'exceptions' if exceptions else 'ready','signature':work['signature'],'modelCalls':0,'rendered':[p['id'] for p in eligible],'reused':sorted(completed),'exceptions':exceptions,'exceptionsPath':str(folder/'exceptions-work.json') if exceptions else None})
 except Exception as e:
  P.write_json(path,{'status':'error','error':str(e),'modelCalls':0,'exceptions':exceptions,'log':str(folder/'local-render.log')})
 finally:
  with _lock:_active.discard(str(proj.path))
