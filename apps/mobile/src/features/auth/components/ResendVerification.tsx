import { useState } from "react";
import { View } from "react-native";

import { resendVerification } from "../api";
import { Notice, TextButton } from "./AuthForm";

const SPAM_FOLDER_HINT = "Gelen kutunuzda yoksa Gereksiz (spam) klasörüne de bakın.";

function withSpamHint(baseMessage: string): string {
  const trimmed = baseMessage.trim();
  if (/gereksiz|spam/i.test(trimmed)) return trimmed;
  return `${trimmed} ${SPAM_FOLDER_HINT}`;
}

/** Doğrulama linkini yeniden ister (web'deki `ResendVerification` ile aynı metinler). */
export function ResendVerification({ email }: { email: string }) {
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [message, setMessage] = useState("");

  async function resend() {
    setState("sending");
    setMessage("");
    const result = await resendVerification(email);
    if (result.ok) {
      setState("sent");
      setMessage(withSpamHint(result.data || "Doğrulama linki gönderildi."));
    } else {
      setState("error");
      setMessage(result.message);
    }
  }

  return (
    <View>
      <TextButton
        label={state === "sending" ? "Gönderiliyor…" : "Doğrulama linkini yeniden gönder"}
        disabled={state === "sending" || !email}
        onPress={() => void resend()}
      />
      {message ? <Notice tone={state === "error" ? "error" : "success"}>{message}</Notice> : null}
    </View>
  );
}
