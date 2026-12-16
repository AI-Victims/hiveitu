import { Alert, Button, CircularProgress, Link, Stack, TextField } from "@mui/material";
import { useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import { authApi } from "../api";
import { AuthLayout } from "../components/AuthLayout";
import { ResendVerification } from "../components/ResendVerification";
import { NETWORK_ERROR_MESSAGE, errorMessage } from "../errors";
import {
  normalizeEmail,
  validateRegistration,
  type FieldErrors,
  type RegistrationFields,
} from "../validation";

export function RegisterPage() {
  const [fields, setFields] = useState<RegistrationFields>({
    fullName: "",
    email: "",
    password: "",
  });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState("");
  const [registered, setRegistered] = useState(false);
  const [emailSent, setEmailSent] = useState(true);
  const [loading, setLoading] = useState(false);

  function update(field: keyof RegistrationFields, value: string) {
    setFields((current) => ({ ...current, [field]: value }));
  }

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validateRegistration(fields);
    setErrors(nextErrors);
    setFormError("");
    setRegistered(false);
    setEmailSent(true);
    if (Object.keys(nextErrors).length > 0) return;

    setLoading(true);
    try {
      const result = await authApi.POST("/api/v1/auth/register", {
        body: {
          full_name: fields.fullName.trim(),
          email: normalizeEmail(fields.email),
          password: fields.password,
        },
      });

      if (result.error) {
        if (result.error.error?.code === "EMAIL_ALREADY_REGISTERED") {
          setRegistered(true);
        }
        setFormError(errorMessage(result.error, "Kayıt oluşturulamadı. Lütfen tekrar deneyin."));
        return;
      }
      if (result.data) {
        setRegistered(true);
        setEmailSent(result.data.verification_email_sent);
      }
    } catch {
      setFormError(NETWORK_ERROR_MESSAGE);
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      title="HiveITU hesabı oluştur"
      description="Yalnızca @itu.edu.tr adresleriyle kayıt olabilirsiniz."
      footer={
        <Link component={RouterLink} to="/auth/login" underline="hover">
          Zaten hesabınız var mı? Giriş yapın
        </Link>
      }
    >
      <Stack component="form" spacing={2} onSubmit={onSubmit} noValidate>
        {formError ? <Alert severity="error">{formError}</Alert> : null}
        {registered && !formError && emailSent ? (
          <Alert severity="success">
            Hesabınız oluşturuldu. Doğrulama linki e-postanıza gönderildi; gelen kutunuzda yoksa
            Gereksiz (spam) klasörüne de bakın.
          </Alert>
        ) : null}
        {registered && !formError && !emailSent ? (
          <Alert severity="warning">
            Hesabınız oluşturuldu ancak doğrulama e-postası şu anda gönderilemedi. Aşağıdan
            yeniden deneyebilirsiniz.
          </Alert>
        ) : null}
        {registered || formError ? <ResendVerification email={normalizeEmail(fields.email)} /> : null}
        <TextField
          label="Ad ve soyad"
          value={fields.fullName}
          onChange={(event) => update("fullName", event.target.value)}
          error={Boolean(errors.fullName)}
          helperText={errors.fullName}
          autoComplete="name"
          fullWidth
          required
        />
        <TextField
          label="ITU e-posta adresi"
          type="email"
          value={fields.email}
          onChange={(event) => update("email", event.target.value)}
          error={Boolean(errors.email)}
          helperText={errors.email}
          autoComplete="email"
          fullWidth
          required
        />
        <TextField
          label="Şifre"
          type="password"
          value={fields.password}
          onChange={(event) => update("password", event.target.value)}
          error={Boolean(errors.password)}
          helperText={errors.password ?? "En az 8 karakter."}
          autoComplete="new-password"
          fullWidth
          required
        />
        <Button type="submit" variant="contained" size="large" disabled={loading}>
          {loading ? <CircularProgress size={22} color="inherit" /> : "Kayıt ol"}
        </Button>
      </Stack>
    </AuthLayout>
  );
}
