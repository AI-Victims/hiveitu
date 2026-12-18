import { Redirect, router } from "expo-router";
import { useState } from "react";

import { useSession } from "@/lib/session";

import { register } from "../api";
import { AuthLayout, FormField, Notice, PrimaryButton, TextButton } from "../components/AuthForm";
import { ResendVerification } from "../components/ResendVerification";
import { normalizeEmail, validateRegistration, type FieldErrors } from "../validation";

/**
 * @itu.edu.tr ile kayıt. Doğrulama linki web adresine gider (ADR-0007); kullanıcı linki açıp
 * doğruladıktan sonra bu uygulamadan giriş yapar.
 */
export default function RegisterScreen() {
  const { status } = useSession();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState("");
  const [registeredEmail, setRegisteredEmail] = useState<string | null>(null);
  const [emailSent, setEmailSent] = useState(false);
  const [loading, setLoading] = useState(false);

  // Bu route kök düzendeki oturum kapısında listelenmez; girişliyken açılırsa sekmelere döner.
  if (status === "signedIn") return <Redirect href="/" />;

  async function onSubmit() {
    const fields = { fullName, email, password };
    const nextErrors = validateRegistration(fields);
    setErrors(nextErrors);
    setFormError("");
    setRegisteredEmail(null);
    if (Object.keys(nextErrors).length > 0) return;

    setLoading(true);
    try {
      const result = await register(fields);
      if (!result.ok) {
        setFormError(result.message);
        return;
      }
      setRegisteredEmail(normalizeEmail(email));
      setEmailSent(result.data.verification_email_sent);
      setPassword("");
    } finally {
      setLoading(false);
    }
  }

  function goToSignIn() {
    if (router.canGoBack()) router.back();
    else router.replace("/sign-in");
  }

  return (
    <AuthLayout
      title="HiveITU hesabı oluştur"
      description="Yalnızca @itu.edu.tr adresleriyle kayıt olabilirsiniz."
    >
      {formError ? <Notice tone="error">{formError}</Notice> : null}
      {registeredEmail && emailSent ? (
        <Notice tone="success">
          Hesabınız oluşturuldu. Doğrulama linki e-postanıza gönderildi; gelen kutunuzda yoksa
          Gereksiz (spam) klasörüne de bakın.
        </Notice>
      ) : null}
      {registeredEmail && !emailSent ? (
        <Notice tone="warning">
          Hesabınız oluşturuldu ancak doğrulama e-postası şu anda gönderilemedi. Aşağıdan yeniden
          deneyebilirsiniz.
        </Notice>
      ) : null}
      {registeredEmail ? <ResendVerification email={registeredEmail} /> : null}
      <FormField
        label="Ad ve soyad"
        value={fullName}
        onChangeText={setFullName}
        error={errors.fullName}
        autoComplete="name"
        textContentType="name"
        returnKeyType="next"
      />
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
        autoComplete="new-password"
        textContentType="newPassword"
        returnKeyType="go"
        onSubmitEditing={() => void onSubmit()}
      />
      <PrimaryButton label="Kayıt ol" loading={loading} onPress={() => void onSubmit()} />
      <TextButton label="Zaten hesabınız var mı? Giriş yapın" onPress={goToSignIn} />
    </AuthLayout>
  );
}
