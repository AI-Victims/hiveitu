import { Alert, Button, CircularProgress, Divider, Stack, Typography } from "@mui/material";
import type { components } from "@hiveitu/shared";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { authApi } from "../api";
import { AuthLayout } from "../components/AuthLayout";
import { NETWORK_ERROR_MESSAGE, errorMessage } from "../errors";
import { clearTokens, hasSession } from "../storage";

type User = components["schemas"]["UserOut"];

export function AccountPage() {
  const navigate = useNavigate();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    if (!hasSession()) {
      navigate("/auth/login", { replace: true });
      return;
    }
    let active = true;
    void (async () => {
      try {
        const result = await authApi.GET("/api/v1/users/me");
        if (!active) return;
        if (result.error) {
          const status = result.response?.status;
          if (status === 401 || status === 403) {
            clearTokens();
            navigate("/auth/login", { replace: true });
            return;
          }
          setLoadError(errorMessage(result.error, "Hesap bilgileri yüklenemedi."));
          return;
        }
        setUser(result.data ?? null);
      } catch {
        if (active) setLoadError(NETWORK_ERROR_MESSAGE);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [navigate]);

  async function logout() {
    await authApi.logout();
    navigate("/auth/login", { replace: true });
  }

  return (
    <AuthLayout
      title="Hesabım"
      description="HiveITU oturumunuz açık."
      footer={
        <Button type="button" variant="outlined" onClick={logout}>
          Çıkış yap
        </Button>
      }
    >
      {loading ? (
        <Stack direction="row" spacing={1} alignItems="center">
          <CircularProgress size={20} />
          <Typography color="text.secondary">Hesap bilgileri yükleniyor…</Typography>
        </Stack>
      ) : null}
      {loadError ? <Alert severity="error">{loadError}</Alert> : null}
      {user ? (
        <Stack spacing={1.5}>
          <div>
            <Typography variant="overline" color="text.secondary">
              Ad soyad
            </Typography>
            <Typography>{user.full_name}</Typography>
          </div>
          <div>
            <Typography variant="overline" color="text.secondary">
              E-posta
            </Typography>
            <Typography>{user.email}</Typography>
          </div>
          <div>
            <Typography variant="overline" color="text.secondary">
              Roller
            </Typography>
            <Typography>{user.roles.join(", ") || "student"}</Typography>
          </div>
          <Divider />
          <Typography variant="body2" color="text.secondary">
            Oturumunuz bu tarayıcıda saklanır. Ortak kullanılan bilgisayarlarda çıkış yapmayı
            unutmayın.
          </Typography>
        </Stack>
      ) : null}
    </AuthLayout>
  );
}
