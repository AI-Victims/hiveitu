const MESSAGES: Record<string, string> = {
  EMAIL_ALREADY_REGISTERED:
    "Bu e-posta zaten kayıtlı. Giriş yapabilir veya doğrulama linkini yeniden isteyebilirsiniz.",
  ACCOUNT_NOT_VERIFIED:
    "Hesabınız doğrulanmamış. E-postanıza gelen doğrulama linkini kullanın veya yeni bir link isteyin.",
  ACCOUNT_SUSPENDED: "Bu hesap askıya alınmış. Destek için üniversite yönetimine başvurun.",
  INVALID_CREDENTIALS: "E-posta veya şifre hatalı.",
  INVALID_TOKEN: "Doğrulama linki geçersiz veya süresi dolmuş. Yeni bir link isteyin.",
  TOKEN_EXPIRED: "Doğrulama linkinin süresi dolmuş. Yeni bir link isteyin.",
  VALIDATION_ERROR: "Girdiğiniz bilgiler geçerli değil. Alanları kontrol edin.",
  LLM_UNAVAILABLE: "Servis şu anda kullanılamıyor. Lütfen daha sonra tekrar deneyin.",
};

interface ErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
  };
}

export function errorMessage(error: unknown, fallback: string): string {
  const envelope = error as ErrorEnvelope | undefined;
  const code = envelope?.error?.code;
  if (code && MESSAGES[code]) return MESSAGES[code];
  return envelope?.error?.message ?? fallback;
}
