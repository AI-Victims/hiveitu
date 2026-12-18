/**
 * Auth hata kodlarının kullanıcıya gösterilen metinleri. Doğrulanmamış ve askıya alınmış hesaplar
 * dahil, metinler web'deki `apps/web/src/features/auth/errors.ts` ile birebir aynıdır (#9).
 * Uygulamalar birbirini import edemediği için kopyadır; değiştirirken ikisini birlikte değiştir.
 */
export const NETWORK_ERROR_MESSAGE =
  "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.";

const MESSAGES: Record<string, string> = {
  EMAIL_ALREADY_REGISTERED:
    "Bu e-posta zaten kayıtlı. Giriş yapabilir veya doğrulama linkini yeniden isteyebilirsiniz.",
  EMAIL_NOT_VERIFIED:
    "Hesabınız doğrulanmamış. E-postanıza gelen doğrulama linkini kullanın veya yeni bir link isteyin.",
  ACCOUNT_SUSPENDED: "Bu hesap askıya alınmış. Destek için üniversite yönetimine başvurun.",
  INVALID_CREDENTIALS: "E-posta veya şifre hatalı.",
  VERIFICATION_LINK_INVALID: "Doğrulama linki geçersiz. Yeni bir link isteyin.",
  VERIFICATION_LINK_EXPIRED: "Doğrulama linkinin süresi dolmuş. Yeni bir link isteyin.",
  EMAIL_DOMAIN_NOT_ALLOWED: "Yalnızca @itu.edu.tr adresleriyle kayıt olabilirsiniz.",
  EMAIL_INVALID: "Geçerli bir e-posta adresi girin.",
  EMAIL_SERVICE_UNAVAILABLE:
    "Doğrulama e-postası şu anda gönderilemiyor. Lütfen daha sonra tekrar deneyin.",
  VALIDATION_ERROR: "Girdiğiniz bilgiler geçerli değil. Alanları kontrol edin.",
};

interface ErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: { new_link_sent?: boolean };
  };
}

/** Hata zarfındaki kod (ör. `EMAIL_NOT_VERIFIED`); yoksa `null`. */
export function errorCode(error: unknown): string | null {
  const code = (error as ErrorEnvelope | undefined)?.error?.code;
  return typeof code === "string" ? code : null;
}

export function errorMessage(error: unknown, fallback: string): string {
  const envelope = error as ErrorEnvelope | undefined;
  const code = envelope?.error?.code;
  if (code === "VERIFICATION_LINK_EXPIRED") {
    if (envelope?.error?.details?.new_link_sent === true) {
      return "Doğrulama linkinin süresi dolmuş. Yeni bir doğrulama linki e-posta adresinize gönderildi.";
    }
    if (envelope?.error?.details?.new_link_sent === false) {
      return MESSAGES[code] ?? "Doğrulama linkinin süresi dolmuş. Yeni bir link isteyin.";
    }
  }
  if (code && MESSAGES[code]) return MESSAGES[code];
  return envelope?.error?.message ?? fallback;
}

/**
 * Sunucu oturumu kapattığında giriş ekranında gösterilen metin (`useSession().lastEndedReason`).
 * Askıya alma web'deki metinle aynıdır; diğer nedenler yeniden giriş ister.
 */
export function sessionEndedMessage(code: string): string {
  if (code === "ACCOUNT_SUSPENDED") return MESSAGES.ACCOUNT_SUSPENDED;
  return "Oturumunuzun süresi doldu. Lütfen yeniden giriş yapın.";
}
