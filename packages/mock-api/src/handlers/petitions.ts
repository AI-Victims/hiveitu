/**
 * Dilekçeler ve imzalar (#44; T-04 uçlarını taklit eder). Açan kişi otomatik imzalamaz
 * (#17 karar 1); eşik sabittir (#429), topluluk açılışı mock'ta yoktur.
 */
import {
  currentUser,
  intParam,
  MockError,
  noContent,
  notFound,
  ok,
  optionalInt,
  optionalIntQuery,
  optionalString,
  paginate,
  requiredEnum,
  requiredString,
  invalid,
  type HandlerContext,
  type HandlerMap,
  type Schemas,
} from "../http.ts";
import { SIGNATURE_THRESHOLD, type SeedPetition } from "../seed/petitions.ts";
import { key, nowIso, type Store } from "../store.ts";

const TYPES = ["quota_increase", "new_section", "unoffered_course"] as const;

function signatureCount(store: Store, petition: SeedPetition): number {
  let signed = 0;
  for (const k of store.signatures) if (k.endsWith(`:${petition.id}`)) signed += 1;
  return petition.base_signatures + signed;
}

function petitionOut(store: Store, petition: SeedPetition, userId: number): Schemas["PetitionOut"] {
  return {
    id: petition.id,
    type: petition.type,
    course_id: petition.course_id,
    course_code: petition.course_code,
    course_name: petition.course_name,
    title: petition.title,
    body: petition.body,
    creator: { id: petition.creator_id, full_name: store.users.get(petition.creator_id)?.full_name ?? "" },
    signature_count: signatureCount(store, petition),
    signature_threshold: petition.type === "unoffered_course" ? SIGNATURE_THRESHOLD : null,
    my_signature: store.signatures.has(key(userId, petition.id)),
    community_id: petition.community_id,
    created_at: petition.created_at,
  };
}

function findPetition(ctx: HandlerContext): SeedPetition {
  const petition = ctx.store.petitions.get(intParam(ctx, "petition_id"));
  if (!petition) throw notFound("PETITION_NOT_FOUND", "Dilekçe bulunamadı.");
  return petition;
}

export const petitionHandlers: HandlerMap = {
  "GET /api/v1/petitions": (ctx) => {
    const user = currentUser(ctx);
    const courseId = optionalIntQuery(ctx, "course_id");
    const type = ctx.req.query.get("type");
    if (type && !(TYPES as readonly string[]).includes(type)) throw invalid("'type' geçersiz.");
    // Yalnızca açılmayan ders dilekçelerinde, kodda (boşluksuz) ve adda arar (#444).
    const fold = (text: string) => text.toLocaleLowerCase("tr").replaceAll("ı", "i");
    const q = fold(ctx.req.query.get("q") ?? "").trim();
    const matches = (p: SeedPetition) =>
      p.type === "unoffered_course" &&
      (fold(p.course_code).replaceAll(" ", "").includes(q.replaceAll(" ", "")) ||
        fold(p.course_name).includes(q));
    const petitions = [...ctx.store.petitions.values()]
      .filter((p) => !q || matches(p))
      .filter((p) => courseId === null || p.course_id === courseId)
      .filter((p) => !type || p.type === type)
      .sort((a, b) => b.id - a.id);
    const page = paginate(ctx, petitions);
    return ok({ ...page, items: page.items.map((p) => petitionOut(ctx.store, p, user.id)) });
  },

  "POST /api/v1/petitions": (ctx) => {
    const user = currentUser(ctx);
    const type = requiredEnum(ctx, "type", TYPES);
    const title = requiredString(ctx, "title", { min: 1, max: 200 });
    const body = requiredString(ctx, "body", { min: 1, max: 5000 });
    let course: { id: number | null; code: string; name: string };
    if (type === "unoffered_course") {
      const code = optionalString(ctx, "course_code", { min: 1 });
      const name = optionalString(ctx, "course_name", { min: 1, max: 200 });
      if (!code || !name) throw invalid("Açılmayan ders için ders kodu ve adı zorunlu.");
      const duplicate = [...ctx.store.petitions.values()].some(
        (p) => p.type === "unoffered_course" && p.course_code.toLowerCase() === code.toLowerCase(),
      );
      if (duplicate) throw new MockError(409, "PETITION_DUPLICATE_COURSE", "Bu ders için zaten bir dilekçe açılmış.");
      course = { id: null, code, name };
    } else {
      const courseId = optionalInt(ctx, "course_id");
      if (courseId === null) throw invalid("'course_id' zorunlu.");
      const found = ctx.store.courses.get(courseId);
      if (!found) throw notFound("COURSE_NOT_FOUND", "Ders bulunamadı.");
      course = { id: found.id, code: found.code, name: found.name };
    }
    const petition: SeedPetition = {
      id: ctx.store.nextId(),
      type,
      course_id: course.id,
      course_code: course.code,
      course_name: course.name,
      creator_id: user.id,
      title,
      body,
      base_signatures: 0,
      community_id: null,
      created_at: nowIso(),
    };
    ctx.store.petitions.set(petition.id, petition);
    return ok(petitionOut(ctx.store, petition, user.id), 201);
  },

  "GET /api/v1/petitions/{petition_id}": (ctx) =>
    ok(petitionOut(ctx.store, findPetition(ctx), currentUser(ctx).id)),

  "PUT /api/v1/petitions/{petition_id}/signature": (ctx) => {
    const user = currentUser(ctx);
    const petition = findPetition(ctx);
    const k = key(user.id, petition.id);
    if (ctx.store.signatures.has(k)) {
      throw new MockError(409, "PETITION_ALREADY_SIGNED", "Bu dilekçeyi zaten imzaladınız.");
    }
    ctx.store.signatures.add(k);
    return ok(petitionOut(ctx.store, petition, user.id));
  },

  "DELETE /api/v1/petitions/{petition_id}/signature": (ctx) => {
    const user = currentUser(ctx);
    const petition = findPetition(ctx);
    ctx.store.signatures.delete(key(user.id, petition.id));
    return noContent();
  },
};
