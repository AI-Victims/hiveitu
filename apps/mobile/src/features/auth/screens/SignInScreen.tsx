import { router } from "expo-router";
import { useState } from "react";

import { useSession } from "@/lib/session";

import { login } from "../api";
import { AuthLayout, FormField, Notice, PrimaryButton, TextButton } from "../components/AuthForm";
import { ResendVerification } from "../components/ResendVerification";
import { sessionEndedMessage } from "../errors";
import { normalizeEmail, validateLogin, type FieldErrors } from "../validation";

const STORE_FAILED_MESSAGE = "Oturum bilgileri cihazda saklanamadı. Lütfen tekrar deneyin.";

/**
 * @itu.edu.tr ile giriş. Başarılı girişte token'lar SecureStore'a yazılır ve kök düzendeki
 * oturum kapısı sekmeleri açar; oturum 30 gün ya da çıkışa kadar sürer (FR-05, NFR-02).
 */
export default function SignInScreen() {
  const { signIn, lastEndedReason } = useSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState("");
  const [needsVerification, setNeedsVerification] = useState(false);
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  async function onSubmit() {
    const nextErrors = validateLogin(email, password);
    setErrors(nextErrors);
    setFormError("");
    setNeedsVerification(false);
    setSubmitted(true);
    if (Object.keys(nextErrors).length > 0) return;

    setLoading(true);
    try {
      const result = await login(email, password);
      if (!result.ok) {
        setNeedsVerification(result.code === "EMAIL_NOT_VERIFIED");
        setFormError(result.message);
        return;
      }
      try {
        await signIn(result.data);
      } catch {
        setFormError(STORE_FAILED_MESSAGE);
      }
    } finally {
      setLoading(false);
    }
  }

  // Sunucunun kapattığı oturumun nedeni, kullanıcı yeniden denemeye başlayana kadar görünür.
  const endedMessage =
    lastEndedReason && !submitted ? sessionEndedMessage(lastEndedReason.code) : "";

  return (
    <AuthLayout title="Giriş yap" description="HiveITU'ya ITU e-posta adresinizle oturum açın.">
      {endedMessage ? <Notice tone="warning">{endedMessage}</Notice> : null}
      {formError ? <Notice tone="error">{formError}</Notice> : null}
      {needsVerification ? <ResendVerification email={normalizeEmail(email)} /> : null}
      <FormField
        label="ITU e-posta adresi"
        value={email}
        onChangeText={setEmail}
        error={errors.email}
        placeholder="ad.soyad@itu.edu.tr"
        keyboardType="email-address"
        autoCapitalize="none"
        autoCorrect={false}
        autoComplete="email"
        textContentType="username"
        returnKeyType="next"
      />
      <FormField
        label="Şifre"
        value={password}
        onChangeText={setPassword}
        error={errors.password}
        secureTextEntry
        autoCapitalize="none"
        autoComplete="current-password"
        textContentType="password"
        returnKeyType="go"
        onSubmitEditing={() => void onSubmit()}
      />
      <PrimaryButton label="Giriş yap" loading={loading} onPress={() => void onSubmit()} />
      <TextButton label="Hesabınız yok mu? Kayıt olun" onPress={() => router.push("/register")} />
    </AuthLayout>
  );
}
