# Exportación con pista gráfica · 2026-11-30

`edit_server.run_render` consulta las capas vigentes de `editorial.rendered_layers` antes de exportar. Si existe un manifiesto desactualizado, detiene la exportación con error; no omite gráficos silenciosamente. Si no hay capas, conserva el flujo de exportación anterior.

Con capas, produce el montaje base mediante edit_render.py, y después `export_graphics.compose` integra los WEBM alpha/PNG/SVG en sus tiempos exactos. El resultado con gráficos es vertical 1080×1920, usando contain para conservar el encuadre de la cámara base. Los boards completos cubren cámara durante su intervalo y el overlay deja de repetirse al terminar. No se aplana ni sustituye el plan editable.

El compositor copia la pista de audio del montaje base sin volver a procesarla. Esto no cambia el hecho de que el exportador base existente tiene su propia normalización/compresión de voz. La exportación solo audio y la generación de subtítulos no incluyen gráficos.

El archivo final se reemplaza atómicamente tras terminar y comprobar decodificación. Un fallo conserva el export anterior. Se vuelven a comprobar las capas después de preparar la cámara para detectar cambios concurrentes. La UI del botón indica exportación con gráficos.

Pruebas: test_export_graphics.py verifica desplazamiento temporal, decoder VP9 alpha, copia de audio, no repetir último frame y conservación de export previo ante error. MP4 real de 46 s con tres capas generado y decodificado; se comparó hash del payload de audio con el video base. Se verificó además la ruta HTTP de exportación del proyecto real.
