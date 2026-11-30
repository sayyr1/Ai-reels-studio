import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'apps/eyeline-edit'))
from editorial_variations import catalog,validate

class VariationTests(unittest.TestCase):
    def proposal(self,id='1',variation='type-integrated',graphic='G01'):
        return {'id':id,'graphic':graphic,'variationId':variation,'variationReason':'Mantener cámara con énfasis localizado.'}
    def test_unique_registry(self):
        rows=catalog();self.assertEqual(len(rows),16);self.assertEqual(len({r['id'] for r in rows}),16)
        self.assertTrue(all(r['renderReadiness']=='requires-adapter-check' for r in rows))
    def test_valid_selection(self):
        p=self.proposal();r=validate([p]);self.assertEqual(r['families'],['type']);self.assertFalse(r['selections'][0]['repeated'])
    def test_incompatible_resource_rejected(self):
        with self.assertRaises(ValueError):validate([self.proposal(graphic='G04')])
    def test_repetition_requires_intent(self):
        first,second=self.proposal(),self.proposal('2')
        with self.assertRaises(ValueError):validate([first,second])
        second['reuseReason']='La misma composición permite comparar las dos afirmaciones.'
        self.assertTrue(validate([first,second])['selections'][1]['repeated'])
    def test_no_forced_variety_or_minimum(self):
        self.assertEqual(validate([])['selections'],[])

if __name__=='__main__':unittest.main()
