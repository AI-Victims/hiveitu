import { Alert, Button, Stack } from "@mui/material";
import { useState } from "react";

import { authApi } from "../api";
import { NETWORK_ERROR_MESSAGE, errorMessage } from "../errors";

interface ResendVerificationProps {
  email: string;
  disabled?: boolean;
}

const SPAM_FOLDER_HINT = "Gelen kutunuzda yoksa Gereksiz (spam) klasörüne de bakın.";

function withSpamHint(baseMessage: string): string {
  const trimmed = baseMessage.trim();
  if (/gereksiz|spam/i.test(trimmed)) return trimmed;
  return `${trimmed} ${SPAM_FOLDER_HINT}`;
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
      setMessage(withSpamHint(result.data?.message ?? "Doğrulama linki gönderildi."));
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
