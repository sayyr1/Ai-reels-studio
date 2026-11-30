# Botones editoriales por etapa

Eyeline consulta `/api/editorial/state` al abrir y cada 2,5 segundos. El estado se deriva del SRT/plan actuales y de los archivos de solicitud, respuesta, decisiones, trabajo y capas. No se guardan banderas de progreso ficticias en el navegador.

| Estado | Acción disponible |
|---|---|
| Sin SRT | Generar y guardar subtítulos; preparar análisis deshabilitado |
| Sin solicitud vigente | Preparar análisis |
| Solicitud preparada, sin respuesta vigente | Esperar a Codex; cargar deshabilitado |
| Respuesta vigente sin cargar | Cargar propuestas |
| Propuestas pendientes | Decidir por propuesta o aprobar todas |
| Decisiones completas con alguna aprobada | Preparar trabajo |
| Trabajo preparado | Esperar ejecución por Codex; no duplicar preparación |
| Capas registradas | Revisar timeline y exportar |

`Ver propuestas` permite consultar en cualquier etapa sin regenerar el análisis. Los botones anteriores se deshabilitan con explicación. El botón de aprobar todas puede reabrir decisiones explícitamente rechazadas mientras aún no se preparó el trabajo; las decisiones individuales siguen editables. Cambiar esas decisiones recalcula el estado.

El servidor valida la acción además de la interfaz y rechaza pasos fuera de etapa con 409. Preparar trabajo requiere que no queden propuestas pendientes. El navegador bloquea acciones simultáneas y no reactiva botones durante una petición. Cambios de SRT/corte devuelven el flujo al análisis nuevo, sin sobrescribir respuestas o exportaciones por actualizar el estado.

Pruebas: `test_editorial_workflow.py` cubre preparar/esperar/cargar, decisiones parciales, trabajo preparado/renderizado, firmas antiguas, rechazo total y ausencia de subtítulos. Chromium comprobó los cuatro botones en seis estados simulados. Estado del proyecto real comprobado sin llamadas a IA ni render.
