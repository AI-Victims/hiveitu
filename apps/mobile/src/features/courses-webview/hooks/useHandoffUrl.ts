import { useCallback, useEffect, useState } from "react";

import { createHandoffCode, HANDOFF_ERROR_MESSAGE, HandoffError } from "../api";
import { buildHandoffUrl } from "../embedUrl";

export type HandoffState =
  | { status: "loading" }
  | { status: "ready"; url: string }
  | { status: "error"; message: string };

export interface UseHandoffUrl {
  state: HandoffState;
  /** Yeni bir kod ister; `next` verilirse oturum açılınca o bölüme gidilir. */
  restart: (next?: string) => void;
}

/**
 * WebView'ın açacağı handoff adresini hazırlar. TanStack Query kullanılmaz: kod tek kullanımlık
 * olduğu için önbellekten veya odak değişince yeniden kullanılmamalı. Her `restart` yeni bir kod
 * ister.
 */
export function useHandoffUrl(webBaseUrl: string | null, initialNext: string): UseHandoffUrl {
  const [request, setRequest] = useState({ attempt: 0, next: initialNext });
  const [state, setState] = useState<HandoffState>({ status: "loading" });

  useEffect(() => {
    if (!webBaseUrl) return;
    let active = true;
    createHandoffCode()
      .then((code) => {
        if (active) setState({ status: "ready", url: buildHandoffUrl(webBaseUrl, code, request.next) });
      })
      .catch((error: unknown) => {
        if (!active) return;
        const message = error instanceof HandoffError ? error.message : HANDOFF_ERROR_MESSAGE;
        setState({ status: "error", message });
      });
    return () => {
      active = false;
    };
  }, [webBaseUrl, request]);

  const restart = useCallback((next?: string) => {
    setState({ status: "loading" });
    setRequest((current) => ({ attempt: current.attempt + 1, next: next ?? current.next }));
  }, []);

  return { state, restart };
}
