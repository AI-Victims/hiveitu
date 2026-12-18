/**
 * Auth istekleri. Uygulamanın tek API istemcisini (`@/lib/api`) kullanır; ikinci bir yenileme
 * kilidi yoktur. Fonksiyonlar fırlatmaz: sonuç ya veri ya da ekranda gösterilecek bir hatadır.
 */
import type { AuthTokens, components } from "@hiveitu/shared";

import { getApi } from "@/lib/api";

import { NETWORK_ERROR_MESSAGE, errorCode, errorMessage } from "./errors";
import { normalizeEmail, type RegistrationFields } from "./validation";

export type AuthResult<T> =
  | { ok: true; data: T }
  | { ok: false; code: string | null; message: string };

type RegisterOut = components["schemas"]["RegisterOut"];

function failure(error: unknown, fallback: string): AuthResult<never> {
  return { ok: false, code: errorCode(error), message: errorMessage(error, fallback) };
}

const NETWORK_FAILURE: AuthResult<never> = {
  ok: false,
  code: null,
  message: NETWORK_ERROR_MESSAGE,
};

/** Mobil oturum açar: sunucu oturumu 30 gün sonra kesin olarak kapatır (NFR-02, ADR-0007). */
export async function login(email: string, password: string): Promise<AuthResult<AuthTokens>> {
  try {
    const result = await getApi().POST("/api/v1/auth/login", {
      body: { email: normalizeEmail(email), password, client: "mobile" },
    });
    if (result.error || !result.data) {
      return failure(result.error, "Giriş yapılamadı. Lütfen tekrar deneyin.");
    }
    return {
      ok: true,
      data: { accessToken: result.data.access_token, refreshToken: result.data.refresh_token },
    };
  } catch {
    return NETWORK_FAILURE;
  }
}

export async function register(fields: RegistrationFields): Promise<AuthResult<RegisterOut>> {
  try {
    const result = await getApi().POST("/api/v1/auth/register", {
      body: {
        full_name: fields.fullName.trim(),
        email: normalizeEmail(fields.email),
        password: fields.password,
      },
    });
    if (result.error || !result.data) {
      return failure(result.error, "Kayıt oluşturulamadı. Lütfen tekrar deneyin.");
    }
    return { ok: true, data: result.data };
  } catch {
    return NETWORK_FAILURE;
  }
}

/** Sunucunun mesajını döner (ör. "Doğrulama linki gönderildi."). */
export async function resendVerification(email: string): Promise<AuthResult<string>> {
  try {
    const result = await getApi().POST("/api/v1/auth/resend-verification", {
      body: { email: normalizeEmail(email) },
    });
    if (result.error || !result.data) {
      return failure(result.error, "Doğrulama linki gönderilemedi.");
    }
    return { ok: true, data: result.data.message };
  } catch {
    return NETWORK_FAILURE;
  }
}
