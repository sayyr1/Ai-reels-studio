import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'apps/eyeline-edit'))
import editorial as E

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.project=type('Project',(),{})();self.project.edit=Path(tempfile.mkdtemp());self.folder=self.project.edit/'codex-editorial';self.folder.mkdir()
        self.context=patch.object(E,'context',return_value=([], 'current'));self.context.start();self.addCleanup(self.context.stop)
    def state(self):return E.workflow(self.project)
    def save(self,where,data):E.P.write_json(where,data)
    def proposals(self,statuses):
        self.save(self.project.edit/'editorial-proposals.json',{'signature':'current','proposals':[{'id':str(i),'status':s} for i,s in enumerate(statuses)]})
    def test_prepare_wait_load(self):
        self.assertTrue(self.state()['actions']['prepare'])
        self.save(self.folder/'request.json',{'signature':'current'})
        self.assertEqual(self.state()['step'],'waiting-codex');self.assertFalse(any(self.state()['actions'].values()))
        self.save(self.folder/'response.json',{'signature':'current'})
        self.assertTrue(self.state()['actions']['load']);self.assertFalse(self.state()['actions']['prepare'])
    def test_pending_then_decisions(self):
        self.proposals(['approved','pending']);self.assertFalse(self.state()['actions']['work']);self.assertTrue(self.state()['actions']['approveAll'])
        self.proposals(['approved','rejected']);self.assertTrue(self.state()['actions']['work'])
    def test_prepared_and_rendered(self):
        self.proposals(['approved']);self.save(self.folder/'work-request.json',{'signature':'current','approvedProposals':[{'id':'0'}]})
        self.assertEqual(self.state()['step'],'work-prepared');self.assertFalse(any(self.state()['actions'].values()))
        with patch.object(E,'rendered_layers',return_value={'status':'ready','layers':[{'proposalId':'0'}]}):self.assertEqual(self.state()['step'],'rendered')
    def test_stale_result_does_not_enable_old_steps(self):
        self.save(self.project.edit/'editorial-proposals.json',{'signature':'old','proposals':[{'status':'approved'}]})
        self.assertTrue(self.state()['actions']['prepare']);self.assertFalse(self.state()['actions']['work'])
    def test_reject_all_finishes_without_work(self):
        self.proposals(['rejected']);self.assertEqual(self.state()['step'],'rejected');self.assertFalse(self.state()['actions']['work'])
    def test_missing_subtitles(self):
        with patch.object(E,'context',side_effect=ValueError('missing')):
            self.assertEqual(self.state()['step'],'subtitles');self.assertFalse(any(self.state()['actions'].values()))

if __name__=='__main__':unittest.main()
