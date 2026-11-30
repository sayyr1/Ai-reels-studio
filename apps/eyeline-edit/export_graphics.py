"""Composite validated timeline graphics onto a camera export; copy its audio."""
from pathlib import Path
import os,subprocess,tempfile
import project as P

def compose(base, output, layers):
    base,output=Path(base),Path(output)
    if not layers:raise ValueError('No graphics to composite')
    output.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.eyeline-graphics-',suffix='.mp4',dir=output.parent);os.close(fd)
    temporary=Path(name)
    cmd=[P.ffmpeg(),'-hide_banner','-loglevel','error','-y','-i',str(base)]
    for layer in layers:
        if layer['type']=='video':cmd+=['-c:v','libvpx-vp9','-i',layer['path']]
        else:cmd+=['-loop','1','-i',layer['path']]
    filters=['[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,setsar=1[base]']
    previous='base'
    for i,layer in enumerate(layers,1):
        start,end=layer['start'],layer['end']
        filters.append(f'[{i}:v]scale=1080:1920,format=rgba,trim=duration={end-start:.6f},setpts=PTS-STARTPTS+{start:.6f}/TB[layer{i}]')
        filters.append(f'[{previous}][layer{i}]overlay=0:0:eof_action=pass:repeatlast=0:enable=\'gte(t,{start:.6f})*lt(t,{end:.6f})\'[out{i}]')
        previous=f'out{i}'
    cmd+=['-filter_complex',';'.join(filters),'-map',f'[{previous}]','-map','0:a?',
          '-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(temporary)]
    try:
        print(f'Compositing {len(layers)} graphic layers...',flush=True)
        subprocess.run(cmd,check=True)
        subprocess.run([P.ffmpeg(),'-v','error','-i',str(temporary),'-f','null','-'],check=True)
        os.replace(temporary,output)
        print('Graphics integrated -> '+str(output),flush=True)
    finally:
        temporary.unlink(missing_ok=True)
