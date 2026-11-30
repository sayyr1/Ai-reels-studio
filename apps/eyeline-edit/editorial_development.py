"""Validate decision evidence, never an aesthetic score or an effect quota."""
from editorial_structure import require_text


def contract():
    return {
        'version': 1,
        'instructions': 'docs/editorial-development.md',
        'principle': 'Develop the strongest relevant visual idea before checking recipe availability. Do not equate extra text, capsules or fades with visual development.',
        'blockFields': {'visualDevelopment': {
            'intent': 'Narrative benefit beyond repeating captions',
            'approach': 'developed-sequence | restrained',
            'referenceTranslation': 'Specific composition/mechanic from reference, adapted to this content',
            'states': [{'description': 'Visible state', 'composition': 'Hierarchy, camera, background and protected caption/gesture region', 'change': 'What changes or deliberately stays still', 'cueIds': [1]}],
            'restraintReason': 'Required for restrained approach; narrative reason, not adapter convenience',
            'production': {'status': 'ready | needs-asset | needs-adapter | needs-review', 'nextStep': 'Concrete reusable capability, asset or review needed'}
        }},
        'proposalFields': {'developmentChoice': 'Why this selected treatment beats the developed alternative; explain any simplification'},
        'review': 'Owner reviews boards before motion. Missing capability is an exception, not permission to replace the idea with generic text.',
    }


def validate(data, proposals):
    blocks = {b['id']: b for b in data['discourseBlocks']}
    for block in blocks.values():
        dev = block.get('visualDevelopment')
        if not isinstance(dev, dict):
            raise ValueError('Falta desarrollo visual en bloque ' + block['id'])
        for key in ('intent', 'referenceTranslation'):
            require_text(dev.get(key), 'visualDevelopment.' + key)
        approach = dev.get('approach')
        if approach not in ('developed-sequence', 'restrained'):
            raise ValueError('Enfoque de desarrollo visual invalido.')
        if approach == 'restrained':
            require_text(dev.get('restraintReason'), 'motivo narrativo de contencion')
        states = dev.get('states')
        if not isinstance(states, list) or not states:
            raise ValueError('Faltan estados visibles del board.')
        if approach == 'developed-sequence' and len(states) < 2:
            raise ValueError('Una secuencia desarrollada necesita estados comparables.')
        for state in states:
            if not isinstance(state, dict):
                raise ValueError('Estado de board invalido.')
            for key in ('description', 'composition', 'change'):
                require_text(state.get(key), 'estado.' + key)
            ids = state.get('cueIds')
            if not isinstance(ids, list) or not ids or any(type(n) != int or n not in block['cueIds'] for n in ids):
                raise ValueError('Estado sin anclaje al bloque.')
        if approach == 'developed-sequence' and len({s['description'].strip().casefold() for s in states}) < 2:
            raise ValueError('Estados duplicados no documentan desarrollo.')
        production = dev.get('production')
        if not isinstance(production, dict) or production.get('status') not in ('ready', 'needs-asset', 'needs-adapter', 'needs-review'):
            raise ValueError('Falta disponibilidad real del desarrollo visual.')
        require_text(production.get('nextStep'), 'siguiente paso de produccion')
    for proposal in proposals:
        require_text(proposal.get('developmentChoice'), 'comparacion con desarrollo visual')
        production = blocks[proposal['blockId']]['visualDevelopment']['production']
        execution = proposal.get('execution') or {}
        if production['status'] != 'ready' and execution.get('recipeId') and execution.get('dependencies') == []:
            raise ValueError('Desarrollo pendiente no puede declararse ejecutable sin dependencias.')
    return {'version': 1, 'validated': True, 'artisticQualityApproved': False}
