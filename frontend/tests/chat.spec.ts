import { test, expect, type Page } from "@playwright/test";

const generation = "test_corpus";
const documentId = "00000000-0000-0000-0000-000000000001";
const passageId = "00000000-0000-0000-0000-000000000002";
const conversationId = "00000000-0000-0000-0000-000000000003";
const doc = {
  document_id: documentId, document_type: "publication", title: "Estudio de sensores para detectar caídas",
  authors: [{ name: "Autora de prueba" }], publication_date: "2025-01-01", publication_type: "article",
  language: "es", doi: null, source_url: "https://example.org/study", abstract: "Resumen sintético para pruebas de interfaz.",
  content_level: "abstract", technology: "ND", evidence: "ND",
  identities: [{ openalex_id: "https://openalex.org/W1", snapshot_id: "test", retrieved_at: "2026-11-15T00:00:00Z" }],
};
const ollamaDown = "Ollama no responde en el servidor. Inícialo y reintenta.";
function response(body: any, index = 1) {
  return {
    conversation_id: conversationId, turn_id: body.request_id, turn_index: index,
    index_generation: generation, mode: body.mode, status: "answered", evidence_level: "abstract",
    answer: "El resumen describe sensores para detectar caídas [1].", created_at: "2026-11-15T00:00:00Z",
    model: body.provider === "local" ? "qwen2.5:7b" : "gemini-3.5-flash-lite", provider: body.provider ?? "gemini",
    citations: [{ marker: 1, document_id: documentId, passage_id: passageId, title: doc.title, content_level: "abstract", document_type: "publication", source_url: doc.source_url, doi: null, publication_id: null, publication_date: doc.publication_date }],
    context: [{ rank: 1, document_id: documentId, passage_id: passageId, text_sha256: "a".repeat(64), cited: true }],
  };
}
async function setup(page: Page, bm25 = true, local = true) {
  await page.route("**/api/v1/chat/providers", route => route.fulfill({ json: { default_provider: "gemini", providers: [
    { id: "gemini", model: "gemini-3.5-flash-lite", available: true, reason: null, operation_timeout_seconds: 60 },
    { id: "local", model: "qwen2.5:7b", available: local, reason: local ? null : ollamaDown, operation_timeout_seconds: 150 },
  ] } }));
  await page.route("**/api/v1/ready", route => route.fulfill({ json: { status: "ready", chat: true } }));
  await page.route("**/api/v1/corpus", route => route.fulfill({ json: {
    index_generation: generation, document_count: 3, abstract_count: 2, published_at: "2026-11-15T00:00:00Z",
    publication_types: ["article", "patent"], maintenance_status_unavailable: false, last_run: null,
    manifest: { bm25: bm25 ? {} : null },
  } }));
  await page.route("**/api/v1/documents/*", route => route.fulfill({ json: { index_generation: generation, document: doc } }));
}

test("envía POST, abre citas, recupera el hilo y empieza otro", async ({ page }) => {
  await setup(page);
  const turns: any[] = [];
  await page.route("**/api/v1/chat", async route => {
    expect(route.request().method()).toBe("POST");
    const body = route.request().postDataJSON();
    const result = response(body, turns.length + 1);
    turns.push({ request: body, response: result });
    await route.fulfill({ json: result });
  });
  await page.route(`**/api/v1/chat/${conversationId}*`, route => route.fulfill({ json: {
    conversation_id: conversationId, index_generation: generation, turns, next_cursor: null,
  } }));
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Conversación", exact: true })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "Conversación", exact: true }).click();
  await page.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué sensores se estudian?");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByText("Basado en resúmenes", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Respuesta 1", exact: true })).toBeFocused();
  expect(turns[0].request.mode).toBe("hybrid");
  await page.getByRole("button", { name: `Fuente 1: ${doc.title}`, exact: true }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByRole("dialog")).toContainText(doc.abstract);
  await page.getByRole("button", { name: "Cerrar", exact: true }).click();
  await page.reload();
  await page.getByRole("button", { name: "Conversación", exact: true }).click();
  await expect(page.getByText("¿Qué sensores se estudian?", { exact: true })).toBeVisible();
  await page.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué información aportan sobre sensores en el hogar?");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByRole("heading", { name: "Respuesta 2" })).toBeVisible();
  expect(turns[1].request.index_generation).toBe(generation);
  expect(turns[1].request.conversation_id).toBe(conversationId);
  await page.getByRole("button", { name: "Nueva conversación", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Respuesta 1" })).toHaveCount(0);
  expect(JSON.parse(await page.evaluate(() => sessionStorage.getItem("nexo.conversation.v1")!))).toEqual({});
});

test("elige el modelo local, lo recuerda y lo indica en la respuesta", async ({ page }) => {
  await setup(page);
  const turns: any[] = [];
  await page.route("**/api/v1/chat", async route => {
    const body = route.request().postDataJSON();
    const result = response(body, turns.length + 1);
    turns.push({ request: body, response: result });
    await route.fulfill({ json: result });
  });
  await page.route(`**/api/v1/chat/${conversationId}*`, route => route.fulfill({ json: {
    conversation_id: conversationId, index_generation: generation, turns, next_cursor: null,
  } }));
  await page.goto("/");
  const model = page.getByRole("combobox", { name: "Modelo", exact: true });
  await expect(model).toHaveValue("gemini");
  await expect(page.locator("#chat-model-note")).toHaveText(/^Google recibe la pregunta/);
  await model.selectOption("local");
  await expect(page.locator("#chat-model-note")).toHaveText(/sin enviarla a terceros\.$/);
  await page.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué sensores se estudian?");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByText("Generada con el modelo local (qwen2.5:7b)", { exact: false })).toBeVisible();
  expect(turns[0].request.provider).toBe("local");
  await page.reload();
  await expect(page.getByText("Generada con el modelo local (qwen2.5:7b)", { exact: false })).toBeVisible();
  await expect(model).toHaveValue("local");
});

test("si el modelo elegido no está disponible, permite pasar la pregunta a otro", async ({ page }) => {
  await setup(page, true, false);
  const bodies: any[] = [];
  await page.route("**/api/v1/chat", async route => {
    const body = route.request().postDataJSON();
    bodies.push(body);
    if (body.provider === "local")
      await route.fulfill({ status: 503, json: { detail: { code: "llm_unavailable", message: ollamaDown } } });
    else await route.fulfill({ json: response(body) });
  });
  await page.goto("/");
  const model = page.getByRole("combobox", { name: "Modelo", exact: true });
  await expect(model.locator("option[value=local]")).toHaveText("Modelo local · qwen2.5:7b (no disponible)");
  await model.selectOption("local");
  await expect(page.locator("#chat-model-note")).toHaveText(`Modelo local no está disponible: ${ollamaDown}`);
  await page.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué sensores se usan?");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByText(`${ollamaDown} Puedes editar la pregunta y elegir otro modelo.`)).toBeVisible();
  await expect(model).toBeDisabled();
  await page.getByRole("button", { name: "Editar pregunta" }).click();
  await expect(page.getByLabel("Tu pregunta", { exact: true })).toHaveValue("¿Qué sensores se usan?");
  await model.selectOption("gemini");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByText("Generada con Gemini (gemini-3.5-flash-lite)", { exact: false })).toBeVisible();
  expect(bodies.map(b => b.provider)).toEqual(["local", "gemini"]);
  expect(bodies[1].request_id).not.toBe(bodies[0].request_id);
});

test("reintenta un envío fallido con el mismo ID y sin duplicar turnos", async ({ page }) => {
  await setup(page);
  const bodies: any[] = [];
  await page.route("**/api/v1/chat", async route => {
    const body = route.request().postDataJSON(); bodies.push(body);
    if (bodies.length === 1) await route.abort("failed");
    else if (bodies.length === 2) await route.fulfill({ status: 500, body: "" });
    else await route.fulfill({ json: response(body) });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Conversación", exact: true }).click();
  await page.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué sensores se usan?");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await page.getByRole("button", { name: "Reintentar el mismo envío" }).click();
  await expect(page.getByText(/La aplicación local no devolvió una respuesta válida/)).toBeVisible();
  await page.getByRole("button", { name: "Reintentar el mismo envío" }).click();
  await expect(page.getByRole("heading", { name: "Respuesta 1" })).toBeVisible();
  expect(bodies).toHaveLength(3); expect(bodies[0]).toEqual(bodies[1]); expect(bodies[0]).toEqual(bodies[2]);
});

test("envía y reintenta sin crypto.randomUUID, como en HTTP público", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window.crypto, "randomUUID", { value: undefined });
  });
  await setup(page);
  const bodies: any[] = [];
  await page.route("**/api/v1/chat", async route => {
    const body = route.request().postDataJSON();
    bodies.push(body);
    if (bodies.length === 1) await route.abort("failed");
    else await route.fulfill({ json: response(body) });
  });
  await page.goto("/");
  await page.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué sensores se usan?");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await page.getByRole("button", { name: "Reintentar el mismo envío" }).click();
  await expect(page.getByRole("heading", { name: "Respuesta 1", exact: true })).toBeVisible();
  expect(bodies).toHaveLength(2);
  expect(bodies[0].request_id).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  expect(bodies[1]).toEqual(bodies[0]);
});

const standalone = "sensores para detectar caídas probados en el hogar";
test("un seguimiento muestra su consulta de búsqueda y aplica el filtro nuevo", async ({ page }) => {
  await setup(page);
  const bodies: any[] = [];
  await page.route("**/api/v1/chat", async route => {
    const body = route.request().postDataJSON(); bodies.push(body);
    const queries = [{ text: body.question, method: "question" }, { text: standalone, method: "model" },
      { text: `${standalone} ¿Y en revisiones?`, method: "rule" }];
    await route.fulfill({ json: { ...response(body, bodies.length), retrieval_query: queries[bodies.length - 1] } });
  });
  await page.goto("/");
  const chat = page.getByRole("form", { name: "Pregunta al asistente" });
  await chat.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué sensores detectan caídas en el hogar?");
  await chat.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByRole("heading", { name: "Respuesta 1", exact: true })).toBeVisible();
  // The first question is searched as written: nothing extra to show.
  await expect(page.locator(".retrieval-query")).toHaveCount(0);
  await chat.getByText("Modo y filtros de la próxima pregunta", { exact: true }).click();
  await chat.getByRole("combobox", { name: "Documentos", exact: true }).selectOption("publication");
  await chat.getByLabel("Tu pregunta", { exact: true }).fill("¿Y cuáles se probaron en casa?");
  await chat.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByText(`Búsqueda reformulada con el historial: «${standalone}»`, { exact: true })).toBeVisible();
  expect(bodies[1]).toMatchObject({ conversation_id: conversationId, index_generation: generation, document_type: "publication" });
  await chat.getByLabel("Tu pregunta", { exact: true }).fill("¿Y en revisiones?");
  await chat.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByText(`Búsqueda con la pregunta anterior y la actual: «${standalone} ¿Y en revisiones?»`, { exact: true })).toBeVisible();
});

test("sin resultados con filtros sugiere ampliarlos y permite quitarlos", async ({ page }) => {
  await setup(page);
  const empty = "No se recuperaron fragmentos con los filtros activos. Amplía o quita los filtros de tipo, subtipo o fecha y vuelve a preguntar.";
  await page.route("**/api/v1/chat", async route => {
    const body = route.request().postDataJSON();
    await route.fulfill({ json: { ...response(body), status: "insufficient_evidence", evidence_level: "none",
      answer: empty, citations: [], context: [], model: null, provider: null,
      retrieval_query: { text: body.question, method: "question" } } });
  });
  await page.goto("/");
  const chat = page.getByRole("form", { name: "Pregunta al asistente" });
  await chat.getByText("Modo y filtros de la próxima pregunta", { exact: true }).click();
  await chat.getByRole("combobox", { name: "Documentos", exact: true }).selectOption("patent");
  await chat.getByLabel("Desde", { exact: true }).fill("2026-12-01");
  await chat.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué patentes recientes hay?");
  await chat.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByText(empty, { exact: true })).toBeVisible();
  await expect(page.getByText("Sin resultados", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Quitar filtros", exact: true }).click();
  await expect(chat.getByRole("combobox", { name: "Documentos", exact: true })).toHaveValue("all");
  await expect(chat.getByLabel("Desde", { exact: true })).toHaveValue("");
  await expect(chat.getByLabel("Tu pregunta", { exact: true })).toHaveValue("¿Qué patentes recientes hay?");
  await expect(chat.getByLabel("Tu pregunta", { exact: true })).toBeFocused();
});

test("con la cuota agotada se puede reintentar o pasar la pregunta al otro modelo", async ({ page }) => {
  await setup(page);
  const quota = "Gemini alcanzó su cuota o su límite de solicitudes. Espera unos minutos o elige el modelo local.";
  const bodies: any[] = [];
  await page.route("**/api/v1/chat", async route => {
    const body = route.request().postDataJSON(); bodies.push(body);
    if (body.provider === "gemini")
      await route.fulfill({ status: 429, json: { detail: { code: "llm_quota_exceeded", message: quota } } });
    else await route.fulfill({ json: response(body) });
  });
  await page.goto("/");
  await page.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué sensores se usan?");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByText(`${quota} Puedes editar la pregunta y elegir otro modelo.`)).toBeVisible();
  await page.getByRole("button", { name: "Reintentar el mismo envío" }).click();
  await expect(page.getByText(`${quota} Puedes editar la pregunta y elegir otro modelo.`)).toBeVisible();
  expect(bodies[1]).toEqual(bodies[0]);
  await page.getByRole("button", { name: "Editar pregunta" }).click();
  await page.getByRole("combobox", { name: "Modelo", exact: true }).selectOption("local");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByText("Generada con el modelo local (qwen2.5:7b)", { exact: false })).toBeVisible();
  expect(bodies.map(b => b.provider)).toEqual(["gemini", "gemini", "local"]);
  expect(bodies[2].request_id).not.toBe(bodies[0].request_id);
});

test("presupuesto excedido pide editar; plazo total y error interno, reintentar", async ({ page }) => {
  await setup(page);
  const budget = "La pregunta y los fragmentos recuperados superan el límite de entrada del modelo local (20.000 caracteres). Acorta la pregunta o elige Gemini, que admite más texto.";
  const timeout = "La operación superó el plazo de 60 s. Reintenta el mismo envío: si la respuesta llegó a guardarse, se recupera sin generarla otra vez.";
  const internal = "Ocurrió un error interno en el servidor. Reintenta; si persiste, revisa el registro de la API.";
  const bodies: any[] = [];
  await page.route("**/api/v1/chat", async route => {
    const body = route.request().postDataJSON(); bodies.push(body);
    const replies = [
      { status: 422, json: { detail: { code: "prompt_budget_exceeded", message: budget } } },
      { status: 504, json: { detail: { code: "chat_timeout", message: timeout } } },
      { status: 500, json: { detail: { code: "internal_error", message: internal } } },
    ];
    await route.fulfill(replies[bodies.length - 1] ?? { json: response(body) });
  });
  await page.goto("/");
  await page.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué sensores se usan?");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByText(budget)).toBeVisible();
  // Nothing was saved and repeating it would fail the same way: only editing helps.
  await expect(page.getByRole("button", { name: "Reintentar el mismo envío" })).toHaveCount(0);
  await page.getByRole("button", { name: "Editar pregunta" }).click();
  await page.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué sensores?");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByText(timeout)).toBeVisible();
  // The turn may have been saved: only the same send can confirm it.
  await expect(page.getByRole("button", { name: "Editar pregunta" })).toHaveCount(0);
  await page.getByRole("button", { name: "Reintentar el mismo envío" }).click();
  await expect(page.getByText(internal)).toBeVisible();
  await page.getByRole("button", { name: "Reintentar el mismo envío" }).click();
  await expect(page.getByRole("heading", { name: "Respuesta 1", exact: true })).toBeVisible();
  expect(bodies[1].request_id).not.toBe(bodies[0].request_id);
  expect(bodies[2]).toEqual(bodies[1]); expect(bodies[3]).toEqual(bodies[1]);
});

test("inicia en modo semántico cuando el corpus no tiene BM25", async ({ page }) => {
  await setup(page, false);
  const bodies: any[] = [];
  await page.route("**/api/v1/chat", async route => {
    const body = route.request().postDataJSON();
    bodies.push(body);
    await route.fulfill({ json: response(body, bodies.length) });
  });
  await page.goto("/");
  await page.getByText("Modo y filtros de la próxima pregunta", { exact: true }).click();
  await expect(page.getByRole("combobox", { name: "Modo", exact: true })).toHaveValue("semantic");
  await page.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué sensores se usan?");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByRole("heading", { name: "Respuesta 1", exact: true })).toBeVisible();
  expect(bodies[0].mode).toBe("semantic");
  await expect(page.getByRole("combobox", { name: "Modo", exact: true })).toHaveValue("semantic");
  await page.getByLabel("Tu pregunta", { exact: true }).fill("¿Qué limitaciones tienen esos sensores?");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await expect(page.getByRole("heading", { name: "Respuesta 2", exact: true })).toBeVisible();
  expect(bodies[1].mode).toBe("semantic");
  expect(bodies[1].conversation_id).toBe(conversationId);
});

test("una respuesta tardía no repuebla una conversación abandonada", async ({ page }) => {
  await setup(page);
  let started!: () => void;
  const arriving = new Promise<void>(resolve => { started = resolve; });
  let release!: () => void;
  const pending = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/api/v1/chat", async route => {
    const body = route.request().postDataJSON(); started(); await pending;
    await route.fulfill({ json: response(body) }).catch(() => {});
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Conversación", exact: true }).click();
  await page.getByLabel("Tu pregunta", { exact: true }).fill("Primera pregunta");
  await page.getByRole("button", { name: "Enviar pregunta" }).click();
  await arriving;
  await page.getByRole("button", { name: "Nueva conversación", exact: true }).click();
  release();
  await expect(page.getByRole("heading", { name: "Una pregunta abre la investigación." })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Respuesta 1" })).toHaveCount(0);
});

test("filtro documental limpiable y vacío léxico explicado", async ({ page }) => {
  await setup(page);
  await page.route("**/api/v1/documents?*", async route => {
    const params = new URL(route.request().url()).searchParams;
    await route.fulfill({ json: { mode: params.get("mode"), filtered_document_count: 3,
      matched_document_count: 0, index_generation: generation, page: 1, page_size: 10, has_more: false, results: [] } });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Buscar documentos", exact: true }).click();
  await page.locator("details.filters").evaluate(el => { (el as HTMLDetailsElement).open = true; });
  await page.getByRole("combobox", { name: "Documentos", exact: true }).selectOption("patent");
  const fieldsFit = await page.locator(".filter-fields").evaluate(el => {
    const bounds = el.getBoundingClientRect();
    return Array.from(el.querySelectorAll("input, select")).every(field => {
      const box = field.getBoundingClientRect();
      return box.left >= bounds.left && box.right <= bounds.right + 1;
    });
  });
  expect(fieldsFit).toBe(true);
  await expect(page.getByRole("button", { name: "Limpiar filtros", exact: true })).toBeEnabled();
  await page.getByRole("button", { name: "Limpiar filtros", exact: true }).click();
  await expect(page.getByRole("combobox", { name: "Documentos", exact: true })).toHaveValue("all");
  await page.getByRole("combobox", { name: "Modo de búsqueda", exact: true }).selectOption("lexical");
  await page.locator("#query").fill("términos sin coincidencia");
  await page.getByRole("button", { name: "Buscar", exact: true }).click();
  await expect(page.getByRole("heading", { name: "No hay coincidencias para estos términos" })).toBeVisible();
});

test("la recuperación de modo incompatible cambia a semántico", async ({ page }) => {
  await setup(page);
  const modes: string[] = [];
  await page.route("**/api/v1/documents?*", async route => {
    const mode = new URL(route.request().url()).searchParams.get("mode")!; modes.push(mode);
    if (mode !== "semantic") await route.fulfill({ status: 409, json: { detail: { code: "search_mode_unavailable", message: "Solo semántica" } } });
    else await route.fulfill({ json: { mode, filtered_document_count: 3, matched_document_count: 0, index_generation: generation, page: 1, page_size: 10, has_more: false, results: [] } });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Buscar documentos", exact: true }).click();
  await page.locator("details.filters").evaluate(el => { (el as HTMLDetailsElement).open = true; });
  await page.getByRole("combobox", { name: "Modo de búsqueda", exact: true }).selectOption("hybrid");
  await page.locator("#query").fill("fall");
  await page.getByRole("button", { name: "Buscar", exact: true }).click();
  await page.getByRole("button", { name: "Repetir búsqueda", exact: true }).click();
  await expect(page.getByRole("combobox", { name: "Modo de búsqueda", exact: true })).toHaveValue("semantic");
  expect(modes).toEqual(["hybrid", "semantic"]);
});

test("en móvil las fechas inválidas se pueden corregir y no hay desborde", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await setup(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Conversación", exact: true }).click();
  await page.getByText("Modo y filtros de la próxima pregunta", { exact: true }).click();
  const chat = page.getByRole("form", { name: "Pregunta al asistente" });
  await chat.getByLabel("Desde", { exact: true }).fill("2026-11-15");
  await chat.getByLabel("Hasta", { exact: true }).fill("2025-01-01");
  await expect(chat.getByRole("alert")).toBeVisible();
  await expect(chat.getByLabel("Hasta", { exact: true })).toBeEnabled();
  await chat.getByLabel("Hasta", { exact: true }).fill("2026-11-15");
  await expect(chat.getByRole("alert")).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
