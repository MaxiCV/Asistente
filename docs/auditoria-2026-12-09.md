# Auditoría técnica del repositorio — 9 de diciembre de 2026

Revisión de `main` en `3c4f393`, igual a `origin/main`. Alcance: backend FastAPI y CLI, frontend React, contratos, Compose y Dockerfiles, CI/CD, pruebas, dependencias y documentación. La auditoría no modificó código.

## Conclusión

El código es sólido. Tiene contratos estrictos, escrituras atómicas con hashes, un modelo local verificado que funciona sin red, un chat idempotente con citas validadas contra el contexto y una suite amplia que pasa. Los riesgos están en la operación. El ensayo de restauración del corpus mixto (SCRUM-27, 15–16 de diciembre) fallará tal como está. El despliegue en la VM expone sin control un chat que consume la cuota de Gemini, servido por el servidor de desarrollo de Vite y sin HTTPS. La arquitectura y `PRODUCT.md` describen una demostración local; el despliegue en la VM no está documentado.

## Comprobaciones ejecutadas

| Comprobación | Resultado |
| --- | --- |
| Ruff (`check` y `format --check` sobre `backend/` y `scripts/`) | Sin observaciones; 60 archivos formateados. |
| Pytest sin integración | 174 aprobadas y 35 de integración deseleccionadas, en 27 s. La suite ya no se detiene en Windows. |
| Playwright con Edge (`PLAYWRIGHT_CHANNEL=msedge`) | 8 de 8 aprobadas. |
| `npm run build` (TypeScript y Vite) | Correcto. Bundle de 462 kB (144 kB con gzip). |
| `npm audit` | 0 vulnerabilidades. |
| Secretos en el historial de Git | Ninguno. Las dos coincidencias son un mensaje de error del workflow y una clave sintética de prueba. `.env` nunca se versionó. |

Quedó sin verificar: las pruebas de integración y la restauración completa (el motor de Docker estaba detenido), la auditoría de dependencias Python con `pip-audit` (no se pudo ejecutar en esta sesión) y la configuración real de la VM, que no está en el repositorio.

## Hallazgos

Severidad: **Alta** bloquea un hito o expone recursos; **Media** afecta la entrega o la seguridad de la demo; **Baja** es mantenimiento o robustez.

### A1 · Alta · El ensayo de restauración del corpus mixto fallará

Los hallazgos 1 y 2 de [estado-del-proyecto.md](estado-del-proyecto.md) siguen abiertos en el código.

- `backup` copia `embedding.json`, `openalex.json` y `epo_ops.json`, pero no `chat.json` ([recovery.py:97](../backend/app/recovery.py#L97)). [compose.recovery.yaml:22](../compose.recovery.yaml#L22) monta la carpeta restaurada sobre todo `/app/config`, y `create_app()` lee `chat.json` al importar el módulo ([main.py:58](../backend/app/main.py#L58), [main.py:309](../backend/app/main.py#L309)). La API restaurada termina antes de responder `/health`.
- [check_recovery.py:71](../scripts/check_recovery.py#L71) exige 100 documentos después del rollback y la [línea 51](../scripts/check_recovery.py#L51) fija el snapshot. La generación mixta tiene 106.
- Ninguna prueba arranca la API con la configuración restaurada; por eso CI no lo detectó.

Corrección: respaldar `config/chat.json` y exigirlo en `verify_backup` para los respaldos nuevos. Para los existentes, montar solo `embedding.json` en el Compose de recuperación o dejar que `chat_config()` use los valores por defecto del contrato. Leer el conteo esperado del manifiesto y comprobar una patente por ID. Añadir una prueba `backup → restore → create_app` sobre la carpeta restaurada.

### A2 · Alta · El chat desplegado no tiene control de acceso ni límites de uso

El repositorio indica que la VM se sirve por HTTP público. Vite acepta hosts `.duckdns.org` ([vite.config.ts:6](../frontend/vite.config.ts#L6)), el último commit adapta el frontend a «orígenes HTTP públicos» ([api.ts:67](../frontend/src/api.ts#L67)) y el CD despliega en una VM de Google Cloud. `POST /api/v1/chat` no exige identidad ni limita la tasa ([main.py:264](../backend/app/main.py#L264)). Cada envío con un `request_id` nuevo produce una recuperación híbrida y una llamada a Gemini.

Riesgo: quien conozca la URL puede agotar la cuota de la clave, o generar costo según el plan, y dejar el chat sin servicio durante la demo. `PRODUCT.md` exige ajustarse al presupuesto de demostración.

Corrección: restringir el acceso con el firewall de GCP (IP del equipo y de los evaluadores), autenticación básica en un proxy o un túnel SSH/IAP. Limitar por IP y fijar un tope diario de llamadas a Gemini en la API, que ya corre como proceso único. Configurar alertas o límites de presupuesto en la cuenta de la clave.

### A3 · Media · El contenedor web ejecuta el servidor de desarrollo de Vite

El [Dockerfile del frontend](../frontend/Dockerfile) compila `dist/` pero no lo usa: arranca `npm run dev`, que ejecuta `vite --host 0.0.0.0` ([package.json:10](../frontend/package.json#L10)). El [README](../README.md) lo reconoce en la línea 56: «El servidor web de Vite es para la demostración local». En la VM se sirven fuentes sin minificar y cientos de módulos por carga, con un servidor que Vite no recomienda exponer.

Corrección: un Dockerfile multietapa que sirva `dist/` con Caddy o nginx. El mismo servidor puede hacer de proxy para `/api`, terminar TLS y limitar la tasa (A2 y A4).

### A4 · Media · Sin HTTPS los datos viajan en claro y «Copiar referencia» falla en la VM

En un origen HTTP que no es localhost el navegador oculta las API de contexto seguro. El commit `3c4f393` sustituyó `crypto.randomUUID`, pero `navigator.clipboard` tampoco existe en ese contexto ([App.tsx:114](../frontend/src/App.tsx#L114)). En la VM el botón siempre termina en el aviso de copia manual, y copiar una referencia es criterio de aceptación de SCRUM-15. Preguntas y respuestas viajan sin cifrar.

Corrección: TLS en el proxy; Caddy obtiene certificados automáticamente para un dominio DuckDNS. Con HTTPS el reemplazo de `randomUUID` deja de ser necesario.

### A5 · Media · El chat no informa ni acota el tratamiento de las preguntas

- La vista de chat dice «Trabajamos con la colección local» ([Chat.tsx:257](../frontend/src/Chat.tsx#L257)) y no menciona que la pregunta, los fragmentos y el historial reciente se envían a Google Gemini.
- `chat_turns` conserva cada turno sin plazo y no hay forma de borrarlo. `GET /api/v1/chat/{id}` entrega la conversación a quien conozca el ID ([main.py:290](../backend/app/main.py#L290)). Los IDs son aleatorios y difíciles de adivinar; el riesgo aparece al compartir enlaces o capturas.

Corrección: un aviso de una línea en la vista de chat, una política de retención (vaciar `chat_turns` después de la evaluación) y un comando de CLI para borrar conversaciones.

### A6 · Media · El despliegue no se verifica ni está versionado

- El CD termina al levantar los contenedores, sin esperar `/api/v1/ready` ni probar una búsqueda; es el hallazgo 5 del estado. Además, el healthcheck de Compose usa `/health`, así que `web` arranca aunque no haya corpus publicado.
- `StrictHostKeyChecking=accept-new` en un runner efímero acepta cualquier clave de host en cada ejecución ([ci-cd.yml:196](../.github/workflows/ci-cd.yml#L196)). Conviene guardar la huella de la VM en un secreto y escribir `known_hosts`.
- Lo que hace pública la VM (proxy, override de Compose o reglas de firewall) no está en el repositorio. `git reset --hard` conserva archivos sin seguimiento, como un `compose.override.yaml`, de modo que el entorno puede diferir del código sin que se note.
- Las acciones de GitHub se fijan por etiqueta (`@v4`, `@v5`) y no por SHA.

### A7 · Media · La versión entregable no está identificada y el estado está desactualizado

- La única etiqueta, `v0.1.0`, apunta a `b21a366` (9 de noviembre), 16 commits detrás de `main`. SCRUM-15 pide identificar la revisión que se demostrará.
- Las versiones no coinciden: `pyproject.toml` y `package.json` dicen 0.1.0 y la API, 0.3.0.
- [estado-del-proyecto.md](estado-del-proyecto.md) afirma en la línea 22 que `main` de GitHub está en `56be95c` y que los módulos de retiro no tienen seguimiento. Hoy están en `46c5ec0` y `origin/main` coincide con `main`. Las líneas 48 y 51 hablan de 97 pruebas y de una suite que se detiene en Windows; hoy pasan 174 unitarias y 8 E2E.

Corrección: etiquetar el commit de la demo (por ejemplo, `v0.2.0`), alinear las versiones y actualizar el estado.

### A8 · Baja · Los errores internos se informan como fallos de dependencia

`reader()` convierte cualquier excepción del cuerpo, incluidos errores de programación, en un 503 «No hay conexión con la colección» y registra solo el nombre del tipo ([main.py:125](../backend/app/main.py#L125)). En el chat, un prompt que supera `max_prompt_chars` se informa como «Gemini no pudo generar una respuesta válida» ([service.py:125](../backend/app/chat/service.py#L125)). En la VM esto dificulta el diagnóstico. Usar `logger.exception` en el servidor, sin exponer la traza, y separar el error de presupuesto.

### A9 · Baja · Los contenedores se ejecutan como root

Ningún Dockerfile declara `USER`. Usar el usuario `node` en la imagen web y uno sin privilegios en la API. En Compose, añadir `cap_drop: [ALL]` y `security_opt: [no-new-privileges:true]`.

### A10 · Baja · Cada petición crea un cliente Qdrant nuevo

`qdrant_connection()` construye un cliente por solicitud ([qdrant.py:10](../backend/app/core/qdrant.py#L10)). qdrant-client 1.20 activa `check_compatibility` por defecto, que lanza un hilo con otra petición HTTP en cada construcción. La interfaz consulta `/ready` y `/corpus` cada 15 s por pestaña ([App.tsx:290](../frontend/src/App.tsx#L290)). Reutilizar un cliente en `app.state` o, como mínimo, pasar `check_compatibility=False`, como ya hace el historial ([history.py:39](../backend/app/chat/history.py#L39)).

### A11 · Baja · Las candidatas fallidas no se pueden retirar con la CLI

Un `build` interrumpido deja colecciones en Qdrant y una carpeta sin `manifest.json`. `retire` exige ese manifiesto ([retire.py:50](../backend/app/indexing/retire.py#L50)) y termina con `FileNotFoundError`, así que la limpieza debe hacerse a mano. Permitir retirar candidatas sin manifiesto cuando no tienen alias ni `published.json`.

### A12 · Baja · Sigue abierto el pendiente A-04 de la auditoría del 13 de noviembre

La versión de Qdrant que exige BM25 solo se comprueba al construir ([build.py:160](../backend/app/indexing/build.py#L160)); las consultas léxicas e híbridas no la revisan. Compose y CI fijan 1.20.0, así que el riesgo aparece al actualizar Qdrant. Comprobarla al arrancar la API o en `/ready` cuando la generación activa tenga BM25.

### Detalles menores

- `patents.jsonl` se abre sin `newline="\n"` ([epo_ops.py:233](../backend/app/ingestion/epo_ops.py#L233)). En Windows queda con CRLF y su hash depende del sistema; `openalex.py` sí fija el salto de línea.
- Los mensajes de conexión mencionan «la aplicación local» ([api.ts:93](../frontend/src/api.ts#L93)), lo que confunde en la VM.
- La ficha se titula «Ficha de la publicación» también para patentes ([App.tsx:143](../frontend/src/App.tsx#L143)).
- `contracts.py` vuelve a importar `re` dentro de dos funciones (líneas 34 y 429).
- `App.tsx` tiene 886 líneas; separar búsqueda, ficha y filtros facilitaría el mantenimiento.

## Fortalezas

- Contratos Pydantic con `extra="forbid"`, exportados y comparados en CI.
- Identificadores de generación validados antes de construir rutas; `checked_path` impide salir del respaldo y rechaza enlaces simbólicos.
- Pesos verificados por SHA-256 y cargados sin red; snapshots y selecciones con hashes y escrituras atómicas con `fsync`.
- Chat idempotente: bloqueos por solicitud y por conversación, `request_id_conflict` y reintentos sin turnos duplicados.
- Defensa ante inyección de instrucciones: reglas separadas de los datos, JSON como variable y no como plantilla, citas validadas contra el contexto. React renderiza texto sin `dangerouslySetInnerHTML`, los enlaces externos usan `rel="noreferrer"` y las URL se validan como `HttpUrl`.
- Credenciales con `SecretStr`, fuera de Git, de las imágenes y del navegador; la clave de OpenAlex viaja en un encabezado.
- Puertos de Compose publicados solo en localhost y CI con `permissions: contents: read`.

## Para el Sprint 3

Cuando el modelo devuelve citas inválidas, el chat guarda `rejection_reason="invalid_citations"` ([service.py:32](../backend/app/chat/service.py#L32)) pero muestra el mismo texto que ante evidencia insuficiente. Conviene contar ambos casos por separado en la evaluación; el dato ya está disponible en `GET /api/v1/chat/{id}`.

## Comprobaciones pendientes

```powershell
# Dependencias Python (descarga pip-audit)
.\.venv\Scripts\uv.exe export --frozen --no-hashes --no-emit-project -o "$env:TEMP\requirements-audit.txt"
.\.venv\Scripts\uvx.exe pip-audit -r "$env:TEMP\requirements-audit.txt" --no-deps --disable-pip
# Integración con Qdrant (requiere Docker)
docker compose up -d qdrant
$env:QDRANT_TEST_URL = 'http://127.0.0.1:6333'
.\.venv\Scripts\python.exe -m pytest -q -m integration
```

## Seguimiento al 9 de diciembre

Los números de línea de los enlaces corresponden a `3c4f393`. Las menciones a los hallazgos del estado del proyecto remiten a su revisión del 28 de noviembre, reemplazada por el [estado actual](estado-del-proyecto.md).

| Hallazgo | Situación |
| --- | --- |
| A1 | Corregido en el [PR #3](https://github.com/MaxiCV/Asistente/pull/3), pendiente de fusionar. Se confirmará en el ensayo de SCRUM-27. |
| A5 | Desde el [PR #2](https://github.com/MaxiCV/Asistente/pull/2), el selector de modelo avisa que Google recibe la pregunta, los fragmentos y los turnos recientes. Las conversaciones siguen sin plazo de retención ni forma de borrarlas. |
| A7 | El estado del proyecto está al día. La etiqueta y las versiones siguen sin alinearse. |
| A8 | Corregido en el [PR #4](https://github.com/MaxiCV/Asistente/pull/4), pendiente de fusionar. Los errores internos responden 500 `internal_error` y quedan en el registro de la API; un prompt demasiado largo responde 422 `prompt_budget_exceeded`. |
| A2–A4, A6 y A9–A12 | Abiertos. |

Las pruebas de integración se ejecutaron el 9 de diciembre. Con `main` y los PR #3 y #4 fusionados localmente pasaron 263 pruebas, incluida la restauración en un Qdrant vacío. Falta ejecutar `pip-audit`.
