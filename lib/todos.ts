import https from "node:https";
import { normalizeDueDate } from "@/lib/dates";

export type Todo = {
  id: string;
  title: string;
  content: string;
  dueDate: string;
  createdAt: string;
  updatedAt: string;
};

export type TodoInput = {
  title: string;
  content: string;
  dueDate: string;
};

type GasResponse = {
  ok?: boolean;
  error?: string;
  todos?: Todo[];
  todo?: Todo | null;
  spreadsheetUrl?: string;
};

export type TodoListResult =
  | { configured: false }
  | { configured: true; todos: Todo[]; spreadsheetUrl: string | null };

export type TodoResult =
  | { configured: false }
  | { configured: true; todo: Todo | null; spreadsheetUrl: string | null };

function config() {
  const url = process.env.APPS_SCRIPT_URL?.trim();
  const secret = process.env.APPS_SCRIPT_SECRET?.trim();
  if (!url || !secret) return null;
  return { url, secret };
}

export function isConfigured() {
  return config() !== null;
}

function asSheetUrl(value: unknown) {
  if (typeof value !== "string") return null;
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" || url.hostname !== "docs.google.com") return null;
    return url.toString();
  } catch {
    return null;
  }
}

function asTodo(value: unknown): Todo | null {
  if (!value || typeof value !== "object") return null;
  const row = value as Record<string, unknown>;
  if (typeof row.id !== "string" || typeof row.title !== "string") return null;
  return {
    id: row.id,
    title: row.title,
    content: typeof row.content === "string" ? row.content : "",
    dueDate: typeof row.dueDate === "string" ? normalizeDueDate(row.dueDate) : "",
    createdAt: typeof row.createdAt === "string" ? row.createdAt : "",
    updatedAt: typeof row.updatedAt === "string" ? row.updatedAt : "",
  };
}

type RawResponse = {
  status: number;
  location: string | null;
  text: string;
};

function httpsRequest(target: URL, method: string, body?: string) {
  return new Promise<RawResponse>((resolve, reject) => {
    const req = https.request(
      {
        hostname: target.hostname,
        path: `${target.pathname}${target.search}`,
        method,
        headers: body
          ? {
              "Content-Type": "text/plain;charset=utf-8",
              "Content-Length": Buffer.byteLength(body),
            }
          : { Accept: "application/json" },
      },
      (res) => {
        const chunks: Buffer[] = [];
        res.on("data", (chunk: Buffer) => chunks.push(chunk));
        res.on("end", () => {
          const locationHeader = res.headers.location;
          resolve({
            status: res.statusCode ?? 0,
            location: Array.isArray(locationHeader) ? locationHeader[0] : locationHeader || null,
            text: Buffer.concat(chunks).toString("utf8"),
          });
        });
      },
    );
    req.setTimeout(20000, () => req.destroy(new Error("timeout")));
    req.on("error", reject);
    if (body) req.write(body);
    req.end();
  });
}

async function postJson(url: string, payload: string) {
  let current = new URL(url);
  let method = "POST";
  let body: string | undefined = payload;

  for (let hop = 0; hop < 5; hop += 1) {
    const response = await httpsRequest(current, method, body);
    if (response.status >= 300 && response.status < 400 && response.location) {
      current = new URL(response.location, current);
      method = "GET";
      body = undefined;
      continue;
    }
    if (response.status < 200 || response.status >= 300) {
      console.error("apps-script status", response.status, response.text.startsWith("<"));
      throw new Error("request_failed");
    }
    return response.text;
  }

  throw new Error("invalid_response");
}

async function call(body: Record<string, unknown>) {
  const current = config();
  if (!current) throw new Error("not_configured");

  let text: string;
  try {
    text = await postJson(current.url, JSON.stringify({ secret: current.secret, ...body }));
  } catch (error) {
    if (error instanceof Error && (error.message === "request_failed" || error.message === "invalid_response")) {
      throw error;
    }
    console.error("apps-script request", error instanceof Error ? error.message : "unknown");
    throw new Error("request_failed");
  }

  let data: GasResponse;
  try {
    data = JSON.parse(text) as GasResponse;
  } catch {
    console.error("apps-script invalid", text.startsWith("<"), text.length);
    throw new Error("invalid_response");
  }
  if (!data.ok) throw new Error(data.error || "request_failed");
  return data;
}

function sortTodos(todos: Todo[]) {
  return [...todos].sort((a, b) => {
    if (a.dueDate !== b.dueDate) return a.dueDate < b.dueDate ? -1 : 1;
    return a.createdAt < b.createdAt ? -1 : 1;
  });
}

export async function listTodos(): Promise<TodoListResult> {
  if (!config()) return { configured: false };
  const data = await call({ action: "list" });
  const todos = Array.isArray(data.todos)
    ? data.todos.flatMap((item) => {
        const todo = asTodo(item);
        return todo ? [todo] : [];
      })
    : [];
  return {
    configured: true,
    todos: sortTodos(todos),
    spreadsheetUrl: asSheetUrl(data.spreadsheetUrl),
  };
}

export async function getTodo(id: string): Promise<TodoResult> {
  if (!config()) return { configured: false };
  const data = await call({ action: "get", id });
  return {
    configured: true,
    todo: asTodo(data.todo),
    spreadsheetUrl: asSheetUrl(data.spreadsheetUrl),
  };
}

export async function createTodo(input: TodoInput) {
  const data = await call({ action: "create", todo: input });
  const todo = asTodo(data.todo);
  if (!todo) throw new Error("invalid_response");
  return todo;
}

export async function updateTodo(id: string, input: TodoInput) {
  const data = await call({ action: "update", todo: { id, ...input } });
  const todo = asTodo(data.todo);
  if (!todo) throw new Error("invalid_response");
  return todo;
}

export async function deleteTodo(id: string) {
  await call({ action: "delete", id });
}
