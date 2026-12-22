import { Alert, Button, CircularProgress, Link, Stack, TextField } from "@mui/material";
import { useState, useSyncExternalStore } from "react";
import { Link as RouterLink, Navigate, useNavigate } from "react-router-dom";

import { authApi } from "../api";
import { AuthLayout } from "../components/AuthLayout";
import { ResendVerification } from "../components/ResendVerification";
import { NETWORK_ERROR_MESSAGE, errorMessage } from "../errors";
import { hasSession, setTokens, subscribeAuth } from "../storage";
import { normalizeEmail, validateLogin, type FieldErrors } from "../validation";

export function LoginPage() {
  const navigate = useNavigate();
  const signedIn = useSyncExternalStore(subscribeAuth, hasSession, () => false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState("");
  const [needsVerification, setNeedsVerification] = useState(false);
  const [loading, setLoading] = useState(false);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validateLogin(email, password);
    setErrors(nextErrors);
    setFormError("");
    setNeedsVerification(false);
    if (Object.keys(nextErrors).length > 0) return;

    setLoading(true);
    try {
      const result = await authApi.POST("/api/v1/auth/login", {
        body: { email: normalizeEmail(email), password, client: "web" },
      });

      if (result.error) {
        setNeedsVerification(result.error.error?.code === "EMAIL_NOT_VERIFIED");
        setFormError(errorMessage(result.error, "Giriş yapılamadı. Lütfen tekrar deneyin."));
        return;
      }
      if (result.data) {
        setTokens({
          accessToken: result.data.access_token,
          refreshToken: result.data.refresh_token,
        });
        navigate("/auth/account", { replace: true });
      }
    } catch {
      setFormError(NETWORK_ERROR_MESSAGE);
    } finally {
      setLoading(false);
    }
  }

  if (signedIn) return <Navigate to="/auth/account" replace />;

  return (
    <AuthLayout
      title="HiveITU'ya giriş"
      description="ITU e-posta adresinizle oturum açın."
      footer={
        <Stack spacing={1}>
          <Link component={RouterLink} to="/auth/register" underline="hover">
            Hesabınız yok mu? Kayıt olun
          </Link>
          <Link component={RouterLink} to="/auth/verify-email" underline="hover">
            E-posta doğrulama linkini aç
          </Link>
        </Stack>
      }
    >
      <Stack component="form" spacing={2} onSubmit={onSubmit} noValidate>
        {formError ? <Alert severity="error">{formError}</Alert> : null}
        {needsVerification ? <ResendVerification email={normalizeEmail(email)} /> : null}
        <TextField
          label="ITU e-posta adresi"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={Boolean(errors.email)}
          helperText={errors.email}
          autoComplete="email"
          fullWidth
          required
        />
        <TextField
          label="Şifre"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={Boolean(errors.password)}
          helperText={errors.password}
          autoComplete="current-password"
          fullWidth
          required
        />
        <Button type="submit" variant="contained" size="large" disabled={loading}>
          {loading ? <CircularProgress size={22} color="inherit" /> : "Giriş yap"}
        </Button>
      </Stack>
    </AuthLayout>
  );
}
