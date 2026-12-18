# Demo local y recuperación — SCRUM-14 y SCRUM-27

Demo verificada el 7 de noviembre de 2026; restauración del corpus mixto preparada el 9 de diciembre de 2026. Ejecutar desde `Asistente` en PowerShell.

El recorrido de demostración se ensayó con la colección de 100 publicaciones del Sprint 1. La restauración describe el ensayo de SCRUM-27 con el corpus mixto `s17_20261112_patents`: 106 documentos, de los que 100 son publicaciones y 6 son patentes o solicitudes.

## Preparar y mostrar

```powershell
docker compose up -d --build
.\.venv\Scripts\python.exe -m app.cli check-env
Invoke-RestMethod http://localhost:8000/api/v1/ready
```

Esperar `status: ready` antes del recorrido. La salud del proceso no sustituye este chequeo: también deben estar disponibles Qdrant, el modelo y el corpus. Abrir <http://localhost:5173/>.

1. Comprobar cobertura: **100 publicaciones, 90 con resumen y 10 solo con metadatos**.
2. Pulsar «Detección de caídas con cámaras»; revisar orden y paginación. Cada publicación aparece una vez.
3. Abrir una ficha, revisar resumen, procedencia y DOI; copiar la referencia.
4. Buscar «Wearable fall detection at home»; probar tipo y fechas.
5. Usar fecha inicial `2099-01-01`: mostrar el estado vacío. Agregar fecha final `2020-01-01`: mostrar el error de intervalo. Limpiar filtros.
6. Explicar que los documentos sin resumen se recuperan solo por título. No se usa texto completo ni se genera todavía una respuesta.

Las consultas demuestran funcionamiento, no relevancia validada. RAGAS, juicios de relevancia y comparación de recuperadores corresponden a SCRUM-22. Este recorrido es el del Sprint 1: no incluye patentes, BM25, búsqueda híbrida ni chat, disponibles desde el Sprint 2.

## Crear respaldo comprobado

```powershell
$respaldo = 'data/backups/nombre_nuevo'
.\.venv\Scripts\python.exe -m app.cli backup --output $respaldo
```

El destino debe ser nuevo. El comando toma el bloqueo del escritor y respalda **solo la generación activa**: snapshots nativos de ambas colecciones, alias, manifiesto y recibo de publicación, captura OpenAlex original, selección y capturas EPO de las patentes, CSV usado, configuración pública (`embedding.json`, `openalex.json`, `chat.json` y, con patentes, `epo_ops.json`), dependencias fijadas, registros y pesos locales. Verifica procedencia, integridad y contenido del índice antes de respaldar. Publica `backup.json` al final; sin ese archivo el respaldo no está completo. No copia `.env`, credenciales ni cachés.

Desde SCRUM-27, `backup.json` declara el formato 2: `restore` exige `config/chat.json` y, si la generación tiene patentes, `config/epo_ops.json`. Los respaldos de formato 1, anteriores a ese cambio, se siguen restaurando sin esos archivos. `data/backups/s17_20261112_patents` es de formato 1.

Los alias se guardan aparte porque los snapshots de colección no los incluyen. Véase la [documentación de snapshots de Qdrant](https://qdrant.tech/documentation/snapshots/).

El paquete sirve para recuperar datos y configuración con esta versión del código. **No incluye el código fuente ni las imágenes Docker**: conservar también el repositorio y las imágenes ya construidas para una instalación sin Internet. No reemplaza un respaldo de todas las generaciones históricas. Copiar el paquete completo a otro disco permite sobrevivir a la pérdida del disco de trabajo.

## Ensayo de restauración aislada

`data/recovery/backup` y `data/recovery/restored` conservan el ensayo de SCRUM-14 con `s13_20261105_v2`. No reutilizarlos: `restore` exige un directorio nuevo y un Qdrant vacío. La variable `RECOVERY_DIR` elige la carpeta restaurada para `compose.recovery.yaml` y `scripts/check_recovery.py`, sin editar archivos. Sin definirla, ambos usan `data/recovery/restored`.

| Criterio de SCRUM-27 | Dónde se comprueba |
| --- | --- |
| Arranque | `/api/v1/ready` en el puerto 5174 responde `ready` con `s17_20261112_patents`. |
| Los dos alias | `restore` publica `documents` y `passages` juntos; `check_recovery.py` los registra en `aliases`. |
| Conteo del manifiesto | `check_recovery.py` compara `/corpus` con `document_count` del manifiesto (106) antes del piloto y después del rollback. |
| Patente por ID | `check_recovery.py` abre por ID las 6 patentes de la selección y busca una en los modos semántico, BM25 e híbrido. |
| Chat con citas | `check_chat.py`, en el paso aparte con acceso al proveedor. |

Antes de empezar:

- Construir las imágenes desde la revisión que se ensaya: `docker compose build api web`. La API restaurada usa la `config/` de esa imagen, salvo `embedding.json`. Ese archivo se monta desde la carpeta restaurada porque está ligado al índice y a los pesos respaldados. Por eso arranca también con respaldos de formato 1, que no traen `chat.json`.
- Mantener encendido el Qdrant principal (`docker compose up -d qdrant`). `check_recovery.py` lo lee para comparar y comprueba que no cambie.
- Comprobar que no quede el volumen de un ensayo anterior: `docker volume ls --filter name=asistente-recovery`. Si aparece, no reutilizarlo y añadir `-p asistente-recovery-s27` a cada comando con `compose.recovery.yaml`.

```powershell
$env:RECOVERY_DIR = './data/recovery/s27_restored'
$respaldo = 'data/backups/s17_20261112_patents'
docker compose -f compose.recovery.yaml up -d qdrant
$env:QDRANT_URL = 'http://127.0.0.1:6335'
.\.venv\Scripts\python.exe -m app.cli restore --backup $respaldo --output $env:RECOVERY_DIR
Remove-Item Env:QDRANT_URL
docker compose -f compose.recovery.yaml up -d api web
Invoke-RestMethod http://127.0.0.1:5174/api/v1/ready
```

Repetir la última consulta hasta obtener `status: ready` e `index_generation: s17_20261112_patents`, porque el modelo tarda en cargar. Abrir <http://localhost:5174/>. La API restaurada usa una red interna sin ruta a Internet; el frontend ofrece acceso local y Qdrant permite administración en `127.0.0.1:6335`. La API no recibe claves de OpenAlex, EPO OPS ni Gemini.

`restore` verifica hashes, modelo, manifiestos, CSV y selección de patentes antes de escribir. Exige Qdrant **1.20.0**, vacío y exclusivo, además de un directorio nuevo. Restaura primero los datos y valida ambas colecciones y el catálogo de patentes; solo después publica los dos alias juntos. No se debe ejecutar otro escritor en el destino durante la restauración.

Si falla una carga, conservar el destino para diagnóstico: no hay rollback automático ni se publican alias antes de validar las dos colecciones. Corregir la causa y usar un destino nuevo y vacío. Un respaldo alterado se rechaza antes de modificar Qdrant.

```powershell
# Verifica dentro del contenedor que OpenAlex y el acceso TCP externo están bloqueados.
Get-Content -Raw scripts/check_offline.py | docker compose -f compose.recovery.yaml exec -T api python -
# Compara payloads y vectores, comprueba conteo y patentes, construye el piloto real y vuelve atrás.
.\.venv\Scripts\python.exe scripts/check_recovery.py
# Comprueba persistencia; esperar ready otra vez al reiniciar el modelo.
docker compose -f compose.recovery.yaml restart
Get-Content -Raw scripts/check_offline.py | docker compose -f compose.recovery.yaml exec -T api python -
```

`check_recovery.py` escribe solo en el Qdrant de recuperación y en la carpeta restaurada. Lee el conteo esperado del manifiesto de la generación restaurada y abre por ID cada patente de su `patent_selection.json`. Construye en cada ejecución una generación piloto nueva con `corpus/revision_piloto.csv` y el snapshot del manifiesto, la publica y vuelve a la generación restaurada. Lee el corpus principal para comparar y comprueba que no cambió. Deja la evidencia en `docs/evidence/scrum-27-recovery.json`; `--output` cambia la ruta.

En <http://localhost:5174/>, comprobar a mano los modos semántico, BM25 e híbrido y el filtro «Patentes y solicitudes», que deja 6 documentos. Abrir la ficha de `US.2016189026.A1`.

Si el respaldo es de formato 2, comparar su configuración del chat con la de la versión instalada. Si no hay salida, coinciden. Registrar cualquier diferencia como incidencia: la API restaurada y la del paso siguiente usan la de la versión instalada.

```powershell
git diff --no-index -- config/chat.json "$env:RECOVERY_DIR/config/chat.json"
```

### Chat con citas sobre la colección restaurada

La red del ensayo es interna, así que la API restaurada no llega ni a Gemini ni a Ollama, y su chat responde `llm_unavailable`. No conectarla: el aislamiento es lo que comprueba `check_offline.py`. Para verificar el chat, iniciar en el equipo otra API de la misma versión, con acceso al proveedor, sobre el Qdrant y la carpeta restaurados:

```powershell
$env:QDRANT_URL = 'http://127.0.0.1:6335'
$env:ASISTENTE_DATA_DIR = "$env:RECOVERY_DIR/data"
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Esta API lee `GEMINI_API_KEY` de `.env` y `config/` del repositorio, y usa el Ollama del equipo. Guarda el historial solo en el Qdrant de recuperación (`chat_turns` en el puerto 6335). Cuando <http://127.0.0.1:8001/api/v1/ready> responda `ready`, abrir otra ventana de PowerShell en `Asistente`:

```powershell
.\.venv\Scripts\python.exe scripts/check_chat.py --url http://127.0.0.1:8001/api/v1 --provider gemini --output docs/evidence/scrum-27-chat.json
```

El informe debe terminar con `passed: true`: todos los casos son válidos y la generación activa no cambia. Entre otras comprobaciones, las citas pertenecen al contexto, la pregunta sobre WAND cita `US.2016189026.A1` y la pregunta fuera de dominio termina en evidencia insuficiente. Para el modelo local, repetir con `--provider local --output docs/evidence/scrum-27-chat-local.json`. Al terminar, detener Uvicorn con Ctrl+C y quitar las variables en su ventana:

```powershell
Remove-Item Env:QDRANT_URL, Env:ASISTENTE_DATA_DIR, Env:HF_HUB_OFFLINE, Env:TRANSFORMERS_OFFLINE
```

### Cierre del ensayo

Registrar en SCRUM-27 la revisión (`git rev-parse --short HEAD`), los dos informes y las incidencias. Después, detener la instancia de recuperación:

```powershell
docker compose -f compose.recovery.yaml stop
```

La demo principal sigue en el puerto 5173. No usar `down -v`: elimina los volúmenes.

## Fallos y vuelta a la generación anterior

- Captura interrumpida con Ctrl+C: snapshot incompleto, registros parciales conservados, no elegible para indexar; repetir con ID nuevo.
- Build interrumpido con Ctrl+C: ejecución fallida, candidata retenida, bloqueo liberado y corpus activo disponible; repetir con generación nueva.
- Terminación forzada o corte de energía: puede quedar el bloqueo `data/index-writer.lock` y un registro `running`. Detener/verificar que no exista otro escritor antes de retirar manualmente ese bloqueo. No publicar una candidata sin manifiesto validado. Las pruebas automatizadas de interrupción cubren Ctrl+C simulado, no un corte físico de energía.
- Timeout al publicar: si ambos alias ya apuntan a la candidata, se reconcilia como éxito; si no se confirma, se informa fallo y se inspecciona el estado antes de reintentar.
- Rollback: `python -m app.cli rollback <generacion_publicada>` valida la generación y cambia ambos alias en una operación. No modifica los documentos históricos.
- Modelo ausente, corpus inconsistente o dependencia caída: respuesta 503; no se representa como una lista vacía. Una versión retirada solicitada por un lector devuelve 409 y permite reiniciar la búsqueda.

## Retiro de una generación histórica

Usar la CLI desde la raíz del repositorio y con el mismo directorio de datos y servidor Qdrant que la API. Antes del primer mantenimiento, actualizar todas las instancias de la API a esta versión. En Compose se actualiza con `docker compose up -d --build api`. Cada proceso registra su presencia en `data/maintenance/` mientras está en ejecución.

1. Elegir la generación y previsualizar la operación. Revisar en la salida la generación activa, la reservada para rollback y los nombres de las colecciones que se eliminarían.

   ```powershell
   $generacion = 'id_de_la_generacion_historica'
   .\.venv\Scripts\python.exe -m app.cli retire $generacion
   ```

2. Detener todas las instancias que sirven ese corpus, incluidas las iniciadas con Uvicorn fuera de Compose. Mantener Qdrant encendido. El comando comprueba que la versión anterior sigue disponible para rollback y rechaza retirar la activa, la anterior o cualquier colección protegida por un alias.

   ```powershell
   docker compose stop api
   .\.venv\Scripts\python.exe -m app.cli retire $generacion --apply
   ```

3. Si falla tras eliminar una colección, corregir la causa y repetir el mismo comando con la API detenida. El marcador `retired.json` se escribe antes del primer borrado. El reintento elimina solo lo que falta. Una nueva previsualización de esa generación debe mostrar `collections: []`.

4. Reiniciar la API y consultar su disponibilidad cuando termine de cargar el modelo.

   ```powershell
   docker compose start api
   Invoke-RestMethod http://localhost:8000/api/v1/ready
   ```

El retiro elimina de Qdrant las colecciones de documentos y fragmentos de la generación elegida. Conserva los manifiestos, los registros y el historial de conversación. Una consulta a la versión retirada devuelve HTTP 409 (`generation_retired`). El usuario puede iniciar una búsqueda en la versión activa.

Si un cierre forzado deja un marcador `api-*` o `exclusive` en `data/maintenance/`, comprobar que todas las API y los procesos de mantenimiento asociados a esos datos estén detenidos antes de quitar manualmente el marcador abandonado. Conservar `retired.json` para poder reanudar el retiro.
