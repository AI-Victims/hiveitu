import {
  buildEmbedUrl,
  buildHandoffUrl,
  getWebBaseUrl,
  isEmbedPage,
  isHandoffPage,
  isWebOrigin,
} from "../embedUrl";
import { COURSE_SECTIONS, visibleSections, type CourseSection } from "../sections";

const WEB = "http://192.168.1.10:5173";

describe("getWebBaseUrl", () => {
  test("adresin origin kısmını döner", () => {
    expect(getWebBaseUrl(" http://192.168.1.10:5173/ ")).toBe(WEB);
  });

  test.each([undefined, "", "   "])("tanımsızsa açıklayıcı hata fırlatır (%p)", (value) => {
    expect(() => getWebBaseUrl(value)).toThrow("EXPO_PUBLIC_WEB_URL");
  });
});

describe("buildHandoffUrl", () => {
  test("kodu ve hedefi sorgu parametresi olarak kodlar; token taşımaz", () => {
    const url = new URL(buildHandoffUrl(WEB, "a+b/c=", "/embed/study-groups"));
    expect(url.origin).toBe(WEB);
    expect(url.pathname).toBe("/embed/handoff");
    expect(url.searchParams.get("code")).toBe("a+b/c=");
    expect(url.searchParams.get("next")).toBe("/embed/study-groups");
    expect([...url.searchParams.keys()]).toEqual(["code", "next"]);
  });
});

test("buildEmbedUrl bölüm yolunu web adresine ekler", () => {
  expect(buildEmbedUrl(WEB, "/embed/slides")).toBe(`${WEB}/embed/slides`);
});

describe("adres sınıflandırma", () => {
  test("yalnızca aynı origin web uygulamasıdır", () => {
    expect(isWebOrigin(WEB, `${WEB}/embed/courses`)).toBe(true);
    expect(isWebOrigin(WEB, "http://192.168.1.10:8000/embed/courses")).toBe(false);
    expect(isWebOrigin(WEB, "https://www.itu.edu.tr")).toBe(false);
    expect(isWebOrigin(WEB, "geçersiz")).toBe(false);
  });

  test("handoff sayfası embed sayfası sayılmaz", () => {
    expect(isHandoffPage(WEB, `${WEB}/embed/handoff?code=x`)).toBe(true);
    expect(isEmbedPage(WEB, `${WEB}/embed/handoff`)).toBe(false);
    expect(isEmbedPage(WEB, `${WEB}/embed/courses/12`)).toBe(true);
    expect(isEmbedPage(WEB, `${WEB}/auth/login`)).toBe(false);
    expect(isEmbedPage(WEB, "https://evil.example/embed/courses")).toBe(false);
  });
});

describe("bölümler", () => {
  test("beş ders özelliği de tanımlı ve hepsi embed altında", () => {
    expect(COURSE_SECTIONS.map((section) => section.key)).toEqual([
      "catalog",
      "communities",
      "petitions",
      "study-groups",
      "slides",
    ]);
    for (const section of COURSE_SECTIONS) expect(section.path.startsWith("/embed/")).toBe(true);
  });

  test("beş bölüm de gösterilir (FR-39, #451)", () => {
    expect(visibleSections()).toEqual(COURSE_SECTIONS);
  });

  test("web sayfası olmayan bölümler gizlenir", () => {
    const sections: CourseSection[] = [
      { key: "a", label: "Hazır", path: "/embed/a", available: true },
      { key: "b", label: "Hazır değil", path: "/embed/b", available: false },
    ];
    expect(visibleSections(sections).map((section) => section.label)).toEqual(["Hazır"]);
  });
});
