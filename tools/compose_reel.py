"""Compile source-linked layered manifests to editable HyperFrames and FFmpeg.

No NLE, speech synthesis, source modifications, automatic model calls or uploads.
CLI: compile MANIFEST PROJECT; compose MANIFEST PROJECT OUTPUT; qa ...
HyperFrames renders each editable HTML layer to PNG sequence (preserves alpha).
The final FFmpeg graph composites these layers with source-linked camera regions.
"""
from __future__ import annotations
import argparse, hashlib, html, json, math, os, re, shutil, subprocess, sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def write(p, data):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ffmpeg():
    if shutil.which('ffmpeg'): return shutil.which('ffmpeg')
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()
def probe_media(source,ffprobe_path=None,captions='unknown'):
    source=Path(source).resolve()
    probe=ffprobe_path or shutil.which('ffprobe')
    if not probe:raise ValueError('FFprobe required for exact ingestion; provide --ffprobe PATH or a verified --media JSON')
    data=json.loads(subprocess.check_output([str(probe),'-v','error','-show_streams','-show_format','-of','json',str(source)],text=True))
    video=next(s for s in data['streams'] if s['codec_type']=='video')
    audio=next((s for s in data['streams'] if s['codec_type']=='audio'),None)
    if not audio or audio['codec_name']!='aac':raise ValueError('This MP4 adapter requires original AAC audio for bit-exact stream copy')
    fps=Fraction(video['avg_frame_rate']);nominal=Fraction(video['r_frame_rate'])
    if abs(float(fps-nominal))>.001:raise ValueError('VFR or ambiguous source FPS needs explicit normalization review')
    return {'path':str(source),'sha256':digest(source),'duration':float(data['format']['duration']),'fps':float(fps),'width':video['width'],'height':video['height'],'source_video_frames':int(video.get('nb_frames',0)),'source_video_duration':float(video['duration']),'audio_codec':'aac','captions_burned_in':{'present':True,'absent':False,'unknown':None}[captions],'probe':data}
def run(args, log=None):
    if log:
        with Path(log).open('w', encoding='utf-8') as out: subprocess.run(list(map(str,args)), stdout=out, stderr=subprocess.STDOUT, check=True)
    else: subprocess.run(list(map(str,args)), check=True)
def verify_manifest(p):
    # The JS contract is authoritative: hand-edited manifests pass the same gate.
    script="const fs=require('fs');require('./tools/composition.cjs').validateManifest(JSON.parse(fs.readFileSync(process.argv[1],'utf8')),JSON.parse(fs.readFileSync('reels-educativo/catalog.json','utf8')));"
    subprocess.run(['node','-e',script,str(Path(p).resolve())],cwd=ROOT,check=True)
    m=read(p)
    if digest(m['source']) != m['source_sha256']: raise ValueError('Source SHA256 mismatch')
    for file, expected in m['provenance'].items():
        if digest(file)!=expected: raise ValueError('Changed evidence/policy '+file)
    return m

BIND_JS = r'''({board,values,tokens,theme}) => {
 const themeNode=document.createElement('style');themeNode.textContent=theme;document.head.append(themeNode);
 const root=document.querySelector('.ebs');
 for(const [key,v] of Object.entries(tokens))document.documentElement.style.setProperty(key,v);
 for(const [key,value] of Object.entries(values)){
  const p=board.parameters.find(p=>p.id===key);if(!p)throw Error('Unbound parameter '+key);
  const items=p.schema.type==='array'?value:[value];
  p.bindings.forEach((b,i)=>{
   const e=root.querySelectorAll(b.selector)[b.matchIndex];if(!e)throw Error('Missing binding '+b.selector);
   const v=items[i];
   if(b.target==='css-custom-property'){e.style.setProperty(b.property,(-v*b.encoding.rowHeightPx)+'px');return;}
   if(b.target==='text'){e.textContent=v;return;}
   if(b.target==='direct-text-lines') [...e.childNodes].filter(n=>n.nodeType===3||n.nodeName==='BR').forEach(n=>n.remove());
   else if(b.target==='lines')e.replaceChildren();else throw Error('Unsupported binding '+b.target);
   v.split('\n').forEach((line,j)=>{if(j)e.append(document.createElement('br'));e.append(document.createTextNode(line));});
  });
 }
 root.dataset.board=board.id;
 const names=new Set(document.getAnimations().map(a=>a.animationName));
 function keep(r){
  if(r.type===CSSRule.STYLE_RULE){let s=r.selectorText.replace(/::(?:before|after)/g,'');try{return document.querySelector(s)?r.cssText:'';}catch{return r.cssText;}}
  if(r.type===CSSRule.KEYFRAMES_RULE)return names.has(r.name)?r.cssText:'';
  if(r.type===CSSRule.FONT_FACE_RULE||r.type===CSSRule.IMPORT_RULE)return '';
  return r.cssText;
 }
 const styles=[...document.querySelectorAll('style')].flatMap(s=>[...s.sheet.cssRules].map(keep)).join('\n');
 const computed=getComputedStyle(document.documentElement);
 const defaults=[...computed].filter(k=>k.startsWith('--')).map(k=>k+':'+computed.getPropertyValue(k)+';').join('');
 return {markup:root.outerHTML,css:styles+'\n:root{'+defaults+'}',animations:document.getAnimations().map(a=>({name:a.animationName,keyframes:a.effect.getKeyframes(),timing:a.effect.getTiming()}))};
}'''

SEEK_JS = '''
window.renderAt = t => {
 const root=document.getElementById('root'),end=Number(root.dataset.duration);
 const compact=document.documentElement.dataset.variant==='compact-sirio';
 // New compact variant preserves the original reveal mechanics and holds the
 // readable native state until the contextual exit. Native boards are unretimed.
 let local=compact?(t<6?t:t<end-.6?6:Math.min(7.99,6+(t-(end-.6))*1.99/.6)):t;
 if(root.dataset.entrance==='none')local=Math.max(local,Math.min(3,end*.5));
 if(root.dataset.exit==='none')local=Math.min(local,end*.75);
 document.getAnimations().forEach(a=>{a.pause();a.currentTime=Math.max(0,local)*1000;});
};
window.addEventListener('hf-seek', e=>window.renderAt(e.detail.time));
document.fonts.ready.then(()=>window.renderAt(0));
'''

def root_html(event,css,markup):
    duration=event['end_time']-event['start_time']
    width,height=event['width'],event['height']
    # CSS keyframes remain untouched; autonomous infinite iteration is bounded in
    # the generated adapter. No original HTML/CSS/playback file is changed.
    variables=[]
    if event['variant']=='compact-sirio':
        v=event['data_bindings'];values={'heading':v['heading'],'note':v['note'],**{'phrase-'+str(i):s for i,s in enumerate(v['phrases'])}}
        variables=[{'id':k,'type':'string','label':k,'default':v} for k,v in values.items()]
    variable_attr=html.escape(json.dumps(variables,ensure_ascii=False),quote=True)
    return f'''<!doctype html><html lang="es" data-variant="{event['variant']}"><head><meta charset="utf-8">
<style>{css}
html,body{{margin:0;width:{width}px;height:{height}px;overflow:hidden;background:transparent}}
#root{{position:relative;width:{width}px;height:{height}px;overflow:hidden}}
#root *{{animation-iteration-count:1!important}}
</style></head><body><div id="root" data-composition-id="main" data-composition-variables="{variable_attr}" data-entrance="{event['entrance_animation']}" data-exit="{event['exit_animation']}" data-width="{width}" data-height="{height}" data-fps="30" data-start="0" data-duration="{duration:.9f}" data-no-timeline>
{markup}</div><script>{SEEK_JS}</script></body></html>'''

def compile_project(manifest,folder,renderer='hyperframes'):
    from playwright.sync_api import sync_playwright
    m=verify_manifest(manifest); folder=Path(folder).resolve()
    if folder.exists(): raise ValueError('Refusing to overwrite project')
    folder.mkdir(parents=True); (folder/'assets').mkdir()
    # An editable preview asset is an independent copy: replacing it must never
    # write through a hardlink to the immutable source. Mapping/hash stay explicit.
    shutil.copy2(m['source'],folder/'assets/source.mp4')
    catalog=read(ROOT/'reels-educativo/catalog.json')
    tokens=next(s for s in catalog['styles'] if s['id']==catalog['defaultStyleId'])['tokens']
    # Use a local system font deliberately; do not request remote fonts on render.
    tokens['--ep-font']='"Studio Sans", sans-serif'
    protected=[ROOT/'reels-educativo/catalog.json',ROOT/'reels-educativo/theme.css',*list((ROOT/'reels-educativo/boards').glob('*.html')),*list((ROOT/'templates/design/animated/boards').glob('*.html'))]
    before={str(p):digest(p) for p in protected}
    receipt={'source_files':before,'bindings':[],'layers':[],'renderer':renderer,'font':'Studio Sans alias for local Arial regular/bold, embedded from Windows fonts for this private review only'}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1080,'height':1920})
        for e in m['events']:
            if not e['board_id']:continue
            b=next((b for b in catalog['boards'] if b['id']==e['board_id']),None)
            layer=folder/'layers'/e['id'];layer.mkdir(parents=True)
            fonts=layer/'assets/fonts';fonts.mkdir(parents=True)
            for font in ['arial.ttf','arialbd.ttf']:
                fontfile=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/font
                if not fontfile.exists():raise ValueError('Missing local font '+str(fontfile))
                shutil.copy2(fontfile,fonts/font)
            custom_script=None
            if e['variant']=='sirio-editorial':
                from editorial_motion import compile_resource
                css,markup,custom_script=compile_resource(e)
                receipt['bindings'].append({'id':e['id'],'applied':e['data_bindings'],'motion_events':e['motion_events'],'method':'Original Sirio keyframe segments, cue-bound WAAPI adapter, no external animation framework'})
            elif e['variant']=='native':
                page.goto((ROOT/'reels-educativo'/b['path']).resolve().as_uri())
                page.evaluate('document.fonts.ready')
                result=page.evaluate(BIND_JS,{'board':b,'values':e['data_bindings'],'tokens':tokens,'theme':(ROOT/'reels-educativo/theme.css').read_text(encoding='utf-8')})
                css=result['css'];markup=result['markup'];receipt['bindings'].append({'id':e['id'],'applied':e['data_bindings'],'original_animation_count':len(result['animations'])})
                if e['board_id']=='P196Kinetic':
                    # Original slam/shake overshoots beyond the title-safe area.
                    # A viewport mask contains its travel without changing a single
                    # keyframe, timing, readable resting state or original source.
                    markup='<div class="source-safe-mask">'+markup.replace('class="ebs"','class="ebs" style="position:absolute;left:-72px;top:-150px"',1)+'</div>'
                    css+='\n.source-safe-mask{position:absolute;left:72px;top:150px;width:828px;height:1450px;overflow:hidden}'
                    receipt['bindings'][-1]['safe_adapter']='Independent viewport mask contains original overshoot/shake'
            else:
                # Copy the actual source keyframes instead of imitating the motion.
                source=(ROOT/'reels-educativo/boards/P197MaskReveal.html').read_text(encoding='utf-8')
                motion=re.search(r'@keyframes rise\{.*?(?=\.ebs \.rise)',source,re.S)
                if not motion: raise ValueError('Original mask reveal keyframes missing')
                css=(ROOT/'compositions/editorial/compact.css').read_text(encoding='utf-8')+'\n'+motion.group(0)
                values=e['data_bindings']; narrow=' narrow' if e['width']<500 else ''
                lines=''.join(f'<div class="mask"><div class="rise" style="animation-delay:{i*.15}s" data-var-text="phrase-{i}">{html.escape(s)}</div></div>' for i,s in enumerate(values['phrases']))
                markup=f'<main class="compact{narrow}"><h1 data-var-text="heading">{html.escape(values["heading"])}</h1><div class="phrases">{lines}</div><div class="note" data-var-text="note">{html.escape(values["note"])}</div></main>'
                receipt['bindings'].append({'id':e['id'],'applied':values,'motion_source':'P197MaskReveal @keyframes rise','clock':'native entrance, readable hold at 6s, native exit over final 0.6s'})
            token_css=':root{'+''.join(k+':'+v+';' for k,v in tokens.items())+'}'
            font_css='@font-face{font-family:"Studio Sans";src:url("assets/fonts/arial.ttf");font-weight:400 600}@font-face{font-family:"Studio Sans";src:url("assets/fonts/arialbd.ttf");font-weight:700 900}'
            css=css.replace('"Inter"','"Studio Sans"').replace("'Inter'",'"Studio Sans"')
            source=root_html(e,font_css+css+'\n'+token_css,markup)
            if custom_script:source=source.replace('<script>'+SEEK_JS+'</script>',custom_script)
            (layer/'index.html').write_text(source,encoding='utf-8')
            write(layer/'event.json',e)
            receipt['layers'].append({'id':e['id'],'file':str(layer/'index.html'),'html_sha256':digest(layer/'index.html')})
        browser.close()
    if any(digest(p)!=h for p,h in before.items()):raise ValueError('Protected source modified')
    shutil.copy2(manifest,folder/'composition.json')
    write(folder/'compile-receipt.json',receipt)
    # Full native HyperFrames preview: separate media and graphic clips, no
    # flattened board movie. External scene mounts embed each editable HTML layer.
    if renderer=='native':build_native_preview(m,folder)
    else:build_preview(m,folder)
    print(json.dumps({'project':str(folder),'layers':len(m['events'])}))

def build_native_preview(m,folder):
    """A direct HTML preview sharing the exact layer clock used by PNG export."""
    layers=[]
    for e in m['events']:
        if not e['board_id']:continue
        layers.append(f'<iframe id="layer-{e["id"]}" src="layers/{e["id"]}/index.html" title="{e["id"]}" style="position:absolute;border:0;left:{e["position"]["x"]}px;top:{e["position"]["y"]}px;width:{e["width"]}px;height:{e["height"]}px;transform:scale({e["scale"]});transform-origin:top left;z-index:{e["z_index"]};opacity:0"></iframe>')
    config=json.dumps({'duration':m['duration'],'events':m['events']},ensure_ascii=False).replace('<','\\u003c')
    script='''
const plan=JSON.parse(document.getElementById('plan').textContent),camera=document.getElementById('camera');
function graphicsAt(t){
 const active=plan.events.find(e=>e.start_time<=t&&t<e.end_time);
 const r=active?.camera_position||{x:0,y:0,width:1080,height:1920};
 camera.style.visibility=active&&!active.camera_visible?'hidden':'visible';
 Object.assign(camera.style,{left:r.x+'px',top:r.y+'px',width:r.width+'px',height:r.height+'px',objectFit:active?.camera_crop.fit||'contain',zIndex:String(active?.camera_z_index||2)});
 for(const e of plan.events){const f=document.getElementById('layer-'+e.id);if(!f)continue;const visible=e.start_time<=t&&t<e.end_time;f.style.opacity=visible?String(e.opacity):'0';if(visible&&typeof f.contentWindow.renderAt==='function')f.contentWindow.renderAt(t-e.start_time);}
}
window.seek=async t=>{
 if(Math.abs(camera.currentTime-t)>=.002){
  const presented=new Promise(resolve=>{
   if(!camera.requestVideoFrameCallback){resolve();return;}
   const check=(now,metadata)=>{if(Math.abs(metadata.mediaTime-t)<.05)resolve();else camera.requestVideoFrameCallback(check);};camera.requestVideoFrameCallback(check);
  });
  const done=new Promise(resolve=>camera.addEventListener('seeked',resolve,{once:true}));camera.currentTime=t;await done;await presented;
 }
 graphicsAt(t);
};
window.play=()=>camera.play();window.pause=()=>camera.pause();window.previewTime=()=>camera.currentTime;
camera.addEventListener('timeupdate',()=>graphicsAt(camera.currentTime));
function tick(){if(!camera.paused)graphicsAt(camera.currentTime);requestAnimationFrame(tick);}tick();graphicsAt(0);
window.previewReady=Promise.all([...document.querySelectorAll('iframe')].map(f=>new Promise(resolve=>f.addEventListener('load',resolve,{once:true}))));
'''
    root=f'<!doctype html><html lang="es"><head><meta charset="utf-8"><style>html,body{{margin:0;background:#101010}}#root{{position:relative;width:1080px;height:1920px;overflow:hidden}}video{{position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:contain}}</style></head><body><main id="root"><video id="camera" src="assets/source.mp4" preload="auto" playsinline></video>{"".join(layers)}</main><script id="plan" type="application/json">{config}</script><script>{script}</script></body></html>'
    (folder/'index.html').write_text(root,encoding='utf-8')
    review='''<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Revisión editorial</title><style>body{margin:0;background:#181818;color:white;font:16px Arial;text-align:center}iframe{width:378px;height:672px;border:0;display:block;margin:16px auto}button,input{margin:8px;padding:10px}input{width:360px}</style></head><body><iframe id="p" src="index.html"></iframe><button onclick="p.contentWindow.play()">Reproducir</button><button onclick="p.contentWindow.pause()">Pausa</button><input id="t" type="range" min="0" max="DURATION" step=".033333" value="0" oninput="p.contentWindow.pause();p.contentWindow.seek(Number(this.value));clock.textContent=Number(this.value).toFixed(2)+' s'"><output id="clock">0 s</output><script>p.onload=()=>{p.contentDocument.documentElement.style.zoom='0.35';};</script></body></html>'''.replace('DURATION',str(m['duration']))
    (folder/'review.html').write_text(review,encoding='utf-8')

def render_native_layers(manifest,folder,event_ids=None):
    """Direct deterministic seek + RGBA PNG export; original Sirio renderer pattern."""
    from playwright.sync_api import sync_playwright
    m=verify_manifest(manifest);folder=Path(folder).resolve();receipt=read(folder/'native-render-receipt.json') if (folder/'native-render-receipt.json').exists() else []
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        for e in m['events']:
            if not e['board_id']:continue
            if event_ids and e['id'] not in event_ids:continue
            layer=folder/'layers'/e['id'];frames=layer/'frames'
            if frames.exists():raise ValueError('Frames already exist; keep them and choose a new candidate')
            frames.mkdir();page=browser.new_page(viewport={'width':e['width'],'height':e['height']},device_scale_factor=1)
            page.goto((layer/'index.html').as_uri());page.evaluate('document.fonts.ready')
            count=math.ceil((e['end_time']-e['start_time'])*float(m['fps'])-1e-7)
            for frame in range(count):
                page.evaluate('t=>window.renderAt(t)',frame/float(m['fps']))
                page.screenshot(path=str(frames/f'frame_{frame+1:06d}.png'),omit_background=True)
            receipt.append({'id':e['id'],'frames':count,'html_sha256':digest(layer/'index.html'),'driver':'window.renderAt, original Sirio keyframe segments; Playwright RGBA screenshots'})
            page.close();print(f'Rendered {e["id"]}: {count} frames',file=sys.stderr,flush=True)
        browser.close()
    write(folder/'native-render-receipt.json',receipt)

def camera_css(e,source_canvas=None):
    r=e['camera_position']; crop=e['camera_crop']; x,y=crop['position']
    if crop.get('source_rect'):
        c=crop['source_rect'];source_canvas=source_canvas or {'width':1080,'height':1920};sw,sh=source_canvas['width'],source_canvas['height'];scale=max(r['width']/(sw*c['width']),r['height']/(sh*c['height'])) if crop['fit']=='cover' else min(r['width']/(sw*c['width']),r['height']/(sh*c['height']))
        fw,fh=sw*scale,sh*scale
        bx=r['x']+(r['width']-c['width']*fw)*x;by=r['y']+(r['height']-c['height']*fh)*y
        left,top=bx-c['x']*fw,by-c['y']*fh
        vl,vt=max(r['x'],bx),max(r['y'],by);vr,vb=min(r['x']+r['width'],bx+c['width']*fw),min(r['y']+r['height'],by+c['height']*fh)
        return f"left:{left}px;top:{top}px;width:{fw}px;height:{fh}px;object-fit:fill;clip-path:inset({(vt-top)/fh*100}% {(left+fw-vr)/fw*100}% {(top+fh-vb)/fh*100}% {(vl-left)/fw*100}%);"
    return f"left:{r['x']}px;top:{r['y']}px;width:{r['width']}px;height:{r['height']}px;object-fit:{crop['fit']};object-position:{x*100}% {y*100}%;"

def build_preview(m,folder):
    # Shared external templates are deterministic and editable in HyperFrames.
    hosts=[]; media=[]
    for i,p in enumerate(m['coverage']):
        active=next((e for e in m['events'] if e['id'] in p['event_ids']),None)
        if active and not active['camera_visible']:continue
        e=active or {'camera_position':{'x':0,'y':0,'width':1080,'height':1920},'camera_crop':{'fit':'contain','position':[.5,.5]}}
        duration=p['end']-p['start']
        media.append(f'<video id="camera-{i}" class="clip" src="assets/source.mp4" muted playsinline data-start="{p["start"]}" data-duration="{duration}" data-media-start="{p["start"]}" data-track-index="0" style="position:absolute;{camera_css(e,m.get("source_canvas"))}z-index:{e.get("camera_z_index",2)}"></video>')
    for e in m['events']:
        if not e['board_id']:continue
        layer=folder/'layers'/e['id'];content=(layer/'index.html').read_text(encoding='utf-8')
        # Template content must include all styles/scripts, and scene IDs match.
        content=re.sub(r'<!doctype html>|</?html[^>]*>|</?head>|</?body>','',content,flags=re.I)
        content=content.replace('data-composition-id="main"',f'data-composition-id="{e["id"]}"')
        # Scene scripts close over their own root/time, never a global renderAt.
        script=f'''(() => {{
 const root=document.getElementById('{e['id']}');
 const duration={e['end_time']-e['start_time']};
 const compact={str(e['variant']=='compact-sirio').lower()};
 function seek(globalTime) {{
  const t=Math.max(0,globalTime-{e['start_time']});
  let local=compact?(t<6?t:t<duration-.6?6:Math.min(7.99,6+(t-(duration-.6))*1.99/.6)):t;
  if('{e['entrance_animation']}'==='none')local=Math.max(local,Math.min(3,duration*.5));
  if('{e['exit_animation']}'==='none')local=Math.min(local,duration*.75);
  document.getAnimations().filter(a=>root?.contains(a.effect.target)).forEach(a=>{{a.pause();a.currentTime=local*1000;}});
 }}
 window.addEventListener('hf-seek',e=>seek(e.detail.time));
}})();'''
        content=content.replace('id="root"',f'id="{e["id"]}"').replace('#root',f'#{e["id"]}').replace(SEEK_JS,script)
        (layer/'compositions').mkdir(exist_ok=True)
        (layer/'compositions/scene.html').write_text('<template>'+content+'</template>',encoding='utf-8')
        # All scene assets use root-project paths in the HyperFrames contract.
        (folder/'assets/fonts').mkdir(exist_ok=True)
        for font in ['arial.ttf','arialbd.ttf']:shutil.copy2(layer/'assets/fonts'/font,folder/'assets/fonts'/font)
        duration=e['end_time']-e['start_time']
        hosts.append(f'<div id="{e["id"]}" class="clip" data-composition-id="{e["id"]}" data-composition-src="layers/{e["id"]}/compositions/scene.html" data-start="{e["start_time"]}" data-duration="{duration}" data-width="{e["width"]}" data-height="{e["height"]}" data-track-index="1" data-track-kind="graphics" style="position:absolute;left:{e["position"]["x"]}px;top:{e["position"]["y"]}px;width:{e["width"]}px;height:{e["height"]}px;opacity:{e["opacity"]};transform:scale({e["scale"]});transform-origin:top left;z-index:{e["z_index"]}"></div>')
    captions=[]
    if m['captions']['enabled']:
        for i,c in enumerate(m['captions']['cues']):
            text=html.escape(c['text']).replace('\n','<br>')
            captions.append(f'<div id="caption-{i}" class="clip caption" data-start="{c["start"]}" data-duration="{c["end"]-c["start"]}" data-track-index="3" data-track-kind="captions">{text}</div>')
    root=f'''<!doctype html><html lang="es"><head><meta charset="utf-8"><style>html,body{{margin:0;background:#101010}}#root{{position:relative;width:1080px;height:1920px;overflow:hidden}}#background{{position:absolute;inset:0;background:#101010}}.caption{{position:absolute;left:72px;bottom:340px;width:828px;font:700 52px/1.15 Arial,sans-serif;text-align:center;color:#fff;text-shadow:2px 2px 3px #000;z-index:100}}</style></head><body><div id="root" data-composition-id="main" data-start="0" data-duration="{m['duration']}" data-width="1080" data-height="1920" data-fps="{m['fps']}" data-no-timeline><div id="background"></div>{''.join(media)}{''.join(hosts)}{''.join(captions)}<audio id="source-audio" src="assets/source.mp4" data-start="0" data-duration="{m['duration']}" data-track-index="2" data-volume="1"></audio></div></body></html>'''
    (folder/'index.html').write_text(root,encoding='utf-8')

def write_captions(m,file):
    def stamp(t):
        cs=round(t*100);return f'{cs//360000}:{cs//6000%60:02d}:{cs//100%60:02d}.{cs%100:02d}'
    header='[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\nStyle: Default,Arial,52,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,0,2,72,180,340,1\n[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n'
    lines=[]
    for c in m['captions']['cues']:
        text=c['text'].replace('\\','\\\\').replace('{','\\{').replace('}','\\}').replace('\n',r'\N')
        lines.append(f'Dialogue: 0,{stamp(c["start"])},{stamp(c["end"])},Default,,0,0,0,,{text}')
    Path(file).write_text(header+'\n'.join(lines)+'\n',encoding='utf-8')

def camera_filters(e, tag):
    r=e['camera_position'];crop=e['camera_crop'];x,y=crop['position'];parts=[]
    if crop.get('source_rect'):
        c=crop['source_rect'];parts.append(f"crop=iw*{c['width']}:ih*{c['height']}:iw*{c['x']}:ih*{c['y']}")
    w,h=round(r['width']),round(r['height'])
    if crop['fit']=='cover':parts.extend([f'scale={w}:{h}:force_original_aspect_ratio=increase',f'crop={w}:{h}:(iw-ow)*{x}:(ih-oh)*{y}'])
    else:parts.extend([f'scale={w}:{h}:force_original_aspect_ratio=decrease',f'pad={w}:{h}:(ow-iw)*{x}:(oh-ih)*{y}:color=0x101010'])
    return ','.join(parts)+f',setsar=1[{tag}]'

def layer_sequence(folder,e):
    # HyperFrames PNG output may use frame_000000.png or frame-000000.png.
    d=folder/'layers'/e['id']/'frames'
    files=sorted(d.glob('*.png'))
    if not files:raise ValueError(f'Missing HyperFrames PNG sequence: {d}')
    match=re.search(r'(\d+)(?=\.png$)',files[0].name)
    if not match:raise ValueError('Unrecognized frame naming')
    pattern=files[0].name[:match.start()]+f'%0{len(match[0])}d'+'.png'
    return d/pattern,int(match[0]),len(files)

def compose(manifest,folder,output):
    m=verify_manifest(manifest);folder=Path(folder).resolve();output=Path(output).resolve()
    if output.exists():raise ValueError('Refusing overwrite')
    if read(folder/'composition.json')!=m:raise ValueError('Recompile after manifest edits')
    args=[ffmpeg(),'-hide_banner','-nostdin','-n','-filter_complex_threads','1','-i',m['source']]
    filters=['[0:v]setpts=PTS-STARTPTS,scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x101010,setsar=1[base]'];current='base';index=1;asset_receipts=[];paint=[]
    # Camera transformation events are independently timed; graphics then respect
    # z-index. Compatible overlapping graphic events reuse one camera transform.
    seen=set()
    for e in sorted(m['events'],key=lambda e:e['start_time']):
        sig=json.dumps([e['start_time'],e['end_time'],e['camera_visible'],e['camera_position'],e['camera_crop']],sort_keys=True)
        if sig in seen:continue
        seen.add(sig);a,b=e['start_time'],e['end_time'];enable=f'gte(t,{a:.9f})*lt(t,{b:.9f})'
        # Clear the event's canvas before placing source camera or graphics.
        filters.append(f'[{current}]drawbox=x=0:y=0:w=iw:h=ih:color=0x101010:t=fill:enable=\'{enable}\'[clear{index}]');current=f'clear{index}'
        if e['camera_visible']:
            filters.append('[0:v]'+camera_filters(e,f'camera{index}'))
            r=e['camera_position'];paint.append({'tag':f'camera{index}','z':e.get('camera_z_index',2),'x':r['x'],'y':r['y'],'enable':enable})
        index+=1
    for k,e in enumerate(sorted([e for e in m['events'] if e['board_id']],key=lambda e:(e['z_index'],e['start_time'])),1):
        pattern,start,count=layer_sequence(folder,e);duration=e['end_time']-e['start_time']
        expected=math.ceil(duration*float(m['fps'])-1e-7)
        if count<expected:raise ValueError(f'Incomplete rendered layer {e["id"]}: {count}<{expected}')
        args.extend(['-framerate',m['fps'],'-start_number',str(start),'-i',str(pattern)])
        asset_receipts.append({'id':e['id'],'frames':count,'first_frame':start,'html_sha256':digest(folder/'layers'/e['id']/'index.html')})
        f=[f'format=rgba',f'scale={round(e["width"]*e["scale"])}:{round(e["height"]*e["scale"])}',f'colorchannelmixer=aa={e["opacity"]}']
        if e['transition']['type']=='fade' or e['entrance_animation']=='fade':
            fade=e['transition']['duration'] or .2;f.append(f'fade=t=in:st=0:d={fade}:alpha=1')
        if e['transition']['type']=='fade' or e['exit_animation']=='fade':
            fade=e['transition']['duration'] or .2;f.append(f'fade=t=out:st={duration-fade}:d={fade}:alpha=1')
        f.append(f'setpts=PTS-STARTPTS+{e["start_time"]:.9f}/TB')
        filters.append(f'[{k}:v]'+','.join(f)+f'[graphic{k}]')
        enable=f'gte(t,{e["start_time"]:.9f})*lt(t,{e["end_time"]:.9f})'
        paint.append({'tag':f'graphic{k}','z':e['z_index'],'x':e['position']['x'],'y':e['position']['y'],'enable':enable})
    for i,item in enumerate(sorted(paint,key=lambda p:p['z'])):
        filters.append(f'[{current}][{item["tag"]}]overlay={item["x"]}:{item["y"]}:enable=\'{item["enable"]}\':eof_action=pass:repeatlast=0[composite{i}]');current=f'composite{i}'
    if m['captions']['enabled']:
        captionfile=folder/'captions.ass';write_captions(m,captionfile)
        escaped=captionfile.as_posix().replace(':',r'\:').replace("'",r"\'")
        filters.append(f'[{current}]ass=filename=\'{escaped}\'[captioned]');current='captioned'
    script=folder/'filter.ffscript';script.write_text(';\n'.join(filters),encoding='utf-8')
    partial=output.with_name(output.stem+'.partial.mp4')
    args.extend(['-filter_complex',script.read_text(encoding='utf-8'),'-map',f'[{current}]','-map','0:a:0','-sn','-dn','-map_metadata','-1','-map_chapters','-1','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-r',m['fps'],'-fps_mode','cfr','-c:a','copy','-movflags','+faststart',str(partial)])
    write(folder/'render-command.json',{'args':args,'layers':asset_receipts,'frame_policy':'start<=frame/fps<end, source montage untrimmed','audio':'exact source AAC stream copy'})
    try:run(args,folder/'compose.log');partial.replace(output)
    finally:
        if partial.exists():partial.unlink()
    print(json.dumps({'output':str(output),'bytes':output.stat().st_size}))

def inventory(output):
    original=read(ROOT/'templates/design/animated/catalog.json');native=read(ROOT/'reels-educativo/catalog.json')
    ids={Path(b['source']).name:b['id'] for b in native['boards']};rows=[]
    for b in original:
        file=ROOT/'templates/design/animated'/b['file']
        if not file.exists():file=ROOT/'templates/design/animated/boards'/Path(b['file']).name
        s=file.read_text(encoding='utf-8')
        dims=re.search(r'width\s*:\s*(\d+)px\s*;\s*height\s*:\s*(\d+)px',s)
        w,h=map(int,dims.groups()) if dims else (None,None)
        adapted=ids.get(file.name)
        category='native-vertical' if w and h and h>w else 'requires-vertical-variant'
        reason='Declared portrait canvas; still requires safe-area/runtime QA' if category=='native-vertical' else 'Landscape geometry; never blindly scale into portrait'
        if adapted:category='adaptable-composition';reason='Existing independent 1080x1920 Educativo Premium variant: '+adapted
        if '<video' in s and not adapted:category='not-suitable-with-current-adapter';reason='External/demo video dependency; needs explicit media binding and asynchronous decode QA'
        rows.append({'id':file.stem,'source':str(file.relative_to(ROOT)),'declared_canvas':[w,h],'classification':category,'reason':reason,'adapted_board':adapted,'source_sha256':digest(file),'runtime_verified':False})
    write(output,{'boards':rows,'counts':{k:sum(r['classification']==k for r in rows) for k in sorted({r['classification'] for r in rows})},'classification_scope':'Static audit of every local catalog entry; no inference of upstream functionality or approval.'})
    print(json.dumps({'inventory':str(output),'boards':len(rows)}))

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    c=s.add_parser('compile');c.add_argument('manifest');c.add_argument('folder');c.add_argument('--renderer',choices=['native','hyperframes'],default='hyperframes')
    c=s.add_parser('render-native');c.add_argument('manifest');c.add_argument('folder')
    c=s.add_parser('compose');c.add_argument('manifest');c.add_argument('folder');c.add_argument('output')
    c=s.add_parser('inventory');c.add_argument('output')
    c=s.add_parser('probe');c.add_argument('source');c.add_argument('output');c.add_argument('--ffprobe');c.add_argument('--source-captions',choices=['present','absent','unknown'],default='unknown')
    a=p.parse_args()
    if a.command=='compile':compile_project(a.manifest,a.folder,a.renderer)
    elif a.command=='render-native':render_native_layers(a.manifest,a.folder)
    elif a.command=='compose':compose(a.manifest,a.folder,a.output)
    elif a.command=='inventory':inventory(a.output)
    elif a.command=='probe':
        if Path(a.output).exists():raise ValueError('Refusing overwrite')
        write(a.output,probe_media(a.source,a.ffprobe,a.source_captions));print(a.output)
if __name__=='__main__':main()
