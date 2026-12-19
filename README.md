# Asistente de revisión de literatura

Asistente local para investigar detección de caídas en el hogar mediante ML/DL. La colección activa, `s17_20261112_patents`, reúne 100 publicaciones científicas y seis patentes o solicitudes, incluida la de Óscar Rojas/USACH sobre consultas WAND ([selección](docs/patent-corpus-2026-11-12.md)). La web permite buscar en español e inglés en modo semántico, léxico (BM25) o híbrido, filtrar por fecha y tipo, leer fichas, copiar referencias y conversar sobre el contexto recuperado con Gemini o con un modelo local. Las respuestas citan sus fuentes, los seguimientos se reformulan con el historial y cada conversación conserva la generación de su primer turno. La CLI captura, construye, publica, respalda y restaura el corpus y retira generaciones históricas. La evaluación de relevancia y fidelidad sigue pendiente.

El [estado del proyecto](docs/estado-del-proyecto.md), revisado el 9 de diciembre, resume lo terminado, lo pendiente y los riesgos. El [índice de la documentación](docs/README.md) separa las guías vigentes de los registros de cada incremento, que conservan sus cifras y fechas originales.

## Requisitos

- Docker Desktop con contenedores Linux.
- Python 3.12 (versión usada: 3.12.14) para la CLI.
- Node 24.21.0 para desarrollo fuera de Docker.
- Clave de OpenAlex en `.env`, solo para comprobación y captura.
- Credenciales EPO OPS solo para nuevas capturas de patentes; `GEMINI_API_KEY` para generar respuestas de chat con Gemini.
- Opcional: [Ollama](https://ollama.com) 0.32.9 con `qwen2.5:7b` (4,7 GB) para el modelo local del chat.
- Espacio para imágenes, entorno virtual y pesos de E5-small.

Versiones directas fijadas en `pyproject.toml` y `frontend/package.json`; versiones transitivas y hashes en `uv.lock` y `frontend/package-lock.json`. Qdrant 1.20.0. PyTorch se instala desde su índice CPU. La búsqueda, el chat y la evaluación comparten una sola operación de ranking; Gemini o un modelo local en Ollama generan las respuestas mediante LlamaIndex. Buscar y consultar historial no requieren un proveedor generativo. RAGAS queda para Sprint 3.

## Primer arranque en PowerShell

Desde la raíz del repositorio:

```powershell
.\scripts\bootstrap.ps1 -Python python
```

El script crea `.venv`, instala con el lockfile y crea directorios locales. Si Python no está en PATH, pasar su ruta mediante `-Python`. No modifica una configuración `.env` existente.

Configurar `OPENALEX_API_KEY` en `.env`. Obtenerla en [OpenAlex](https://openalex.org/settings/api). La clave no se guarda en Git, snapshots, imágenes Docker ni en la web.

```powershell
.\.venv\Scripts\python.exe -m app.cli check-openalex
.\.venv\Scripts\python.exe -m app.cli prepare-model
.\.venv\Scripts\python.exe -m app.cli check-model
docker compose up -d --build
.\.venv\Scripts\python.exe -m app.cli check-env
```

`prepare-model` es el único comando que descarga pesos. Fija el hash de revisión y registra hashes SHA-256 de los archivos. `check-model` y la API usan rutas locales, `local_files_only=True` y modo offline; comprueban los archivos antes de cargar.

- Web: http://localhost:5173
- API y contrato interactivo: http://localhost:8000/docs
- Qdrant: http://localhost:6333/dashboard

La API puede tardar en arrancar por la primera carga del modelo. `/api/v1/health` responde 200 cuando el proceso está disponible. **`/api/v1/ready` responde 503 mientras no exista una generación publicada**, aunque Qdrant y el modelo ya funcionen. En este equipo está publicada `s17_20261112_patents`; un entorno nuevo necesita construir y publicar su colección con los comandos siguientes. El campo `chat` indica configuración local de clave, sin consultar Gemini ni condicionar la disponibilidad del buscador. `/api/v1/chat/providers` informa si cada modelo del chat puede responder.

Los puertos de Compose se publican solo en localhost. La CLI escribe el corpus. La API monta `data/` en modo de solo lectura con un subdirectorio escribible, `data/maintenance/`, para coordinar las paradas. En Qdrant escribe el historial en `chat_turns`. Ejecutar **un solo proceso API**, necesario para serializar turnos y reintentos. El servidor web de Vite es para la demostración local.

## Desarrollo sin reconstruir imágenes

```powershell
docker compose up -d qdrant
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
# En otra terminal:
npm --prefix frontend run dev -- --host 127.0.0.1
```

Detener antes los servicios `api` y `web` de Compose si ocupan esos puertos. Vite reenvía `/api` al backend; no requiere exponer credenciales al navegador.

## Conversación con fuentes

El selector «Modelo» de la conversación elige quién redacta cada respuesta. Recuperación, citas e historial no cambian. `config/chat.json` define los dos modelos, la recuperación híbrida y hasta cinco fragmentos, uno por documento. Gemini es el predeterminado; el navegador recuerda la última elección.

| Modelo | Requisito | Quién recibe la pregunta |
| --- | --- | --- |
| Gemini · `gemini-3.5-flash-lite` | `GEMINI_API_KEY` en `.env`; se admite el alias `GOOGLE_API_KEY`, con menor prioridad | Google: pregunta, fragmentos con metadatos y hasta cuatro pares de pregunta/respuesta recientes |
| Modelo local · `qwen2.5:7b` | Ollama en ejecución con el modelo descargado | Solo el equipo que ejecuta Ollama |

Preparar el modelo local una vez y mantener Ollama abierto:

```powershell
ollama pull qwen2.5:7b
ollama serve
```

La API nativa usa `OLLAMA_BASE_URL`, por defecto `http://127.0.0.1:11434`. En Compose, la API llega al Ollama del equipo por `host.docker.internal:11434` y este conserva la GPU; Docker Desktop no ofrece GPU AMD a los contenedores. Ollama no tiene autenticación; con Docker Desktop no hace falta `OLLAMA_HOST=0.0.0.0`, que lo abre a la red local. Sin Ollama instalado, el perfil `ollama` lo ejecuta en un contenedor, solo con CPU:

```powershell
$env:DOCKER_OLLAMA_URL = 'http://ollama:11434'
docker compose --profile ollama up -d
docker compose exec ollama ollama pull qwen2.5:7b
```

`config/chat.json` fija el digest del modelo; si Ollama tiene otra versión de `qwen2.5:7b`, el selector la muestra como no disponible. El 9 de diciembre, en una RX 6600 XT de 8 GB con Vulkan, cada respuesta tardó 11–16 s en una primera serie y 25–43 s en la [comprobación de SCRUM-21](docs/implementation-scrum-21.md#límites-observados), sin que se aclarara la diferencia; la primera carga añadió unos 10 s. Gemini tardó entre 1,6 y 6 s. Sin GPU, un modelo de 7B puede superar el plazo de 120 s.

Abrir «Conversación», elegir el modelo, enviar una pregunta y pulsar sus citas para abrir fichas de la misma generación. Sin ningún modelo el buscador sigue disponible.

Un seguimiento puede omitir el tema, como «¿Y cuáles se probaron en casa?». Antes de buscar, el modelo elegido lo reescribe como consulta autónoma a partir de los turnos recientes. Si falla o no responde en 10 s (Gemini) o 20 s (modelo local), se busca con la consulta anterior seguida de la pregunta actual. La conversación muestra la búsqueda usada cuando difiere de la pregunta. Cada envío aplica sus propios filtros y conserva la generación del primer turno. Reescribir añade una llamada al modelo: con Gemini, una solicitud más de la cuota. Los límites de evidencia distinguen resúmenes, metadatos y evidencia insuficiente; las citas comprueban pertenencia al contexto, no fidelidad semántica. Esa evaluación es parte de SCRUM-22.

Si el modelo elegido no está disponible, agotó su cuota o falló, el mensaje lo indica y «Editar pregunta» permite enviarla con el otro. Si la pregunta y los fragmentos superan el límite de entrada del modelo, hay que editarla o cambiar de modelo. Cuando no se recupera ningún fragmento, el turno lo dice sin llamar al modelo; si había filtros, «Quitar filtros» los limpia y devuelve la pregunta al cuadro. Un error interno no muestra detalles: queda en el registro de la API. Códigos y mensajes: [contratos](docs/contracts/README.md#conversación-e-historial).

La pestaña conserva el identificador de conversación y el envío pendiente en `sessionStorage`; recargar recupera el hilo desde Qdrant. «Reintentar el mismo envío» conserva el ID y evita duplicar un turno guardado. «Nueva conversación» inicia otro hilo, sin borrar el anterior. El respaldo de corpus **no incluye el historial**. No se admite ejecutar varias réplicas de la API en este incremento.

## CLI y contratos

```powershell
.\.venv\Scripts\python.exe -m app.cli --help
.\.venv\Scripts\python.exe -m app.cli export-schemas
.\.venv\Scripts\python.exe -m app.cli create-collections mi_generacion
.\.venv\Scripts\python.exe -m app.cli validate-review --snapshot data/snapshots/mi_snapshot
```

Crear colecciones no publica datos ni cambia los alias. La CLI construye nuevas generaciones sin sobrescribir las anteriores:

```powershell
# Elegir un identificador nuevo para cada construcción.
.\.venv\Scripts\python.exe -m app.cli build mi_generacion --snapshot data/snapshots/openalex_20261105_s12 --csv corpus/revision_corpus.csv
# Para una generación mixta con búsqueda léxica/híbrida:
.\.venv\Scripts\python.exe -m app.cli build mi_generacion_mixta --snapshot data/snapshots/openalex_20261105_s12 --csv corpus/revision_corpus.csv --patent-selection corpus/patent_selection.json --bm25
.\.venv\Scripts\python.exe -m app.cli publish mi_generacion
# Solo una versión previamente publicada y compatible:
.\.venv\Scripts\python.exe -m app.cli rollback mi_generacion_anterior
```

`build` comprueba snapshot/CSV, fragmenta sin truncar, vectoriza offline y verifica escrituras antes de finalizar el manifiesto. `publish` cambia ambos alias en una operación. Las generaciones publicadas se conservan para paginación, detalle y rollback. Para retirar una versión histórica, previsualizar el cambio con `retire` y aplicar con la API detenida, como se describe en la [guía de mantenimiento](docs/demo-local.md#retiro-de-una-generación-histórica). Un bloqueo `data/index-writer.lock` tras un cierre abrupto debe revisarse comprobando que no exista otro escritor antes de retirarlo.

- [Contratos y propiedad de datos](docs/contracts/README.md).
- [Arquitectura C4 y decisiones](docs/architecture/README.md).
- [Reglas de revisión del corpus](corpus/README.md) y [patentes reales, con el caso Óscar Rojas/USACH](docs/patent-corpus-2026-11-12.md).
- [Guion de demo y comandos de respaldo/restauración](docs/demo-local.md).
- [Registros de cada incremento](docs/README.md#registros-por-incremento), de SCRUM-10 a SCRUM-21.

## Captura y selección del corpus

`fetch` necesita red y la clave configurada. Usa las búsquedas y límites versionados en `config/openalex.json`. El corte es explícito y cada intento exige un identificador nuevo: no sobrescribe snapshots anteriores. «Completo» significa que terminó el lote configurado, no que se descargó toda la literatura.

```powershell
# Ejemplo de nueva captura: ajustar identificador y corte a la fecha de ejecución.
.\.venv\Scripts\python.exe -m app.cli fetch mi_snapshot --cutoff 2026-11-05
# Captura EPO OPS separada, con búsquedas y límites de config/epo_ops.json:
.\.venv\Scripts\python.exe -m app.cli fetch-patents mi_snapshot_patentes
.\.venv\Scripts\python.exe -m app.cli prepare-review --snapshot data/snapshots/mi_snapshot --csv corpus/mi_revision.csv --date 2026-11-05
.\.venv\Scripts\python.exe -m app.cli normalize --snapshot data/snapshots/mi_snapshot --output data/normalized/mi_captura
```

El último comando genera candidatos normalizados para revisar. Completar el CSV con decisiones, motivos y evidencia leída del título/resumen; nunca aprobar automáticamente todos los candidatos. `prepare-review` crea únicamente pendientes y exige un archivo nuevo.

La selección ya realizada se comprueba sin red:

```powershell
.\.venv\Scripts\python.exe -m app.cli validate-review --snapshot data/snapshots/openalex_20261105_s12 --csv corpus/revision_corpus.csv
.\.venv\Scripts\python.exe -m app.cli validate-review --snapshot data/snapshots/openalex_20261105_s12 --csv corpus/revision_piloto.csv
# Usar un directorio de salida nuevo en cada reproducción:
.\.venv\Scripts\python.exe -m app.cli normalize --snapshot data/snapshots/openalex_20261105_s12 --csv corpus/revision_corpus.csv --output data/normalized/mi_reproduccion
```

`normalize --csv` genera solo incluidos, resuelve identidades y rechaza contradicciones. Un snapshot incompleto o con hashes incorrectos no puede usarse. Los archivos crudos están en `data/` y fuera de Git: respaldarlos junto con los CSV. Reconsultar OpenAlex puede producir otros resultados; para reproducir exactamente se necesita el snapshot original. Ninguno de estos comandos publica datos en Qdrant.

## Comprobaciones

```powershell
.\.venv\Scripts\ruff.exe check backend
.\.venv\Scripts\ruff.exe format --check backend
.\.venv\Scripts\python.exe -m pytest -q -m 'not integration'
$env:QDRANT_TEST_URL = 'http://127.0.0.1:6333'
.\.venv\Scripts\python.exe -m pytest -q -m integration
npm --prefix frontend run build
# Instalar Chromium una vez; en Windows con Edge puede usarse PLAYWRIGHT_CHANNEL=msedge.
npm --prefix frontend exec -- playwright install chromium
npm --prefix frontend run test:e2e
# Medición HTTP funcional; iniciar una API nueva para medir consultas sin caché previa.
.\.venv\Scripts\python.exe scripts/check_search.py --output data/checks/search.json
# Opcional, consume cuota Gemini, guarda turnos reales y escribe docs/evidence/scrum-21-chat-gemini.json:
.\.venv\Scripts\python.exe scripts/check_chat.py
# Igual con el modelo local; no consume cuota y escribe docs/evidence/scrum-21-chat-local.json:
.\.venv\Scripts\python.exe scripts/check_chat.py --provider local
```

Las pruebas de integración crean y eliminan solo colecciones y alias de prueba identificados por UUID. No modifican los alias `documents` y `passages`. Los datos sintéticos se usan únicamente en tests; los CSV de `corpus/` referencian registros reales de OpenAlex.

## Despliegue en la VM

Cada push a `main` que supera la verificación se despliega en la VM de Google Cloud. El workflow entra por SSH, lleva `~/Asistente` al commit con `git reset --hard`, reconstruye `api` y `web` con Compose y borra las imágenes que quedan sin uso. La imagen de la API instala las dependencias antes de copiar el código, así que un cambio en `backend/` no reinstala PyTorch. El reset conserva los archivos sin seguimiento, como `.env` y `data/`, y descarta los cambios locales en archivos versionados.

La IP de la VM cambia, así que tanto la web como el SSH pasan por un túnel de Cloudflare. `cloudflared` corre en la VM como servicio del sistema, configurado desde el panel de Cloudflare y fuera de este repositorio. El dominio está registrado en name.com y usa los nameservers de Cloudflare.

| Ruta del túnel | Servicio |
| --- | --- |
| `oriongroup.dev` | `http://127.0.0.1:5173` |
| `ssh.oriongroup.dev` | `ssh://localhost:22` |

Secretos de GitHub Actions:

- `GCP_VM_HOST`: la ruta SSH del túnel, `ssh.oriongroup.dev`.
- `GCP_VM_USER`: el usuario de la VM.
- `GCP_VM_SSH_KEY`: la clave privada cuya clave pública figura en `~/.ssh/authorized_keys` de ese usuario.

## Persistencia y credenciales

`docker compose stop` detiene servicios conservando volúmenes. `docker compose start` los reinicia. `docker compose down` conserva volúmenes; **añadir `-v` los elimina** y no forma parte del procedimiento normal.

El comando `backup --output <directorio_nuevo>` respalda la generación activa mediante snapshots nativos, sus alias, procedencia, configuración y pesos locales. `restore --backup <respaldo> --output <directorio_nuevo>` exige un Qdrant vacío. Seguir la [guía de recuperación](docs/demo-local.md); conservar también código e imágenes Docker. No basta con conservar el CSV para recuperar pesos y generaciones. Los alias de Qdrant son la autoridad de la generación activa.

`.env.example` contiene solo nombres y valores públicos. La comprobación OpenAlex usa un encabezado Authorization y devuelve únicamente estado y cuota permitida. Rotar una clave desde OpenAlex y reemplazarla en `.env`; reiniciar la CLI para leer el valor nuevo. La API no recibe esa clave en Compose.

