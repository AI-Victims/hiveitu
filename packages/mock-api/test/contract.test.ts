/**
 * Mock sunucunun sözleşmeye bağlılığı (#44, ADR-0002, ADR-0008).
 *
 * - Her handler `contracts/openapi.json`'daki bir işleme karşılık gelir (bayat mock kalmaz).
 * - Handler'ı olmayan sözleşme ucu 501 `NOT_MOCKED`, sözleşmede olmayan yol 404 döner.
 * - Kabul kriterindeki alanların (dersler, topluluklar, dilekçeler, dokümanlar) seed'i dolu.
 */
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { handlers } from "../src/handlers/index.ts";
import { listOperations, loadSpec } from "../src/openapi.ts";
import { DEMO_PASSWORD, DEMO_USERS } from "../src/seed/users.ts";
import { startMockServer, type RunningMockServer } from "../src/server.ts";

const spec = loadSpec();
const operations = listOperations(spec);
const operationKeys = new Set(operations.map((op) => `${op.method} ${op.path}`));

// Yanıt gövdeleri sözleşmeye göre farklı şekillerde; testler alanlara serbestçe erişir.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Body = any;

let mock: RunningMockServer;
let token: string;

async function call(
  method: string,
  path: string,
  options: { token?: string | null; body?: unknown; headers?: Record<string, string> } = {},
): Promise<{ status: number; body: Body; headers: Headers }> {
  const headers: Record<string, string> = { ...options.headers };
  const bearer = options.token === undefined ? token : options.token;
  if (bearer) headers.Authorization = `Bearer ${bearer}`;
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(mock.url + path, {
    method,
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  const text = await response.text();
  return { status: response.status, body: text ? JSON.parse(text) : null, headers: response.headers };
}

function expectError(result: { status: number; body: Body }, status: number, code: string): void {
  expect(result.status).toBe(status);
  expect(result.body).toMatchObject({ error: { code, message: expect.any(String) } });
}

beforeAll(async () => {
  mock = await startMockServer({ port: 0, host: "127.0.0.1" });
  const login = await call("POST", "/api/v1/auth/login", {
    token: null,
    body: { email: DEMO_USERS.student.email, password: DEMO_PASSWORD, client: "web" },
  });
  expect(login.status).toBe(200);
  token = login.body.access_token;
});

afterAll(async () => {
  await mock.close();
});

describe("sözleşme", () => {
  it("sözleşmedeki tüm işlemleri okur", () => {
    expect(operations.length).toBeGreaterThan(50);
    expect(operationKeys.has("GET /api/v1/courses")).toBe(true);
  });

  it("her handler sözleşmedeki bir işleme karşılık gelir", () => {
    const stale = Object.keys(handlers).filter((key) => !operationKeys.has(key));
    expect(stale).toEqual([]);
  });

  it("kabul kriterindeki alanların ve oturumun uçları mock'lanmış", () => {
    const required = [
      "POST /api/v1/auth/login",
      "POST /api/v1/auth/refresh",
      "POST /api/v1/auth/logout",
      "POST /api/v1/auth/handoff",
      "POST /api/v1/auth/handoff/exchange",
      "GET /api/v1/users/me",
      "GET /api/v1/health",
      "GET /api/v1/courses",
      "GET /api/v1/courses/{course_id}",
      "GET /api/v1/courses/terms/current",
      "GET /api/v1/courses/demands/me",
      "PUT /api/v1/courses/{course_id}/demand",
      "DELETE /api/v1/courses/{course_id}/demand",
      "GET /api/v1/communities/mine",
      "GET /api/v1/communities/{community_id}",
      "GET /api/v1/communities/courses/{course_id}",
      "PUT /api/v1/communities/{community_id}/membership",
      "DELETE /api/v1/communities/{community_id}/membership",
      "GET /api/v1/communities/{community_id}/threads",
      "POST /api/v1/communities/{community_id}/threads",
      "GET /api/v1/communities/threads/{thread_id}",
      "GET /api/v1/communities/threads/{thread_id}/comments",
      "POST /api/v1/communities/threads/{thread_id}/comments",
      "GET /api/v1/petitions",
      "POST /api/v1/petitions",
      "GET /api/v1/petitions/{petition_id}",
      "PUT /api/v1/petitions/{petition_id}/signature",
      "DELETE /api/v1/petitions/{petition_id}/signature",
      "GET /api/v1/slides/courses/{course_id}/documents",
      "GET /api/v1/locations",
      "GET /api/v1/locations/{location_id}",
      "GET /api/v1/listings",
      "POST /api/v1/listings",
      "GET /api/v1/listings/{listing_id}",
      "PATCH /api/v1/listings/{listing_id}",
      "POST /api/v1/listings/{listing_id}/cancel",
      "POST /api/v1/listings/{listing_id}/join",
      "POST /api/v1/listings/{listing_id}/leave",
      "GET /api/v1/communities/{community_id}/announcements",
      "POST /api/v1/communities/{community_id}/announcements",
      "GET /api/v1/slides/documents/{document_id}/questions",
      "POST /api/v1/slides/documents/{document_id}/questions",
    ];
    expect(required.filter((key) => !(key in handlers))).toEqual([]);
  });
});

describe("yönlendirme", () => {
  it("handler'ı olmayan sözleşme ucu 501 NOT_MOCKED döner", async () => {
    const unmocked = operations.find((op) => !(`${op.method} ${op.path}` in handlers));
    expect(unmocked).toBeDefined();
    const path = unmocked!.path.replace(/\{[^}]+\}/g, "1");
    expectError(await call(unmocked!.method, path, { body: {} }), 501, "NOT_MOCKED");
  });

  it("sözleşmede olmayan yol 404, yanlış metot 405 döner", async () => {
    expectError(await call("GET", "/api/v1/yok-boyle-bir-uc"), 404, "NOT_FOUND");
    expectError(await call("DELETE", "/api/v1/courses"), 405, "METHOD_NOT_ALLOWED");
  });

  it("korumalı uç token'sız 401 UNAUTHORIZED, geçersiz token'la 401 INVALID_TOKEN döner", async () => {
    expectError(await call("GET", "/api/v1/courses", { token: null }), 401, "UNAUTHORIZED");
    expectError(await call("GET", "/api/v1/courses", { token: "uydurma" }), 401, "INVALID_TOKEN");
  });

  it("açık uç token istemez", async () => {
    const health = await call("GET", "/api/v1/health", { token: null });
    expect(health.status).toBe(200);
    expect(health.body).toMatchObject({ status: "ok", env: "mock" });
  });

  it("CORS ön isteğine izin verir", async () => {
    const response = await fetch(mock.url + "/api/v1/courses", {
      method: "OPTIONS",
      headers: {
        Origin: "http://localhost:5173",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
      },
    });
    expect(response.status).toBe(204);
    expect(response.headers.get("access-control-allow-origin")).toBe("*");
    expect(response.headers.get("access-control-allow-headers")?.toLowerCase()).toContain(
      "authorization",
    );
  });

  it("geçersiz JSON gövdesi 422 VALIDATION_ERROR döner", async () => {
    const response = await fetch(mock.url + "/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{bozuk",
    });
    expect(response.status).toBe(422);
    expect(await response.json()).toMatchObject({ error: { code: "VALIDATION_ERROR" } });
  });
});

describe("seed", () => {
  it("dersler, topluluklar, dilekçeler, dokümanlar ve konumlar dolu", async () => {
    const courses = await call("GET", "/api/v1/courses?limit=100");
    expect(courses.status).toBe(200);
    expect(courses.body.items.length).toBeGreaterThanOrEqual(8);

    const petitions = await call("GET", "/api/v1/petitions?limit=100");
    expect(petitions.body.items.length).toBeGreaterThanOrEqual(3);

    const locations = await call("GET", "/api/v1/locations?limit=100");
    expect(locations.body.items.length).toBeGreaterThanOrEqual(5);

    let communities = 0;
    let documents = 0;
    let threads = 0;
    for (const course of courses.body.items) {
      const community = await call("GET", `/api/v1/communities/courses/${course.id}`);
      if (community.status === 200) {
        communities += 1;
        const page = await call("GET", `/api/v1/communities/${community.body.id}/threads`);
        if (page.status === 200) threads += page.body.items.length;
      }
      const docs = await call("GET", `/api/v1/slides/courses/${course.id}/documents`);
      if (docs.status === 200) documents += docs.body.items.length;
    }
    expect(communities).toBeGreaterThanOrEqual(3);
    expect(threads).toBeGreaterThanOrEqual(2);
    expect(documents).toBeGreaterThanOrEqual(3);
  });

  it("ilanlar, duyurular ve slayt soruları dolu", async () => {
    const listings = await call("GET", "/api/v1/listings?limit=100");
    expect(listings.status).toBe(200);
    expect(listings.body.items.length).toBeGreaterThanOrEqual(3);
    expect(listings.body.items.some((l: Body) => l.status === "cancelled")).toBe(true);
    expect(listings.body.items.every((l: Body) => !l.is_removed && l.participants === null)).toBe(true);

    const announcements = await call("GET", "/api/v1/communities/202/announcements");
    expect(announcements.status).toBe(200);
    expect(announcements.body.items.length).toBeGreaterThanOrEqual(2);

    const questions = await call("GET", "/api/v1/slides/documents/603/questions");
    expect(questions.status).toBe(200);
    expect(questions.body.items.length).toBeGreaterThanOrEqual(3);
  });

  it("demo hesaplar @itu.edu.tr ve demo hesabı işaretli", () => {
    for (const user of Object.values(DEMO_USERS)) {
      expect(user.email).toMatch(/@itu\.edu\.tr$/);
    }
    expect(DEMO_USERS.admin.roles).toContain("admin");
    expect(DEMO_USERS.demo.demo_mode).toBe(true);
  });
});
