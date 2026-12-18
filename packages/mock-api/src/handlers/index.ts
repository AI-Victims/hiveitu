/**
 * Mock'lanan uçların tamamı (#44). Burada olmayan sözleşme ucu `501 NOT_MOCKED` döner.
 * Yeni handler eklerken anahtar sözleşmedeki yolla birebir aynı olmalı (`test/contract.test.ts`).
 */
import {
  currentUser,
  forbidden,
  intParam,
  notFound,
  ok,
  paginate,
  requiredString,
  type HandlerContext,
  type HandlerMap,
  type Schemas,
} from "../http.ts";
import { authHandlers } from "./auth.ts";
import { communityHandlers } from "./communities.ts";
import { courseHandlers } from "./courses.ts";
import type { SeedQuestion } from "../seed/documents.ts";
import { key, nowIso } from "../store.ts";
import { listingHandlers } from "./listings.ts";
import { petitionHandlers } from "./petitions.ts";

/** Dokümanı bulur; dersin topluluğunun üyesi, moderatörü ya da admin değilse 403 (FR-27). */
function documentForReader(ctx: HandlerContext): Schemas["DocumentOut"] {
  const user = currentUser(ctx);
  const doc = ctx.store.documents.get(intParam(ctx, "document_id"));
  if (!doc) throw notFound("DOCUMENT_NOT_FOUND", "Doküman bulunamadı.");
  const community = [...ctx.store.communities.values()].find((c) => c.course_id === doc.course_id);
  const allowed =
    user.roles.includes("admin") ||
    (community !== undefined &&
      (ctx.store.memberships.has(key(user.id, community.id)) || ctx.store.moderators.has(key(user.id, community.id))));
  if (!allowed) {
    throw forbidden("NOT_COMMUNITY_MEMBER", "Bu dersin dokümanları yalnızca topluluk üyelerine açıktır.");
  }
  return doc;
}

const normalizeQuestion = (text: string): string =>
  text.toLocaleLowerCase("tr").replace(/[^\p{L}\p{N}\s]/gu, " ").replace(/\s+/g, " ").trim();

const significantWords = (text: string): Set<string> =>
  new Set(normalizeQuestion(text).split(" ").filter((w) => w.length > 3));

/** Mock'ta yapay zekâ yoktur: aynı ya da en az iki anlamlı sözcüğü ortak olan saklı soru yanıtlanır. */
function findStoredQuestion(questions: SeedQuestion[], text: string): SeedQuestion | undefined {
  const norm = normalizeQuestion(text);
  const words = significantWords(text);
  return (
    questions.find((q) => normalizeQuestion(q.question_text) === norm) ??
    questions.find((q) => {
      const shared = [...significantWords(q.question_text)].filter((w) => words.has(w));
      return shared.length >= 2;
    })
  );
}

function questionOut(q: SeedQuestion, doc: Schemas["DocumentOut"]): Schemas["QuestionOut"] {
  return {
    qa_id: q.qa_id,
    document_id: q.document_id,
    document_version: q.document_version,
    question_text: q.question_text,
    answer_text: q.is_removed ? null : q.answer_text,
    page_refs: q.is_removed ? [] : q.page_refs,
    is_not_covered: q.is_not_covered,
    is_removed: q.is_removed,
    is_stale: q.document_version < doc.document_version,
    answer_version: q.answer_version,
    ask_count: q.ask_count,
    can_report: !q.is_removed,
    created_at: q.created_at,
    last_asked_at: q.last_asked_at,
  };
}

const slideHandlers: HandlerMap = {
  "GET /api/v1/slides/documents/{document_id}/questions": (ctx) => {
    const doc = documentForReader(ctx);
    const items = [...ctx.store.questions.values()]
      .filter((q) => q.document_id === doc.id)
      .map((q) => questionOut(q, doc))
      .sort((a, b) => Number(a.is_stale) - Number(b.is_stale) || b.ask_count - a.ask_count || b.qa_id - a.qa_id);
    return ok(paginate(ctx, items));
  },

  "POST /api/v1/slides/documents/{document_id}/questions": (ctx) => {
    const doc = documentForReader(ctx);
    const text = requiredString(ctx, "question", { min: 1, max: 1000 });
    if (normalizeQuestion(text) === "") {
      const empty: Schemas["AnswerOut"] = {
        document_id: doc.id,
        document_version: doc.document_version,
        answer_text: "Bu bilgi slaytlarda yok.",
        page_refs: [],
        is_not_covered: true,
        citations: [],
        qa_id: null,
        answer_version: null,
      };
      return ok(empty);
    }
    const current = [...ctx.store.questions.values()].filter(
      (q) => q.document_id === doc.id && q.document_version === doc.document_version && !q.is_removed,
    );
    const stored = findStoredQuestion(current, text);
    if (stored) {
      stored.ask_count += 1;
      stored.last_asked_at = nowIso();
      const answer: Schemas["AnswerOut"] = {
        document_id: doc.id,
        document_version: stored.document_version,
        answer_text: stored.answer_text,
        page_refs: stored.page_refs,
        is_not_covered: stored.is_not_covered,
        citations: stored.page_refs.map((slide_number) => ({
          slide_number,
          quote: `Slayt ${slide_number}: ${stored.answer_text}`.slice(0, 200),
        })),
        qa_id: stored.qa_id,
        answer_version: stored.answer_version,
      };
      return ok(answer);
    }
    const now = nowIso();
    const created: SeedQuestion = {
      qa_id: ctx.store.nextId(),
      document_id: doc.id,
      document_version: doc.document_version,
      question_text: text.trim(),
      answer_text: "Bu bilgi slaytlarda yok.",
      page_refs: [],
      is_not_covered: true,
      is_removed: false,
      ask_count: 1,
      answer_version: 1,
      created_at: now,
      last_asked_at: now,
    };
    ctx.store.questions.set(created.qa_id, created);
    const answer: Schemas["AnswerOut"] = {
      document_id: doc.id,
      document_version: doc.document_version,
      answer_text: created.answer_text,
      page_refs: [],
      is_not_covered: true,
      citations: [],
      qa_id: created.qa_id,
      answer_version: created.answer_version,
    };
    return ok(answer);
  },


  "GET /api/v1/slides/courses/{course_id}/documents": (ctx) => {
    const courseId = intParam(ctx, "course_id");
    if (!ctx.store.courses.has(courseId)) throw notFound("COURSE_NOT_FOUND", "Ders bulunamadı.");
    const documents = [...ctx.store.documents.values()]
      .filter((d) => d.course_id === courseId)
      .sort((a, b) => a.created_at.localeCompare(b.created_at) || a.id - b.id);
    return ok(paginate(ctx, documents));
  },
};

const healthHandlers: HandlerMap = {
  "GET /api/v1/health": (ctx) => {
    const body: Schemas["HealthResponse"] = { status: "ok", version: ctx.store.apiVersion, env: "mock", commit: null };
    return ok(body);
  },
};

const locationHandlers: HandlerMap = {
  "GET /api/v1/locations": (ctx) => ok(paginate(ctx, [...ctx.store.locations.values()])),
  "GET /api/v1/locations/{location_id}": (ctx) => {
    const location = ctx.store.locations.get(intParam(ctx, "location_id"));
    if (!location) throw notFound();
    return ok(location);
  },
};

export const handlers: HandlerMap = {
  ...healthHandlers,
  ...authHandlers,
  ...courseHandlers,
  ...communityHandlers,
  ...petitionHandlers,
  ...listingHandlers,
  ...slideHandlers,
  ...locationHandlers,
};
