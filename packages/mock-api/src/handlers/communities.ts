/**
 * Ders toplulukları, başlıklar ve yorumlar (#44; T-03 uçlarını taklit eder).
 * Başlık ve yorumları yalnızca üyeler görür ve yazar (`403 COMMUNITY_MEMBERS_ONLY`).
 */
import {
  currentUser,
  forbidden,
  intParam,
  noContent,
  notFound,
  ok,
  paginate,
  requiredString,
  type HandlerContext,
  type HandlerMap,
  type Schemas,
} from "../http.ts";
import type { SeedAnnouncement, SeedCommunity, SeedThread } from "../seed/communities.ts";
import { key, nowIso, type Store, type StoredUser } from "../store.ts";

const communityNotFound = () => notFound("COMMUNITY_NOT_FOUND", "Topluluk bulunamadı.");
const threadNotFound = () => notFound("THREAD_NOT_FOUND", "Başlık bulunamadı.");

function memberCount(store: Store, community: SeedCommunity): number {
  let joined = 0;
  for (const k of store.memberships) if (k.endsWith(`:${community.id}`)) joined += 1;
  return community.base_members + joined;
}

function communityOut(store: Store, community: SeedCommunity, user: StoredUser): Schemas["CommunityOut"] {
  return {
    id: community.id,
    course_id: community.course_id,
    code: community.code,
    name: community.name,
    member_count: memberCount(store, community),
    is_member: store.memberships.has(key(user.id, community.id)),
    can_moderate: user.roles.includes("admin") || store.moderators.has(key(user.id, community.id)),
  };
}

function author(store: Store, userId: number): Schemas["AuthorOut"] {
  return { id: userId, full_name: store.users.get(userId)?.full_name ?? "Silinmiş kullanıcı" };
}

function commentsOf(store: Store, threadId: number) {
  return [...store.comments.values()]
    .filter((c) => c.thread_id === threadId)
    .sort((a, b) => a.created_at.localeCompare(b.created_at) || a.id - b.id);
}

function threadOut(store: Store, thread: SeedThread): Schemas["ThreadOut"] {
  const comments = commentsOf(store, thread.id);
  return {
    id: thread.id,
    community_id: thread.community_id,
    title: thread.title,
    body: thread.body,
    author: author(store, thread.author_id),
    created_at: thread.created_at,
    last_activity_at: comments.at(-1)?.created_at ?? thread.created_at,
    comment_count: comments.length,
    is_removed: false,
    is_pinned: false,
  };
}

function findCommunity(ctx: HandlerContext): SeedCommunity {
  const community = ctx.store.communities.get(intParam(ctx, "community_id"));
  if (!community) throw communityNotFound();
  return community;
}

function requireMember(ctx: HandlerContext, communityId: number): StoredUser {
  const user = currentUser(ctx);
  if (!ctx.store.memberships.has(key(user.id, communityId)) && !user.roles.includes("admin")) {
    throw forbidden("COMMUNITY_MEMBERS_ONLY", "Bu içeriği görmek için topluluğa katılın.");
  }
  return user;
}

function findThread(ctx: HandlerContext): SeedThread {
  const thread = ctx.store.threads.get(intParam(ctx, "thread_id"));
  if (!thread) throw threadNotFound();
  requireMember(ctx, thread.community_id);
  return thread;
}

function announcementOut(store: Store, a: SeedAnnouncement): Schemas["AnnouncementOut"] {
  return {
    id: a.id,
    community_id: a.community_id,
    title: a.title,
    body: a.body,
    author: author(store, a.author_id),
    created_at: a.created_at,
    is_pinned: false,
  };
}

export const communityHandlers: HandlerMap = {
  "GET /api/v1/communities/{community_id}/announcements": (ctx) => {
    currentUser(ctx);
    const community = findCommunity(ctx);
    const items = [...ctx.store.announcements.values()]
      .filter((a) => a.community_id === community.id)
      .sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id)
      .map((a) => announcementOut(ctx.store, a));
    return ok(paginate(ctx, items));
  },

  "POST /api/v1/communities/{community_id}/announcements": (ctx) => {
    const user = currentUser(ctx);
    const community = findCommunity(ctx);
    if (!user.roles.includes("admin") && !ctx.store.moderators.has(key(user.id, community.id))) {
      throw forbidden();
    }
    const title = requiredString(ctx, "title", { min: 1, max: 200 });
    const text = requiredString(ctx, "body", { min: 1, max: 5000 });
    const announcement: SeedAnnouncement = {
      id: ctx.store.nextId(),
      community_id: community.id,
      author_id: user.id,
      title,
      body: text,
      created_at: nowIso(),
    };
    ctx.store.announcements.set(announcement.id, announcement);
    return ok(announcementOut(ctx.store, announcement), 201);
  },

  "GET /api/v1/communities/mine": (ctx) => {
    const user = currentUser(ctx);
    const mine = [...ctx.store.communities.values()]
      .filter((c) => ctx.store.memberships.has(key(user.id, c.id)))
      .sort((a, b) => a.code.localeCompare(b.code, "tr"));
    const page = paginate(ctx, mine);
    return ok({ ...page, items: page.items.map((c) => communityOut(ctx.store, c, user)) });
  },

  "GET /api/v1/communities/courses/{course_id}": (ctx) => {
    const courseId = intParam(ctx, "course_id");
    const community = [...ctx.store.communities.values()].find((c) => c.course_id === courseId);
    if (!community) throw communityNotFound();
    return ok(communityOut(ctx.store, community, currentUser(ctx)));
  },

  "GET /api/v1/communities/{community_id}": (ctx) =>
    ok(communityOut(ctx.store, findCommunity(ctx), currentUser(ctx))),

  "PUT /api/v1/communities/{community_id}/membership": (ctx) => {
    const user = currentUser(ctx);
    const community = findCommunity(ctx);
    ctx.store.memberships.add(key(user.id, community.id));
    return ok(communityOut(ctx.store, community, user));
  },

  "DELETE /api/v1/communities/{community_id}/membership": (ctx) => {
    const user = currentUser(ctx);
    const community = findCommunity(ctx);
    ctx.store.memberships.delete(key(user.id, community.id));
    return noContent();
  },

  "GET /api/v1/communities/{community_id}/threads": (ctx) => {
    const community = findCommunity(ctx);
    requireMember(ctx, community.id);
    const threads = [...ctx.store.threads.values()]
      .filter((t) => t.community_id === community.id)
      .map((t) => threadOut(ctx.store, t))
      .sort((a, b) => b.last_activity_at.localeCompare(a.last_activity_at) || b.id - a.id);
    return ok(paginate(ctx, threads));
  },

  "POST /api/v1/communities/{community_id}/threads": (ctx) => {
    const community = findCommunity(ctx);
    const user = requireMember(ctx, community.id);
    const title = requiredString(ctx, "title", { min: 1, max: 200 });
    const body = requiredString(ctx, "body", { min: 1, max: 5000 });
    const thread: SeedThread = {
      id: ctx.store.nextId(),
      community_id: community.id,
      author_id: user.id,
      title,
      body,
      created_at: nowIso(),
    };
    ctx.store.threads.set(thread.id, thread);
    return ok(threadOut(ctx.store, thread), 201);
  },

  "GET /api/v1/communities/threads/{thread_id}": (ctx) => ok(threadOut(ctx.store, findThread(ctx))),

  "GET /api/v1/communities/threads/{thread_id}/comments": (ctx) => {
    const thread = findThread(ctx);
    const since = ctx.req.query.get("since");
    const comments = commentsOf(ctx.store, thread.id)
      .filter((c) => !since || c.created_at > since)
      .map(
        (c): Schemas["CommentOut"] => ({
          id: c.id,
          thread_id: c.thread_id,
          body: c.body,
          author: author(ctx.store, c.author_id),
          created_at: c.created_at,
          updated_at: c.updated_at,
          is_removed: false,
        }),
      );
    const page = paginate(ctx, comments);
    const body: Schemas["CommentPage"] = {
      ...page,
      next_since: comments.at(-1)?.created_at ?? since ?? null,
    };
    return ok(body);
  },

  "POST /api/v1/communities/threads/{thread_id}/comments": (ctx) => {
    const thread = findThread(ctx);
    const user = currentUser(ctx);
    const text = requiredString(ctx, "body", { min: 1, max: 5000 });
    const now = nowIso();
    const comment = { id: ctx.store.nextId(), thread_id: thread.id, author_id: user.id, body: text, created_at: now, updated_at: now };
    ctx.store.comments.set(comment.id, comment);
    const out: Schemas["CommentOut"] = {
      id: comment.id,
      thread_id: thread.id,
      body: text,
      author: author(ctx.store, user.id),
      created_at: now,
      updated_at: now,
      is_removed: false,
    };
    return ok(out, 201);
  },
};
