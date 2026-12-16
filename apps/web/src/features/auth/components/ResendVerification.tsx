import { Alert, Button, Stack } from "@mui/material";
import { useState } from "react";

import { authApi } from "../api";
import { NETWORK_ERROR_MESSAGE, errorMessage } from "../errors";

interface ResendVerificationProps {
  email: string;
  disabled?: boolean;
}

export function ResendVerification({ email, disabled = false }: ResendVerificationProps) {
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [message, setMessage] = useState("");

  async function resend() {
    setState("sending");
    setMessage("");
    try {
      const result = await authApi.POST("/api/v1/auth/resend-verification", {
        body: { email },
      });
      if (result.error) {
        setState("error");
        setMessage(errorMessage(result.error, "Doğrulama linki gönderilemedi."));
        return;
      }
      setState("sent");
      setMessage(result.data?.message ?? "Doğrulama linki gönderildi.");
    } catch {
      setState("error");
      setMessage(NETWORK_ERROR_MESSAGE);
    }
  }

  return (
    <Stack spacing={1}>
      <Button
        type="button"
        variant="text"
        disabled={disabled || state === "sending" || !email}
        onClick={resend}
      >
        {state === "sending" ? "Gönderiliyor…" : "Doğrulama linkini yeniden gönder"}
      </Button>
      {message ? <Alert severity={state === "error" ? "error" : "success"}>{message}</Alert> : null}
    </Stack>
  );
}
