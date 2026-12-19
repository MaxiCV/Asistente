# Revisión de literatura

Vocabulario del corpus de publicaciones y sus versiones disponibles para consulta.

## Language

**Generación**:
Versión concreta del corpus, sus fragmentos y la configuración con la que se prepararon para buscar.
_Avoid_: Lote de captura, snapshot

**Generación candidata**:
Generación preparada para validación que todavía no tiene una publicación confirmada.
_Avoid_: Generación histórica

**Generación activa**:
Generación publicada que se elige para iniciar las consultas nuevas.
_Avoid_: Última generación construida

**Generación histórica**:
Generación publicada anteriormente que permite continuar consultas de esa misma versión mientras se conserve disponible.
_Avoid_: Copia de respaldo, candidata

**Manifiesto de generación**:
Descripción de la procedencia, configuración, contenido y conteos de una generación.
_Avoid_: Recibo de publicación

**Recibo de publicación**:
Evidencia de la primera publicación confirmada de una generación, vinculada a su manifiesto.
_Avoid_: Generación activa, registro de intento

**Generación fijada**:
Generación elegida al comenzar una consulta y conservada durante esa consulta aunque cambie la activa.
_Avoid_: Generación actual

**Ranking**:
Orden de los documentos de la **Generación fijada** para una consulta, un modo de búsqueda y unos filtros, en el que cada documento aparece una sola vez, representado por su **Fragmento ganador**. La búsqueda muestra páginas del ranking, y el **Contexto recuperado** de un **Turno** sale de sus primeros documentos.
_Avoid_: Resultados, grupos, hits

**Fragmento ganador**:
Fragmento de un documento que mejor coincide con la consulta y que lo representa en el **Ranking**. Es el único fragmento de ese documento que puede entrar en el **Contexto recuperado**.
_Avoid_: Mejor hit, fragmento principal

**Conversación**:
Hilo persistente de preguntas y respuestas, ligado a la generación elegida en su primer turno.
_Avoid_: Sesión de búsqueda, generación

**Turno**:
Pregunta y respuesta guardadas juntas, con orden, configuración, contexto y citas. Su ID de envío permite recuperar el mismo resultado al reintentar.
_Avoid_: Intento remoto, mensaje sin confirmar

**Seguimiento**:
Pregunta que depende de turnos anteriores, como «¿Y cuáles se probaron en casa?». Es un turno nuevo; antes de buscar se reformula como consulta autónoma.
_Avoid_: Reintento

**Consulta de recuperación**:
Texto con que se buscan los fragmentos de un turno: la pregunta, su reformulación por el modelo elegido o, si esta falla, la consulta anterior seguida de la pregunta. El turno la guarda con su método; la respuesta contesta la pregunta, no la consulta.
_Avoid_: Pregunta reescrita, prompt

**Contexto recuperado**:
Fragmentos de la colección seleccionados con la consulta de recuperación del turno. Recuperarlos no significa que sean relevantes ni que se citen todos.
_Avoid_: Evidencia evaluada, historial

**Cita**:
Referencia numerada a un documento y fragmento del contexto del turno. Permite abrir la ficha de esa generación; la comprobación de IDs no demuestra fidelidad semántica.
_Avoid_: Garantía de exactitud

**Evidencia insuficiente**:
Estado que indica que el contexto no permite responder o que la estructura de citas fue rechazada. No demuestra ausencia de antecedentes en toda la literatura.
_Avoid_: Error de conexión, cero resultados globales
