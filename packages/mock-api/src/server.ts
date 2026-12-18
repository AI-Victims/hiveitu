/**
 * Mock HTTP sunucusu (#44). Yalnızca `node:http`; çerçeve yok.
 *
 * İstek sırası: CORS ön isteği → `/__mock/*` denetim uçları → sözleşmede yol var mı (404/405) →
 * korumalı uçta token (401) → handler yoksa 501 `NOT_MOCKED` → gövde (422) → handler.
 */
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";

import { authenticate, expireAccessTokens } from "./handlers/auth.ts";
import { handlers as defaultHandlers } from "./handlers/index.ts";
import { errorBody, MockError, type HandlerMap, type HandlerResult } from "./http.ts";
import { DEFAULT_SPEC_PATH, listOperations, loadSpec, Router } from "./openapi.ts";
import { createStore, type Store } from "./store.ts";

export interface MockServerOptions {
  port?: number;
  /** Varsayılan `0.0.0.0`: telefonlar LAN IP'si üzerinden bağlanabilsin (Expo Go). */
  host?: string;
  specPath?: string;
  handlers?: HandlerMap;
}

export interface RunningMockServer {
  /** Ör. `http://127.0.0.1:4010` (sonunda `/` yok). */
  url: string;
  port: number;
  reset: () => void;
  close: () => Promise<void>;
}

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
  "Access-Control-Allow-Headers": "Authorization, Content-Type",
  "Access-Control-Max-Age": "600",
} as const;

const MAX_BODY_BYTES = 1024 * 1024;

function send(res: ServerResponse, result: HandlerResult): void {
  const headers: Record<string, string> = { ...CORS_HEADERS };
  if (result.body === undefined || result.status === 204) {
    res.writeHead(result.status, headers).end();
    return;
  }
  headers["Content-Type"] = "application/json; charset=utf-8";
  res.writeHead(result.status, headers).end(JSON.stringify(result.body));
}

function sendError(res: ServerResponse, status: number, code: string, message: string): void {
  send(res, { status, body: errorBody(code, message) });
}

async function readBody(req: IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const chunk of req) {
    size += (chunk as Buffer).length;
    if (size > MAX_BODY_BYTES) throw new MockError(413, "PAYLOAD_TOO_LARGE", "İstek gövdesi çok büyük.");
    chunks.push(chunk as Buffer);
  }
  const raw = Buffer.concat(chunks).toString("utf8");
  if (raw.trim() === "") return undefined;
  const type = req.headers["content-type"] ?? "";
  if (!type.includes("application/json")) return undefined;
  try {
    return JSON.parse(raw) as unknown;
  } catch {
    throw new MockError(422, "VALIDATION_ERROR", "Gövde geçerli bir JSON değil.");
  }
}

function bearer(req: IncomingMessage): string | null {
  const header = req.headers.authorization ?? "";
  const match = /^Bearer\s+(.+)$/i.exec(header);
  return match ? match[1]!.trim() : null;
}

export function createMockHandler(options: Pick<MockServerOptions, "specPath" | "handlers"> = {}) {
  const spec = loadSpec(options.specPath ?? DEFAULT_SPEC_PATH);
  const router = new Router(listOperations(spec));
  const handlers = options.handlers ?? defaultHandlers;
  let store: Store = createStore(spec.info.version);

  async function handle(req: IncomingMessage, res: ServerResponse): Promise<void> {
    const method = (req.method ?? "GET").toUpperCase();
    const url = new URL(req.url ?? "/", "http://mock.local");

    if (method === "OPTIONS") {
      send(res, { status: 204 });
      return;
    }
    if (url.pathname === "/__mock/reset" && method === "POST") {
      store = createStore(spec.info.version);
      send(res, { status: 204 });
      return;
    }
    if (url.pathname === "/__mock/expire-tokens" && method === "POST") {
      expireAccessTokens(store);
      send(res, { status: 204 });
      return;
    }

    const match = router.match(method, url.pathname);
    if (match.kind === "not-found") {
      sendError(res, 404, "NOT_FOUND", "Kayıt bulunamadı.");
      return;
    }
    if (match.kind === "method-not-allowed") {
      sendError(res, 405, "METHOD_NOT_ALLOWED", "Bu yol bu metodu desteklemiyor.");
      return;
    }

    const { operation, params } = match;
    const token = bearer(req);
    const user = operation.secured ? authenticate(store, token) : null;
    const handler = handlers[`${operation.method} ${operation.path}`];
    if (!handler) {
      sendError(res, 501, "NOT_MOCKED", `Bu uç mock sunucuda yok: ${operation.method} ${operation.path}`);
      return;
    }
    const body = await readBody(req);
    send(res, handler({ req: { method, template: operation.path, params, query: url.searchParams, body, token }, store, user }));
  }

  return {
    reset: () => {
      store = createStore(spec.info.version);
    },
    listener: (req: IncomingMessage, res: ServerResponse): void => {
      handle(req, res).catch((error: unknown) => {
        if (error instanceof MockError) {
          sendError(res, error.status, error.code, error.message);
          return;
        }
        console.error("[mock-api] beklenmeyen hata:", error);
        sendError(res, 500, "INTERNAL_ERROR", "Beklenmeyen bir hata oluştu.");
      });
    },
  };
}

export async function startMockServer(options: MockServerOptions = {}): Promise<RunningMockServer> {
  const { listener, reset } = createMockHandler(options);
  const server = createServer(listener);
  const host = options.host ?? "0.0.0.0";
  await new Promise<void>((resolve, reject) => {
    server.once("error", reject);
    server.listen(options.port ?? 4010, host, () => resolve());
  });
  const { port } = server.address() as AddressInfo;
  const urlHost = host === "0.0.0.0" || host === "::" ? "localhost" : host;
  return {
    url: `http://${urlHost}:${port}`,
    port,
    reset,
    close: () =>
      new Promise<void>((resolve, reject) => {
        server.closeAllConnections();
        server.close((error) => (error ? reject(error) : resolve()));
      }),
  };
}
