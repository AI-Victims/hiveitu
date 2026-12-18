import { Alert, Box, CircularProgress, Typography } from "@mui/material";
import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { api } from "../app/api";
import { clearTokens, setTokens } from "../features/auth";
import { safeNext } from "./safeNext";

export const HANDOFF_ERROR_MESSAGE =
  "Oturum açılamadı. Uygulamaya dönüp bu sayfayı yeniden açmayı deneyin.";

/**
 * Mobil WebView'ın açtığı karşılama sayfası (ADR-0003, T-11.2).
 * Tek kullanımlık handoff kodunu web oturumuna çevirir ve `next` hedefine yönlendirir.
 * Kod tarayıcı geçmişinde bırakılmaz.
 */
export function HandoffPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [failed, setFailed] = useState(false);
  // Kod tek kullanımlık: StrictMode'da efekt iki kez çalışsa da takas yalnızca bir kez yapılır.
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;

    const code = searchParams.get("code");
    const next = safeNext(searchParams.get("next"));

    // Paylaşılan cihazda önceki kullanıcının oturumu kalmasın: yeni takas her zaman temiz başlar.
    clearTokens();

    const fail = () => {
      // Kod geçersiz de olsa URL'de ve geçmişte kalmasın.
      navigate("/embed/handoff", { replace: true });
      setFailed(true);
    };

    if (!code) {
      fail();
      return;
    }

    api
      .POST("/api/v1/auth/handoff/exchange", { body: { code } })
      .then((result) => {
        if (!result.data) {
          fail();
          return;
        }
        setTokens({
          accessToken: result.data.access_token,
          refreshToken: result.data.refresh_token,
        });
        navigate(next, { replace: true });
      })
      .catch(fail);
  }, [navigate, searchParams]);

  if (failed) {
    return (
      <Alert severity="error" role="alert">
        {HANDOFF_ERROR_MESSAGE}
      </Alert>
    );
  }

  return (
    <Box
      sx={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 2, py: 6 }}
      aria-live="polite"
    >
      <CircularProgress aria-label="Oturum açılıyor" />
      <Typography color="text.secondary">Oturum açılıyor…</Typography>
    </Box>
  );
}
