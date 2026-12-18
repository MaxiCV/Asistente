# Nexo · Estado y plan de entrega

Revisión del 9 de diciembre de 2026. Los hitos 1 y 2 se cerraron en Jira el 28 de noviembre. Del segundo queda una verificación: el ensayo de instalación y restauración del corpus mixto (SCRUM-27), previsto para el 15 y 16 de diciembre. Los seguimientos del chat (SCRUM-21), planificados para el Sprint 3, se adelantaron. Faltan la evaluación de calidad (SCRUM-22), el despliegue (SCRUM-23 y SCRUM-24) y la entrega del 7 de enero (SCRUM-25).

## Dónde encontrar cada cosa

| Para… | Consultar |
| --- | --- |
| Ver todos los documentos | [Índice de la documentación](README.md). |
| Revisar objetivos, alcance y calendario académico | `propuesta_asistente_id/main.tex`, en la carpeta que acompaña al repositorio y fuera de Git. `IA_2.pdf` es el antecedente del 25 de octubre. |
| Instalar, iniciar y utilizar el producto | [README](../README.md), [guía de demo y recuperación](demo-local.md) y [contexto del producto](../PRODUCT.md). |
| Entender el diseño implementado | [Arquitectura C4](architecture/README.md), [contratos de la API](contracts/README.md) y [sistema visual](../DESIGN.md). |
| Revisar publicaciones y patentes | [Selección científica](../corpus/README.md) y [selección de patentes](patent-corpus-2026-11-12.md). El CSV operativo está en `corpus/`. |
| Localizar resultados y decisiones | [Evidencia por incremento](evidence/), [auditoría técnica del 9 de diciembre](auditoria-2026-12-09.md) y épicas de Jira del [Sprint 2](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-7) y del [Sprint 3](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-8). Los snapshots, pesos y respaldos están en `data/`, fuera de Git. |

## Qué está terminado

| Entrega | Estado comprobado | Evidencia |
| --- | --- | --- |
| Corpus científico | 100 publicaciones incluidas, 90 con resumen; supera el mínimo del 80 %. El piloto de 20 forma parte de la selección (SCRUM-12). | [Revisión del corpus](../corpus/README.md) |
| Colección mixta | La generación activa `s17_20261112_patents` suma 6 patentes o solicitudes de EPO OPS (SCRUM-16) a las 100 publicaciones: 106 documentos, 96 con resumen y 109 fragmentos. Una solicitud sobre WAND sirve como caso externo al dominio. | [Selección y publicación de las patentes](patent-corpus-2026-11-12.md) |
| Búsqueda | Modo semántico (SCRUM-13), BM25 e híbrido (SCRUM-17), filtros de tipo y fecha, fichas, referencias y paginación fijada a una generación. | [SCRUM-13](implementation-scrum-13.md) y [SCRUM-17](implementation-scrum-17.md) |
| Conversación | Citas validadas contra el contexto, niveles de evidencia e historial fijado a la generación del primer turno (SCRUM-18 y SCRUM-19). Cada respuesta la redacta Gemini o `qwen2.5:7b` en Ollama, a elección (SCRUM-28). Los seguimientos se reformulan antes de buscar y cada error indica su causa (SCRUM-21, en el [PR #4](https://github.com/MaxiCV/Asistente/pull/4), pendiente de fusionar). | [SCRUM-18](implementation-scrum-18.md), [SCRUM-21](implementation-scrum-21.md) y comprobaciones con [Gemini](evidence/scrum-21-chat-gemini.json) y con el [modelo local](evidence/scrum-21-chat-local.json) |
| Mantenimiento del corpus | Construcción, publicación, rollback, respaldo y restauración, ensayada en el Sprint 1 (SCRUM-14). Retiro controlado de generaciones históricas (SCRUM-26), ya en `main`. | [Guía de mantenimiento](demo-local.md) |
| Hitos | [SCRUM-15](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-15) (buscador semántico local) y [SCRUM-20](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-20) (búsqueda híbrida y conversación), cerrados el 28 de noviembre. | Jira |

Desde la revisión del 28 de noviembre se resolvieron los dos hallazgos que habrían hecho fallar el ensayo de restauración: el respaldo no incluía `config/chat.json` y el guion exigía 100 documentos. La corrección está en el [PR #3](https://github.com/MaxiCV/Asistente/pull/3), pendiente de fusionar.

## Qué falta

| Cuándo | Pendiente | Criterio de cierre |
| --- | --- | --- |
| Antes del ensayo | Revisar y fusionar el [PR #3](https://github.com/MaxiCV/Asistente/pull/3) (respaldo y ensayo del corpus mixto) y el [PR #4](https://github.com/MaxiCV/Asistente/pull/4) (seguimientos y errores del chat). No comparten archivos. | Ambos en `main` antes de construir las imágenes del ensayo. |
| 15–16 dic. | [SCRUM-27 · Ensayar instalación y restauración](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-27), según la [guía](demo-local.md). | En un entorno vacío y aislado, restaurar los dos alias del corpus mixto y verificar los tres modos, los filtros y la ficha de una patente. Verificar también el chat con referencias en un entorno con acceso al proveedor. Registrar versión, incidencias y recuperación. |
| 18–31 dic. | [SCRUM-22 · Evaluar y documentar](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-22). Congelar la generación, los filtros y la configuración. Preparar consultas ES/EN con sus IDs relevantes y ejecutar los tres modos con el mismo `k`. | Precisión y recall sobre IDs documentales únicos, Hit@5, latencias p50/p95 y revisión de afirmaciones con RAGAS y juicio humano. Meta: al menos 8 de 10 consultas con un relevante entre los cinco primeros. Informar aparte las consultas sin relevantes conocidos. |
| 28 dic.–7 ene. | [SCRUM-23 · Preparar el despliegue final](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-23), [SCRUM-24 · Desplegar y verificar el MVP](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-24) y [SCRUM-25 · Entrega final](https://usach-team-nkit7ccq.atlassian.net/browse/SCRUM-25). Antes, atender los hallazgos 1 a 4 y decidir si la VM ofrece el modelo local (hallazgo 7). | Repetir el recorrido en el entorno acordado del 4 al 6 de enero de 2027. Entregar el 7 de enero la versión identificada, acceso, guía, informe de resultados y límites. |

## Hallazgos que afectan a la entrega

1. **El despliegue automático nunca se ha completado.** Cada push a `main` ejecuta el despliegue en la VM de Google Cloud, y las ocho ejecuciones fallaron. El 9 de noviembre y el 3 de diciembre la VM rechazó la autenticación SSH (`Permission denied (publickey)`). El 16 y el 28 de noviembre y el 9 de diciembre se agotó el tiempo de conexión, como ocurre con la VM apagada, que es su estado actual. Mientras siga apagada, cada fusión en `main` terminará con el despliegue fallido; la verificación de CI no se ve afectada. Para SCRUM-23, encender la VM, comprobar que acepta el usuario y la clave de los secretos `GCP_VM_USER` y `GCP_VM_SSH_KEY` y repetir el despliegue. El flujo termina al levantar los contenedores, sin esperar `/api/v1/ready` ni probar una búsqueda ([auditoría A6](auditoria-2026-12-09.md#a6--media--el-despliegue-no-se-verifica-ni-está-versionado)).
2. **La demo publicada no tiene control de acceso ni HTTPS.** Quien conozca la URL puede agotar la cuota de Gemini. La web se sirve con el servidor de desarrollo de Vite y, sin HTTPS, las preguntas viajan sin cifrar y «Copiar referencia» falla. Las conversaciones se guardan sin plazo y no hay forma de borrarlas (auditoría A2 a A5).
3. **La versión entregable no está identificada.** La única etiqueta, `v0.1.0`, va 19 commits detrás de `main`. Los paquetes dicen 0.1.0 y la API, 0.3.0 (auditoría A7).
4. **El recorrido de la guía de demo es el del Sprint 1.** Usa la colección de 100 publicaciones y no muestra patentes, BM25 ni el chat. Hay que actualizarlo antes de verificar el despliegue.
5. **La ficha de una cita no muestra el fragmento citado.** El backend conserva `passage_id`, pero la interfaz abre la ficha con el ID del documento y la generación. Mostrar el pasaje utilizado facilitaría contrastar cada afirmación, sobre todo en documentos con varios fragmentos.
6. **La evaluación necesita juicios por pregunta.** El CSV selecciona documentos para el corpus a partir de títulos y resúmenes. Para SCRUM-22, justificar la relevancia de cada ID respecto de cada consulta, conservar los juicios humanos y desagregar ES/EN y resumen/solo título. La solicitud WAND sirve como control fuera del dominio.
7. **El modelo local tiene latencia variable.** El 9 de diciembre, con la misma GPU, `qwen2.5:7b` tardó 11–16 s por respuesta en una corrida y 25–43 s en otra; no se investigó la diferencia. Sin GPU puede superar el plazo de 120 s.

## Comprobaciones del 9 de diciembre

| Comprobación | Resultado |
| --- | --- |
| `main` con los PR #3 y #4 fusionados localmente | Ruff sin observaciones. Pasaron 263 pruebas, unitarias y de integración con Qdrant 1.20.0, incluida la restauración en un Qdrant vacío aparte. Esquemas y OpenAPI al día. |
| Interfaz, en la rama del PR #4 | La compilación TypeScript/Vite termina correctamente y pasan los 14 recorridos de Playwright con Edge. |
| CI de GitHub | Aprobada en los PR #3 y #4. |
| Chat con proveedores reales | `check_chat.py` aprobó 7 de 7 casos con Gemini y con `qwen2.5:7b` sobre `s17_20261112_patents`, incluido un seguimiento con cambio de filtro. |
| Sin verificar | El ensayo completo de restauración (SCRUM-27), la auditoría de dependencias Python con `pip-audit` y la VM, que está apagada. |
