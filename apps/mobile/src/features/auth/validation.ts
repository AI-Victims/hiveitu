/**
 * Giriş ve kayıt formu doğrulaması. Kurallar ve metinler web'deki
 * `apps/web/src/features/auth/validation.ts` ile aynıdır; sunucu da aynı kuralları uygular.
 */
const ITU_EMAIL = /^[^@\s]+@itu\.edu\.tr$/i;
const EMAIL = /^[^@\s]+@[^@\s]+$/;

export interface RegistrationFields {
  fullName: string;
  email: string;
  password: string;
}

export type FieldErrors = Partial<Record<keyof RegistrationFields, string>>;

export function normalizeEmail(value: string): string {
  return value.trim().toLowerCase();
}

export function isItuEmail(value: string): boolean {
  return ITU_EMAIL.test(normalizeEmail(value));
}

export function validateRegistration(fields: RegistrationFields): FieldErrors {
  const errors: FieldErrors = {};
  if (fields.fullName.trim().length < 1) {
    errors.fullName = "Ad ve soyadınızı girin.";
  } else if (fields.fullName.trim().length > 120) {
    errors.fullName = "Ad ve soyad en fazla 120 karakter olabilir.";
  }

  const email = normalizeEmail(fields.email);
  if (!EMAIL.test(email)) {
    errors.email = "Geçerli bir e-posta adresi girin.";
  } else if (!isItuEmail(email)) {
    errors.email = "Yalnızca @itu.edu.tr adresleriyle kayıt olabilirsiniz.";
  }

  if (fields.password.length < 8) {
    errors.password = "Şifre en az 8 karakter olmalıdır.";
  } else if (fields.password.length > 128) {
    errors.password = "Şifre en fazla 128 karakter olabilir.";
  }
  return errors;
}

export function validateLogin(email: string, password: string): FieldErrors {
  const errors: FieldErrors = {};
  if (!EMAIL.test(normalizeEmail(email))) {
    errors.email = "Geçerli bir e-posta adresi girin.";
  }
  if (password.length < 1) {
    errors.password = "Şifrenizi girin.";
  }
  return errors;
}
