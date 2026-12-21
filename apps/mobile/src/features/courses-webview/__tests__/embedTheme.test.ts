import { EMBED_SCHEME_EVENT, EMBED_SCHEME_GLOBAL, embedSchemeScript } from "../embedTheme";

test("betik şemayı global değişkene yazar ve olayı tetikler (#366)", () => {
  const target = { dispatched: [] as string[] } as Record<string, unknown> & { dispatched: string[] };
  const fakeWindow = Object.assign(target, {
    dispatchEvent: (event: { type: string }) => target.dispatched.push(event.type),
  });
  class FakeEvent {
    constructor(public type: string) {}
  }
  const result = new Function("window", "Event", `return (function(){${embedSchemeScript("arduvaz-dark")}})()`)(
    fakeWindow,
    FakeEvent,
  );
  expect(fakeWindow[EMBED_SCHEME_GLOBAL]).toBe("arduvaz-dark");
  expect(target.dispatched).toEqual([EMBED_SCHEME_EVENT]);
  expect(result).toBeUndefined();
});

test("betik yalnızca şema adını taşır; başka veri içermez", () => {
  for (const scheme of ["kehribar-light", "arduvaz-dark", "adacayi-light"] as const) {
    const script = embedSchemeScript(scheme);
    expect(script).toContain(`"${scheme}"`);
    expect(script.endsWith("true;")).toBe(true);
  }
});
