/**
 * Dersler ve ders talebi (#44; T-01/T-02 uçlarını taklit eder).
 */
import {
  currentUser,
  intParam,
  MockError,
  noContent,
  notFound,
  ok,
  optionalString,
  paginate,
  type HandlerContext,
  type HandlerMap,
  type Schemas,
} from "../http.ts";
import { CURRENT_TERM, type SeedCourse } from "../seed/courses.ts";
import { key, nowIso, type Store } from "../store.ts";

const courseNotFound = () => notFound("COURSE_NOT_FOUND", "Ders bulunamadı.");

function sortedCourses(store: Store): SeedCourse[] {
  return [...store.courses.values()].sort((a, b) => a.code.localeCompare(b.code, "tr"));
}

function demandsOf(store: Store, courseId: number): string[] {
  const crns: string[] = [];
  for (const [k, demand] of store.demands) {
    if (k.endsWith(`:${courseId}`)) crns.push(demand.crn ?? "");
  }
  return crns;
}

function demandCount(store: Store, course: SeedCourse): number {
  return course.base_demand + demandsOf(store, course.id).length;
}

function instructorOf(course: SeedCourse, crn: string | null): string | null {
  return course.sections.find((s) => s.crn === crn)?.instructor ?? null;
}

function summary(store: Store, course: SeedCourse): Schemas["CourseSummaryOut"] {
  return {
    id: course.id,
    code: course.code,
    name: course.name,
    instructors: [...new Set(course.sections.map((s) => s.instructor))],
    demand_count: demandCount(store, course),
  };
}

function detail(store: Store, course: SeedCourse, userId: number): Schemas["CourseDetailOut"] {
  const preferences = new Map(Object.entries(course.base_preferences));
  for (const crn of demandsOf(store, course.id)) {
    const instructor = instructorOf(course, crn || null);
    if (instructor) preferences.set(instructor, (preferences.get(instructor) ?? 0) + 1);
  }
  const mine = store.demands.get(key(userId, course.id));
  return {
    id: course.id,
    code: course.code,
    name: course.name,
    term: CURRENT_TERM,
    sections: course.sections,
    demand_count: demandCount(store, course),
    instructor_preferences: [...preferences]
      .map(([instructor, count]) => ({ instructor, count }))
      .sort((a, b) => b.count - a.count || a.instructor.localeCompare(b.instructor, "tr")),
    my_demand: mine ? { crn: mine.crn, instructor: instructorOf(course, mine.crn) } : null,
  };
}

function myDemand(store: Store, course: SeedCourse, userId: number): Schemas["MyDemandOut"] {
  const demand = store.demands.get(key(userId, course.id))!;
  return {
    course_id: course.id,
    code: course.code,
    name: course.name,
    is_active: true,
    crn: demand.crn,
    instructor: instructorOf(course, demand.crn),
    demand_count: demandCount(store, course),
  };
}

function findCourse(ctx: HandlerContext): SeedCourse {
  const course = ctx.store.courses.get(intParam(ctx, "course_id"));
  if (!course) throw courseNotFound();
  return course;
}

export const courseHandlers: HandlerMap = {
  "GET /api/v1/courses": (ctx) => {
    const q = (ctx.req.query.get("q") ?? "").trim().toLocaleLowerCase("tr");
    const courses = sortedCourses(ctx.store).filter(
      (c) => !q || c.code.toLocaleLowerCase("tr").includes(q) || c.name.toLocaleLowerCase("tr").includes(q),
    );
    const page = paginate(ctx, courses);
    return ok({ ...page, items: page.items.map((c) => summary(ctx.store, c)) });
  },

  "GET /api/v1/courses/terms/current": () => ok(CURRENT_TERM),

  "GET /api/v1/courses/{course_id}": (ctx) => ok(detail(ctx.store, findCourse(ctx), currentUser(ctx).id)),

  "GET /api/v1/courses/demands/me": (ctx) => {
    const user = currentUser(ctx);
    const mine = sortedCourses(ctx.store).filter((c) => ctx.store.demands.has(key(user.id, c.id)));
    const page = paginate(ctx, mine);
    return ok({ ...page, items: page.items.map((c) => myDemand(ctx.store, c, user.id)) });
  },

  "PUT /api/v1/courses/{course_id}/demand": (ctx) => {
    const user = currentUser(ctx);
    const course = findCourse(ctx);
    const crn = optionalString(ctx, "crn", { min: 1, max: 10 });
    if (crn !== null && !course.sections.some((s) => s.crn === crn)) {
      throw new MockError(422, "SECTION_INVALID", `${crn} CRN'li şube bu dersin aktif şubeleri arasında yok.`);
    }
    ctx.store.demands.set(key(user.id, course.id), { crn, updated_at: nowIso() });
    return ok(myDemand(ctx.store, course, user.id));
  },

  "DELETE /api/v1/courses/{course_id}/demand": (ctx) => {
    const user = currentUser(ctx);
    ctx.store.demands.delete(key(user.id, intParam(ctx, "course_id")));
    return noContent();
  },
};
