import { Alert, Button, CircularProgress, Link, Stack, TextField } from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useSearchParams } from "react-router-dom";

import { authApi } from "../api";
import { AuthLayout } from "../components/AuthLayout";
import { ResendVerification } from "../components/ResendVerification";
import { NETWORK_ERROR_MESSAGE, errorMessage } from "../errors";

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [verified, setVerified] = useState(false);
  const [loading, setLoading] = useState(false);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (!token) {
      setError("Doğrulama bağlantısında token yok. E-postanızdaki linki yeniden açın.");
      return;
    }
    if (!password) {
      setError("Hesabınızın şifresini girin.");
      return;
    }

    setLoading(true);
    try {
      const result = await authApi.POST("/api/v1/auth/verify-email", {
        body: { token, password },
      });
      if (result.error) {
        setError(errorMessage(result.error, "E-posta doğrulanamadı. Linki yeniden isteyin."));
        return;
      }
      setVerified(true);
    } catch {
      setError(NETWORK_ERROR_MESSAGE);
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      title="E-posta adresini doğrula"
      description="Doğrulama linkini açtıktan sonra hesabınızın şifresini girin."
      footer={
        <Stack spacing={1}>
          <Link component={RouterLink} to="/auth/login" underline="hover">
            Giriş sayfasına dön
          </Link>
          <Link component={RouterLink} to="/auth/register" underline="hover">
            Yeni hesap oluştur
          </Link>
        </Stack>
      }
    >
      <Stack component="form" spacing={2} onSubmit={onSubmit} noValidate>
        {error ? <Alert severity="error">{error}</Alert> : null}
        {verified ? (
          <Alert severity="success">
            E-posta adresiniz doğrulandı. Artık giriş yapabilirsiniz.
          </Alert>
        ) : null}
        {!token ? (
          <Alert severity="warning">
            Doğrulama bağlantısı eksik. E-postanızdaki linki yeniden açın veya yeni bir link
            isteyin.
          </Alert>
        ) : null}
        {!verified ? (
          <>
            <TextField
              label="ITU e-posta adresi (yeniden göndermek için)"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              autoComplete="email"
              fullWidth
            />
            <ResendVerification email={email} />
            <TextField
              label="Hesap şifresi"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              fullWidth
              required
            />
            <Button type="submit" variant="contained" size="large" disabled={loading}>
              {loading ? <CircularProgress size={22} color="inherit" /> : "Doğrula"}
            </Button>
          </>
        ) : (
          <Button component={RouterLink} to="/auth/login" variant="contained" size="large">
            Giriş yap
          </Button>
        )}
      </Stack>
    </AuthLayout>
  );
}
