# Preparación visual local

`tools/prepare_visual_analysis.py` usa FFmpeg local para detectar cambios de plano, muestrear intervalos y puntos medios de cues SRT, descartar imágenes casi iguales y preparar evidencia. No llama modelos ni proveedores.

```powershell
.\.venv\Scripts\python.exe tools/prepare_visual_analysis.py --video VIDEO.mp4 --srt SUBTITULOS.srt --out .local/evidencia
```

Opciones: `--max-frames 10` (1–40), `--interval 3` (segundos). El destino debe estar vacío. El proceso conserva el video y el SRT originales.

Salidas: `index.html` con imágenes, tiempos y texto; `contact.jpg` en orden de lectura; JPEGs independientes y `analysis-input.json` con criterios y procedencia. La hoja JPEG no lleva tiempos impresos: consultar galería o JSON para su correspondencia.

Eyeline ejecuta esta preparación al preparar la solicitud de Codex y adjunta `visualEvidence`. Reutiliza la evidencia por firma de SRT/plan. Usa proxies disponibles, sin volver a codificar video. Los tiempos de imágenes son de la toma fuente; en cortes con varias tomas o intervalos editados es necesario mapearlos con `sourceLinkedPlan`. El SRT del corte no se presenta como alineación verificada de cada toma.

Límites: la comparación de píxeles no identifica significado, gestos ni rostros. El máximo de imágenes es un presupuesto de evidencia y puede omitir momentos importantes. Codex sigue encargado de la decisión editorial, no de extraer imágenes. La versión actual no verifica automáticamente si el contenido del proxy cambió bajo la misma ruta; preparar un proyecto nuevo si se sustituye el medio.

Comprobación inicial: clip real de 23 s, 10 imágenes generadas, 0 llamadas IA. Evidencia privada en `.local/visual-analysis-demo/`. No se generó MP4.
