/**
 * Mock'lanan uçların tamamı (#44). Burada olmayan sözleşme ucu `501 NOT_MOCKED` döner.
 * Yeni handler eklerken anahtar sözleşmedeki yolla birebir aynı olmalı (`test/contract.test.ts`).
 */
import { notFound, ok, paginate, intParam, type HandlerMap, type Schemas } from "../http.ts";
import { authHandlers } from "./auth.ts";
import { communityHandlers } from "./communities.ts";
import { courseHandlers } from "./courses.ts";
import { petitionHandlers } from "./petitions.ts";

const slideHandlers: HandlerMap = {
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
  ...slideHandlers,
  ...locationHandlers,
};
