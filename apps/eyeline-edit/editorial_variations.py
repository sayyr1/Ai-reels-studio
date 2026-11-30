"""Visual treatment vocabulary for future analyses, not executable render templates."""
VARIATIONS=[
 ('type-integrated',['G01'],'type','overlay','Titular integrado con máscara y énfasis localizado','Conservar al presentador y cambiar jerarquía de una idea'),
 ('type-margin',['G01','G09'],'type','margin','Tipografía lateral con llamada o anotación','Necesita espacio lateral real; no reducir texto para forzarlo'),
 ('type-phrase-chain',['G08','G09'],'type','phrase-chain','Frases que se acumulan y ceden foco','No copiar cada línea de subtítulos'),
 ('agenda-ledger',['G02'],'sequence','ledger','Lista editorial con numeración, líneas y foco acumulativo','Para partes o argumentos con orden sustentado'),
 ('compare-open',['G12'],'comparison','open-columns','Comparación abierta sin tarjetas genéricas','Alternativas equivalentes y lectura comparable'),
 ('bars-calendar',['G03','G16'],'data','bars','Magnitudes y calendario construidos sobre escala común','Solo valores verificados; no heredar datos de demo'),
 ('total-to-parts',['G04','G05'],'data','partition','Un total se transforma en partes y conserva contexto','Anchuras proporcionales, etiquetas ancladas y suma coherente'),
 ('curve-focus',['G06'],'data','axes','Ejes, trazo de serie, umbral y foco','No inventar tendencia ni causalidad'),
 ('relation-branch',['G07'],'diagram','branch','Conceptos conectados con rama, bracket o convergencia','Elegir conector por significado, no por decoración'),
 ('relation-path',['G07'],'diagram','path','Recorrido de pasos que persisten y se transforman','No presentar una secuencia narrativa como causalidad demostrada'),
 ('paper-reading',['G10','G16'],'document','paper','Página editorial con gráfico/tabla y pasaje marcado','Síntesis identificada; requiere tiempo de lectura'),
 ('paper-lens',['G11'],'document','reading-focus','Contexto a pasaje protagonista y regreso','Conservar referencia y procedencia al enfocar'),
 ('metric-context',['G13'],'data','metric','Cifra protagonista, unidad, denominador y explicación','No usar porcentaje sin base o cambiarlo por impacto'),
 ('object-anchor',['G14'],'object','semantic-object','Objeto con función narrativa anclado a un concepto','Activo adecuado con procedencia; no objetos por cuota'),
 ('identity-orbit',['G15'],'identity','surround','Identidades en torno a cámara con centro protegido','Necesita activos de marcas reales y encuadre revisado'),
 ('close-editorial',['G09'],'type','closing','Cierre en cursiva con énfasis y hold','Reservar para un cierre real; no repetirlo en cada bloque')
]

def catalog():
    return [{'id':id,'resources':resources,'family':family,'composition':composition,'treatment':treatment,'selectionCondition':condition,
             'status':'editorial-candidate','renderReadiness':'requires-adapter-check',
             'note':'Describe una variación; no prueba que su geometría/animación esté implementada.'}
            for id,resources,family,composition,treatment,condition in VARIATIONS]

def validate(proposals):
    """Validate diversity rationale, without requiring random choices or quotas."""
    registry={r['id']:r for r in catalog()};used={};report=[]
    for p in proposals:
        variant=registry.get(p.get('variationId'))
        if not variant or p['graphic'] not in variant['resources']:raise ValueError('Variación visual inexistente o incompatible con el gráfico.')
        reason=p.get('variationReason')
        if not isinstance(reason,str) or not reason.strip():raise ValueError('Falta justificar la variación elegida.')
        key=(variant['family'],variant['composition'])
        repeated=key in used
        if repeated and (not isinstance(p.get('reuseReason'),str) or not p['reuseReason'].strip()):raise ValueError('Repetir composición requiere explicar continuidad o identidad, no usarla por defecto.')
        used[key]=used.get(key,0)+1
        p['variationReadiness']='requires-adapter-check'
        report.append({'proposalId':p['id'],'variationId':variant['id'],'family':variant['family'],'composition':variant['composition'],'repeated':repeated})
    return {'selections':report,'families':sorted({r['family'] for r in report}),'note':'Diversidad descriptiva, no puntuación estética ni cuota. Repetir con intención es válido.'}
