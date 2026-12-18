/**
 * Sosyal ilanlar (#44; T-07 uçlarını taklit eder). Zamanı geçen ilan "başlamış" sayılır
 * (409 `LISTING_STARTED`); açan kişi kapasiteye dahil değildir.
 */
import {
  currentUser,
  forbidden,
  intParam,
  invalid,
  MockError,
  notFound,
  ok,
  paginate,
  requiredEnum,
  requiredString,
  type HandlerContext,
  type HandlerMap,
  type Schemas,
} from "../http.ts";
import type { SeedListing } from "../seed/listings.ts";
import { key, nowIso, type Store, type StoredUser } from "../store.ts";

const CATEGORIES = ["sport", "game", "other"] as const;

const conflict = (code: string, message: string): MockError => new MockError(409, code, message);

function participantsOf(store: Store, listingId: number): number[] {
  const suffix = `:${listingId}`;
  return [...store.listingParticipants].filter((k) => k.endsWith(suffix)).map((k) => Number(k.split(":")[0]));
}

function userOut(store: Store, userId: number): Schemas["ListingUserOut"] {
  return { id: userId, full_name: store.users.get(userId)?.full_name ?? "Silinmiş kullanıcı" };
}

function listingOut(store: Store, listing: SeedListing, user: StoredUser, detail: boolean): Schemas["ListingOut"] {
  const ids = participantsOf(store, listing.id);
  const isParticipant = ids.includes(user.id);
  const canSee = detail && !listing.removed && (isParticipant || listing.author_id === user.id);
  return {
    id: listing.id,
    category: listing.category,
    title: listing.removed ? "" : listing.title,
    description: listing.removed ? "" : listing.description,
    place: listing.removed ? "" : listing.place,
    starts_at: listing.starts_at,
    capacity: listing.capacity,
    participant_count: ids.length,
    status: listing.cancelled ? "cancelled" : "active",
    is_removed: listing.removed,
    author: userOut(store, listing.author_id),
    can_manage: listing.author_id === user.id,
    is_participant: isParticipant,
    participants: canSee ? ids.map((id) => userOut(store, id)) : null,
    created_at: listing.created_at,
    updated_at: listing.created_at,
  };
}

function findListing(ctx: HandlerContext): SeedListing {
  const listing = ctx.store.listings.get(intParam(ctx, "listing_id"));
  if (!listing) throw notFound("LISTING_NOT_FOUND", "İlan bulunamadı.");
  return listing;
}

const hasStarted = (listing: SeedListing): boolean => Date.parse(listing.starts_at) <= Date.now();

function requireOwner(listing: SeedListing, user: StoredUser): void {
  if (listing.author_id !== user.id) {
    throw forbidden("NOT_LISTING_OWNER", "Bu işlemi yalnızca ilanı açan kişi yapabilir.");
  }
}

function requireEditable(listing: SeedListing, user: StoredUser): void {
  requireOwner(listing, user);
  if (listing.removed) throw conflict("ITEM_REMOVED", "Bu ilan bir moderatör tarafından kaldırıldı.");
  if (hasStarted(listing)) throw conflict("LISTING_STARTED", "İlanın zamanı geçti.");
  if (listing.cancelled) throw conflict("LISTING_CANCELLED", "Bu ilan iptal edildi.");
}

function futureDate(value: unknown): string {
  if (typeof value !== "string" || Number.isNaN(Date.parse(value))) {
    throw invalid("'starts_at' saat dilimli bir tarih olmalı.");
  }
  if (Date.parse(value) <= Date.now()) {
    throw new MockError(422, "LISTING_IN_PAST", "İlanın zamanı gelecekte olmalı.");
  }
  return new Date(value).toISOString().replace(/\.\d{3}Z$/, "Z");
}

function body(ctx: HandlerContext): Record<string, unknown> {
  const raw = ctx.req.body;
  return raw && typeof raw === "object" && !Array.isArray(raw) ? (raw as Record<string, unknown>) : {};
}

function capacityValue(value: unknown): number {
  if (typeof value !== "number" || !Number.isInteger(value) || value < 1 || value > 100) {
    throw invalid("'capacity' 1 ile 100 arasında bir tam sayı olmalı.");
  }
  return value;
}

export const listingHandlers: HandlerMap = {
  "GET /api/v1/listings": (ctx) => {
    const user = currentUser(ctx);
    const category = ctx.req.query.get("category");
    if (category && !(CATEGORIES as readonly string[]).includes(category)) throw invalid("'category' geçersiz.");
    const listings = [...ctx.store.listings.values()]
      .filter((l) => !l.removed && !hasStarted(l))
      .filter((l) => !category || l.category === category)
      .sort((a, b) => a.starts_at.localeCompare(b.starts_at) || a.id - b.id);
    const page = paginate(ctx, listings);
    return ok({ ...page, items: page.items.map((l) => listingOut(ctx.store, l, user, false)) });
  },

  "POST /api/v1/listings": (ctx) => {
    const user = currentUser(ctx);
    const input = body(ctx);
    const category = requiredEnum(ctx, "category", CATEGORIES);
    const title = requiredString(ctx, "title", { min: 1, max: 120 });
    const place = requiredString(ctx, "place", { min: 1, max: 200 });
    const description = typeof input.description === "string" ? input.description : "";
    if (description.length > 2000) throw invalid("'description' en fazla 2000 karakter olabilir.");
    const capacity = capacityValue(input.capacity);
    const startsAt = futureDate(input.starts_at);
    const now = nowIso();
    const listing: SeedListing = {
      id: ctx.store.nextId(),
      category,
      title,
      description,
      place,
      starts_at: startsAt,
      capacity,
      author_id: user.id,
      created_at: now,
      cancelled: false,
      removed: false,
    };
    ctx.store.listings.set(listing.id, listing);
    return ok(listingOut(ctx.store, listing, user, true), 201);
  },

  "GET /api/v1/listings/{listing_id}": (ctx) =>
    ok(listingOut(ctx.store, findListing(ctx), currentUser(ctx), true)),

  "PATCH /api/v1/listings/{listing_id}": (ctx) => {
    const user = currentUser(ctx);
    const listing = findListing(ctx);
    requireEditable(listing, user);
    const input = body(ctx);
    const present = (name: string): boolean => input[name] !== undefined && input[name] !== null;
    if (present("category")) listing.category = requiredEnum(ctx, "category", CATEGORIES);
    if (present("title")) listing.title = requiredString(ctx, "title", { min: 1, max: 120 });
    if (present("place")) listing.place = requiredString(ctx, "place", { min: 1, max: 200 });
    if (present("description")) {
      if (typeof input.description !== "string" || input.description.length > 2000) {
        throw invalid("'description' en fazla 2000 karakterlik bir metin olmalı.");
      }
      listing.description = input.description;
    }
    if (present("starts_at")) listing.starts_at = futureDate(input.starts_at);
    if (present("capacity")) {
      const capacity = capacityValue(input.capacity);
      if (capacity < participantsOf(ctx.store, listing.id).length) {
        throw conflict("CAPACITY_BELOW_PARTICIPANTS", "Kapasite katılımcı sayısının altına inemez.");
      }
      listing.capacity = capacity;
    }
    return ok(listingOut(ctx.store, listing, user, true));
  },

  "POST /api/v1/listings/{listing_id}/cancel": (ctx) => {
    const user = currentUser(ctx);
    const listing = findListing(ctx);
    requireOwner(listing, user);
    if (listing.removed) throw conflict("ITEM_REMOVED", "Bu ilan bir moderatör tarafından kaldırıldı.");
    if (!listing.cancelled) {
      if (hasStarted(listing)) throw conflict("LISTING_STARTED", "İlanın zamanı geçti.");
      listing.cancelled = true;
    }
    return ok(listingOut(ctx.store, listing, user, true));
  },

  "POST /api/v1/listings/{listing_id}/join": (ctx) => {
    const user = currentUser(ctx);
    const listing = findListing(ctx);
    if (listing.removed) throw conflict("ITEM_REMOVED", "Bu ilan bir moderatör tarafından kaldırıldı.");
    if (listing.author_id === user.id) throw conflict("CANNOT_JOIN_OWN_LISTING", "Kendi ilanınıza katılamazsınız.");
    if (hasStarted(listing)) throw conflict("LISTING_STARTED", "İlanın zamanı geçti.");
    if (listing.cancelled) throw conflict("LISTING_CANCELLED", "Bu ilan iptal edildi.");
    const k = key(user.id, listing.id);
    if (!ctx.store.listingParticipants.has(k)) {
      if (participantsOf(ctx.store, listing.id).length >= listing.capacity) {
        throw conflict("LISTING_FULL", "İlanın kapasitesi doldu.");
      }
      ctx.store.listingParticipants.add(k);
    }
    return ok(listingOut(ctx.store, listing, user, true));
  },

  "POST /api/v1/listings/{listing_id}/leave": (ctx) => {
    const user = currentUser(ctx);
    const listing = findListing(ctx);
    const k = key(user.id, listing.id);
    if (ctx.store.listingParticipants.has(k)) {
      if (hasStarted(listing)) throw conflict("LISTING_STARTED", "İlanın zamanı geçti.");
      ctx.store.listingParticipants.delete(k);
    }
    return ok(listingOut(ctx.store, listing, user, true));
  },
};
