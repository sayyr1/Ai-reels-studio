import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'apps/eyeline-edit'))
from editorial_structure import validate,validate_exploration,coverage_report

class StructureTests(unittest.TestCase):
    def setUp(self):
        self.cues=[{'id':1,'start':0,'end':3},{'id':2,'start':3,'end':7}]
        self.files={'frame.jpg':1.5}
        self.data={'discourseBlocks':[{'id':'b1','cueIds':[1,2],'function':'Comparación','viewerNeed':'Entender diferencia','visualDecision':'Página con gráfico y regreso a cámara'}],
                   'visualObservations':[{'file':'frame.jpg','time':1.5,'observation':'Página puede ocupar lienzo completo; cámara pendiente de revisión.'}]}
        layer={'id':'page','role':'paper','contentSource':'Síntesis de cues 1/2'}
        self.proposals=[{'start':0,'end':7,'cueIds':[1,2],'blockId':'b1','graphic':'G16','referencePattern':'editorial-document','readiness':'needs-adapter',
                         'communicationGoal':'Comparar importes','cameraAlternative':'Mantener explicación oral','selectionReason':'La comparación necesita escala visible','visualEvidence':['frame.jpg'],
                         'stages':[{'start':0,'end':3,'compositionMode':'FULL_SCREEN_BOARD','intent':'Establecer comparación','continuity':'Conservar cifra de la frase anterior','layers':[layer],
                                    'motionEvents':[{'phase':'build','target':'page','anchorCue':1,'behavior':'Construir dos barras','reason':'Comparar en una escala'}]},
                                   {'start':3,'end':7,'compositionMode':'CAMERA_ONLY','intent':'Devolver foco al hablante','continuity':'Retirar página al completar la comparación','layers':[{'id':'camera','role':'camera','contentSource':'Toma original'}],
                                    'motionEvents':[{'phase':'hold','target':'camera','anchorCue':2,'behavior':'Conservar cámara','reason':'Dar espacio al cierre oral'}]}]}]
    def test_document_and_return_are_structurally_valid_not_production_ready(self):
        result=validate(self.data,self.cues,self.proposals,self.files)
        self.assertTrue(result['structureValidated']);self.assertFalse(result['artisticQualityApproved'])
        self.assertEqual(self.proposals[0]['executionStatus'],'needs-composition-review')
    def test_missing_discourse_coverage(self):
        self.data['discourseBlocks'][0]['cueIds']=[1]
        with self.assertRaises(ValueError):validate(self.data,self.cues,self.proposals,self.files)
    def test_unknown_frame_or_wrong_time(self):
        for value in [('invented.jpg',1.5),('frame.jpg',8)]:
            with self.subTest(value=value):
                data=copy.deepcopy(self.data);data['visualObservations'][0].update(file=value[0],time=value[1])
                with self.assertRaises(ValueError):validate(data,self.cues,self.proposals,self.files)
    def test_gap_and_overlap(self):
        for t in [2.5,4]:
            p=copy.deepcopy(self.proposals);p[0]['stages'][1]['start']=t
            with self.assertRaises(ValueError):validate(self.data,self.cues,p,self.files)
    def test_unknown_motion_target(self):
        self.proposals[0]['stages'][0]['motionEvents'][0]['target']='ghost'
        with self.assertRaises(ValueError):validate(self.data,self.cues,self.proposals,self.files)
    def test_visual_exploration_required(self):
        with self.assertRaises(ValueError):validate_exploration(self.data,self.proposals)
        self.data['discourseBlocks'][0]['visualOpportunities']=[{'treatment':'Página con comparación','decision':'selected','reason':'Hace visible la escala'}]
        validate_exploration(self.data,self.proposals)
    def test_camera_only_needs_specific_reason(self):
        block=self.data['discourseBlocks'][0]
        block['visualOpportunities']=[{'treatment':'Diagrama','decision':'deferred','reason':'Faltan datos verificables'}]
        with self.assertRaises(ValueError):validate_exploration(self.data,[])
        block['cameraOnlyReason']='Preservar gesto mientras se verifica la relación propuesta.'
        validate_exploration(self.data,[])
    def test_coverage_counts_only_graphics_and_merges_overlap(self):
        proposals=self.proposals+copy.deepcopy(self.proposals)
        report=coverage_report(self.cues,proposals)
        self.assertEqual(report['graphicSeconds'],3)
        self.assertEqual(report['speechSpanSeconds'],7)

if __name__=='__main__':unittest.main()
