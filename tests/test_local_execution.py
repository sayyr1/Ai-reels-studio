import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'apps/eyeline-edit'))
import local_execution as L

class LocalExecutionTests(unittest.TestCase):
 def proposal(self):
  return {'id':'1','graphic':'G01','variationId':'type-margin','placement':'lower','parameters':{'headline':'Una idea','support':'Contexto'},'stages':[{'compositionMode':'LOWER_THIRD'}],
          'execution':{'recipeId':'margin-title-v1','dependencies':[],'compositionReviewed':True,'background':{'mode':'lower','opacity':.65}}}
 def test_recipe_and_background(self):
  p=self.proposal();self.assertIsNone(L.classify(p))
  for mode in ['none','local','lower','left','veil']:
   p['execution']['background']['mode']=mode;self.assertIsNone(L.classify(p))
  p['execution']['background']['opacity']=2;self.assertIsNotNone(L.classify(p))
 def test_missing_dependencies_and_unsupported(self):
  p=self.proposal();p['execution']['dependencies']=['Fuente limpia'];self.assertIsNotNone(L.classify(p))
  p.pop('execution');self.assertIsNotNone(L.classify(p))
 def test_no_silent_layout_fallback(self):
  p=self.proposal();p['placement']='full';self.assertIsNotNone(L.classify(p))
  p=self.proposal();p['parameters']['headline']='x'*80;self.assertIsNotNone(L.classify(p))
 def test_worker_returns_only_exceptions_without_render(self):
  proj=type('Proj',(),{})();proj.path=Path(tempfile.mkdtemp());proj.edit=proj.path/'edit';folder=proj.edit/'codex-editorial';folder.mkdir(parents=True)
  p=self.proposal();p.pop('execution');work={'signature':'s','approvedProposals':[p]}
  with patch('editorial.rendered_layers',return_value={'layers':[]}),patch.object(L.subprocess,'run') as run:
   L._run(proj,work);run.assert_not_called()
  state=L.status(proj);self.assertEqual(state['status'],'exceptions');self.assertEqual(state['modelCalls'],0);self.assertEqual(state['exceptions'][0]['proposalId'],'1')
 def test_existing_layers_are_reused_without_render(self):
  proj=type('Proj',(),{})();proj.path=Path(tempfile.mkdtemp());proj.edit=proj.path/'edit';(proj.edit/'codex-editorial').mkdir(parents=True)
  with patch('editorial.rendered_layers',return_value={'layers':[{'proposalId':'1'}]}),patch.object(L.subprocess,'run') as run:
   L._run(proj,{'signature':'s','approvedProposals':[self.proposal()]});run.assert_not_called()
  self.assertEqual(L.status(proj)['reused'],['1'])

if __name__=='__main__':unittest.main()
