# Documentación

Los documentos vigentes describen el producto tal como está y se actualizan con cada cambio. Los registros de cada incremento conservan las cifras, fechas y pendientes de su momento: no se corrigen después, y lo que dejaron abierto se sigue en el [estado del proyecto](estado-del-proyecto.md).

## Vigentes

| Documento | Contenido |
| --- | --- |
| [Estado y plan de entrega](estado-del-proyecto.md) | Qué está terminado, qué falta, riesgos abiertos y última verificación. |
| [README](../README.md) | Requisitos, arranque, conversación, CLI y comprobaciones. |
| [Contexto del producto](../PRODUCT.md) y [glosario](../GLOSSARY.md) | Usuarios, alcance, capacidades, restricciones y vocabulario. |
| [Arquitectura C4](architecture/README.md) y [modelo Structurizr](architecture/workspace.dsl) | Procesos, responsabilidades y decisiones implementadas. |
| [Contratos](contracts/README.md) | Esquemas, API, códigos de error y propiedad de los datos. |
| [Demo, mantenimiento y recuperación](demo-local.md) | Recorrido de demostración, retiro de generaciones y ensayo de restauración. |
| [Revisión del corpus](../corpus/README.md) y [selección de patentes](patent-corpus-2026-11-12.md) | Criterios y resultados de la selección de publicaciones y patentes. |
| [Sistema visual](../DESIGN.md) y [rediseño «Sala de lectura»](design-reading-room.md) | Colores, tipografía, componentes y dirección vigente de la interfaz. |
| [Auditoría técnica del 9 de diciembre](auditoria-2026-12-09.md) | Hallazgos de seguridad, operación y mantenimiento, con su seguimiento. |

## Registros por incremento

| Incremento | Registro |
| --- | --- |
| SCRUM-10 y SCRUM-11 · entorno, contratos y modelo C4 | [implementation-scrum-10-11.md](implementation-scrum-10-11.md) |
| SCRUM-12 · captura y selección del corpus | [implementation-scrum-12.md](implementation-scrum-12.md) |
| SCRUM-13 · búsqueda local, API e interfaz | [implementation-scrum-13.md](implementation-scrum-13.md) y [dirección visual de entonces](design-scrum-13.md) |
| SCRUM-14 · pruebas y demo local | [implementation-scrum-14.md](implementation-scrum-14.md) |
| SCRUM-16 · conector de patentes, primer incremento | [implementation-scrum-16.md](implementation-scrum-16.md) |
| SCRUM-17 · BM25 y búsqueda híbrida | [implementation-scrum-17.md](implementation-scrum-17.md) |
| SCRUM-16 y SCRUM-17 · correcciones del 14 de noviembre | [revision-scrum-16-17-2026-11-14.md](revision-scrum-16-17-2026-11-14.md) |
| SCRUM-18 · conversación con fuentes | [implementation-scrum-18.md](implementation-scrum-18.md) |
| SCRUM-21 · seguimiento de consultas y manejo de errores | [implementation-scrum-21.md](implementation-scrum-21.md) |
| Revisión documental del 8 de noviembre | [revision-documentacion-2026-11-08.md](revision-documentacion-2026-11-08.md) |
| Actualización del frontend del 9 de noviembre | [frontend-update-2026-11-09.md](frontend-update-2026-11-09.md) |

SCRUM-28, el selector entre Gemini y el modelo local, no tiene registro propio: su verificación está en la incidencia de Jira y en el [PR #2](https://github.com/MaxiCV/Asistente/pull/2).

## Evidencia

[`evidence/`](evidence/) guarda las capturas y los JSON de cada comprobación, nombrados por incremento o por fecha. Los snapshots, pesos, generaciones y respaldos están en `data/`, fuera de Git.
