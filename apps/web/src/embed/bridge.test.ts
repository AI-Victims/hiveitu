/** #452 (FR-16, ADR-0003 madde 3): web sayfasından mobil uygulamaya tipli mesaj. */
import { afterEach, describe, expect, it, vi } from "vitest";

import { postToApp } from "./bridge";

afterEach(() => vi.unstubAllGlobals());

describe("postToApp", () => {
  it("uygulamanın içinde mesajı JSON olarak iletir ve true döner", () => {
    const postMessage = vi.fn();
    vi.stubGlobal("ReactNativeWebView", { postMessage });

    expect(postToApp({ type: "petition-pdf", petitionId: 5 })).toBe(true);
    expect(postMessage).toHaveBeenCalledExactlyOnceWith('{"type":"petition-pdf","petitionId":5}');
  });

  it("tarayıcıda (köprü yokken) hiçbir şey yapmaz ve false döner", () => {
    expect(postToApp({ type: "petition-pdf", petitionId: 5 })).toBe(false);
  });
});
