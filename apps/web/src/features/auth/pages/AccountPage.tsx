import { Button, CircularProgress, Divider, Stack, Typography } from "@mui/material";
import type { components } from "@hiveitu/shared";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { authApi } from "../api";
import { AuthLayout } from "../components/AuthLayout";
import { clearTokens, hasSession } from "../storage";

type User = components["schemas"]["UserOut"];

export function AccountPage() {
  const navigate = useNavigate();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!hasSession()) {
      navigate("/auth/login", { replace: true });
      return;
    }
    let active = true;
    void authApi.GET("/api/v1/users/me").then((result) => {
      if (!active) return;
      setLoading(false);
      if (result.error) {
        clearTokens();
        navigate("/auth/login", { replace: true });
        return;
      }
      setUser(result.data ?? null);
    });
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
