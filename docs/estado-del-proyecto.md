# Nexo · Estado y plan de entrega

Revisión del 28 de noviembre de 2026. El proyecto entra en el Sprint 2 con el buscador y el chat implementados. El primer hito sigue abierto. Las prioridades son identificar la versión entregable, ensayar la recuperación del corpus mixto y obtener en el Sprint 3 evidencia de la calidad de búsqueda y de las respuestas.

## Dónde encontrar cada cosa

| Para… | Consultar |
| --- | --- |
| Revisar objetivos, alcance y calendario académico | `propuesta_asistente_id/main.tex`, en la carpeta que acompaña al repositorio. `IA_2.pdf` es el antecedente del 25 de octubre. |
| Instalar, iniciar y utilizar el producto | [README](../README.md), [guía de demo y recuperación](demo-local.md) y [contexto del producto](../PRODUCT.md). |
| Entender el diseño implementado | [Arquitectura C4](architecture/README.md), [modelo Structurizr](architecture/workspace.dsl) y [contratos de la API](contracts/README.md). La arquitectura de la carpeta de propuesta documenta el diseño académico. |
| Revisar publicaciones y patentes | [Selección científica](../corpus/README.md) y [selección de patentes](patent-corpus-2026-11-12.md). El CSV operativo está en `Asistente/corpus/`. La propuesta conserva el encabezado inicial. |
| Localizar resultados y decisiones | [Evidencia por incremento](evidence/), [verificación del chat](implementation-scrum-18.md) y [tablero del proyecto](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-7). Los snapshots, pesos y respaldos están en `data/` fuera de Git. `tmp/` en la carpeta superior contiene copias de revisión y salidas de compilación. |

## Qué está terminado y qué sigue abierto

| Entrega | Estado comprobado | Evidencia |
| --- | --- | --- |
| Corpus científico | 100 publicaciones incluidas, 90 con resumen. Supera el mínimo del 80 %. El piloto de 20 ya forma parte de la selección. | [Revisión del corpus](../corpus/README.md) |
| Colección mixta | La generación publicada registrada `s17_20261112_patents` reúne 100 publicaciones y 6 patentes o solicitudes. En total son 106 documentos, 96 con resumen y 109 fragmentos. Una solicitud sobre WAND se incorporó como caso externo al dominio. | [Selección y publicación de las patentes](patent-corpus-2026-11-12.md) |
| Búsqueda y conversación | Están implementados los modos semántico, BM25 e híbrido, filtros, fichas, referencias e historial por generación. Jira marca SCRUM-16 a SCRUM-19 como finalizadas. | [Implementación](implementation-scrum-18.md) y [verificación funcional](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-19) |
| Mantenimiento de generaciones | SCRUM-26 figura finalizada y el comando `retire` está en la copia de trabajo. Al revisar, `main` de GitHub apuntaba a `56be95c` y los módulos de retiro y coordinación estaban sin seguimiento local. Una instalación desde ese commit carece de ese cambio. | [Cierre técnico del 22 de noviembre](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-26) y [versión de GitHub](https://github.com/MaxiCV/Asistente/commit/56be95c5d08e54322d4519aa116a7fb7cb433603) |
| Calidad de recuperación y generación | Hay pruebas de funcionamiento y seis consultas registradas con Gemini. Quedan por medir la pertinencia de los resultados y el respaldo de cada afirmación. | [Comprobaciones del chat](evidence/scrum-18-checks.json) y [criterios de evaluación](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-22) |

## Orden de trabajo

| Cuándo | Pendiente | Criterio de cierre |
| --- | --- | --- |
| Ahora · hito previsto para el 26 nov. | [SCRUM-15 · Aceptar el buscador](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-15). Identificar la revisión de código que se demostrará e integrar los archivos de mantenimiento que esa versión requiera. | Desde esa revisión se puede buscar, filtrar, abrir la fuente y copiar una referencia. Adjuntar cobertura del corpus, instrucciones, revisión y retrospectiva. |
| Antes del hito 2 · ensayo previsto 15–16 dic. | [SCRUM-27 · Ensayar instalación y restauración](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-27). Resolver las dos incompatibilidades de restauración descritas abajo. | En un entorno vacío y aislado, restaurar los dos alias del corpus mixto, verificar los tres modos, filtros y ficha. Verificar también el chat con referencias en un entorno con acceso al proveedor. Registrar versión, incidencias y recuperación. |
| 17 dic. | [SCRUM-20 · Aceptar búsqueda híbrida y conversación](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-20). Reunir la verificación funcional y el ensayo de instalación. | Demo de publicación y patente, conversación con fuente, caso de evidencia insuficiente, revisión y retrospectiva registradas. |
| 18–24 dic. | [SCRUM-21 · Preguntas de seguimiento](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-21). Hoy la recuperación usa la pregunta actual. El historial llega al generador después de seleccionar los pasajes. | Tras preguntar por sensores de caídas, «¿Y cuáles se probaron en casa?» recupera evidencia del tema anterior, mantiene la generación y respeta un cambio de filtro. Probar también el caso sin evidencia. |
| 18–31 dic. | [SCRUM-22 · Evaluar y documentar](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-22). Congelar la generación, los filtros y la configuración. Preparar consultas ES/EN y sus IDs relevantes, y ejecutar los tres modos con el mismo `k`. | Informar precisión y recall sobre IDs documentales únicos, Hit@5, latencias p50/p95 y revisión de afirmaciones con RAGAS y juicio humano. Meta de Hit@5 de al menos 8 de 10 consultas con un relevante entre los cinco primeros. Informar aparte las consultas sin relevantes conocidos. |
| 28–31 dic. y 4–7 ene. | [SCRUM-23 · Preparar entrega](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-23), [SCRUM-24 · Verificar despliegue](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-24) y [SCRUM-25 · Entrega final](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-25). | Repetir el recorrido en el entorno acordado del 4 al 6 de enero de 2027. Entregar el 7 de enero la versión identificada, acceso, guía, informe de resultados y límites. |

## Hallazgos que afectan a la entrega

1. **La API restaurada necesita `config/chat.json` para arrancar.** El respaldo mixto superó `verify_backup`. Al ejecutar el lector de configuración sobre ese respaldo, `chat_config()` devolvió `FileNotFoundError`. El Compose de recuperación monta la carpeta restaurada sobre todo `/app/config`, lo que oculta el archivo incluido en la imagen. Para los respaldos nuevos, incluir la configuración pública del chat. Para los existentes, cargar la configuración correspondiente a la versión de la aplicación. Aceptar la corrección cuando la API restaurada alcance `/ready` sin clave de Gemini y la búsqueda funcione. [Respaldo y validación](../backend/app/recovery.py) · [Configuración](../backend/app/core/config.py) · [Compose de recuperación](../compose.recovery.yaml)
2. **El ensayo anterior comprueba otra colección.** `data/recovery/backup` corresponde a `s13_20261105_v2`. El respaldo mixto está en `data/backups/s17_20261112_patents`. El guion de recuperación exige literalmente 100 documentos después del rollback y la red del ensayo deja la API sin salida a Gemini. Leer la cantidad esperada del manifiesto, comprobar al menos una patente por ID y preparar un paso con acceso al proveedor para el chat. Conservar el ensayo sin conexión para el buscador. [Guía](demo-local.md) · [Guion de comprobación](../scripts/check_recovery.py)
3. **La ficha de una cita puede mostrar mejor la evidencia.** El backend conserva `passage_id`, pero al abrir una cita la interfaz envía el ID del documento y la generación. Mostrar el pasaje utilizado y destacar la parte del resumen correspondiente facilitaría contrastar afirmaciones, especialmente cuando un documento tiene varios fragmentos. [Contratos](../backend/app/contracts.py) · [Interfaz del chat](../frontend/src/Chat.tsx)
4. **La evaluación necesita juicios por pregunta.** El CSV selecciona documentos para el corpus y sus anotaciones se hicieron a partir de títulos y resúmenes. Para Sprint 3, justificar la relevancia de cada ID respecto de cada consulta, conservar los juicios humanos y revisar qué afirmación respalda cada pasaje. Desagregar ES/EN y resumen/solo título. La solicitud WAND sirve como control fuera del dominio de caídas. Las diez consultas permiten describir el desempeño de esta muestra. [Criterios del corpus](../corpus/README.md) · [Evaluación acordada](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-22)
5. **El despliegue automatizado termina al levantar los contenedores.** Si se utiliza la VM para la demo, añadir una comprobación de `/api/v1/ready` y una búsqueda que abra una ficha de la generación prevista. Esto detectaría una VM con el proceso web activo pero sin corpus publicado. [Flujo de despliegue](../.github/workflows/ci-cd.yml)

## Comprobaciones del 28 de noviembre

| Comprobación | Resultado |
| --- | --- |
| Backend | Pasaron 97 pruebas seleccionadas de contratos, generaciones, revisión del corpus, normalización y conectores. Ruff aprobó el análisis y el formato de los 56 archivos de `backend/`. |
| API y web | Los 38 archivos JSON de contratos, incluido OpenAPI, coinciden con el código. La compilación TypeScript/Vite terminó correctamente. |
| Datos de recuperación | El verificador del proyecto aceptó el respaldo mixto. La lectura de la configuración del chat desde ese mismo respaldo reprodujo la ausencia de `chat.json`. |
| Límites de esta ejecución | La suite completa quedó detenida al crear el socket local de `TestClient` en Windows y Playwright recibió acceso denegado al servidor local. El motor de Docker estaba inaccesible para repetir la integración con Qdrant y la restauración completa. La comprobación anterior de seis casos con Gemini está en el [registro de SCRUM-18](evidence/scrum-18-chat.json). |
