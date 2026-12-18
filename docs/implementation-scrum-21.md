# SCRUM-21 · Seguimiento de consultas y manejo de errores

Implementación del 9 de diciembre de 2026 en la rama `claude/scrum-21-seguimiento-8dd113`, basada en `main` (`68e3d40`). No cambia estados de Jira, la generación publicada ni los alias del corpus. El criterio de cierre figuraba en la revisión del 28 de noviembre del [estado del proyecto](estado-del-proyecto.md): tras preguntar por sensores de caídas, «¿Y cuáles se probaron en casa?» debe recuperar evidencia del tema anterior, conservar la generación y respetar un cambio de filtro; también se prueba el caso sin evidencia.

## Seguimientos

Hasta ahora se recuperaba con la pregunta actual. Un seguimiento elíptico como «¿Y cuáles se probaron en casa?» no nombra caídas ni sensores, y el historial llegaba al generador después de elegir los fragmentos.

- Con historial, el modelo elegido en ese envío reescribe la pregunta como consulta autónoma antes de recuperar. Recibe un JSON con la pregunta y hasta cuatro pares recientes. De los turnos respondidos incluye la respuesta sin marcadores, recortada a 500 caracteres; de los turnos sin evidencia, solo la pregunta. El prompt se limita a 8.000 caracteres y, si no cabe, descarta primero los turnos más antiguos. La salida estructurada `{query}` admite hasta 400 caracteres.
- Reescribe el mismo modelo que redacta la respuesta. Así, con el modelo local ninguna parte de la conversación sale del equipo, y no hace falta configurar un segundo proveedor.
- La reescritura tiene su propio plazo, `rewrite_timeout_seconds`: 10 s en Gemini y 20 s en el modelo local. Si falla, vence el plazo o la consulta queda vacía o supera 400 caracteres, se aplica una regla determinista: la consulta del turno anterior, recortada a 300 caracteres, seguida de la pregunta actual. La regla siempre produce una búsqueda que conserva el tema anterior.
- `ChatResponse.retrieval_query` guarda en cada turno `text` y `method`: `question`, `model` o `rule`. El campo es opcional, de modo que los turnos guardados antes siguen validando; si el turno anterior no lo tiene, la regla usa su pregunta.
- La recuperación usa esa consulta con el modo y los filtros del envío actual, sobre la generación fijada por el primer turno. El prompt de respuesta recibe la pregunta original y, si difiere, `retrieval_query`: se responde la pregunta, no la consulta.
- La conversación muestra «Búsqueda reformulada con el historial» o «Búsqueda con la pregunta anterior y la actual» cuando la consulta difiere de la pregunta. Así el usuario puede advertir una reescritura equivocada.
- Con `max_history_turns` en 0 no hay reescritura.

## Errores

| Situación | API | Interfaz |
| --- | --- | --- |
| Cuota o límite de frecuencia del proveedor (HTTP 429) | 429 `llm_quota_exceeded`; el mensaje sugiere esperar o elegir el otro modelo | «Editar pregunta» para cambiar de modelo y «Reintentar el mismo envío» |
| Proveedor sin conexión, clave rechazada, modelo no ofrecido o sin descargar | 503 `llm_unavailable` | Igual |
| Plazo del proveedor, respuesta con formato inválido u otro fallo | 502 `llm_failed`, con la causa | Igual |
| La pregunta y los fragmentos superan `max_prompt_chars` | 422 `prompt_budget_exceeded`; sugiere el otro modelo si admite más texto | «Editar pregunta» |
| Plazo total de la operación | 504 `chat_timeout` | «Reintentar el mismo envío» |
| Defecto no previsto | 500 `internal_error`; `logger.exception` registra la traza | «Reintentar el mismo envío» |
| Sin fragmentos | 200 con `insufficient_evidence` y sin modelo. El texto sugiere ampliar los filtros activos, otras palabras en modo léxico u otra formulación | Distintivo «Sin resultados» y, si había filtros, «Quitar filtros» |

- Un error no guarda turno, salvo que el plazo total venza durante el guardado. El mismo `request_id` puede reintentarse: si el turno llegó a guardarse, se devuelve sin generarlo otra vez.
- Si la reescritura falló por cuota o porque el proveedor no está disponible y hay fragmentos, la API devuelve ese error en lugar de volver a llamarlo: la segunda llamada fallaría igual y, con Gemini, consumiría cuota. Sin fragmentos, el turno se guarda sin modelo.
- Los mensajes del proveedor pueden repetir datos de la solicitud. Ni la respuesta ni el log los incluyen: el log registra el tipo de excepción y el código HTTP y, en fallos no clasificados, hasta ocho marcos de la traza sin el mensaje.
- `guarded()` envuelve las rutas del chat, y `reader()`, la lectura del corpus. Los errores de Qdrant, HTTP y E/S siguen respondiendo 503 `dependency_unavailable`; cualquier otro se registra con `logger.exception` y responde 500 sin traza.

## Comprobaciones

Las pruebas automáticas usan proveedores falsos y `httpx.MockTransport`, sin red:

- `test_chat_followup.py`: regla, validación de la consulta, límites del prompt de reescritura y textos sin resultados. Consulta autónoma con generación fijada y filtros nuevos; respaldo ante plazo vencido, salida larga o excepción; errores bloqueantes sin guardar turno y con reintento del mismo envío; seguimiento sin fragmentos con el proveedor caído; presupuesto excedido y reintento tras ampliarlo; historial desactivado.
- `test_chat_llm.py`: ocho fallos de Gemini y cinco de Ollama convertidos en códigos claros, y la consulta con salida estructurada en ambos adaptadores.
- `test_chat_api.py`: el recorrido completo por HTTP (tema, generación y filtro nuevo), un 429 de Gemini simulado con reintento del mismo envío y un error interno registrado sin exponer la traza.
- Playwright, cuatro recorridos nuevos: seguimiento con su consulta y el filtro nuevo; sin resultados con «Quitar filtros»; cuota agotada con reintento o cambio de modelo; presupuesto excedido, plazo total y error interno.

Resultado: **215 pruebas unitarias, 39 de integración y 14 recorridos Playwright aprobados**; Ruff y la compilación TypeScript/Vite, correctos. Se omitió la prueba de restauración, que necesita un segundo Qdrant exclusivo en `QDRANT_RESTORE_TEST_URL`. Esquemas y OpenAPI regenerados, con `RetrievalQuery` nuevo.

```powershell
.\.venv\Scripts\ruff.exe check backend scripts
.\.venv\Scripts\ruff.exe format --check backend scripts
.\.venv\Scripts\python.exe -m pytest -q -m 'not integration'
$env:QDRANT_TEST_URL = 'http://127.0.0.1:6333'
.\.venv\Scripts\python.exe -m pytest -q -m integration
.\.venv\Scripts\python.exe -m app.cli export-schemas
npm --prefix frontend run build
$env:PLAYWRIGHT_CHANNEL = 'msedge'
npm --prefix frontend run test:e2e
```

La comprobación con proveedores reales repite siete casos con cada modelo sobre `s17_20261112_patents`. Guarda el historial en una colección de prueba y no cambia la generación activa. Evidencia: [Gemini](evidence/scrum-21-chat-gemini.json) y [modelo local](evidence/scrum-21-chat-local.json). `quality_evaluated=false`: se verifican el contrato, la pertenencia de las citas y las condiciones de cada caso, no la exactitud de las afirmaciones.

| Caso | Gemini 3.5 Flash-Lite | qwen2.5:7b |
| --- | --- | --- |
| `sensors_es` | Respondida, 5 citas · 2,8 s | Respondida, 4 citas · 29,7 s |
| `followup_home`, «¿Y cuáles se probaron en casa?» con solo publicaciones | Reformulada · 5 publicaciones · respondida, 5 citas · 2,7 s | Reformulada · 5 publicaciones · respondida, 1 cita · 30,6 s |
| `followup_no_results`, patentes desde diciembre de 2026 | Sin fragmentos ni modelo; sugiere ampliar los filtros · 1,6 s | Igual · 2,9 s |
| `limits_es` | Evidencia insuficiente · 1,9 s | Respondida, 3 citas · 40,6 s |
| `techniques_en` | Respondida, 3 citas · 2,2 s | Respondida, 5 citas · 43,1 s |
| `wand` | Cita `US.2016189026.A1` · 2,0 s | Cita `US.2016189026.A1` · 9,2 s |
| `outside_domain` | Evidencia insuficiente · 1,6 s | Evidencia insuficiente · 25,5 s |

Los tiempos son de la solicitud completa; en los seguimientos incluyen la reescritura. WAND tardó 9,2 s con qwen porque Ollama reutilizó en caché el prompt, idéntico al de una corrida anterior. Consultas de `followup_home`: Gemini escribió «sensores probados en casa para la detección de caídas en personas mayores»; qwen, «sensores probados en hogar para detección de caídas». En `followup_no_results`, ambas consultas conservaron el tema de caídas y la API guardó el turno sin llamar al modelo.

## Límites observados

- **Corpus estrecho.** Todo el corpus trata de caídas, así que la pregunta sola también recupera documentos del tema. En `followup_home`, 3 de los 5 documentos coinciden con los de la consulta reformulada. La comprobación muestra que el seguimiento conserva el tema y aplica el filtro, pero no mide si la reescritura mejora la recuperación. Para eso hacen falta los juicios por pregunta de SCRUM-22.
- **Fidelidad no evaluada.** En dos corridas de `followup_home`, Gemini respondió distinto. La primera dijo que las fuentes no detallan pruebas en hogares; la segunda afirmó que se probaron en casa relojes inteligentes y sensores térmicos. qwen solo citó el sensor térmico. Las citas pertenecen al contexto, pero nada comprueba que respalden cada afirmación: esa evaluación queda para S3.
- **Costo.** Cada seguimiento añade una llamada al modelo antes de buscar. Con Gemini es una solicitud más de la cuota; con qwen2.5:7b, la reescritura tardó entre 2,6 y 3,6 s.
- **Reescrituras equivocadas.** Nada detecta una reformulación errónea del modelo, salvo el usuario al leer la búsqueda mostrada. La regla de respaldo mezcla los temas si el usuario cambia de tema.
- **Sensibilidad de qwen2.5:7b al prompt.** Dos redacciones de la línea del prompt de sistema sobre seguimientos hicieron que marcara como `insufficient_evidence` una respuesta sobre WAND que citaba bien, y el servicio descarta esas respuestas. Se conservó la redacción de `main` cambiando solo el origen de la recuperación: con los mismos fragmentos, WAND se respondió en dos de dos corridas. Además, con temperatura 0 y el mismo prompt, `limits_es` y `techniques_en` se respondieron en una corrida y se marcaron como insuficientes en otra: con este modelo, el estado de las preguntas límite no es estable.
- **Latencia local.** En esta sesión, con la misma RX 6600 XT y `ollama serve`, qwen2.5:7b procesó el prompt a 180–240 tokens/s y generó a unos 10,5 tokens/s. Sin caché, cada respuesta tardó 25–43 s, frente a los 11–16 s registrados antes ese mismo día. No se investigó la diferencia.
- **Cuota real no observada.** El 429 se probó con una respuesta simulada de Gemini. La clasificación depende solo del código HTTP.
- **Sin resultados.** El mensaje indica qué filtros revisar según los activos, no cuál dejó la búsqueda vacía.
- **Plazo total.** Tras `chat_timeout`, el turno puede haberse guardado; solo el reintento con el mismo `request_id` lo aclara.
