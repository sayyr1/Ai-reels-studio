"""Render approved static SVG compositions as transparent, editable motion layers.

Config names approved boards and cue-local states; never includes camera/captions.
No model calls. Output registration happens only after encode/decode and signature checks.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
NS = 'http://www.w3.org/2000/svg'
ET.register_namespace('', NS)


def overlay(path):
    """Remove review-only camera, guides and illustrative captions explicitly."""
    svg = ET.fromstring(path.read_text(encoding='utf-8'))
    for child in list(svg):
        tag = child.tag.rsplit('}', 1)[-1]
        if tag == 'image' or child.get('class') == 'guides' or (tag == 'text' and 'font-family:Arial' in child.get('style', '')):
            svg.remove(child)
    assert not list(svg.iter('{' + NS + '}image')), 'Camera must not enter a graphic layer'
    return ET.tostring(svg, encoding='unicode')


def run(project, config_path):
    os.environ.setdefault('EYELINE_EDIT_HOME', str(ROOT/'.local/eyeline-home'))
    sys.path.insert(0, str(ROOT/'apps/eyeline-edit'))
    import editorial
    import project as P
    proj = P.Project(project)
    config = json.loads(config_path.read_text(encoding='utf-8'))
    folder = proj.edit/'codex-editorial'
    review = folder/'design-review'
    approval = json.loads((review/'review.json').read_text())
    assert approval['status'] == 'BOARDS_APPROVED', 'Owner board approval required'
    assert approval['signature'] == config['signature'] == editorial.context(proj)[1]
    decisions = {p['id']: p for p in editorial.read(proj)['proposals'] if p['status'] == 'approved'}
    for name, digest in approval['boardHashes'].items():
        assert hashlib.sha256((review/name).read_bytes()).hexdigest() == digest, 'Approved board changed'
    out = folder/'renders'; out.mkdir(exist_ok=True)
    assets = {}
    for layer in config['layers']:
        approved = decisions[layer['proposalId']]
        assert approved['start'] <= layer['start'] < layer['end'] <= approved['end']
        previous = layer['start']
        for state in layer['states']:
            assert state['start'] == previous and state['end'] > previous
            previous = state['end']
            assert state['board'] in approval['boardHashes']
            assets[state['board']] = overlay(review/state['board'])
        assert previous == layer['end']
    payload = json.dumps({'boards': assets, 'layers': config['layers']})
    html = '''<!doctype html><meta charset="utf-8"><style>html,body{margin:0;width:1080px;height:1920px;background:transparent;overflow:hidden}#root,svg{width:1080px;height:1920px;position:absolute;inset:0}</style><div id="root"></div><script>
const data=PAYLOAD; let layer,current=-1;
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-Math.pow(1-clamp(x),3);
function select(index){layer=data.layers[index];current=-1;document.querySelector('#root').replaceChildren();}
function seek(t){const s=layer.states.findIndex(s=>s.start<=t&&t<s.end); if(s<0){document.querySelector('#root').replaceChildren();current=-1;return;}
const state=layer.states[s]; if(current!==s){document.querySelector('#root').innerHTML=data.boards[state.board];current=s;}
const svg=document.querySelector('svg'),local=t-state.start;
const overall=Math.min(ease((t-layer.start)/.16),ease((layer.end-t)/.18));svg.style.opacity=overall;
const objects=[...svg.children].filter(e=>e.tagName==='use'),texts=[...svg.children].filter(e=>e.tagName==='text'),paths=[...svg.children].filter(e=>e.tagName==='path');
if(state.motion==='grow'){texts.forEach((e,i)=>{e.style.transformBox='fill-box';e.style.transformOrigin='left center';e.style.transform=`scale(${i? .86+.14*ease(local/.65):1})`;e.style.opacity=ease((local-i*.06)/.22);});}
if(state.motion==='object'){objects.forEach(e=>{e.style.opacity=ease(local/.28);e.style.translate=`${28*(1-ease(local/.4))}px 0px`;});}
if(state.motion==='accumulate'){objects.forEach((e,i)=>{const a=ease((local-i*.085)/.28);e.style.opacity=a;e.style.translate=`0px ${22*(1-a)}px`;});texts.forEach(e=>e.style.opacity=ease((local-.32)/.25));}
if(state.motion==='punch'){texts.forEach((e,i)=>{e.style.clipPath=`inset(0 ${100*(1-ease((local-i*.06)/.2))}% 0 0)`;});}
paths.forEach(e=>{let n=e.getTotalLength();e.style.strokeDasharray=n;e.style.strokeDashoffset=n*(1-ease((local-.15)/.4));});
}
window.seek=seek;window.select=select;document.fonts.ready.then(()=>window.ready=true);
</script>'''.replace('PAYLOAD', payload)
    (out/'approved-boards-motion.html').write_text(html, encoding='utf-8')
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    fps = config.get('fps', 24000/1001)
    layers = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width':1080, 'height':1920}, device_scale_factor=1)
        page.goto((out/'approved-boards-motion.html').as_uri()); page.wait_for_function('window.ready')
        for index, layer in enumerate(config['layers']):
            page.evaluate('i=>select(i)', index)
            page.evaluate('t=>seek(t)', layer['start']+.5)
            page.evaluate('document.fonts.ready')
            frames = out/('approved-'+layer['proposalId']+'-frames'); frames.mkdir(exist_ok=True)
            count = math.ceil((layer['end']-layer['start'])*fps)
            for frame in range(count):
                page.evaluate('t=>seek(t)', layer['start']+frame/fps)
                page.screenshot(path=str(frames/f'{frame:05d}.png'), omit_background=True)
            target = out/('approved-'+layer['proposalId']+'.webm')
            subprocess.run([ff,'-v','error','-framerate',str(fps),'-i',str(frames/'%05d.png'),'-c:v','libvpx-vp9','-pix_fmt','yuva420p','-b:v','0','-crf','24','-auto-alt-ref','0','-an','-y',str(target)], check=True)
            subprocess.run([ff,'-v','error','-c:v','libvpx-vp9','-i',str(target),'-f','null','-'], check=True)
            layers.append({k:layer[k] for k in ('proposalId','start','end')})
            layers[-1].update(file='renders/'+target.name, type='video')
            print('Encoded and decoded proposal '+layer['proposalId'], flush=True)
        browser.close()
    assert editorial.context(proj)[1] == config['signature'], 'Project changed during render'
    manifest = {'signature':config['signature'], 'layers':layers}
    P.write_json(folder/'rendered-layers.json', manifest)
    assert len(editorial.rendered_layers(proj)['layers']) == len(layers)
    P.write_json(folder/'local-execution.json', {'status':'ready','signature':config['signature'],'modelCalls':0,'rendered':[l['proposalId'] for l in layers],'exceptions':[]})
    P.write_json(folder/'work-result.json', {'status':'REVIEW_READY','layers':layers,'sourceModified':False,'voiceModified':False,'finalExported':False,'timingEvidence':config['timingEvidence'],'ownerContextualReviewRequired':True})
    print('Approved layers registered; final video not exported.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('project', type=Path)
    parser.add_argument('config', type=Path)
    args = parser.parse_args()
    run(args.project, args.config)
