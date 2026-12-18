/**
 * Bellek içi durum (#44). Sunucu her açılışta ve `POST /__mock/reset` ile seed'e döner.
 * Sayaçlar (talep, üye, imza) seed'deki tabanla demo kullanıcıların işlemlerinin toplamıdır.
 */
import { SEED_ANNOUNCEMENTS, SEED_COMMENTS, SEED_COMMUNITIES, SEED_MEMBERSHIPS, SEED_MODERATORS, SEED_THREADS } from "./seed/communities.ts";
import type { SeedAnnouncement, SeedComment, SeedCommunity, SeedThread } from "./seed/communities.ts";
import { SEED_COURSES, SEED_DEMANDS } from "./seed/courses.ts";
import type { SeedCourse } from "./seed/courses.ts";
import { SEED_DOCUMENTS, SEED_QUESTIONS } from "./seed/documents.ts";
import type { SeedQuestion } from "./seed/documents.ts";
import { SEED_LISTINGS, SEED_LISTING_PARTICIPANTS } from "./seed/listings.ts";
import type { SeedListing } from "./seed/listings.ts";
import { SEED_LOCATIONS } from "./seed/locations.ts";
import { SEED_PETITIONS, SEED_SIGNATURES } from "./seed/petitions.ts";
import type { SeedPetition } from "./seed/petitions.ts";
import { DEMO_PASSWORD, SEED_USERS } from "./seed/users.ts";
import type { SeedUser } from "./seed/users.ts";
import type { Schemas } from "./http.ts";

export interface StoredUser extends SeedUser {
  password: string;
}

export interface Demand {
  crn: string | null;
  updated_at: string;
}

export interface Session {
  id: number;
  user_id: number;
  active: boolean;
  expires_at: string;
}

export interface AccessToken {
  session_id: number;
  expired: boolean;
}

export interface RefreshToken {
  session_id: number;
  used: boolean;
}

export interface Store {
  /** Sözleşmenin sürümü (`info.version`); health yanıtında döner. */
  apiVersion: string;
  users: Map<number, StoredUser>;
  courses: Map<number, SeedCourse>;
  /** Anahtar: `"<kullanıcı>:<ders>"`. */
  demands: Map<string, Demand>;
  communities: Map<number, SeedCommunity>;
  /** `"<kullanıcı>:<topluluk>"` */
  memberships: Set<string>;
  moderators: Set<string>;
  threads: Map<number, SeedThread>;
  comments: Map<number, SeedComment & { updated_at: string }>;
  announcements: Map<number, SeedAnnouncement>;
  listings: Map<number, SeedListing>;
  /** `"<kullanıcı>:<ilan>"` */
  listingParticipants: Set<string>;
  questions: Map<number, SeedQuestion>;
  petitions: Map<number, SeedPetition>;
  /** `"<kullanıcı>:<dilekçe>"` */
  signatures: Set<string>;
  documents: Map<number, Schemas["DocumentOut"]>;
  locations: Map<number, Schemas["LocationOut"]>;
  sessions: Map<number, Session>;
  accessTokens: Map<string, AccessToken>;
  refreshTokens: Map<string, RefreshToken>;
  /** Handoff kodu → oturumu açan kullanıcı; kullanılınca silinir. */
  handoffCodes: Map<string, number>;
  nextId: () => number;
  token: (kind: string) => string;
}

export const key = (a: number, b: number): string => `${a}:${b}`;

export function createStore(apiVersion = "0.0.0"): Store {
  let id = 10_000;
  let tokenCounter = 0;
  const byId = <T extends { id: number }>(items: readonly T[]): Map<number, T> =>
    new Map(items.map((item) => [item.id, structuredClone(item)]));

  return {
    apiVersion,
    users: new Map(SEED_USERS.map((user) => [user.id, { ...structuredClone(user), password: DEMO_PASSWORD }])),
    courses: byId(SEED_COURSES),
    demands: new Map(
      SEED_DEMANDS.map(([user, course, crn]) => [key(user, course), { crn, updated_at: "2026-12-01T09:00:00Z" }]),
    ),
    communities: byId(SEED_COMMUNITIES),
    memberships: new Set(SEED_MEMBERSHIPS.map(([user, community]) => key(user, community))),
    moderators: new Set(SEED_MODERATORS.map(([user, community]) => key(user, community))),
    threads: byId(SEED_THREADS),
    comments: new Map(SEED_COMMENTS.map((c) => [c.id, { ...structuredClone(c), updated_at: c.created_at }])),
    announcements: byId(SEED_ANNOUNCEMENTS),
    listings: byId(SEED_LISTINGS),
    listingParticipants: new Set(SEED_LISTING_PARTICIPANTS.map(([user, listing]) => key(user, listing))),
    questions: new Map(SEED_QUESTIONS.map((q) => [q.qa_id, structuredClone(q)])),
    petitions: byId(SEED_PETITIONS),
    signatures: new Set(SEED_SIGNATURES.map(([user, petition]) => key(user, petition))),
    documents: byId(SEED_DOCUMENTS),
    locations: byId(SEED_LOCATIONS),
    sessions: new Map(),
    accessTokens: new Map(),
    refreshTokens: new Map(),
    handoffCodes: new Map(),
    nextId: () => ++id,
    token: (kind) => `mock-${kind}-${++tokenCounter}-${Math.random().toString(36).slice(2, 10)}`,
  };
}

export const nowIso = (): string => new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
