# Estructura de análisis editorial v3

Las solicitudes nuevas incluyen `developmentContract`: brief de estados visibles por bloque, traducción concreta de la referencia y disponibilidad de producción. Lee [editorial-development.md](editorial-development.md). La carga valida ese contrato antes de guardar propuestas; los trabajos preparados anteriores conservan su contrato original. Se exige una decisión documentada, no una cuota de efectos ni una puntuación estética.

El objetivo es decidir tratamientos comparables con la referencia, no acumular overlays. Codex mantiene la responsabilidad semántica; los scripts preparan y validan evidencia. No hay clasificador por palabras clave ni selector creativo automático.

## Solicitud

`editorial.generate` escribe request.json con SRT, plan fuente, 16 recursos, evidencia visual y 7 patrones de referencia: tesis integrada, argumento acumulativo, transformación cuantitativa, construcción de relaciones, documento editorial, objeto semántico y cierre. Cada patrón declara propósito, familias, modos, mecánicas, tiempos de captura y tradeoff. Adjunta rutas de contactos de referencia para inspección selectiva, sin volver a extraerlos.

Las firmas incluyen catálogo, instrucciones y código del contrato. La v3 requiere un análisis nuevo; no cambia firmas ni contenido de respuestas anteriores para fingir compatibilidad. Los archivos y capas anteriores se conservan. Al preparar una nueva respuesta, las aprobaciones anteriores no se trasladan automáticamente.

## Decisión estructurada

1. `discourseBlocks`: función narrativa, necesidad del espectador y decisión visual. Debe cubrir todo el SRT, incluyendo cámara sola.
2. `visualObservations`: archivos y tiempos preparados que se inspeccionaron. El validador comprueba su existencia en el manifiesto, no la veracidad de la interpretación.
3. `proposals`: objetivo comunicativo, alternativa de cámara, comparación de tratamientos, referencia, contenido verificado y requisitos. Continúan validándose parámetros y evidencia de cues.
4. `stages`: etapas contiguas dentro de la propuesta; cada etapa contiene modo de composición, intención, continuidad, capas y eventos de movimiento. La simultaneidad se expresa mediante varias capas en una etapa.
5. Cada `motionEvent` expresa fase, destino, cue de anclaje, comportamiento y motivo. `hold` es explícito y válido. No se confunde anclaje de cue con sincronía por palabra.

El contrato exacto se adjunta en `analysisContract`; las instrucciones de Codex están en `.local/skills/editorial-analysis/SKILL.md`. `editorial_structure.py` mantiene gramática y validación. Los patrones son criterios para explorar, no reglas que obliguen a elegir gráficos por mencionar una cifra.

## Ejecución y UI

El panel muestra detalles de cada etapa y su continuidad. FULL_SCREEN_BOARD, CAMERA_ONLY dentro de una secuencia y demás composiciones nuevas quedan como `needs-composition-review`, aunque el recurso aislado tenga un adaptador. El trabajo preparado conserva los bloques narrativos y las etapas, sin ejecutarlas silenciosamente como overlays.

Las capas transparentes ya implementadas no son un compositor de documentos/cámara ni un exportador multicapas completo. Esta fase mejora decisión y trazabilidad; no declara implementadas esas capacidades pendientes. La ruta API antigua está deshabilitada con aviso hasta migrarla a v3, evitando respuestas con el contrato limitado anterior.

## Verificación

`python -m unittest discover -s tests -p test_editorial_structure.py`: secuencia documento → cámara aceptada como revisión pendiente; cobertura incompleta, imagen/tiempo inventados, huecos/superposición y destino de movimiento inexistente rechazados. Prueba de integración temporal de generación y aceptación: 16 recursos, 7 patrones y conservación de propuesta anterior si la respuesta nueva falla. Sin llamada a modelo ni render audiovisual.
