'use strict';
// Spatial contract shared by the editorial adapter, compiler and review tools.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {validateParameters} = require('./plan_editorial.cjs');
const EXPLAINERS = require('../compositions/editorial/reference-resources.json');
const MODES = ['CAMERA_ONLY','GRAPHIC_OVERLAY','LOWER_THIRD','UPPER_THIRD','SIDE_PANEL','FULL_SCREEN_BOARD','CAMERA_PICTURE_IN_PICTURE','BOARD_WITH_CAMERA_FOREGROUND','SPLIT_SCREEN','STACKED_COMPOSITION'];
const box = (x,y,width,height) => ({x,y,width,height});
const SAFE = box(72,150,828,1450);
const FULL = box(0,0,1080,1920);
const PRESETS = {
 CAMERA_ONLY:{graphic:null,camera:FULL},
 GRAPHIC_OVERLAY:{graphic:box(72,1150,828,420),camera:FULL},
 LOWER_THIRD:{graphic:box(72,1160,828,440),camera:FULL},
 UPPER_THIRD:{graphic:box(72,150,828,440),camera:FULL},
 SIDE_PANEL:{graphic:box(540,150,360,1450),camera:box(72,150,440,1450)},
 FULL_SCREEN_BOARD:{graphic:FULL,camera:null},
 CAMERA_PICTURE_IN_PICTURE:{graphic:box(72,150,828,500),camera:box(250,700,500,890)},
 BOARD_WITH_CAMERA_FOREGROUND:{graphic:box(72,150,828,500),camera:box(126,700,720,900)},
 SPLIT_SCREEN:{graphic:box(506,150,394,1450),camera:box(72,150,394,1450)},
 STACKED_COMPOSITION:{graphic:box(72,1150,828,450),camera:box(72,150,828,940)}
};
const sha = value => crypto.createHash('sha256').update(value).digest('hex');
const overlaps = (a,b) => a&&b&&a.x < b.x+b.width&&a.x+a.width>b.x&&a.y<b.y+b.height&&a.y+a.height>b.y;
function parseSrt(text) {
 const cues = []; let previous=0;
 const seconds=s=>{const m=s.match(/^(\d{2,}):(\d{2}):(\d{2})[,.](\d{3})$/);if(!m||+m[2]>59||+m[3]>59)throw Error('Invalid SRT timestamp: '+s);return +m[1]*3600 + +m[2]*60 + +m[3] + +m[4]/1000;};
 for(const block of text.replace(/^\uFEFF/,'').replace(/\r/g,'').trim().split(/\n\s*\n/)) {
  const lines=block.split('\n'); const timing=lines.findIndex(l=>l.includes('-->'));
  if(timing<0)throw Error('SRT block without timestamp');
  const m=lines[timing].match(/^(\S+)\s+-->\s+(\S+)/);if(!m)throw Error('Invalid SRT range');
  const start=seconds(m[1]),end=seconds(m[2]),copy=lines.slice(timing+1).join('\n');
  if(start<previous-1e-7||end<=start||!copy.trim())throw Error('Overlapping or empty SRT cue');
  previous=end;cues.push({id:'srt-'+(timing?lines[0]:cues.length+1),start,end,text:copy});
 }
 if(!cues.length||new Set(cues.map(c=>c.id)).size!==cues.length)throw Error('Empty or duplicate SRT');return cues;
}
function finite(n){return typeof n==='number'&&Number.isFinite(n);}
function validBox(b,canvas=FULL){return b&&['x','y','width','height'].every(k=>finite(b[k]))&&b.width>0&&b.height>0&&b.x>=canvas.x&&b.y>=canvas.y&&b.x+b.width<=canvas.x+canvas.width+1e-6&&b.y+b.height<=canvas.y+canvas.height+1e-6;}
function resolveSpatial(decision, policies) {
 if(!MODES.includes(decision.composition_mode))throw Error('Unknown composition mode');
 const mode=decision.composition_mode, preset=PRESETS[mode];
 const graphic=decision.graphic_box||preset.graphic,camera=decision.camera_position||preset.camera;
 if(graphic&&!validBox(graphic)||camera&&!validBox(camera))throw Error('Composition outside canvas');
 const crop=decision.camera_crop||{fit:'contain',position:[.5,.5],source_rect:null};
 if(!['contain','cover'].includes(crop.fit)||!Array.isArray(crop.position)||crop.position.length!==2||crop.position.some(n=>!finite(n)||n<0||n>1))throw Error('Invalid camera crop');
 if(crop.source_rect){const r=crop.source_rect;if(!validBox(r,box(0,0,1,1))||!crop.manual_review)throw Error('Source crop requires a reviewed normalized rectangle');}
 const protection=decision.face_protection||{method:'separate-regions',detected:false,regions:[]};
 if(!['separate-regions','manual','detected','camera-hidden'].includes(protection.method))throw Error('Unknown face protection method');
 const cameraForeground=['CAMERA_PICTURE_IN_PICTURE','BOARD_WITH_CAMERA_FOREGROUND'].includes(mode)&&(decision.camera_z_index??20)>(decision.z_index??10);
 if(camera&&graphic&&overlaps(camera,graphic)&&!cameraForeground) {
  // Never guess face coordinates: overlays require evidence covering their entire interval.
  if(!['manual','detected'].includes(protection.method)||!Array.isArray(protection.regions)||!protection.regions.length||protection.reviewed_entire_interval!==true)throw Error('Overlay requires verified face regions for the entire interval; use separate regions');
  for(const region of protection.regions)if(!validBox(region)||overlaps(region,graphic))throw Error('Graphic obstructs protected face region');
 }
 if(camera&&policies.composition.requireContainWithoutReviewedCrop&&crop.fit==='cover'&&!crop.manual_review)throw Error('Cover crop needs manual review; fallback is contain');
 return {graphic,camera,crop,protection};
}
function validateManifest(m,catalog) {
 if(m.version!==2||m.width!==1080||m.height!==1920||!finite(m.duration)||m.duration<=0||!finite(Number(m.fps))||Number(m.fps)<=0||Number(m.fps)>120)throw Error('Invalid composition envelope');
 if(m.audio?.policy!=='copy-source-stream'||m.source_segments?.length!==1||m.source_segments[0].source_in!==0||m.source_segments[0].source_out!==m.duration)throw Error('Source montage/audio must remain complete');
 if(m.captions?.enabled&&(!Array.isArray(m.captions.cues)||m.captions.source_burned_in!==false))throw Error('Captions require exact cues and confirmation source has no baked captions');
 const ids=new Set();let end=0;
 for(const e of m.events){
  if(typeof e.id!=='string'||!/^[a-zA-Z][a-zA-Z0-9_-]{0,79}$/.test(e.id)||ids.has(e.id)||!MODES.includes(e.composition_mode)||!finite(e.start_time)||!finite(e.end_time)||e.start_time<0||e.end_time<=e.start_time||e.end_time>m.duration)throw Error('Invalid event interval/id');ids.add(e.id);
  if(!['cut','fade'].includes(e.transition?.type)||!finite(e.transition.duration)||e.transition.duration<0||e.transition.duration>(e.end_time-e.start_time)/2||(e.transition.type==='cut'&&e.transition.duration!==0))throw Error('Unsupported transition');
  if(!['none','native','fade'].includes(e.entrance_animation)||!['none','native','fade'].includes(e.exit_animation))throw Error('Unsupported animation');
  if(e.anchor!=='top-left'||![e.width,e.height,e.scale,e.opacity,e.z_index].every(finite)||e.opacity<0||e.opacity>1||e.scale<=0)throw Error('Invalid layer geometry');
  if(e.board_id){
   if(!validBox(box(e.position.x,e.position.y,e.width*e.scale,e.height*e.scale)))throw Error('Scaled layer outside canvas');
   if(e.variant==='sirio-editorial'){
    const resource=EXPLAINERS.resources.find(r=>r.id===e.board_id);
    if(!resource||e.width!==resource.width||e.height!==resource.height)throw Error('Unknown editorial resource or incompatible geometry');
    const p=e.data_bindings,count={funding:2,flow:3,contrast:2,emphasis:1,paper:3}[resource.kind];
    if(Object.keys(p).some(k=>!resource.bindings.includes(k))||typeof p.heading!=='string'||p.heading.length>90||!Array.isArray(p.items)||p.items.length!==count||p.items.some(s=>typeof s!=='string'||s.length>52)||resource.kind==='paper'&&(typeof p.lead!=='string'||typeof p.note!=='string'))throw Error('Invalid editorial bindings');
    if(!Array.isArray(e.motion_events)||!e.motion_events.length)throw Error('Missing cue-bound motion');
    for(const motion of e.motion_events){
     const cue=e.source_cues.find(c=>c.id===motion.cue_id);
     if(!resource.roles.includes(motion.role)||!EXPLAINERS.motion_sources[motion.profile]||!cue||!finite(motion.at)||motion.at<0||motion.at>=e.end_time-e.start_time||!finite(motion.duration)||motion.duration<=0||motion.duration>1.5||Math.abs(motion.at-Math.max(0,cue.start-e.start_time))>1e-6)throw Error('Invalid motion role/profile/cue anchor');
    }
   } else if(e.variant==='compact-sirio'){
   const keys=Object.keys(e.data_bindings);if(e.board_id!=='P197MaskReveal'||keys.some(k=>!['heading','phrases','note'].includes(k))||typeof e.data_bindings.heading!=='string'||!Array.isArray(e.data_bindings.phrases)||e.data_bindings.phrases.length<1||e.data_bindings.phrases.length>4||e.data_bindings.phrases.some(s=>typeof s!=='string'||s.length>52)||typeof e.data_bindings.note!=='string')throw Error('Invalid compact bindings');
   } else {const b=catalog.boards.find(b=>b.id===e.board_id);if(!b)throw Error('Unknown board ID');if(e.width!==1080||e.height!==1920)throw Error('Native V3 canvas requires full dimensions; choose a compact variant for partial regions');validateParameters(b,e.data_bindings);if(e.end_time-e.start_time+1e-6<b.duration)throw Error('Native motion window too short');}
  } else if(e.composition_mode!=='CAMERA_ONLY')throw Error('Visual mode without a board');
  resolveSpatial({...e,graphic_box:e.board_id?box(e.position.x,e.position.y,e.width*e.scale,e.height*e.scale):null},m.policies);
  if(!e.editorial_reason||!e.source_cues.length)throw Error('Missing narration evidence');
 }
 for(const p of m.coverage){if(Math.abs(p.start-end)>1e-6||p.end<=p.start)throw Error('Timeline gap or overlapping passages');end=p.end;}if(Math.abs(end-m.duration)>1e-6)throw Error('Incomplete coverage');
 return m;
}
function orchestrate({srt,decisions,media,policies,catalog,provenance={}}) {
 const cues=parseSrt(srt),duration=media.duration;
 if(decisions.captions?.enabled&&media.captions_burned_in!==false)throw Error('Do not duplicate captions: source must explicitly have no baked captions');
 const captions=decisions.captions?.enabled?{enabled:true,source_burned_in:false,cues,policy:'exact-srt-copy'}:{enabled:false,reason:'Keep supplied source captions; no new caption track requested'};
 if(cues.at(-1).end>duration+.05)throw Error('SRT extends beyond source');
 for(const key of ['editorial','composition','board_design','motion','visual_qa'])if(!policies[key]||!policies[key].rules?.length)throw Error('Missing policy '+key);
 if(!decisions.main_idea||!Array.isArray(decisions.discourse)||!Array.isArray(decisions.opportunities))throw Error('Semantic analysis is required; request it rather than claiming regex understands discourse');
 const evidence=ids=>ids.map(id=>{const c=cues.find(c=>c.id===id);if(!c)throw Error('Unknown evidence cue '+id);return structuredClone(c);});
 const discourse=decisions.discourse.map(d=>({...d,source_cues:evidence(d.cue_ids)}));
 const covered=new Set(discourse.flatMap(d=>d.cue_ids));if(cues.some(c=>!covered.has(c.id)))throw Error('Discourse analysis must cover the complete SRT');
 const events=[];const opportunities=[];
 for(const [i,d] of decisions.opportunities.entries()){
  const source_cues=evidence(d.cue_ids);if(!d.reason||!d.visual_objective||!finite(d.confidence)||d.confidence<0||d.confidence>1)throw Error('Opportunity lacks editorial reasoning/confidence');
  const opportunity={...d,source_cues,narration:source_cues.map(c=>c.text).join('\n')};opportunities.push(opportunity);
  if(d.composition_mode==='CAMERA_ONLY')continue;
  const {graphic,camera,crop,protection}=resolveSpatial(d,policies);
  const start=d.start_time??source_cues[0].start,end=d.end_time??source_cues.at(-1).end;
  if(!source_cues.some(c=>c.start<end&&c.end>start))throw Error('Visual does not overlap evidence');
  const b=d.variant==='sirio-editorial'?EXPLAINERS.resources.find(b=>b.id===d.board_id):catalog.boards.find(b=>b.id===d.board_id);if(!b)throw Error('Unknown board '+d.board_id);
  const parameters=['compact-sirio','sirio-editorial'].includes(d.variant)?d.data_bindings:{...Object.fromEntries(b.parameters.map(p=>[p.id,structuredClone(p.default)])),...d.data_bindings};
  events.push({id:d.id||'visual-'+(i+1),composition_mode:d.composition_mode,board_id:d.board_id,variant:d.variant||'native',style_id:catalog.defaultStyleId,start_time:start,end_time:end,position:{x:graphic.x,y:graphic.y},anchor:'top-left',width:graphic.width,height:graphic.height,scale:d.scale??1,opacity:d.opacity??1,z_index:d.z_index??10,camera_z_index:d.camera_z_index??(['CAMERA_PICTURE_IN_PICTURE','BOARD_WITH_CAMERA_FOREGROUND'].includes(d.composition_mode)?20:2),camera_visible:!!camera,camera_crop:crop,camera_position:camera,face_protection:camera?protection:{method:'camera-hidden',detected:false,regions:[]},entrance_animation:d.entrance_animation||'native',exit_animation:d.exit_animation||'native',transition:d.transition||{type:'cut',duration:0},subtitle_policy:'source-burned-in-only',data_bindings:parameters,editorial_reason:d.reason,visual_objective:d.visual_objective,required_elements:d.required_elements||['editorial type'],confidence:d.confidence,source_cues,narration:opportunity.narration,evidence_status:d.evidence_status||'CONCEPTUAL',review_status:'INTERNAL_TEST_CANDIDATE'});
  if(d.variant==='sirio-editorial'){
   events.at(-1).motion_events=(d.motion_events||[]).map(m=>{const cue=source_cues.find(c=>c.id===m.cue_id);if(!cue)throw Error('Motion has no supporting source cue');return {...m,at:Math.max(0,cue.start-start),timing_basis:'supplied-SRT-cue-boundary; not word alignment'};});
   events.at(-1).focus_at=d.focus_at??3;
  }
 }
 events.sort((a,b)=>a.start_time-b.start_time||a.z_index-b.z_index);
 // Graphic layers may overlap; independent camera transformations must agree.
 for(let i=0;i<events.length;i++)for(let j=i+1;j<events.length;j++)if(events[i].start_time<events[j].end_time&&events[j].start_time<events[i].end_time&&JSON.stringify([events[i].camera_position,events[i].camera_visible,events[i].camera_crop])!==JSON.stringify([events[j].camera_position,events[j].camera_visible,events[j].camera_crop]))throw Error('Conflicting simultaneous camera compositions');
 const bounds=[...new Set([0,duration,...events.flatMap(e=>[e.start_time,e.end_time])])].sort((a,b)=>a-b);
 const coverage=bounds.slice(0,-1).map((start,i)=>({start,end:bounds[i+1],event_ids:events.filter(e=>e.start_time<=start&&e.end_time>start).map(e=>e.id),composition_mode:events.find(e=>e.start_time<=start&&e.end_time>start)?.composition_mode||'CAMERA_ONLY'}));
 return validateManifest({version:2,status:'INTERNAL_TEST_CANDIDATE',width:1080,height:1920,fps:String(media.fps),duration,safe_area:SAFE,source:media.path,source_sha256:media.sha256,source_canvas:{width:media.width||1080,height:media.height||1920},source_segments:[{take:'input',source_in:0,source_out:duration,output_in:0,speed:1}],audio:{policy:'copy-source-stream',processing:[]},captions,main_idea:decisions.main_idea,supporting_arguments:decisions.supporting_arguments,discourse,opportunities,events,coverage,policies,provenance,approval:{development:true,internal_test_render:true,cut:false,boards:false,final:false,publication:false},limitations:['Semantic choices supplied by a bounded editorial pass; scripts validate and compile, no hidden model or regex comprehension claim.','SRT cue timing is not word alignment.','No face detector installed: disjoint camera/graphic regions or reviewed manual coordinates.','Source recognition uncertainties remain flagged; no speech or numbers repaired.']},catalog);
}
function main(){const [srtFile,decisionFile,mediaFile,policyFile,out]=process.argv.slice(2);if(!out)throw Error('Usage: node tools/composition.cjs INPUT.srt DECISIONS.json MEDIA.json POLICIES.json OUTPUT.json');if(fs.existsSync(out))throw Error('Refusing overwrite');const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));const catalog=read(path.resolve(__dirname,'../reels-educativo/catalog.json'));const m=orchestrate({srt:fs.readFileSync(srtFile,'utf8'),decisions:read(decisionFile),media:read(mediaFile),policies:read(policyFile),catalog,provenance:Object.fromEntries([srtFile,decisionFile,mediaFile,policyFile].map(p=>[path.resolve(p),sha(fs.readFileSync(p))]))});fs.mkdirSync(path.dirname(out),{recursive:true});fs.writeFileSync(out,JSON.stringify(m,null,2)+'\n',{flag:'wx'});console.log(JSON.stringify({manifest:out,events:m.events.length,modes:[...new Set(m.coverage.map(p=>p.composition_mode))]}));}
if(require.main===module)try{main();}catch(e){console.error(e.message);process.exitCode=1;}
module.exports={MODES,PRESETS,SAFE,parseSrt,resolveSpatial,validateManifest,orchestrate,sha};
