# Ejecución local tras aprobación

Implementada para los próximos trabajos. No se reprocesa un video existente al instalar esta capacidad.

## Flujo

1. Una intervención editorial de Codex usa SRT, frames y `executionRecipes` de la solicitud. El navegador no invoca automáticamente la conversación.
2. El propietario revisa las propuestas y aprueba la composición, fondo y contenido.
3. **Preparar y ejecutar gráficos** guarda work-request.json y lanza el worker local.
4. El worker separa propuestas compatibles de excepciones. Reutiliza capas vigentes existentes.
5. Playwright y FFmpeg renderizan recursos compatibles y comprueban decodificación; el manifiesto se reemplaza atómicamente y conserva otras capas vigentes.
6. El timeline detecta las capas y la exportación existente las compone. Las excepciones se guardan aparte en exceptions-work.json: Codex interviene solo en ellas.

El botón **Ejecutar recursos disponibles** permite ejecutar o reintentar un trabajo preparado. No prepara otro análisis ni hace llamadas a modelos. El worker reporta progreso, errores y recuperación tras reinicio. No realiza publicación.

## Alcance real

Recetas iniciales: margin-title-v1 (G01/type-margin) y phrase-chain-v1 (G08/type-phrase-chain). Solo colocación inferior, modos overlay/lower third y contenido acotado que no obliga a reducir tipografía. Otros recursos, geometrías, entradas y modos se devuelven como excepciones; no se sustituyen por una tarjeta genérica.

`execution.dependencies` tiene que reflejar requisitos pendientes. Sin contrato explícito y composición revisada se devuelve excepción, evitando aplicar automáticamente propuestas antiguas que no fueron concebidas para esta receta. No se invoca modelo para clasificar compatibilidad: son verificaciones de datos.

Fondo negro configurable por propuesta: none, local (tras el gráfico), lower (degradado inferior), left (degradado lateral) y veil (velo general). Opacidad 0–0.85. El gráfico mantiene su geometría de receta; cambiar el fondo no lo mueve a otra zona. No se toca el archivo fuente ni se añaden filtros al audio. La aprobación humana sigue necesaria; el ejecutor no acredita detección de rostro ni sincronía por palabra.

## Límites de coste

La transcripción, extracción, compatibilidad, render, registro y exportación son procesamiento local. El análisis y adaptaciones de Codex siguen consumiendo uso de la sesión. `modelCalls: 0` describe al worker, no toda la conversación ni la facturación del proveedor. No hay una cifra de ahorro medida.

## Verificación

Cinco pruebas de clasificación/reutilización/excepciones, seis del flujo editorial y una prueba real de worker con capa de 0.5 s en `.local/local-execution-smoke/`. Se generó únicamente esa capa técnica; ningún video del propietario fue reanalizado o exportado para estas pruebas. El renderer y el registro pasaron sin llamadas de IA. Falta acumular revisión contextual en proyectos nuevos para ampliar recetas con evidencia de uso.
