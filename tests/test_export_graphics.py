import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'apps/eyeline-edit'))
import export_graphics as E

class ExportGraphicsTests(unittest.TestCase):
    def test_failure_preserves_previous_export(self):
        folder=Path(tempfile.mkdtemp());out=folder/'review.mp4';out.write_bytes(b'previous')
        with patch.object(E.subprocess,'run',side_effect=RuntimeError('encoder failure')):
            with self.assertRaises(RuntimeError):E.compose(folder/'base.mp4',out,[{'type':'video','path':'layer.webm','start':1,'end':2}])
        self.assertEqual(out.read_bytes(),b'previous')
        self.assertEqual(list(folder.glob('.eyeline-graphics-*')),[])
    def test_alpha_timing_and_audio_copy(self):
        folder=Path(tempfile.mkdtemp());out=folder/'review.mp4';commands=[]
        def run(cmd,**kwargs):
            commands.append(cmd)
            if '-filter_complex' in cmd:Path(cmd[-1]).write_bytes(b'composited')
        with patch.object(E.subprocess,'run',side_effect=run):
            E.compose(folder/'base.mp4',out,[{'type':'video','path':'alpha.webm','start':3,'end':5}])
        command=commands[0];graph=command[command.index('-filter_complex')+1]
        self.assertIn('PTS-STARTPTS+3.000000/TB',graph)
        self.assertIn('repeatlast=0',graph)
        self.assertEqual(command[command.index('-c:a')+1],'copy')
        self.assertIn('libvpx-vp9',command)
        self.assertEqual(len(commands),2)
        self.assertEqual(out.read_bytes(),b'composited')

if __name__=='__main__':unittest.main()
