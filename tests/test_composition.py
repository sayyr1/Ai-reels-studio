"""Integration regressions for defects invisible to schema-only checks."""
import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from compose_reel import compile_project,compose,digest,ffmpeg,read,write
from qa_composition import MEASURE,audio_hash

@unittest.skipUnless(os.name=='nt','Private local font adapter targets Windows')
class CompositionIntegration(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.p=Path(self.temp.name)
  self.source=self.p/'source.mp4'
  subprocess.run([ffmpeg(),'-v','error','-f','lavfi','-i','color=c=0x454545:s=1080x1920:r=30:d=12','-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-t','12','-c:v','libx264','-preset','ultrafast','-crf','35','-c:a','aac','-y',str(self.source)],check=True)
 def tearDown(self):self.temp.cleanup()
 def plan(self,captions=False,native=False,editorial=False):
  catalog=read(ROOT/'reels-educativo/catalog.json');b=next(b for b in catalog['boards'] if b['id']=='P196Kinetic')
  policies={k:{'rules':['integration fixture']} for k in ['editorial','composition','board_design','motion','visual_qa']}
  opportunity={'cue_ids':['srt-1'],'start_time':0,'end_time':10.8,'composition_mode':'FULL_SCREEN_BOARD','board_id':'P196Kinetic','data_bindings':{'phrases':['El consejo','necesita','TU','contexto.']},'reason':'Contextual close','visual_objective':'Retain context','confidence':.9}
  if editorial:
   native=True
   opportunity={'cue_ids':['srt-1'],'start_time':0,'end_time':12,'composition_mode':'GRAPHIC_OVERLAY','variant':'sirio-editorial','board_id':'EPFundingOverlay','graphic_box':{'x':72,'y':1360,'width':828,'height':240},'face_protection':{'method':'manual','detected':False,'reviewed_entire_interval':True,'regions':[{'x':0,'y':0,'width':1080,'height':1340}]},'data_bindings':{'heading':'Cómo se financió','items':['¿Efectivo?','¿Préstamo?']},'motion_events':[{'role':r,'profile':'highlight' if r=='highlight' else 'reveal','cue_id':'srt-1','duration':.5} for r in ['heading','first','second','highlight']],'reason':'Question alternatives','visual_objective':'Retain camera and question','confidence':.9}
  payload={'srt':'1\n00:00:00,000 --> 00:00:12,000\nEl consejo necesita tu contexto.\n','decisions':{'main_idea':'Context','discourse':[{'cue_ids':['srt-1'],'idea':'Context'}],'opportunities':[opportunity] if native else [],'captions':{'enabled':captions}},'media':{'path':str(self.source),'sha256':digest(self.source),'duration':12,'fps':30,'captions_burned_in':False},'policies':policies,'catalog':catalog}
  write(self.p/'payload.json',payload)
  js="const fs=require('fs'),c=require('./tools/composition.cjs');const m=c.orchestrate(JSON.parse(fs.readFileSync(process.argv[1],'utf8')));fs.writeFileSync(process.argv[2],JSON.stringify(m));"
  manifest=self.p/'composition.json';subprocess.run(['node','-e',js,str(self.p/'payload.json'),str(manifest)],cwd=ROOT,check=True)
  return manifest
 def test_native_has_readable_content_and_contains_original_overshoot(self):
  from playwright.sync_api import sync_playwright
  manifest=self.plan(native=True);folder=self.p/'compiled';source_hash=digest(self.source);compile_project(manifest,folder)
  with sync_playwright() as pw:
   browser=pw.chromium.launch();page=browser.new_page(viewport={'width':1080,'height':1920});page.goto((folder/'layers/visual-1/index.html').as_uri());page.evaluate('document.fonts.ready')
   for t in [0,.1,.3,2.833333,3,5,7]:
    page.evaluate('t=>renderAt(t)',t);nodes=page.evaluate(MEASURE)
    if t==3:self.assertGreater(len(nodes),0,'A blank board must never pass QA')
    for n in nodes:
     b=n['box'];self.assertGreaterEqual(b['x'],71.5);self.assertGreaterEqual(b['y'],149.5);self.assertLessEqual(b['x']+b['width'],900.5);self.assertLessEqual(b['y']+b['height'],1600.5)
   browser.close()
  self.assertEqual(digest(self.source),source_hash)
 def test_optional_caption_adapter_renders_and_preserves_audio(self):
  manifest=self.plan(captions=True);folder=self.p/'compiled';compile_project(manifest,folder);output=self.p/'captioned.mp4';compose(manifest,folder,output)
  self.assertEqual(audio_hash(self.source),audio_hash(output))
  # Caption region differs from uniform source pixels and includes bright glyphs.
  raw=subprocess.check_output([ffmpeg(),'-v','error','-ss','3','-i',str(output),'-frames:v','1','-vf','crop=828:200:72:1400,format=gray','-f','rawvideo','-'])
  self.assertGreater(max(raw),220);self.assertIn('El consejo necesita tu contexto.',(folder/'captions.ass').read_text(encoding='utf-8'))
 def test_direct_overlay_retains_alpha_and_original_keyframe_seek(self):
  from playwright.sync_api import sync_playwright
  manifest=self.plan(editorial=True);folder=self.p/'compiled';compile_project(manifest,folder,renderer='native')
  with sync_playwright() as pw:
   browser=pw.chromium.launch();page=browser.new_page(viewport={'width':828,'height':240});page.goto((folder/'layers/visual-1/index.html').as_uri());page.evaluate('document.fonts.ready')
   self.assertEqual(page.evaluate('JSON.parse(document.getElementById("motion-spec").textContent).motion_sources.highlight.keyframe'),'hl1')
   page.evaluate('renderAt(3)');first=page.screenshot(omit_background=True);page.evaluate('renderAt(11)');page.evaluate('renderAt(3)');self.assertEqual(first,page.screenshot(omit_background=True));(self.p/'overlay.png').write_bytes(first)
   browser.close()
  alpha=subprocess.check_output([ffmpeg(),'-v','error','-i',str(self.p/'overlay.png'),'-vf','alphaextract','-frames:v','1','-f','rawvideo','-'])
  # The gradient's first sampled pixel can have alpha=1 through antialiasing.
  self.assertLessEqual(min(alpha),2);self.assertEqual(max(alpha),255);self.assertTrue(any(0<v<255 for v in alpha));self.assertIn('window.seek',(folder/'index.html').read_text(encoding='utf-8'))

if __name__=='__main__':unittest.main()
