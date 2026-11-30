"""Adapters for original Sirio motion, driven by SRT cue anchors, without HyperFrames."""
import html,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/'compositions/editorial/reference-resources.json'

def extract_keyframes(file,name):
    source=Path(file).read_text(encoding='utf-8')
    match=re.search(r'@keyframes\s+'+re.escape(name)+r'\s*\{',source)
    if not match:raise ValueError('Missing original keyframes '+name)
    start=match.end();depth=1;end=start
    while depth and end<len(source):
        if source[end]=='{':depth+=1
        elif source[end]=='}':depth-=1
        end+=1
    text=source[start:end-1];rows=[]
    for positions,declarations in re.findall(r'([^{}]+)\{([^{}]+)\}',text):
        properties={}
        for declaration in declarations.split(';'):
            if ':' not in declaration:continue
            key,value=declaration.split(':',1);key=re.sub(r'-([a-z])',lambda m:m[1].upper(),key.strip())
            if key in ['opacity','transform','strokeDashoffset']:properties[key]=value.strip()
        for position in positions.split(','):
            p=position.strip();offset=0 if p=='from' else 1 if p=='to' else float(p.rstrip('%'))/100
            rows.append({'offset':offset,**properties})
    return sorted(rows,key=lambda r:r['offset'])

def compile_resource(e):
    registry=json.loads(REGISTRY.read_text(encoding='utf-8'))
    resource=next(r for r in registry['resources'] if r['id']==e['board_id'])
    data=e['data_bindings'];esc=lambda s:html.escape(s).replace('\n','<br>')
    item=lambda role,text,extra='':f'<div class="item {extra}" data-role="{role}">{esc(text)}</div>'
    heading=f'<h1 data-role="heading">{esc(data["heading"])}</h1>'
    kind=resource['kind'];items=data['items']
    if kind=='funding':
        body=heading+'<div class="row">'+item('first',items[0])+f'<div class="item accent" data-role="second">{esc(items[1])}<i class="underline" data-role="highlight"></i></div></div>'
    elif kind=='flow':
        nodes=''.join(f'<div class="item" data-role="{role}"><span>{i+1:02d}</span>{esc(text)}</div>' for i,(role,text) in enumerate(zip(['first','second','third'],items)))
        body=heading+'<svg class="links" viewBox="0 0 788 12" aria-hidden="true"><path data-role="link1" d="M0 6 H360" pathLength="700"/><path data-role="link2" d="M385 6 H788" pathLength="700"/></svg><div class="row">'+nodes+'</div>'
    elif kind=='contrast':
        body=heading+'<div class="row">'+''.join(f'<div class="item {"accent" if i else ""}" data-role="{role}"><span>{"Hoy" if i else "Antes"}</span>{esc(text)}<i class="underline" data-role="highlight{i+1}"></i></div>' for i,(role,text) in enumerate(zip(['first','second'],items)))+'</div>'
    elif kind=='emphasis':
        body=heading+f'<div class="row"><div class="item" data-role="first">{esc(items[0])}<i class="underline" data-role="highlight"></i></div></div>'
    else:
        lines=data['heading'].split('\n');headline='<br>'.join(esc(s) for s in lines[:-1])+('<br>' if len(lines)>1 else '')+f'<span class="paper-emphasis">{esc(lines[-1])}<i class="underline" data-role="highlight"></i></span>'
        rows=''.join(f'<div class="paper-row" data-role="{role}"><span class="number">{i+1:02d}</span>{esc(text)}</div>' for i,(role,text) in enumerate(zip(['first','second','third'],items)))
        body=f'<div class="paper-window"><div class="paper-enter" data-role="page"><article class="paper-page"><div class="paper-topline"></div><h1 data-role="heading">{headline}</h1><div data-role="context"><p class="paper-lead" data-role="lead">{esc(data["lead"])}</p><div class="paper-rows">{rows}</div><div class="paper-note">{esc(data["note"])}</div></div></article></div></div>'
    css=(ROOT/'compositions/editorial/reference.css').read_text(encoding='utf-8')
    runtime=(ROOT/'compositions/editorial/reference-runtime.js').read_text(encoding='utf-8')
    profiles={}
    for event in e['motion_events']:
        definition=registry['motion_sources'][event['profile']]
        profiles[event['profile']]={**definition,'keyframes':extract_keyframes(ROOT/definition['file'],definition['keyframe'])}
    spec={'motion_sources':profiles,'motion_events':e['motion_events'],'duration':e['end_time']-e['start_time'],'focus_at':e.get('focus_at',3)}
    serialized=json.dumps(spec,ensure_ascii=False).replace('<','\\u003c')
    markup=f'<main class="reference-layer {"paper" if kind=="paper" else "overlay"}"><section class="{kind}">{body}</section></main>'
    return css,markup,f'<script id="motion-spec" type="application/json">{serialized}</script><script>{runtime}</script>'
