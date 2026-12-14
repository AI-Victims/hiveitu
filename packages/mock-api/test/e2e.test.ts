/**
 * Uçtan uca: web ve mobilin kullandığı `createApiClient` (#4) mock sunucuya karşı çalışır (#44).
 *
 * Durum bellek içindedir: imza, talep, üyelik ve yazılar sonraki isteklerde görünür;
 * `POST /__mock/reset` her şeyi seed'e döndürür, `POST /__mock/expire-tokens` erişim
 * token'larının süresini doldurur (yenileme akışını denemek için).
 */
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import { createApiClient, type ApiClient, type AuthTokens } from "@hiveitu/shared";

import { DEMO_PASSWORD, DEMO_USERS } from "../src/seed/users.ts";
import { startMockServer, type RunningMockServer } from "../src/server.ts";

let mock: RunningMockServer;
let tokens: AuthTokens | null;
let api: ApiClient;
const onUnauthorized = vi.fn();

async function login(email: string, password = DEMO_PASSWORD): Promise<void> {
  const { data, error } = await api.POST("/api/v1/auth/login", {
    body: { email, password, client: "mobile" },
  });
  expect(error).toBeUndefined();
  tokens = { accessToken: data!.access_token, refreshToken: data!.refresh_token };
}

async function mockControl(path: "/__mock/reset" | "/__mock/expire-tokens"): Promise<void> {
  const response = await fetch(mock.url + path, { method: "POST" });
  expect(response.status).toBe(204);
}

beforeAll(async () => {
  mock = await startMockServer({ port: 0, host: "127.0.0.1" });
});

afterAll(async () => {
  await mock.close();
});

beforeEach(async () => {
  await mockControl("/__mock/reset");
  tokens = null;
  onUnauthorized.mockReset();
  api = createApiClient({
    baseUrl: mock.url,
    getAccessToken: () => tokens?.accessToken ?? null,
    getRefreshToken: () => tokens?.refreshToken ?? null,
    setTokens: (next) => {
      tokens = next;
    },
    clearTokens: () => {
      tokens = null;
    },
    onUnauthorized,
  });
  await login(DEMO_USERS.student.email);
});

describe("oturum", () => {
  it("giriş yapan kullanıcıyı döner", async () => {
    const { data } = await api.GET("/api/v1/users/me");
    expect(data).toMatchObject({
      email: DEMO_USERS.student.email,
      full_name: DEMO_USERS.student.full_name,
      roles: ["student"],
      email_verified: true,
    });
  });

  it("yanlış şifre ve İTÜ dışı adres 401 INVALID_CREDENTIALS döner", async () => {
    for (const [email, password] of [
      [DEMO_USERS.student.email, "yanlis"],
      ["biri@gmail.com", DEMO_PASSWORD],
    ] as const) {
      const { error, response } = await api.POST("/api/v1/auth/login", {
        body: { email, password, client: "web" },
      });
      expect(response.status).toBe(401);
      expect(error?.error.code).toBe("INVALID_CREDENTIALS");
    }
  });

  it("süresi dolan erişim token'ı istemcide sessizce yenilenir", async () => {
    const before = tokens;
    await mockControl("/__mock/expire-tokens");
    const { data, response } = await api.GET("/api/v1/users/me");
    expect(response.status).toBe(200);
    expect(data?.email).toBe(DEMO_USERS.student.email);
    expect(tokens?.accessToken).not.toBe(before?.accessToken);
    expect(tokens?.refreshToken).not.toBe(before?.refreshToken);
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it("kullanılmış refresh token'la yenileme 401 REFRESH_TOKEN_ROTATED döner", async () => {
    const old = tokens!.refreshToken;
    const first = await api.POST("/api/v1/auth/refresh", { body: { refresh_token: old } });
    expect(first.response.status).toBe(200);
    const second = await api.POST("/api/v1/auth/refresh", { body: { refresh_token: old } });
    expect(second.response.status).toBe(401);
    expect(second.error?.error.code).toBe("REFRESH_TOKEN_ROTATED");
  });

  it("çıkıştan sonra eski token geçersizdir", async () => {
    const old = tokens!.accessToken;
    await api.logout();
    expect(tokens).toBeNull();
    const response = await fetch(mock.url + "/api/v1/users/me", {
      headers: { Authorization: `Bearer ${old}` },
    });
    expect(response.status).toBe(401);
    expect(await response.json()).toMatchObject({ error: { code: "INVALID_TOKEN" } });
  });

  it("mobil→web handoff kodu bir kez kullanılır", async () => {
    const handoff = await api.POST("/api/v1/auth/handoff");
    expect(handoff.response.status).toBe(201);
    const code = handoff.data!.handoff_code;
    const first = await api.POST("/api/v1/auth/handoff/exchange", { body: { code } });
    expect(first.response.status).toBe(200);
    expect(first.data?.access_token).toEqual(expect.any(String));
    const second = await api.POST("/api/v1/auth/handoff/exchange", { body: { code } });
    expect(second.response.status).toBe(401);
  });
});

describe("dersler", () => {
  it("arama ve sayfalama yapar", async () => {
    const search = await api.GET("/api/v1/courses", { params: { query: { q: "BLG" } } });
    expect(search.data!.items.length).toBeGreaterThan(0);
    for (const course of search.data!.items) expect(course.code).toContain("BLG");

    const first = await api.GET("/api/v1/courses", { params: { query: { limit: 2 } } });
    expect(first.data!.items).toHaveLength(2);
    expect(first.data!.next_cursor).toEqual(expect.any(String));
    const second = await api.GET("/api/v1/courses", {
      params: { query: { limit: 2, cursor: first.data!.next_cursor! } },
    });
    const firstIds = first.data!.items.map((c) => c.id);
    for (const course of second.data!.items) expect(firstIds).not.toContain(course.id);
  });

  it("ders talebi eklenir, detayda ve listemde görünür, kaldırılır", async () => {
    const list = await api.GET("/api/v1/courses", { params: { query: { limit: 100 } } });
    const detail = await api.GET("/api/v1/courses/{course_id}", {
      params: { path: { course_id: list.data!.items[0]!.id } },
    });
    const course = detail.data!;
    expect(course.term.code).toEqual(expect.any(String));
    const section = course.sections[0]!;
    const path = { course_id: course.id };

    const put = await api.PUT("/api/v1/courses/{course_id}/demand", {
      params: { path },
      body: { crn: section.crn },
    });
    expect(put.response.status).toBe(200);
    expect(put.data).toMatchObject({ course_id: course.id, crn: section.crn, is_active: true });

    const after = await api.GET("/api/v1/courses/{course_id}", { params: { path } });
    const expected = course.my_demand ? course.demand_count : course.demand_count + 1;
    expect(after.data!.demand_count).toBe(expected);
    expect(after.data!.my_demand).toEqual({ crn: section.crn, instructor: section.instructor });

    const mine = await api.GET("/api/v1/courses/demands/me");
    expect(mine.data!.items.map((d) => d.course_id)).toContain(course.id);

    const del = await api.DELETE("/api/v1/courses/{course_id}/demand", { params: { path } });
    expect(del.response.status).toBe(204);
    const removed = await api.GET("/api/v1/courses/{course_id}", { params: { path } });
    expect(removed.data!.my_demand).toBeNull();
  });

  it("olmayan ders 404 COURSE_NOT_FOUND döner", async () => {
    const { error, response } = await api.GET("/api/v1/courses/{course_id}", {
      params: { path: { course_id: 999999 } },
    });
    expect(response.status).toBe(404);
    expect(error?.error.code).toBe("COURSE_NOT_FOUND");
  });
});

describe("dilekçeler", () => {
  it("imza sayacı artar, ikinci imza 409 döner, imza geri çekilir", async () => {
    const list = await api.GET("/api/v1/petitions", { params: { query: { limit: 100 } } });
    const petition = list.data!.items.find((p) => !p.my_signature)!;
    const path = { petition_id: petition.id };

    const signed = await api.PUT("/api/v1/petitions/{petition_id}/signature", { params: { path } });
    expect(signed.response.status).toBe(200);
    expect(signed.data).toMatchObject({
      my_signature: true,
      signature_count: petition.signature_count + 1,
    });

    const again = await api.PUT("/api/v1/petitions/{petition_id}/signature", { params: { path } });
    expect(again.response.status).toBe(409);
    expect(again.error?.error.code).toBe("PETITION_ALREADY_SIGNED");

    const unsigned = await api.DELETE("/api/v1/petitions/{petition_id}/signature", {
      params: { path },
    });
    expect(unsigned.response.status).toBe(204);
    const after = await api.GET("/api/v1/petitions/{petition_id}", { params: { path } });
    expect(after.data).toMatchObject({ my_signature: false, signature_count: petition.signature_count });
  });

  it("yeni dilekçe oluşturulur ve listede görünür; reset seed'e döner", async () => {
    const created = await api.POST("/api/v1/petitions", {
      body: {
        type: "unoffered_course",
        title: "Bahar döneminde açılsın",
        body: "Bu ders bahar döneminde de açılırsa mezuniyetimiz gecikmez.",
        course_code: "BLG 999",
        course_name: "Deneme Dersi",
      },
    });
    expect(created.response.status).toBe(201);
    // Açan kişi otomatik imzalamaz (#17 karar 1).
    expect(created.data).toMatchObject({ my_signature: false, signature_count: 0 });

    const list = await api.GET("/api/v1/petitions", { params: { query: { limit: 100 } } });
    expect(list.data!.items.map((p) => p.id)).toContain(created.data!.id);

    await mockControl("/__mock/reset");
    await login(DEMO_USERS.student.email);
    const reset = await api.GET("/api/v1/petitions", { params: { query: { limit: 100 } } });
    expect(reset.data!.items.map((p) => p.id)).not.toContain(created.data!.id);
  });

  it("eksik alanlı dilekçe 422 VALIDATION_ERROR döner", async () => {
    const { response, error } = await api.POST("/api/v1/petitions", {
      body: { type: "quota_increase", title: "", body: "x" } as never,
    });
    expect(response.status).toBe(422);
    expect(error?.error.code).toBe("VALIDATION_ERROR");
  });
});

describe("topluluklar ve dokümanlar", () => {
  it("üye olunur, başlık ve yorum yazılır", async () => {
    const courses = await api.GET("/api/v1/courses", { params: { query: { limit: 100 } } });
    let community = null;
    for (const course of courses.data!.items) {
      const found = await api.GET("/api/v1/communities/courses/{course_id}", {
        params: { path: { course_id: course.id } },
      });
      if (found.data && !found.data.is_member) {
        community = found.data;
        break;
      }
    }
    expect(community).not.toBeNull();
    const path = { community_id: community!.id };

    const blocked = await api.GET("/api/v1/communities/{community_id}/threads", { params: { path } });
    expect(blocked.response.status).toBe(403);
    expect(blocked.error?.error.code).toBe("COMMUNITY_MEMBERS_ONLY");

    const joined = await api.PUT("/api/v1/communities/{community_id}/membership", {
      params: { path },
    });
    expect(joined.data).toMatchObject({ is_member: true, member_count: community!.member_count + 1 });
    const mine = await api.GET("/api/v1/communities/mine");
    expect(mine.data!.items.map((c) => c.id)).toContain(community!.id);

    const thread = await api.POST("/api/v1/communities/{community_id}/threads", {
      params: { path },
      body: { title: "Vize hazırlığı", body: "Geçen yılın soruları olan var mı?" },
    });
    expect(thread.response.status).toBe(201);
    const threadPath = { thread_id: thread.data!.id };

    const comment = await api.POST("/api/v1/communities/threads/{thread_id}/comments", {
      params: { path: threadPath },
      body: { body: "Bende var, paylaşırım." },
    });
    expect(comment.response.status).toBe(201);

    const comments = await api.GET("/api/v1/communities/threads/{thread_id}/comments", {
      params: { path: threadPath },
    });
    expect(comments.data!.items.map((c) => c.body)).toContain("Bende var, paylaşırım.");
    const updated = await api.GET("/api/v1/communities/threads/{thread_id}", {
      params: { path: threadPath },
    });
    expect(updated.data!.comment_count).toBe(1);

    const left = await api.DELETE("/api/v1/communities/{community_id}/membership", {
      params: { path },
    });
    expect(left.response.status).toBe(204);
  });

  it("dersin slayt dokümanları listelenir", async () => {
    const courses = await api.GET("/api/v1/courses", { params: { query: { limit: 100 } } });
    let total = 0;
    for (const course of courses.data!.items) {
      const docs = await api.GET("/api/v1/slides/courses/{course_id}/documents", {
        params: { path: { course_id: course.id } },
      });
      expect(docs.response.status).toBe(200);
      for (const doc of docs.data!.items) expect(doc.course_id).toBe(course.id);
      total += docs.data!.items.length;
    }
    expect(total).toBeGreaterThanOrEqual(3);
  });
});
