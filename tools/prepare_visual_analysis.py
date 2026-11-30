"""Prepare local visual evidence, without AI calls or video exports.

Usage: python tools/prepare_visual_analysis.py --video clip.mp4 --srt clip.srt --out .local/evidence
Requires imageio-ffmpeg (already used by Eyeline).
"""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
import imageio_ffmpeg

def cues_from(path):
    rows=[]
    def seconds(value):
        h,m,s=value.replace(',','.').split(':');return int(h)*3600+int(m)*60+float(s)
    for block in re.split(r'\n\s*\n',path.read_text(encoding='utf-8-sig').strip().replace('\r\n','\n')):
        lines=block.splitlines()
        if len(lines)<3 or ' --> ' not in lines[1]:raise ValueError('SRT inválido')
        a,b=lines[1].split(' --> ');start,end=seconds(a),seconds(b)
        if end<=start:raise ValueError('Intervalo SRT inválido')
        rows.append({'id':len(rows)+1,'start':start,'end':end,'text':' '.join(lines[2:])})
    return rows

def prepare(video,srt,out,max_frames=10,interval=3.0):
    video=video.resolve();srt=srt.resolve();out=out.resolve()
    if out.exists() and any(out.iterdir()):raise ValueError('El destino debe estar vacío para conservar revisiones anteriores.')
    out.mkdir(parents=True,exist_ok=True)
    ff=imageio_ffmpeg.get_ffmpeg_exe();cues=cues_from(srt)
    # Probe by reading the container; no inference or model dependencies.
    probe=subprocess.run([ff,'-hide_banner','-i',str(video)],capture_output=True,text=True,encoding='utf-8',errors='replace')
    match=re.search(r'Duration: (\d+):(\d+):(\d+\.\d+)',probe.stderr)
    if not match:raise ValueError('No se pudo leer duración del video.')
    h,m,s=map(float,match.groups());duration=h*3600+m*60+s
    # Scene detector is pixel-difference based; the regular grid catches gestures
    # in fixed shots, which a scene detector alone would miss.
    scan=subprocess.run([ff,'-hide_banner','-i',str(video),'-an','-vf',"scale=160:-2,select='gt(scene,0.30)',showinfo",'-f','null','-'],capture_output=True,text=True,encoding='utf-8',errors='replace',check=True)
    scenes=[float(t) for t in re.findall(r'pts_time:([0-9.]+)',scan.stderr)]
    candidates={.1:max(1,0)}
    for t in scenes:candidates[round(min(t+.12,duration-.05),3)]=3
    t=interval/2
    while t<duration:candidates.setdefault(round(t,3),1);t+=interval
    # Midpoints provide transcript coverage without assuming word timestamps.
    for c in cues:
        t=min((c['start']+c['end'])/2,duration-.05)
        if t>=0:candidates.setdefault(round(t,3),2)
    signatures=[];selected=[];rejected=[]
    for t,priority in sorted(candidates.items(),key=lambda item:(-item[1],item[0])):
        if not 0<=t<duration:continue
        if any(abs(t-r['time'])<.65 for r in selected):continue
        raw=subprocess.check_output([ff,'-v','error','-ss',str(t),'-i',str(video),'-frames:v','1','-vf','scale=32:18,format=gray','-f','rawvideo','-'])
        if len(raw)!=576:continue
        distance=min((sum(abs(a-b) for a,b in zip(raw,old))/576 for old in signatures),default=255)
        if distance<4.0:
            rejected.append({'time':t,'reason':'near_duplicate','meanPixelDistance':round(distance,2)});continue
        signatures.append(raw);selected.append({'time':t,'selection':'scene' if priority==3 else 'cue_midpoint' if priority==2 else 'regular_sample','meanPixelDistance':round(distance,2)})
        if len(selected)>=max_frames:break
    selected.sort(key=lambda r:r['time'])
    for i,row in enumerate(selected,1):
        row['file']=f'frame-{i:02d}.jpg';row['index']=i
        row['cues']=[c for c in cues if c['start']<=row['time']<=c['end']]
        subprocess.run([ff,'-v','error','-ss',str(row['time']),'-i',str(video),'-frames:v','1','-vf','scale=480:480:force_original_aspect_ratio=decrease,pad=480:480:(ow-iw)/2:(oh-ih)/2:black','-q:v','3',str(out/row['file'])],check=True)
    if not selected:raise ValueError('No se extrajeron imágenes.')
    subprocess.run([ff,'-v','error','-i',str(out/'frame-%02d.jpg'),'-vf',f'tile=4x{(len(selected)+3)//4}:padding=8:margin=8:color=black','-frames:v','1',str(out/'contact.jpg')],check=True)
    report={'version':1,'video':str(video),'sourceBytes':video.stat().st_size,'srt':str(srt),'srtSHA256':hashlib.sha256(srt.read_bytes()).hexdigest(),'duration':duration,'frames':selected,'duplicatesRejected':rejected,'sceneChanges':scenes,'aiCalls':0,'policy':'Local pixel/scene sampling. No semantic inference, face detection, word alignment or editorial approval. A fixed frame budget can omit meaningful gestures. Reading order: left to right, top to bottom.'}
    (out/'analysis-input.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    html=['<!doctype html><meta charset="utf-8"><title>Evidencia visual local</title><style>body{background:#17191c;color:#eee;font:16px Arial;margin:24px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:20px}img{width:100%}article{background:#24272c;padding:12px}p{white-space:pre-wrap}</style><h1>Evidencia visual · sin llamadas de IA</h1><p>Muestreo automático. No sustituye la revisión del movimiento completo.</p><main>']
    import html as escaping
    for row in selected:
        text=' '.join(c['text'] for c in row['cues']) or '(Sin cue activo)'
        html.append(f'<article><h2>{row["index"]:02d} · {row["time"]:.3f} s</h2><img src="{row["file"]}" alt="Fotograma fuente"><p>{escaping.escape(text)}</p></article>')
    (out/'index.html').write_text('\n'.join(html)+ '</main>',encoding='utf-8')
    return {'folder':str(out),'frames':len(selected),'duplicatesRejected':len(rejected),'aiCalls':0}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video',required=True,type=Path);parser.add_argument('--srt',required=True,type=Path);parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--max-frames',type=int,default=10);parser.add_argument('--interval',type=float,default=3)
    a=parser.parse_args()
    if not 1<=a.max_frames<=40 or a.interval<.5:parser.error('Usa 1–40 frames e intervalo >= 0.5 s.')
    print(json.dumps(prepare(a.video,a.srt,a.out,a.max_frames,a.interval),ensure_ascii=False))
