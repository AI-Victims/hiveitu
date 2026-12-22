import { vi } from "vitest";

import type {
  Community,
  CommunityMember,
  StudyGroup,
  StudyGroupInvitation,
  StudyGroupJoinRequest,
  StudyGroupMember,
  StudyGroupMessage,
  StudyGroupsApi,
} from "./api";

export function makeCommunity(overrides: Partial<Community> = {}): Community {
  return {
    id: 1,
    course_id: 101,
    code: "BLG 101E",
    name: "Bilgisayar Mühendisliğine Giriş",
    member_count: 42,
    is_member: true,
    can_moderate: false,
    ...overrides,
  };
}

export function makeGroup(overrides: Partial<StudyGroup> = {}): StudyGroup {
  return {
    id: 10,
    community_id: 1,
    name: "Final Çalışma Grubu",
    description: "Salı 18.00 kütüphane",
    visibility: "public",
    owner: { id: 100, full_name: "Ayşe Yılmaz" },
    member_count: 3,
    my_status: "none",
    created_at: "2026-12-16T09:00:00Z",
    ...overrides,
  };
}

export function makeInvitation(
  group: StudyGroup,
  overrides: Partial<StudyGroupInvitation> = {},
): StudyGroupInvitation {
  return {
    group,
    invited_by: { id: 100, full_name: "Ayşe Yılmaz" },
    created_at: "2026-12-16T09:30:00Z",
    ...overrides,
  };
}

export function makeMember(
  id: number,
  fullName: string,
  joinedAt = "2026-12-16T09:05:00Z",
): StudyGroupMember {
  return {
    user: { id, full_name: fullName },
    joined_at: joinedAt,
  };
}

export function makeCommunityMember(
  id: number,
  fullName: string,
): CommunityMember {
  return { id, full_name: fullName, is_moderator: false };
}

export function makeJoinRequest(
  id: number,
  fullName: string,
  createdAt = "2026-12-16T09:40:00Z",
): StudyGroupJoinRequest {
  return {
    user: { id, full_name: fullName },
    created_at: createdAt,
  };
}

export function makeMessage(
  id: number,
  body: string | null,
  overrides: Partial<StudyGroupMessage> = {},
): StudyGroupMessage {
  return {
    id,
    group_id: 10,
    body,
    is_removed: false,
    author: { id: 100, full_name: "Ayşe Yılmaz" },
    created_at: "2026-12-16T10:00:00Z",
    updated_at: "2026-12-16T10:00:00Z",
    ...overrides,
  };
}

export function okResponse<T>(data: T, status = 200) {
  return {
    data,
    error: undefined,
    response: new Response(null, { status }),
  };
}

export function noContentResponse() {
  return {
    data: undefined,
    error: undefined,
    response: new Response(null, { status: 204 }),
  };
}

export function errorResponse(
  status: number,
  code: string,
  message = "Hata oluştu.",
) {
  return {
    data: undefined,
    error: { error: { code, message, details: {} } },
    response: new Response(null, { status }),
  };
}

export function createMockStudyGroupsClient(): {
  client: StudyGroupsApi;
  GET: ReturnType<typeof vi.fn>;
  POST: ReturnType<typeof vi.fn>;
  PUT: ReturnType<typeof vi.fn>;
  DELETE: ReturnType<typeof vi.fn>;
} {
  const GET = vi.fn();
  const POST = vi.fn();
  const PUT = vi.fn();
  const DELETE = vi.fn();
  return {
    client: { GET, POST, PUT, DELETE } as unknown as StudyGroupsApi,
    GET,
    POST,
    PUT,
    DELETE,
  };
}
