import { expect, type Page, type Route } from "@playwright/test";

export const TEST_USER = {
  id: 1,
  email: "ogrenci@itu.edu.tr",
  email_verified: true,
  full_name: "Ece Arıkan",
  roles: ["student"],
};

const TERM = { code: "2026-2027-bahar", name: "2026–2027 Bahar" };

const COURSES = [
  {
    id: 102,
    code: "BLG 223E",
    name: "Data Structures",
    instructors: ["Prof. Dr. Ayşe Yılmaz"],
    demand_count: 14,
  },
  {
    id: 105,
    code: "MAT 103E",
    name: "Mathematics I",
    instructors: ["Doç. Dr. Mehmet Demir"],
    demand_count: 0,
  },
];

const DOCUMENT = {
  id: 501,
  course_id: 102,
  title: "Hafta 1: Giriş",
  original_filename: "hafta1.pdf",
  size_bytes: 1024,
  page_count: 30,
  document_version: 1,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const ANSWER = {
  document_id: 501,
  document_version: 1,
  answer_text: "TCP **üçlü el sıkışma** ile kurulur.",
  page_refs: [12, 14],
  citations: [],
  is_not_covered: false,
  qa_id: 1,
  answer_version: 1,
};

interface MockListing {
  id: number;
  category: "sport" | "game" | "other";
  title: string;
  description: string;
  place: string;
  starts_at: string;
  capacity: number;
  participant_count: number;
  status: "active" | "cancelled";
  is_removed: boolean;
  author: { id: number; full_name: string };
  can_manage: boolean;
  is_participant: boolean;
  participants: null;
  created_at: string;
  updated_at: string;
}

const LISTING: MockListing = {
  id: 101,
  category: "sport",
  title: "Tenis maçı",
  description: "Çiftler oyunu",
  place: "İTÜ Kortları",
  starts_at: "2030-07-10T16:00:00Z",
  capacity: 2,
  participant_count: 1,
  status: "active",
  is_removed: false,
  author: { id: 9, full_name: "Öğrenci A" },
  can_manage: false,
  is_participant: false,
  participants: null,
  created_at: "2030-07-01T10:00:00Z",
  updated_at: "2030-07-01T10:00:00Z",
};

const BADGES = {
  demo_mode: false,
  visited_count: 2,
  activity_badges: [
    {
      kind: "activity",
      name: "Kaşif",
      location_id: null,
      category: null,
      threshold: 5,
      earned_at: null,
      is_demo: false,
    },
  ],
  location_badges: [
    {
      kind: "location",
      name: "Merkez Kütüphane",
      location_id: 4,
      category: "library",
      threshold: null,
      earned_at: "2026-12-12T09:00:00Z",
      is_demo: false,
    },
    {
      kind: "location",
      name: "Stadyum",
      location_id: 7,
      category: "sports",
      threshold: null,
      earned_at: null,
      is_demo: false,
    },
  ],
};

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
  "Access-Control-Allow-Headers": "Authorization, Content-Type",
};

function json(route: Route, status: number, body: unknown) {
  return route.fulfill({
    status,
    headers: { ...CORS_HEADERS, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

function textOf(value: unknown): string {
  return typeof value === "string" ? value : "";
}

function bodyOf(route: Route): Record<string, unknown> {
  const raw = route.request().postData();
  if (!raw) return {};
  try {
    const parsed: unknown = JSON.parse(raw);
    return parsed !== null && typeof parsed === "object" ? (parsed as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}

export interface MockState {
  demandAdded: boolean;
  petitionSigned: boolean;
  createdListing: MockListing | null;
}

export interface ApiMock {
  state: MockState;
  unhandled: string[];
}

function courseSummary(course: (typeof COURSES)[number], state: MockState) {
  const demandCount = course.id === 102 && state.demandAdded ? course.demand_count + 1 : course.demand_count;
  return { ...course, demand_count: demandCount };
}

function demandFor(course: (typeof COURSES)[number], state: MockState) {
  const summary = courseSummary(course, state);
  return {
    course_id: course.id,
    code: course.code,
    name: course.name,
    is_active: true,
    crn: null,
    instructor: course.instructors[0],
    demand_count: summary.demand_count,
  };
}

function petition(state: MockState) {
  return {
    id: 1,
    type: "quota_increase",
    title: "BLG 223E kontenjanı artırılsın",
    body: "Kontenjan ilk gün doldu.",
    course_id: 102,
    course_code: "BLG 223E",
    course_name: "Data Structures",
    community_id: null,
    created_at: "2026-12-16T09:00:00Z",
    creator: { id: 7, full_name: "Ayşe Yılmaz" },
    my_signature: state.petitionSigned,
    signature_count: state.petitionSigned ? 8 : 7,
    signature_threshold: null,
  };
}

/**
 * Sözleşmeye uygun sahte API. Oturum, kabuk (me/profil/bildirim/etkinlik) ve akış uçları
 * burada yanıtlanır; tanımsız bir uç çağrılırsa `unhandled` listesine yazılır.
 */
export async function installApiMocks(page: Page): Promise<ApiMock> {
  const state: MockState = { demandAdded: false, petitionSigned: false, createdListing: null };
  const unhandled: string[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const method = request.method();
    if (method === "OPTIONS") {
      await route.fulfill({ status: 204, headers: CORS_HEADERS });
      return;
    }

    const url = new URL(request.url());
    const path = url.pathname;

    if (method === "POST" && path === "/api/v1/auth/login") {
      const body = bodyOf(route);
      if (body.email === TEST_USER.email && body.password === "hive-demo" && body.client === "web") {
        await json(route, 200, {
          access_token: "test-access-token",
          refresh_token: "test-refresh-token",
          expires_in: 3600,
          session_expires_at: "2026-12-31T23:59:59Z",
          token_type: "bearer",
        });
        return;
      }
      await json(route, 401, {
        error: { code: "INVALID_CREDENTIALS", message: "E-posta veya şifre hatalı." },
      });
      return;
    }

    if (method === "POST" && path === "/api/v1/auth/register") {
      await json(route, 201, { verification_email_sent: true });
      return;
    }

    if (method === "GET" && path === "/api/v1/users/me") {
      await json(route, 200, TEST_USER);
      return;
    }

    if (method === "GET" && path === "/api/v1/badges") {
      await json(route, 200, BADGES);
      return;
    }

    if (method === "GET" && path === "/api/v1/profiles/1") {
      await json(route, 200, {
        id: 1,
        full_name: TEST_USER.full_name,
        communities: [],
        badges: [],
        active_listings: [],
        hide_location_badges: false,
      });
      return;
    }

    if (method === "GET" && path === "/api/v1/notifications/unread-count") {
      await json(route, 200, { count: 0 });
      return;
    }

    if (method === "GET" && path === "/api/v1/ai-usage/me") {
      await json(route, 200, {
        limit: 60000,
        used: 0,
        remaining: 60000,
        resets_at: "2026-12-31T21:00:00Z",
      });
      return;
    }

    if (method === "GET" && (path === "/api/v1/notifications" || path === "/api/v1/events")) {
      await json(route, 200, { items: [], next_cursor: null });
      return;
    }

    if (method === "GET" && path === "/api/v1/courses/terms/current") {
      await json(route, 200, TERM);
      return;
    }

    if (method === "GET" && path === "/api/v1/courses") {
      const q = (url.searchParams.get("q") ?? "").toLocaleLowerCase("tr-TR");
      const items = COURSES.map((course) => courseSummary(course, state)).filter((course) => {
        if (!q) return true;
        return `${course.code} ${course.name}`.toLocaleLowerCase("tr-TR").includes(q);
      });
      await json(route, 200, { items, next_cursor: null });
      return;
    }

    if (method === "GET" && path === "/api/v1/courses/demands/me") {
      const demanded = COURSES.find((course) => course.id === 102);
      const items = state.demandAdded && demanded ? [demandFor(demanded, state)] : [];
      await json(route, 200, { items, next_cursor: null });
      return;
    }

    const detailMatch = /^\/api\/v1\/courses\/(\d+)$/.exec(path);
    if (method === "GET" && detailMatch) {
      const courseId = Number(detailMatch[1]);
      const course = COURSES.find((item) => item.id === courseId);
      if (!course) {
        await json(route, 404, { error: { code: "COURSE_NOT_FOUND", message: "Ders bulunamadı." } });
        return;
      }
      const summary = courseSummary(course, state);
      await json(route, 200, {
        id: course.id,
        code: course.code,
        name: course.name,
        term: TERM,
        sections: [{ crn: "21345", instructor: course.instructors[0] }],
        demand_count: summary.demand_count,
        instructor_preferences: [{ instructor: course.instructors[0], count: summary.demand_count }],
        my_demand: state.demandAdded && course.id === 102 ? demandFor(course, state) : null,
      });
      return;
    }

    const demandMatch = /^\/api\/v1\/courses\/(\d+)\/demand$/.exec(path);
    if (demandMatch && (method === "PUT" || method === "DELETE")) {
      const courseId = Number(demandMatch[1]);
      const course = COURSES.find((item) => item.id === courseId);
      if (!course) {
        await json(route, 404, { error: { code: "COURSE_NOT_FOUND", message: "Ders bulunamadı." } });
        return;
      }
      if (method === "PUT") {
        state.demandAdded = true;
        await json(route, 200, demandFor(course, state));
        return;
      }
      state.demandAdded = false;
      await route.fulfill({ status: 204, headers: CORS_HEADERS });
      return;
    }

    if (method === "GET" && path === "/api/v1/listings") {
      const category = url.searchParams.get("category");
      const items = [...(state.createdListing ? [state.createdListing] : []), LISTING].filter(
        (listing) => !category || listing.category === category,
      );
      await json(route, 200, { items, next_cursor: null });
      return;
    }

    if (method === "POST" && path === "/api/v1/listings") {
      const body = bodyOf(route);
      const category =
        body.category === "game" || body.category === "other" ? body.category : "sport";
      const created: MockListing = {
        id: 202,
        category,
        title: textOf(body.title).trim() || "Yeni ilan",
        description: textOf(body.description).trim(),
        place: textOf(body.place).trim(),
        starts_at: textOf(body.starts_at) || LISTING.starts_at,
        capacity: typeof body.capacity === "number" ? body.capacity : 0,
        participant_count: 0,
        status: "active",
        is_removed: false,
        author: { id: TEST_USER.id, full_name: TEST_USER.full_name },
        can_manage: true,
        is_participant: false,
        participants: null,
        created_at: "2026-12-23T00:00:00Z",
        updated_at: "2026-12-23T00:00:00Z",
      };
      state.createdListing = created;
      await json(route, 201, created);
      return;
    }

    const listingMatch = /^\/api\/v1\/listings\/(\d+)$/.exec(path);
    if (method === "GET" && listingMatch) {
      const listingId = Number(listingMatch[1]);
      const listing =
        listingId === 202
          ? state.createdListing
          : listingId === LISTING.id
            ? LISTING
            : null;
      if (!listing) {
        await json(route, 404, { error: { code: "LISTING_NOT_FOUND", message: "İlan bulunamadı." } });
        return;
      }
      await json(route, 200, listing);
      return;
    }

    const petitionMatch = /^\/api\/v1\/petitions\/(\d+)$/.exec(path);
    if (method === "GET" && petitionMatch && Number(petitionMatch[1]) === 1) {
      await json(route, 200, petition(state));
      return;
    }

    if (method === "PUT" && path === "/api/v1/petitions/1/signature") {
      state.petitionSigned = true;
      await json(route, 200, petition(state));
      return;
    }

    if (method === "GET" && path === "/api/v1/slides/courses/102/documents") {
      await json(route, 200, { items: [DOCUMENT], next_cursor: null });
      return;
    }

    if (method === "GET" && path === "/api/v1/slides/documents/501/questions") {
      await json(route, 200, { items: [], next_cursor: null });
      return;
    }

    if (method === "POST" && path === "/api/v1/slides/documents/501/questions") {
      const body = bodyOf(route);
      if (typeof body.question !== "string" || body.question.trim() === "") {
        await json(route, 422, { error: { code: "VALIDATION_ERROR", message: "Soru boş olamaz." } });
        return;
      }
      await json(route, 200, ANSWER);
      return;
    }

    unhandled.push(`${method} ${path}`);
    await json(route, 404, { error: { code: "NOT_FOUND", message: "Testte mock'lanmamış uç." } });
  });

  return { state, unhandled };
}

/** Oturum açık sayfalarda localStorage'ı önceden doldurur. */
export async function signIn(page: Page) {
  await page.addInitScript(() => {
    window.localStorage.setItem("hiveitu.access_token", "test-access-token");
    window.localStorage.setItem("hiveitu.refresh_token", "test-refresh-token");
  });
}

/** NFR-08: 360 px genişlikte yatay kaydırma olmadığını doğrular. */
export async function expectNoHorizontalOverflow(page: Page) {
  await page.setViewportSize({ width: 360, height: 800 });
  await expect.poll(() => page.evaluate(() => window.innerWidth)).toBe(360);

  const overflow = await page.evaluate(() => {
    const width = window.innerWidth;
    const scrollWidth = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth);
    if (scrollWidth <= width + 1) return null;
    const offenders = Array.from(document.querySelectorAll("body *"))
      .map((element) => {
        const rect = element.getBoundingClientRect();
        return {
          tag: element.tagName,
          text: (element.textContent ?? "").trim().slice(0, 40),
          left: Math.round(rect.left),
          right: Math.round(rect.right),
          width: Math.round(rect.width),
        };
      })
      .filter((item) => item.right > width + 1 || item.left < -1)
      .sort((a, b) => b.right - a.right)
      .slice(0, 8);
    return { width, scrollWidth, offenders };
  });

  expect(overflow, "360 px genişlikte yatay taşma olmamalı").toBeNull();
}
