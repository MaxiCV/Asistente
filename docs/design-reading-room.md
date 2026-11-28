# Nexo: Sala de lectura

Rediseño aprobado a partir del sketch verde de Impeccable. La dirección solicitada es editorial académica, clara y sobria, con prioridad en la conversación con IA.

## Cambios

- Conversación como vista inicial, con búsqueda accesible desde la misma navegación.
- Barra lateral verde bosque, fondo salvia y superficies blancas de lectura y escritura. En móvil la navegación pasa a una cabecera compacta.
- Encabezados serif y controles sans. Se conserva el símbolo de libro y puntos conectados de Nexo, adaptando sus colores.
- Ejemplo de pregunta, compositor visible, filtros desplegables y avisos sobre fuentes y alcance de la evidencia.
- Respuestas, resultados y fichas utilizan la misma paleta. Se mantienen citas, copia de referencias, historial, recuperación de envíos y filtros.

Los valores reutilizables están en [DESIGN.md](../DESIGN.md). La implementación está en `frontend/src/`; las capturas y comprobaciones de trabajo se conservan localmente en `.impeccable/review/` (directorio ignorado por Git).

Capturas de la vista inicial: [escritorio](evidence/reading-room-desktop.png) y [móvil](evidence/reading-room-mobile.png).

## Comprobaciones

- Compilación TypeScript y producción: `npm --prefix frontend run build`.
- Seis pruebas Playwright: `PLAYWRIGHT_CHANNEL=msedge`, `npm --prefix frontend run test:e2e`. Se adaptaron las pruebas de búsqueda al cambio intencional de vista inicial y el encabezado de conversación al sketch elegido.
- Comprobación visual en 1440×900, 390×844, 1024×768, 320×740 y 1919×911; navegación, ejemplo, filtros, respuesta, cita, ficha y recuperación de error. Sin desbordamiento horizontal de página ni errores de JavaScript en esos recorridos.
- Detector mecánico Impeccable: una ejecución sobre los cinco archivos de interfaz modificados; resultado vacío.
- Revisión independiente de las correcciones: `ship`. Se verificó que los controles queden dentro de la columna de filtros y que la ficha utilice 180 ms de entrada, 120 ms de salida y 0 ms con movimiento reducido. La tipografía conserva el sketch aprobado, conforme al modo Operate. El veredicto se limita a esas correcciones; no constituye certificación de accesibilidad.

Las pruebas de conversación, búsqueda y fichas utilizan respuestas sintéticas interceptadas en el navegador. No insertan documentos ni conversaciones en la base real ni llaman a Gemini. Docker Desktop y la API estaban detenidos; se comprobó también el aviso real de servicio no disponible en el navegador de Orca. Esta revisión valida la interfaz, no la pertinencia ni la calidad de respuestas del proveedor.
