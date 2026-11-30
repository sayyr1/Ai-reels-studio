import copy
import sys
import unittest
import tempfile
import json
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps/eyeline-edit'))
from editorial_development import validate


class DevelopmentTests(unittest.TestCase):
    def setUp(self):
        self.data = {'discourseBlocks': [{
            'id': 'b', 'cueIds': [1], 'visualDevelopment': {
                'intent': 'Mostrar acumulacion metaforica',
                'approach': 'developed-sequence',
                'referenceTranslation': 'Objeto persistente que se multiplica',
                'states': [
                    {'description': 'Una fruta', 'composition': 'Objeto lateral, cara y subtitulos libres', 'change': 'Establecer unidad', 'cueIds': [1]},
                    {'description': 'Grupo de frutas', 'composition': 'Grupo lateral sobre fondo parcial', 'change': 'Acumular conservando unidad', 'cueIds': [1]},
                ],
                'production': {'status': 'needs-asset', 'nextStep': 'Crear activo de fruta y revisar board'},
            },
        }]}
        self.proposals = [{'blockId': 'b', 'developmentChoice': 'Objeto concreto explica mejor la metafora que otro rotulo',
                           'execution': {'recipeId': None, 'dependencies': ['Falta activo']}}]

    def test_missing_asset_can_be_proposed_without_being_ready(self):
        self.assertFalse(validate(self.data, self.proposals)['artisticQualityApproved'])

    def test_generic_opportunity_record_is_not_enough(self):
        del self.data['discourseBlocks'][0]['visualDevelopment']
        with self.assertRaises(ValueError):
            validate(self.data, self.proposals)

    def test_duplicated_state_is_not_development(self):
        dev = self.data['discourseBlocks'][0]['visualDevelopment']
        dev['states'][1] = copy.deepcopy(dev['states'][0])
        with self.assertRaises(ValueError):
            validate(self.data, self.proposals)

    def test_missing_asset_cannot_be_hidden_behind_recipe(self):
        self.proposals[0]['execution'] = {'recipeId': 'phrase-chain-v1', 'dependencies': []}
        with self.assertRaises(ValueError):
            validate(self.data, self.proposals)

    def test_restrained_camera_is_valid_with_narrative_reason(self):
        dev = self.data['discourseBlocks'][0]['visualDevelopment']
        dev.update(approach='restrained', states=dev['states'][:1])
        with self.assertRaises(ValueError):
            validate(self.data, self.proposals)
        dev['restraintReason'] = 'La expresion comunica el giro sin anticiparlo'
        validate(self.data, self.proposals)

    def test_unrelated_cue_is_rejected(self):
        self.data['discourseBlocks'][0]['visualDevelopment']['states'][0]['cueIds'] = [2]
        with self.assertRaises(ValueError):
            validate(self.data, self.proposals)

    def test_accept_rejects_missing_development_before_saving(self):
        import editorial
        with tempfile.TemporaryDirectory() as folder:
            proj = type('Project', (), {'edit': Path(folder)})()
            request = proj.edit / 'codex-editorial/request.json'
            request.parent.mkdir()
            request.write_text(json.dumps({'signature': 'test', 'developmentContract': {'version': 1}}))
            data = {'version': 3, 'proposals': [], 'cameraOnlyReason': 'Preservar reaccion',
                    'visualObservations': [], 'discourseBlocks': [{'id': 'b', 'cueIds': [1]}]}
            with patch.object(editorial, 'context', return_value=([], 'test')), \
                 patch('editorial_structure.validate', return_value={}), \
                 patch('editorial_structure.validate_exploration'):
                with self.assertRaisesRegex(ValueError, 'Falta desarrollo visual'):
                    editorial.accept(proj, data, 'test')
            self.assertFalse((proj.edit / 'editorial-proposals.json').exists())


if __name__ == '__main__':
    unittest.main()
