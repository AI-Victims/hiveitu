import type { components } from "@hiveitu/shared";

type ApiErrorBody = components["schemas"]["ErrorResponse"];

export const NETWORK_ERROR_MESSAGE =
  "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.";

const FALLBACK_ERROR_MESSAGE = "İşlem tamamlanamadı. Lütfen tekrar deneyin.";

const MESSAGES: Record<string, string> = {
  UNAUTHORIZED: "Bu işlem için giriş yapmalısınız.",
  FORBIDDEN: "Bu işlem için yetkiniz yok.",
  COMMUNITY_NOT_FOUND: "Topluluk bulunamadı.",
  COMMUNITY_MEMBERS_ONLY: "Bu içeriği görmek için topluluğa katılın.",
  STUDY_GROUP_NOT_FOUND: "Çalışma grubu bulunamadı.",
  GROUP_PRIVATE: "Bu grup özeldir; katılma isteği gönderebilirsiniz.",
  GROUP_PUBLIC: "Açık gruba doğrudan katılabilirsiniz.",
  REMOVED_FROM_GROUP: "Gruptan çıkarıldınız; ancak sahibin davetiyle dönebilirsiniz.",
  ALREADY_MEMBER: "Kullanıcı zaten grubun üyesi.",
  OWNER_CANNOT_LEAVE:
    "Grubun sahibi gruptan ayrılamaz. Önce sahipliği başka bir üyeye devredin.",
  NOT_GROUP_MEMBER: "Bu içerik yalnızca grubun üyelerine açık.",
  NOT_GROUP_OWNER: "Bu işlemi yalnızca grubun sahibi yapabilir.",
  NOT_COMMUNITY_MEMBER: "Yalnızca topluluğun üyeleri bu işlemi yapabilir.",
  TARGET_NOT_GROUP_MEMBER: "Sahiplik yalnızca grubun bir üyesine devredilebilir.",
  JOIN_REQUEST_NOT_FOUND: "Katılma isteği bulunamadı.",
  INVITATION_NOT_FOUND: "Bu davet zaten yanıtlandı.",
  VALIDATION_ERROR: "Girdiğiniz bilgiler geçerli değil. Alanları kontrol edin.",
};

export class StudyGroupApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string | null,
    readonly details: Record<string, unknown> | null = null,
  ) {
    super(message);
    this.name = "StudyGroupApiError";
  }
}

export function toApiError(error: unknown, response?: Response): StudyGroupApiError {
  if (error instanceof StudyGroupApiError) {
    return error;
  }
  const body = error as Partial<ApiErrorBody> | undefined;
  const code = typeof body?.error?.code === "string" ? body.error.code : null;
  const rawMessage =
    typeof body?.error?.message === "string" ? body.error.message : undefined;
  const details =
    body?.error?.details && typeof body.error.details === "object"
      ? body.error.details
      : null;
  const message =
    (code && MESSAGES[code]) ?? rawMessage ?? FALLBACK_ERROR_MESSAGE;
  return new StudyGroupApiError(message, response?.status ?? 0, code, details);
}

export function getErrorCode(err: unknown): string | null {
  if (err instanceof StudyGroupApiError) {
    return err.code;
  }
  const body = err as Partial<ApiErrorBody> | undefined;
  return typeof body?.error?.code === "string" ? body.error.code : null;
}

export function isInvitationNotFound(err: unknown): boolean {
  return getErrorCode(err) === "INVITATION_NOT_FOUND";
}

export function isJoinRequestNotFound(err: unknown): boolean {
  return getErrorCode(err) === "JOIN_REQUEST_NOT_FOUND";
}

export function isNotGroupMember(err: unknown): boolean {
  return getErrorCode(err) === "NOT_GROUP_MEMBER";
}

export function isUnauthorized(err: unknown): boolean {
  if (err instanceof StudyGroupApiError) {
    return err.status === 401 || err.code === "UNAUTHORIZED";
  }
  return getErrorCode(err) === "UNAUTHORIZED";
}

export function getErrorMessage(
  err: unknown,
  fallback = FALLBACK_ERROR_MESSAGE,
): string {
  if (err instanceof StudyGroupApiError) {
    return err.message;
  }
  if (err instanceof TypeError) {
    return NETWORK_ERROR_MESSAGE;
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return fallback;
}
