# Boards Educativo Premium

Adaptaciones solicitadas de P196Kinetic, D53Steps y C241ChartFocus. V3, 1080 ? 1920; CSS compartido y reproductor original. Sin cambios en originales ni nuevas dependencias. Keyframes y tiempos originales conservados; colores de estados ajustados al tema.

Previsualizaci?n: index.html. Contenido original demostrativo, cifras sin verificar, sin narraci?n ni sincronizaci?n. Inter usa la fuente local si est? disponible. Pendiente revisi?n visual y aprobaci?n del propietario antes de producci?n.

Refinamiento solicitado: contenido financiero en espanol, titulares utiles sin etiquetas tecnicas, tipografia protagonista ampliada, pasos editoriales y grafico proporcional con $500 de ahorro ilustrativo. Se conserva el movimiento original. Revision visual y aprobacion pendientes.

## Arquitectura multiestilo (2026-11-25)

Catalogo v2 con registros independientes styles/boards y contrato ep-visual-v1. Educativo Premium reutiliza theme.css; sus tokens del catalogo gobiernan la vista previa y :root conserva los valores de respaldo para abrir boards individualmente. Solo V3 esta habilitado. Otros estilos deben cumplir los mismos tokens y layout; cada cambio tipografico o cromatico exige revision visual. Movimiento y geometria pertenecen al board.

index.html carga el catalogo y ofrece seleccion de estilo y la API reelsStudio para seleccionar boards, aplicar parametros y restaurarlos en memoria. Sin renderizador ni nuevos agentes. Los 15 HTML y originales no se modificaron.

Se inspeccionaron 114 bindings DOM/CSS con selectores, tipos, cardinalidad y valores actuales. Textos monetarios son etiquetas, sin recalculo; D45Numbers conserva cifras en keyframes, los graficos conservan sus geometrias y el odometro solo admite indices de filas existentes.

Comprobado en Chrome: bindings de los 15 boards, edicion/restauracion, preservacion de numeracion del recap, limites del odometro, rechazo de parametros inexistentes y estilos con layout incompatible. Un estilo temporal de prueba cambio la paleta sin recargar el DOM ni alterar las animaciones; no se guardo un segundo estilo. Pendiente aprobacion visual para produccion.

## Conexion editorial (2026-11-25)

Se reutilizan agents/design.md y el prompt transcript-to-brief original. La galeria publica solo filtra titulos: no se atribuye al repositorio un motor editorial automatico inexistente. tools/plan_editorial.cjs es el adaptador determinista del catalogo al brief y al sobre JSON de timeline, con puntuacion por finalidad, tags, titulo, estructura de contenido, duracion y bindings reales. No es un agente nuevo.

Entrada: transcripcion en reloj final-cut o synthetic-demo; tiempos ausentes quedan TIMING PENDING. Salida: plan candidato con narracion exacta referenciada, oportunidades, razones, parametros, evidencia y tramos de presentador. Solo V3. Los datos fijos deben coincidir con la estructura del board; un pasaje corto o incompatible conserva al presentador.

Demostracion: .local/editorial-finanzas-demo/transcript.json y editorial-plan.candidate.json. Selecciones: D53Steps 4-13 s, C244Receipt 18-30 s, H145Recap 35-49 s, dentro de 54 segundos sinteticos. Sin aprobacion de corte o boards.

Validacion: cinco pruebas node:test, mapeos de los 15 IDs y parametros verificados, coherencia del recibo, limites de carretes, cobertura de timeline, rutas, falta de tiempos y rechazo de solapamientos. Hashes de originales coinciden. No se modifican HTML, estilos, audio ni renderizador. El renderizador original ignora parametros y no compone camara; por eso rendererReady=false y este archivo es solo handoff de diseno.
