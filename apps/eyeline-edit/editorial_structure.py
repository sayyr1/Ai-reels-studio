"""Reference grammar and structural validation, not an automatic creative selector."""
import math

PATTERNS=[
 {'id':'integrated-thesis','purpose':'Presentar tesis conservando conexión con el hablante','resources':['G01','G15'],'modes':['GRAPHIC_OVERLAY','UPPER_THIRD'],'mechanics':['mask','emphasis','hold'],'reference':'0–7 s de captura','tradeoff':'Jerarquía rápida; evitar repetir rótulos existentes.'},
 {'id':'accumulating-argument','purpose':'Conservar puntos anteriores mientras se construye una explicación','resources':['G02','G08'],'modes':['GRAPHIC_OVERLAY','LOWER_THIRD'],'mechanics':['accumulate','focus','retain'],'reference':'7–11, 53–60, 68–73 s','tradeoff':'Memoria visual frente a espacio y lectura acumulados.'},
 {'id':'quantity-transformation','purpose':'Explicar magnitud, calendario, reparto o margen','resources':['G03','G04','G05','G12','G13'],'modes':['GRAPHIC_OVERLAY','FULL_SCREEN_BOARD','SPLIT_SCREEN'],'mechanics':['build','partition','compare','transform'],'reference':'15–27, 56–59 s','tradeoff':'Necesita valores sustentados y escala honesta; no convertir una metáfora en dato.'},
 {'id':'relationship-construction','purpose':'Relacionar variables o pasos con conectores y foco','resources':['G06','G07'],'modes':['GRAPHIC_OVERLAY','FULL_SCREEN_BOARD'],'mechanics':['trace','connect','threshold','focus'],'reference':'37–45 s','tradeoff':'Una relación visual no demuestra causalidad por sí sola.'},
 {'id':'editorial-document','purpose':'Desarrollar una condición o argumento denso y dirigir la lectura','resources':['G10','G11','G16'],'modes':['FULL_SCREEN_BOARD','BOARD_WITH_CAMERA_FOREGROUND'],'mechanics':['establish','highlight','reading-focus','return'],'reference':'11–15, 27–37, 61–68 s','tradeoff':'Más espacio y contexto; necesita tiempo de lectura y procedencia explícita.'},
 {'id':'semantic-object','purpose':'Dar forma concreta a una idea mediante un activo pertinente','resources':['G14'],'modes':['GRAPHIC_OVERLAY'],'mechanics':['enter','anchor','retain','exit'],'reference':'17, 21–23, 53–55, 65–71 s','tradeoff':'El activo tiene que explicar; vectores locales no equivalen al acabado fotográfico original.'},
 {'id':'editorial-close','purpose':'Resolver una idea o remate sin perder al hablante','resources':['G09','G08'],'modes':['GRAPHIC_OVERLAY','LOWER_THIRD'],'mechanics':['reveal','emphasis','hold','release'],'reference':'68–80 s','tradeoff':'Evitar doble lectura con subtítulos y dar un hold suficiente.'}
]
MODES={'CAMERA_ONLY','GRAPHIC_OVERLAY','UPPER_THIRD','LOWER_THIRD','FULL_SCREEN_BOARD','SPLIT_SCREEN','BOARD_WITH_CAMERA_FOREGROUND'}
PHASES={'enter','build','hold','focus','transform','exit'}

def require_text(value,label):
    if not isinstance(value,str) or not value.strip():raise ValueError('Falta '+label)

def cue_ids(value,known,label):
    if not isinstance(value,list) or not value or any(type(n)!=int or n not in known for n in value):raise ValueError('Cues inválidos: '+label)
    return set(value)

def validate(data,cues,proposals,visual_files):
    """Validate explicit decisions and traceability. Cannot validate artistic merit."""
    known={c['id']:c for c in cues};coverage=set();block_ids=set()
    blocks=data.get('discourseBlocks')
    if not isinstance(blocks,list) or not blocks:raise ValueError('Falta análisis del discurso completo.')
    for block in blocks:
        if not isinstance(block,dict):raise ValueError('Bloque inválido.')
        bid=block.get('id');require_text(bid,'id de bloque')
        if bid in block_ids:raise ValueError('Bloque duplicado.')
        block_ids.add(bid);coverage|=cue_ids(block.get('cueIds'),known,'bloque')
        for key in ['function','viewerNeed','visualDecision']:require_text(block.get(key),key)
    if coverage!=set(known):raise ValueError('El análisis debe considerar todos los cues, incluso los de cámara sola.')
    observations=data.get('visualObservations')
    if not isinstance(observations,list):raise ValueError('Falta evidencia visual.')
    observed=set()
    for obs in observations:
        if not isinstance(obs,dict):raise ValueError('Observación inválida.')
        name=obs.get('file');t=obs.get('time')
        if name not in visual_files or type(t) not in (int,float) or not math.isfinite(t) or abs(visual_files[name]-t)>.06:raise ValueError('La observación no corresponde a una muestra preparada.')
        require_text(obs.get('observation'),'observación');observed.add(name)
    patterns={p['id']:p for p in PATTERNS}
    for p in proposals:
        if p.get('blockId') not in block_ids:raise ValueError('Propuesta sin bloque narrativo.')
        pattern=patterns.get(p.get('referencePattern'))
        if not pattern or p['graphic'] not in pattern['resources']:raise ValueError('Referencia incompatible con el recurso.')
        refs=p.get('visualEvidence')
        if not isinstance(refs,list) or not refs or any(v not in observed for v in refs):raise ValueError('Propuesta sin evidencia visual inspeccionada.')
        for key in ['communicationGoal','cameraAlternative','selectionReason']:require_text(p.get(key),key)
        stages=p.get('stages')
        if not isinstance(stages,list) or not stages:raise ValueError('Falta secuencia de composición.')
        previous=p['start'];retained=set()
        for stage in stages:
            if not isinstance(stage,dict):raise ValueError('Etapa inválida.')
            start,end=stage.get('start'),stage.get('end');mode=stage.get('compositionMode')
            if any(type(v) not in (int,float) or not math.isfinite(v) for v in (start,end)) or not p['start']<=start<end<=p['end'] or start<previous-.001:raise ValueError('Etapas fuera de intervalo o superpuestas; usar layers dentro de la etapa.')
            if abs(start-previous)>.04:raise ValueError('Explica la continuidad sin huecos entre etapas.')
            previous=end
            if mode not in MODES:raise ValueError('Modo de composición inválido.')
            for key in ['intent','continuity']:require_text(stage.get(key),key)
            assets=stage.get('layers')
            if not isinstance(assets,list) or not assets:raise ValueError('Etapa sin capas.')
            for layer in assets:
                if not isinstance(layer,dict):raise ValueError('Capa inválida.')
                for key in ['id','role','contentSource']:require_text(layer.get(key),key)
                retained.add(layer['id'])
            events=stage.get('motionEvents')
            if not isinstance(events,list) or not events:raise ValueError('Etapa sin comportamiento de movimiento/hold.')
            for event in events:
                if not isinstance(event,dict) or event.get('phase') not in PHASES:raise ValueError('Fase de movimiento inválida.')
                cue_ids([event.get('anchorCue')],known,'anclaje')
                if event['anchorCue'] not in p['cueIds']:raise ValueError('Anclaje fuera de la propuesta.')
                for key in ['target','behavior','reason']:require_text(event.get(key),key)
                if event['target'] not in {l['id'] for l in assets}:raise ValueError('Movimiento sin capa destino.')
        if abs(previous-p['end'])>.04:raise ValueError('La secuencia no cubre el final de la propuesta.')
        p['executionStatus']='needs-composition-review' if any(s['compositionMode'] not in ('GRAPHIC_OVERLAY','UPPER_THIRD','LOWER_THIRD') for s in stages) else p['readiness']
    return {'discourseBlocks':blocks,'visualObservations':observations,'structureValidated':True,'artisticQualityApproved':False}

def contract():
    return {'version':3,'principle':'Elegir tratamientos por necesidad narrativa, no por keywords, cuotas ni disponibilidad del renderer.',
            'referencePatterns':PATTERNS,'compositionModes':sorted(MODES),
            'requirements':['discourseBlocks cubre todos los cues','visualObservations usa archivos y tiempos preparados','Cada propuesta tiene blockId, referencePattern, communicationGoal, cameraAlternative, selectionReason y visualEvidence',
                            'stages cubre todo el intervalo; start/end en reloj del corte, sin solapamiento entre etapas; layers independientes permiten simultaneidad',
                            'Cada etapa: compositionMode, intent, continuity, layers [{id,role,contentSource}], motionEvents [{phase,target,anchorCue,behavior,reason}]',
                            'Cada bloque incluye visualOpportunities [{treatment,decision:selected/deferred/rejected,reason}]. Si no tiene propuesta, cameraOnlyReason específico.',
                            'Aplicar visualPolicy de riqueza alta: explorar todo el relato, sin detenerse tras unas pocas intervenciones ni imponer cuotas.',
                            'El servidor valida estructura, no inventa elecciones ni aprueba estética. No se ejecutan etapas automáticamente.']}

def validate_exploration(data,proposals):
    selected={p['blockId'] for p in proposals}
    for block in data['discourseBlocks']:
        opportunities=block.get('visualOpportunities')
        if not isinstance(opportunities,list) or not opportunities:raise ValueError('Falta explorar tratamientos visuales en bloque '+block['id'])
        for option in opportunities:
            if not isinstance(option,dict) or option.get('decision') not in ('selected','deferred','rejected'):raise ValueError('Decisión de oportunidad inválida.')
            require_text(option.get('treatment'),'tratamiento considerado');require_text(option.get('reason'),'razón de selección o descarte')
        if block['id'] not in selected:require_text(block.get('cameraOnlyReason'),'motivo de cámara sola en '+block['id'])
        elif not any(o['decision']=='selected' for o in opportunities):raise ValueError('Bloque con propuesta debe identificar tratamiento seleccionado.')

def coverage_report(cues,proposals):
    """Measured plan coverage, never a target or creative quality score."""
    ranges=sorted((s['start'],s['end']) for p in proposals for s in p['stages'] if s['compositionMode']!='CAMERA_ONLY')
    merged=[]
    for start,end in ranges:
        if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
        else:merged.append([start,end])
    return {'graphicSeconds':round(sum(b-a for a,b in merged),3),'speechSpanSeconds':round(max(c['end'] for c in cues)-min(c['start'] for c in cues),3),
            'proposalCount':len(proposals),'resourceFamilies':sorted({p['graphic'] for p in proposals}),
            'compositionModes':sorted({s['compositionMode'] for p in proposals for s in p['stages']}),
            'note':'Descripción del plan, no cuota, objetivo de cobertura ni puntuación estética.'}
