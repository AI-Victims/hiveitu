import { describe, expect, it } from "vitest";

import {
  NETWORK_ERROR_MESSAGE,
  StudyGroupApiError,
  getErrorCode,
  getErrorMessage,
  isInvitationNotFound,
  isJoinRequestNotFound,
  isNotGroupMember,
  isUnauthorized,
  toApiError,
} from "./errors";

describe("study-groups errors", () => {
  it("maps known ADR-0008 error codes to Turkish messages", () => {
    const err = toApiError(
      {
        error: {
          code: "NOT_COMMUNITY_MEMBER",
          message: "Backend raw message",
          details: {},
        },
      },
      new Response(null, { status: 422 }),
    );

    expect(err).toBeInstanceOf(StudyGroupApiError);
    expect(err.status).toBe(422);
    expect(err.code).toBe("NOT_COMMUNITY_MEMBER");
    expect(err.message).toBe("Yalnızca topluluğun üyeleri bu işlemi yapabilir.");
  });

  it("falls back to envelope message when code is unknown", () => {
    const err = toApiError(
      { error: { code: "SOME_NEW_CODE", message: "Özel mesaj" } },
      new Response(null, { status: 400 }),
    );

    expect(err.code).toBe("SOME_NEW_CODE");
    expect(err.message).toBe("Özel mesaj");
  });

  it("identifies INVITATION_NOT_FOUND, JOIN_REQUEST_NOT_FOUND, NOT_GROUP_MEMBER, and 401", () => {
    const invErr = toApiError(
      { error: { code: "INVITATION_NOT_FOUND", message: "Davet bulunamadı." } },
      new Response(null, { status: 404 }),
    );
    expect(isInvitationNotFound(invErr)).toBe(true);
    expect(isJoinRequestNotFound(invErr)).toBe(false);

    const reqErr = toApiError(
      { error: { code: "JOIN_REQUEST_NOT_FOUND", message: "İstek yok." } },
      new Response(null, { status: 404 }),
    );
    expect(isJoinRequestNotFound(reqErr)).toBe(true);

    const memberErr = toApiError(
      { error: { code: "NOT_GROUP_MEMBER", message: "Üye değil." } },
      new Response(null, { status: 403 }),
    );
    expect(isNotGroupMember(memberErr)).toBe(true);
    expect(getErrorCode(memberErr)).toBe("NOT_GROUP_MEMBER");

    const unauthErr = toApiError(
      { error: { code: "SESSION_EXPIRED", message: "Oturum bitti." } },
      new Response(null, { status: 401 }),
    );
    expect(isUnauthorized(unauthErr)).toBe(true);
  });

  it("returns network message for TypeError", () => {
    expect(getErrorMessage(new TypeError("Failed to fetch"))).toBe(
      NETWORK_ERROR_MESSAGE,
    );
    expect(getErrorMessage(null, "Varsayılan")).toBe("Varsayılan");
  });
});
