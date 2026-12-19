workspace "Plataforma de búsqueda y consulta para I+D" "Sprint 1 semántica; Sprint 2 BM25/híbrida y RAG; Sprint 3 evaluación. Qdrant sin etapa relacional." {
    // Decisiones del 4 de noviembre; documentación revisada el 15 de noviembre de 2026.
    // 18 de diciembre de 2026: una sola operación de ranking; el evaluador la usa en proceso.
    // Cinco contenedores C4 en S1; el evaluador futuro eleva el total a seis.
    !impliedRelationships false
    model {
        investigador = person "Estudiante o investigador" "Revisa literatura sobre detección de caídas en el hogar mediante ML/DL."
        responsable = person "Responsable del corpus" "Selecciona publicaciones en CSV, ejecuta la CLI y prepara modelos y respaldos."
        openalex = softwareSystem "OpenAlex" "Fuente científica principal; solo se consulta durante captura." {
            tags "Externo"
        }
        hub = softwareSystem "Hugging Face Hub" "Descarga inicial de pesos con revisión fijada; búsqueda posterior offline." {
            tags "Externo"
        }
        epo = softwareSystem "EPO OPS" "Patentes capturadas y seleccionadas desde Sprint 2; cobertura acotada." {
            tags "Externo,Sprint2"
        }
        llm = softwareSystem "Proveedor LLM" "Gemini 3.5 Flash-Lite o qwen2.5:7b local en Ollama, a elección por petición; evaluación de respuestas en Sprint 3." {
            tags "Externo,Sprint2"
        }
        plataforma = softwareSystem "Plataforma de consulta para I+D" "Corpus local acotado; búsqueda semántica, léxica, híbrida y conversación." {
            web = container "Aplicación web" "Busca, filtra, muestra fichas y conversa con citas. Conserva generación e ID de envío." "React, TypeScript, Vite, Material UI, TanStack Query" {
                tags "Frontend"
            }
            backend = container "Backend / API" "Un proceso web; módulos compartidos con la CLI y el evaluador. LlamaIndex queda en la generación de respuestas." "Python, FastAPI, Pydantic, qdrant-client" {
                api = component "API" "Valida entradas; expone búsqueda, detalle, corpus, chat e historial." "FastAPI, Pydantic"
                catalogo = component "Catálogo y generaciones" "Resuelve alias una vez; fija pareja física y manifiesto; lee detalle y estado del mantenimiento." "Python, qdrant-client"
                busqueda = component "Ranking" "Una sola operación para búsqueda, chat y evaluación: semántica, BM25/RRF y filtros; un fragmento ganador verificado por documento. Una generación por petición." "Python, qdrant-client"
                embeddings = component "Embeddings de consulta" "Pesos locales fijados; verifica compatibilidad con la generación." "Sentence Transformers, multilingual-e5-small" {
                    tags "ModeloLocal"
                }
                conversacion = component "Conversación" "Turnos serializados e idempotencia; generación fija e historial Qdrant. Reformula seguimientos con el modelo elegido o una regla." "Python, LlamaIndex, qdrant-client" {
                    tags "Sprint2"
                }
                generacion = component "Síntesis y referencias" "Gemini u Ollama reciben contexto; comprueba todos los marcadores e IDs citados. Calidad pendiente." "LlamaIndex, google-genai, ollama" {
                    tags "Sprint2"
                }
            }
            cli = container "CLI de ingesta" "Proceso de mantenimiento del mismo proyecto Python. Único escritor del corpus; fetch/build/publish." "Python, HTTPX, qdrant-client" {
                preparacion = component "Preparación de modelos" "prepare-model descarga una revisión fijada y registra hashes. check-model verifica los pesos locales." "Python, huggingface-hub"
                captura = component "Captura OpenAlex" "Escribe JSONL y manifiesto; captura incompleta no es publicable." "HTTPX, JSONL"
                construccion = component "Construcción completa" "Lee snapshot y CSV; normaliza, deduplica, fragmenta y crea pareja candidata inmutable." "Python, qdrant-client"
                embeddingsCarga = component "Embeddings de corpus" "Modelo, revisión y preparación compatibles con consulta. Control explícito de tokens." "Sentence Transformers, multilingual-e5-small" {
                    tags "ModeloLocal"
                }
                publicacion = component "Publicación, rollback y retiro" "Verifica la candidata, cambia ambos alias y registra el recibo. Retira generaciones con la API detenida y protege la activa y la anterior." "Python, qdrant-client"
            }
            datos = container "Qdrant" "Única BD. documents_g y passages_g; alias documents/passages. chat_turns separado, sin vectores ni alias." "Qdrant local persistente" {
                tags "BaseDatos"
            }
            archivos = container "Archivos persistentes" "Snapshots, CSV, manifiestos, recibos de publicación, runs y pesos fijados. Sin puntero activo independiente de alias." "Volúmenes locales, JSONL, JSON, CSV" {
                tags "Archivo"
            }
            evaluacion = container "Evaluación offline" "Sprint 3: proceso del mismo proyecto Python que usa en proceso el ranking y la generación de respuestas, sin HTTP ni chat_turns. Consultas y relevancia anotada, RAGAS, comparación semántica/BM25/híbrida y revisión de respuestas." "Python, RAGAS" {
                tags "Sprint3"
            }
        }
        investigador -> plataforma "Busca y consulta referencias"
        responsable -> plataforma "Mantiene corpus, modelos y respaldos"
        plataforma -> openalex "Captura publicaciones" "HTTPS"
        plataforma -> hub "Descarga pesos fijados durante preparación" "HTTPS"
        plataforma -> epo "Captura patentes mediante fetch-patents" "HTTPS"
        plataforma -> llm "Genera respuestas; evaluación prevista en S3" "HTTPS"

        investigador -> web "Consulta y navega resultados" "Navegador"
        responsable -> cli "Ejecuta fetch/build/publish y mantenimiento" "CLI"
        responsable -> archivos "Revisa selección CSV y conserva respaldos" "Archivos locales"
        responsable -> evaluacion "Desde S3 ejecuta evaluación" "CLI"
        web -> backend "Búsqueda, detalle, chat e historial" "HTTP / JSON"
        backend -> datos "Lee corpus y conserva historial separado" "HTTP / JSON"
        backend -> archivos "Lee manifiestos, runs y pesos" "Sistema de archivos"
        backend -> llm "Reformula seguimientos y solicita síntesis con contexto e historial breve" "HTTPS"
        cli -> openalex "fetch: captura publicaciones" "HTTPS / JSON"
        cli -> hub "prepare-model: descarga una revisión fijada" "HTTPS"
        cli -> epo "Captura patentes mediante fetch-patents" "HTTPS / OPS"
        cli -> datos "build/publish: escribe candidata y cambia alias" "HTTP / JSON"
        cli -> archivos "Captura, revisiones, manifiestos y pesos" "Sistema de archivos"
        evaluacion -> datos "Desde S3 ordena el corpus congelado con la operación de ranking, en proceso" "HTTP / JSON"
        evaluacion -> archivos "Desde S3 lee manifiesto, configuración y pesos congelados; guarda anotaciones e informes" "Sistema de archivos"
        evaluacion -> llm "Desde S3 genera respuestas en proceso y las evalúa cuando la métrica requiere juez" "HTTPS"

        web -> api "Envía consulta, filtros y generación" "HTTP / JSON"
        api -> catalogo "Fija generación y obtiene detalle/cobertura" "Llamada Python"
        api -> busqueda "Busca con la generación capturada" "Llamada Python"
        api -> conversacion "Procesa preguntas e historial" "Llamada Python"
        catalogo -> datos "Resuelve alias y lee documents_g" "HTTP / JSON"
        catalogo -> archivos "Lee manifiesto g y último intento de mantenimiento" "Archivos"
        busqueda -> embeddings "Vectoriza con la configuración fijada" "Llamada Python"
        busqueda -> datos "Consulta passages_g con filtros, grupos y BM25/RRF" "HTTP / JSON"
        busqueda -> catalogo "Hidrata documentos de la misma generación" "Llamada Python"
        embeddings -> archivos "Carga pesos locales fijados; offline" "Archivos"
        conversacion -> catalogo "Fija generación para todo el turno" "Llamada Python"
        conversacion -> busqueda "Toma los primeros k documentos del Ranking como contexto" "Llamada Python"
        conversacion -> generacion "Entrega fragmentos e IDs permitidos" "Llamada Python"
        conversacion -> datos "Serializa turnos; lee y confirma guardado en chat_turns" "HTTP / JSON"
        generacion -> llm "Solicita síntesis con evidencia" "HTTPS"

        responsable -> preparacion "Ejecuta prepare-model o check-model" "CLI"
        preparacion -> hub "Descarga los pesos durante la preparación inicial" "HTTPS"
        preparacion -> archivos "Guarda o verifica pesos y hashes locales" "Archivos"
        responsable -> captura "Ejecuta fetch" "CLI"
        responsable -> construccion "Ejecuta build con snapshot y CSV" "CLI"
        responsable -> publicacion "Ejecuta publish o rollback" "CLI"
        captura -> openalex "Obtiene registros paginados" "HTTPS / JSON"
        captura -> archivos "Escribe JSONL y manifiesto completo o fallido" "Archivos"
        construccion -> archivos "Lee snapshot completo, CSV y configuración; escribe manifiesto g" "Archivos"
        construccion -> embeddingsCarga "Vectoriza contenido dentro del presupuesto" "Llamada Python"
        embeddingsCarga -> archivos "Carga pesos fijados offline" "Archivos"
        construccion -> datos "Crea documents_g y passages_g; confirma escrituras" "HTTP / JSON"
        publicacion -> archivos "Verifica manifiesto; registra intento y publicación confirmada" "Archivos"
        publicacion -> datos "Verifica candidata y cambia ambos alias juntos; consulta estado ante timeout" "HTTP / JSON"
    }
    views {
        systemContext plataforma "C1-Contexto" {
            include *
            autoLayout lr
        }
        container plataforma "C2-Contenedores" {
            include *
            description "Cinco contenedores C4 de S1 y un evaluador futuro en S3. Docker ejecuta tres servicios."
            autoLayout lr
        }
        component backend "C3-Backend" {
            include *
            autoLayout lr
        }
        component cli "C3-Ingesta" {
            include *
            autoLayout lr
        }
        dynamic cli "D1-Ingesta" "Sprint 1: snapshot y CSV antes de construir; publicar solo una candidata completa." {
            responsable -> captura "Ejecuta fetch"
            captura -> openalex "Captura lote configurado"
            captura -> archivos "Finaliza snapshot y manifiesto"
            responsable -> archivos "Revisa inclusión, tecnología y evidencia en CSV"
            responsable -> construccion "Ejecuta build"
            construccion -> archivos "Lee snapshot completo, CSV y configuración"
            construccion -> embeddingsCarga "Vectoriza documentos seleccionados"
            embeddingsCarga -> archivos "Usa pesos fijados locales"
            construccion -> datos "Escribe y confirma pareja candidata"
            construccion -> archivos "Finaliza manifiesto inmutable g"
            responsable -> publicacion "Ejecuta publish"
            publicacion -> archivos "Verifica manifiesto"
            publicacion -> datos "Verifica integridad y cambia ambos alias atómicamente"
            publicacion -> archivos "Registra la publicación confirmada y su recibo"
            autoLayout lr
        }
        dynamic backend "D0-BusquedaSemantica" "Sprint 1: nombres físicos fijados durante toda la petición y generación conservada al navegar." {
            investigador -> web "Consulta y filtra"
            web -> api "Envía consulta, filtros y generación opcional"
            api -> catalogo "Fija una generación completa"
            catalogo -> datos "Resuelve pareja de alias una vez"
            catalogo -> archivos "Carga manifiesto de esa generación"
            api -> busqueda "Entrega consulta y pareja física fijada"
            busqueda -> embeddings "Vectoriza con modelo compatible"
            busqueda -> datos "Consulta passages_g con filtros y grupos"
            busqueda -> catalogo "Obtiene documentos en la misma g"
            catalogo -> datos "Lee documents_g"
            autoLayout lr
        }
        dynamic backend "D2-ConsultaRAG" "Implementado en S2 y SCRUM-21: reformulación de seguimientos, BM25/RRF y LlamaIndex; citas verificadas estructuralmente. Calidad en S3." {
            web -> api "Envía pregunta"
            api -> conversacion "Procesa turno"
            conversacion -> catalogo "Fija generación del turno"
            catalogo -> datos "Resuelve colecciones físicas"
            catalogo -> archivos "Lee configuración g"
            conversacion -> datos "Lee los turnos recientes"
            conversacion -> generacion "Con historial, pide reformular el seguimiento"
            generacion -> llm "Reescribe la consulta; si falla, se aplica una regla"
            conversacion -> busqueda "Pide los primeros k documentos del Ranking"
            busqueda -> embeddings "Calcula vector denso"
            busqueda -> datos "Ejecuta denso + BM25 + RRF con filtros"
            busqueda -> catalogo "Hidrata documentos g"
            conversacion -> generacion "Entrega contexto e IDs permitidos"
            generacion -> llm "Solicita síntesis con referencias"
            conversacion -> datos "Guarda turno e IDs del contexto"
            autoLayout lr
        }
        dynamic plataforma "D3-Evaluacion" "Sprint 3: todo el arnés, consultas, métricas e informes se prepara y ejecuta aquí." {
            responsable -> evaluacion "Prepara anotaciones y ejecuta evaluación"
            evaluacion -> archivos "Lee manifiesto, configuración y pesos congelados"
            evaluacion -> datos "Ordena las mismas consultas en tres modos con el mismo k"
            evaluacion -> llm "Responde con los fragmentos del Ranking y evalúa cuando corresponda"
            evaluacion -> archivos "Guarda métricas por IDs, Hit@5, latencias e informe"
            autoLayout lr
        }
        styles {
            element "Element" {
                shape RoundedBox
                background #2563eb
                color #ffffff
            }
            element "Person" {
                shape Person
                background #172554
            }
            element "Component" {
                background #dbeafe
                color #172554
            }
            element "Externo" {
                background #64748b
            }
            element "Frontend" {
                shape WebBrowser
            }
            element "BaseDatos" {
                shape Cylinder
                background #0f766e
            }
            element "Archivo" {
                shape Folder
                background #0f766e
            }
            element "ModeloLocal" {
                background #ede9fe
                color #4c1d95
            }
            element "Sprint2" {
                background #fef3c7
                color #78350f
            }
            element "Sprint3" {
                background #fce7f3
                color #831843
            }
            relationship "Relationship" {
                color #475569
                routing Orthogonal
            }
        }
    }
}
