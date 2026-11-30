# Variaciones para los siguientes videos

Solicitud del propietario: preparar el sistema para más variaciones en próximos trabajos; no rehacer el video ya exportado.

`apps/eyeline-edit/editorial_variations.py` registra 16 candidatos editoriales: titular integrado, tipografía al margen, cadena de frases, lista editorial, comparación abierta, barras/calendario, total a partes, curva/foco, relaciones ramificadas, recorrido, página de lectura, lente editorial, métrica contextual, objeto anclado, identidades alrededor de cámara y cierre.

Cada candidato declara recursos compatibles, familia, distribución, tratamiento, condición editorial y estado técnico. Son opciones de análisis, no nuevos archivos gráficos o adaptadores ya renderizados.

Al preparar la próxima solicitud, `editorial.generate` añade `variationCandidates` y `variationContract`. Codex elige `variationId`, explica `variationReason` y añade `reuseReason` si repite familia/composición. El validador comprueba compatibilidad y repetición razonada. La decisión semántica no es una selección automática por keywords. No existe una cuota de estilos ni una puntuación automática de creatividad.

La respuesta guarda `variationReport` con selecciones, familias y repeticiones. Las variaciones aún requieren comprobar adaptación, geometría, activos y movimiento. El campo requires-adapter-check evita etiquetar candidatos como ejecutables por aparecer en el catálogo.

La nueva gramática forma parte de las firmas de futuras solicitudes. Las respuestas anteriores permanecen en disco; no se sobrescriben, migran ni renderizan al actualizar scripts. Reiniciar Eyeline carga la nueva versión del backend; usar el nuevo contrato para el siguiente video. No volver a cargar un análisis antiguo como si satisficiera el contrato nuevo.

Verificación local: test_editorial_variations.py cubre IDs únicos, selección compatible, incompatibilidad, repetición motivada y ausencia de cuota mínima. Sin modelos ni procesos de medios.
