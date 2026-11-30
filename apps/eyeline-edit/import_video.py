"""Create an editable single-take project from a browser-uploaded video."""
from pathlib import Path
import json, subprocess
import soundfile as sf
import project as P

def prepare(folder, source):
    take = folder / 'takes' / 'Take 01'
    take.mkdir(parents=True)
    edit = folder / 'edit'
    (edit / 'proxies').mkdir(parents=True)
    subprocess.run([P.ffmpeg(), '-v', 'error', '-i', str(source), '-map', '0:a:0',
                    '-ac', '1', '-ar', '48000', '-c:a', 'pcm_s16le', str(take/'audio.wav')], check=True)
    duration = sf.info(str(take/'audio.wav')).duration
    subprocess.run([P.ffmpeg(), '-v', 'error', '-i', str(source), '-map', '0:v:0', '-map', '0:a:0',
                    '-vf', 'scale=960:960:force_original_aspect_ratio=decrease', '-c:v', 'libx264',
                    '-preset', 'ultrafast', '-crf', '24', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
                    str(edit/'proxies/take01.mp4')], check=True)
    P.write_json(take/'take.json', {'take': {'number':1, 'duration':duration, 'audio':'audio.wav'}, 'words':[], 'attempts':[]})
    P.write_json(folder/'project.json', {'name':source.stem})
    P.write_json(edit/'footage.json', {'clips':[{'name':source.name,'size':source.stat().st_size,'duration':duration}]})
    (edit/'sync').mkdir()
    P.write_json(edit/'sync/take01.json', {'cam':source.name,'offset':{'a':0,'b':0},'maps':[]})
    proj = P.Project(folder)
    plan = proj.save_plan([{'take':'take01','cam':source.name,'cutIn':0,'cutOut':duration,'camOffset':0,'text':'','chapter':''}])
    P.write_json(edit/'plan.original.json', plan)
    proj.relink(source.parent)
    return proj
