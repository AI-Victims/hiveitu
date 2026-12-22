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
  it("imza eşiği yalnızca açılmayan ders dilekçesinde döner (#429)", async () => {
    const list = await api.GET("/api/v1/petitions", { params: { query: { limit: 100 } } });
    const unoffered = list.data!.items.filter((p) => p.type === "unoffered_course");
    const catalog = list.data!.items.filter((p) => p.type !== "unoffered_course");

    expect(unoffered.length).toBeGreaterThan(0);
    // Topluluk açılışı taklit edilmediği için örnek dilekçe eşiğin altında başlar.
    for (const p of unoffered) expect(p.signature_threshold).toBeGreaterThan(p.signature_count);
    expect(catalog.map((p) => p.signature_threshold)).toEqual(catalog.map(() => null));
  });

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

  it("q yalnızca açılmayan ders dilekçelerini kod ve adla bulur (#444)", async () => {
    const codes = async (q: string) => {
      const { data } = await api.GET("/api/v1/petitions", { params: { query: { q } } });
      return data?.items.map((petition) => petition.course_code);
    };
    expect(await codes("blg475")).toEqual(["BLG 475E"]);
    expect(await codes("quality")).toEqual(["BLG 475E"]);
    // Katalog dersinin dilekçesi: ders seçilerek (`course_id`) bulunur.
    expect(await codes("BLG 223E")).toEqual([]);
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

describe("ilanlar", () => {
  it("katıl, tekrar katıl, ayrıl; kendi ilanına katılamaz", async () => {
    const path = { listing_id: 703 };
    const joined = await api.POST("/api/v1/listings/{listing_id}/join", { params: { path } });
    expect(joined.response.status).toBe(200);
    expect(joined.data).toMatchObject({ is_participant: true, participant_count: 3 });
    expect(joined.data!.participants!.map((p) => p.id)).toContain(1);

    const again = await api.POST("/api/v1/listings/{listing_id}/join", { params: { path } });
    expect(again.data!.participant_count).toBe(3);

    const left = await api.POST("/api/v1/listings/{listing_id}/leave", { params: { path } });
    expect(left.data).toMatchObject({ is_participant: false, participant_count: 2, participants: null });

    const own = await api.POST("/api/v1/listings/{listing_id}/join", { params: { path: { listing_id: 702 } } });
    expect(own.response.status).toBe(409);
    expect(own.error).toMatchObject({ error: { code: "CANNOT_JOIN_OWN_LISTING" } });
  });

  it("geçmiş zamanlı ilan 422, geçerli ilan 201; düzenle ve iptal et", async () => {
    const base = { category: "game", title: "Satranç", place: "Kafe", description: "", capacity: 1 } as const;
    const past = await api.POST("/api/v1/listings", {
      body: { ...base, starts_at: "2020-01-01T10:00:00Z" },
    });
    expect(past.response.status).toBe(422);
    expect(past.error).toMatchObject({ error: { code: "LISTING_IN_PAST" } });

    const startsAt = new Date(Date.now() + 86_400_000).toISOString();
    const created = await api.POST("/api/v1/listings", { body: { ...base, starts_at: startsAt } });
    expect(created.response.status).toBe(201);
    expect(created.data).toMatchObject({ can_manage: true, status: "active", participant_count: 0 });
    const path = { listing_id: created.data!.id };

    const patched = await api.PATCH("/api/v1/listings/{listing_id}", { params: { path }, body: { title: "Satranç turnuvası" } });
    expect(patched.data!.title).toBe("Satranç turnuvası");

    const cancelled = await api.POST("/api/v1/listings/{listing_id}/cancel", { params: { path } });
    expect(cancelled.data!.status).toBe("cancelled");
    const edit = await api.PATCH("/api/v1/listings/{listing_id}", { params: { path }, body: { title: "x" } });
    expect(edit.response.status).toBe(409);
    expect(edit.error).toMatchObject({ error: { code: "LISTING_CANCELLED" } });
  });

  it("başkasının ilanını iptal etmek 403, kategori süzgeci çalışır", async () => {
    const cancel = await api.POST("/api/v1/listings/{listing_id}/cancel", { params: { path: { listing_id: 701 } } });
    expect(cancel.response.status).toBe(403);
    expect(cancel.error).toMatchObject({ error: { code: "NOT_LISTING_OWNER" } });

    const sport = await api.GET("/api/v1/listings", { params: { query: { category: "sport" } } });
    expect(sport.data!.items.length).toBeGreaterThan(0);
    expect(sport.data!.items.every((l) => l.category === "sport")).toBe(true);
  });
});

describe("duyurular", () => {
  it("öğrenci listeler ama yayımlayamaz; moderatör yayımlar ve en üstte görünür", async () => {
    const path = { community_id: 202 };
    const list = await api.GET("/api/v1/communities/{community_id}/announcements", { params: { path } });
    expect(list.data!.items.length).toBeGreaterThanOrEqual(2);

    const denied = await api.POST("/api/v1/communities/{community_id}/announcements", {
      params: { path },
      body: { title: "Selam", body: "Deneme" },
    });
    expect(denied.response.status).toBe(403);

    await login(DEMO_USERS.moderator.email);
    const created = await api.POST("/api/v1/communities/{community_id}/announcements", {
      params: { path },
      body: { title: "Quiz", body: "Cuma günü quiz var." },
    });
    expect(created.response.status).toBe(201);
    const after = await api.GET("/api/v1/communities/{community_id}/announcements", { params: { path } });
    expect(after.data!.items[0]).toMatchObject({ title: "Quiz", author: { id: 3 } });

    const missing = await api.GET("/api/v1/communities/{community_id}/announcements", {
      params: { path: { community_id: 9999 } },
    });
    expect(missing.response.status).toBe(404);
  });
});

describe("slayt soruları", () => {
  it("güncel sürüm önce, eski sürüm sonda listelenir; üye olmayan 403 alır", async () => {
    const list = await api.GET("/api/v1/slides/documents/{document_id}/questions", {
      params: { path: { document_id: 603 } },
    });
    const items = list.data!.items;
    expect(items.map((q) => q.is_stale)).toEqual([false, false, true]);
    expect(items[0]!.ask_count).toBeGreaterThanOrEqual(items[1]!.ask_count);

    const denied = await api.GET("/api/v1/slides/documents/{document_id}/questions", {
      params: { path: { document_id: 605 } },
    });
    expect(denied.response.status).toBe(403);
    expect(denied.error).toMatchObject({ error: { code: "NOT_COMMUNITY_MEMBER" } });

    const missing = await api.GET("/api/v1/slides/documents/{document_id}/questions", {
      params: { path: { document_id: 9999 } },
    });
    expect(missing.response.status).toBe(404);
  });

  it("saklı soru cevaplanır ve sayacı artar; bilinmeyen soru kapsam dışı döner", async () => {
    const path = { document_id: 603 };
    const known = await api.POST("/api/v1/slides/documents/{document_id}/questions", {
      params: { path },
      body: { question: "AVL ağacında dengesizlik nasıl tespit edilir" },
    });
    expect(known.response.status).toBe(200);
    expect(known.data).toMatchObject({ qa_id: 901, is_not_covered: false, document_version: 2 });
    expect(known.data!.citations).toHaveLength(known.data!.page_refs.length);

    const list = await api.GET("/api/v1/slides/documents/{document_id}/questions", { params: { path } });
    expect(list.data!.items.find((q) => q.qa_id === 901)!.ask_count).toBe(8);

    const unknown = await api.POST("/api/v1/slides/documents/{document_id}/questions", {
      params: { path },
      body: { question: "Kuantum dolanıklık nedir?" },
    });
    expect(unknown.data).toMatchObject({ is_not_covered: true, page_refs: [], citations: [] });

    const invalid = await api.POST("/api/v1/slides/documents/{document_id}/questions", {
      params: { path },
      body: { question: "" },
    });
    expect(invalid.response.status).toBe(422);
  });
});
