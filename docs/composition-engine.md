# Motor local de Reels

Implementación en `tools/composition.cjs`, `compose_reel.py`, `editorial_motion.py`, `qa_composition.py` y `run_composition.py`. Reutiliza los bindings de `plan_editorial.cjs`, los boards y keyframes locales de Sirio; no modifica los HTML originales ni necesita Eyeline o un NLE. El contrato es `schemas/composition.schema.json`, con validación semántica adicional en JavaScript.

## Ruta directa de Sirio, sin HyperFrames

El backend predeterminado de `run_composition.py` es `--renderer native`: HTML/CSS/WAAPI, Playwright y FFmpeg. No necesita el launcher, instalación ni autenticación de HyperFrames. El propietario confirma que la referencia usa sus boards; su MP4 no se usa para inferir el software con que Sirio exportó.

`compositions/editorial/reference-resources.json` registra cinco variantes verticales con fuente y rol explícitos. `editorial_motion.py` lee segmentos de keyframes originales de `P237Highlighter`, `C245NodeGraph`, `D53Steps` y `B135DocHighlight`. La geometría está en `reference.css`, el reloj compartido en `reference-runtime.js`. Los anchors provienen del SRT y no se presentan como timings por palabra. Los gráficos transparentes conservan la cámara a tamaño completo; el documento editorial ocupa la pantalla cuando la explicación lo necesita.

```powershell
.\.venv\Scripts\python.exe tools/run_composition.py --srt INPUT.srt --media MEDIA.json --policies POLICIES.json --decisions DECISIONS.json --job .local/mi-prueba --renderer native
```

La ruta por fases directa usa `compile MANIFEST CARPETA --renderer native`, `render-native MANIFEST CARPETA`, `compose MANIFEST CARPETA OUTPUT.mp4` y `qa_composition.py MANIFEST CARPETA OUTPUT.mp4`. Servir mediante `python tools/preview_composition.py CARPETA --port 3031`; el servidor solo escucha en loopback y permite rangos de bytes para buscar el video correctamente. `http://127.0.0.1:3031/review.html` permite reproducir, pausar y buscar; las capas reciben el mismo `window.renderAt(t)` usado por el renderer PNG. La búsqueda espera al frame de video presentado, no solo al evento seeked. Los originales y el audio se conservan.

La captura de referencia y el análisis privado permanecen en `.local/sirio-reference-20261126/`. Para nuevas fuentes con rótulos incrustados se revisa la región protegida antes de permitir overlays. No se añaden objetos decorativos, cifras ajenas a la narración ni subtítulos duplicados.

El análisis editorial es una decisión de IA explícita y auditable sobre el SRT completo. `decisions.json` contiene idea central, argumentos, bloques de discurso y oportunidades con evidencia literal. El ejecutable valida que todos los cues estén considerados y compila esas decisiones. No se presenta una búsqueda por regex como comprensión semántica. Sin decisiones devuelve `EDITORIAL_REQUIRED` con el SRT, políticas y contrato; no inventa análisis ni llama un proveedor oculto. No hay cuota de boards.

## Ejecución

Se necesitan Node, Python con Playwright e imageio-ffmpeg y Chromium. El launcher instalado de HyperFrames solo se necesita para el backend opcional `--renderer hyperframes`; la primera prueba usó 0.9.99. El campo `media.json` contiene ruta absoluta, SHA256, duración exacta y FPS comprobados contra la fuente. El proyecto actual usa una toma completa CFR de 1080×1920 a 30 FPS; no se recorta ni remonta su audio.

```powershell
.\.venv\Scripts\python.exe tools/run_composition.py --srt INPUT.srt --media MEDIA.json --policies POLICIES.json --decisions DECISIONS.json --job .local/mi-prueba --renderer hyperframes --hyperframes-launcher RUTA/plugin-cli.mjs --hyperframes-version 0.9.99
```

`--resume` reutiliza capas únicamente si coinciden entradas, código, HTML y hashes de todos los frames. Un cambio de insumos o un archivo manual desconocido exige un proyecto nuevo; no sobrescribe ediciones. Las llamadas a HyperFrames son locales, con telemetría desactivada y sin publicación. Las fuentes Arial se copian desde Windows al proyecto privado de prueba para fijar la previsualización; no se incluyen en el repositorio público ni se autoriza su redistribución.

También acepta `--source INPUT.mp4 --ffprobe RUTA/ffprobe.exe --source-captions present` en lugar de `--media`. La ingestión registra resolución, duración exacta, FPS, streams y SHA256; rechaza FPS ambiguos/VFR y audio distinto de AAC, que necesita otra política de entrega explícita. `present`, `absent` y `unknown` describen los subtítulos incrustados y controlan la prevención de duplicados. El cuadro completo se contiene en 9:16 por defecto; cover y recortes manuales son decisiones explícitas.

La ruta por fases también es ejecutable:

```powershell
node tools/composition.cjs INPUT.srt DECISIONS.json MEDIA.json POLICIES.json .local/prueba/composition.json
.\.venv\Scripts\python.exe tools/compose_reel.py compile .local/prueba/composition.json .local/prueba/hyperframes
# Para cada layers/ID, usar el launcher oficial fijado:
node RUTA/plugin-cli.mjs --cli-version 0.9.99 check .local/prueba/hyperframes/layers/ID --json
node RUTA/plugin-cli.mjs --cli-version 0.9.99 render .local/prueba/hyperframes/layers/ID --format png-sequence --workers 1 --fps 30 -o .local/prueba/hyperframes/layers/ID/frames
.\.venv\Scripts\python.exe tools/compose_reel.py compose .local/prueba/composition.json .local/prueba/hyperframes .local/prueba/review.candidate.mp4
.\.venv\Scripts\python.exe tools/qa_composition.py .local/prueba/composition.json .local/prueba/hyperframes .local/prueba/review.candidate.mp4
```

## Composición, movimiento y render

Los diez modos tienen geometrías reales: cámara sola, overlay, tercio inferior, tercio superior, panel lateral, board completo, cámara en picture-in-picture, cámara en primer plano, pantalla dividida y apilada. Cada evento lleva intervalo independiente, posición, escala, opacidad, z-index, cámara, crop, protección de rostro, entrada/salida, transición, política de subtítulos y bindings. La cámara tiene su propio `camera_z_index` para aparecer encima de un board; no se confunde la pista de edición con el orden de pintado. Los efectos admitidos son los nativos y fades explícitos; los nombres desconocidos se rechazan.

Sin detección facial se usa contain y regiones separadas. Los overlays sobre la cámara requieren cajas manuales/detectadas revisadas durante todo el intervalo; no se fabrican coordenadas. Cámara sobre un board puede ocultar su fondo: el rostro queda por encima, pero debe revisarse que no tape información del board. Los recortes de fuente requieren rectángulos normalizados y `manual_review`. No hay seguimiento facial automático ni eliminación del fondo.

El compilador materializa bindings DOM y tokens, extrae CSS realmente usado y conserva las mecánicas originales. La variante compacta nueva usa CSS compartido y copia las máscaras de P197; mantiene la entrada, un hold legible y salida contextual documentada. P196 recibe una máscara independiente para contener overshoot/shake sin modificar keyframes ni estados de reposo. El inventario clasifica los 267 HTML locales por geometría y dependencias; la clasificación estática no acredita que todos se hayan renderizado.

HyperFrames genera secuencias PNG RGBA de cada capa editable. FFmpeg coloca cámaras y gráficos en sus regiones y tiempos, respeta z-order/alpha y copia la pista AAC original. Solo el MP4 de revisión se aplana; los HTML, capas RGBA, composición, fuente enlazada y grafo FFmpeg permanecen editables. `hyperframes/index.html` es el proyecto de previsualización con clips de cámara, gráficos y audio independientes.

## QA y límites

QA mide texto visible en cada frame de la animación, considerando máscaras, revisa tamaño mínimo y área segura, exige contenido legible y prueba seeks hacia atrás. Decodifica el MP4 completo, compara el hash del payload AAC y los hashes de originales, y genera contactos de las entradas, medios, salidas y cámaras vecinas. Se inspeccionan las imágenes realmente renderizadas: una medición sin texto no cuenta como éxito.

Los subtítulos incrustados de la fuente no se separan ni duplican. Este candidato usa `captions.enabled=false`. Para otra fuente, `decisions.captions.enabled=true` exige `media.captions_burned_in=false` explícito; genera clips HTML editables y un ASS final con el texto literal del SRT dentro del área segura. No hay karaoke ni timestamps por palabra inventados. El análisis sigue el SRT, no constituye alineación por palabra ni certificación de lo audible. Un error o cálculo dudoso se referencia por cue e intervalo para revisión. Las políticas y los resultados técnicos no sustituyen la aprobación del propietario.

Prueba real y notas privadas: `.local/engine-test/`. No se publica ningún archivo. Comprobaciones de código: `node --test tools/plan_editorial.test.cjs tools/composition.test.cjs` y `python -m unittest discover -s tests`.
