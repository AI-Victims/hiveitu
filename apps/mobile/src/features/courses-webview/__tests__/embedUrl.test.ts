import {
  buildEmbedUrl,
  buildHandoffUrl,
  getWebBaseUrl,
  isEmbedPage,
  isHandoffPage,
  isWebOrigin,
} from "../embedUrl";
import {
  COURSE_SECTIONS,
  sectionForUrl,
  visibleSections,
  type CourseSection,
} from "../sections";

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

describe("sectionForUrl (#472)", () => {
  test.each([
    ["/embed/courses", "catalog"],
    ["/embed/courses?q=mat", "catalog"],
    ["/embed/courses/3", "catalog"],
    ["/embed/courses/3/community", "communities"],
    ["/embed/courses/3/community/", "communities"],
    ["/embed/communities/7/threads/2", "communities"],
    ["/embed/petitions/new", "petitions"],
    ["/embed/study-groups/4", "study-groups"],
    ["/embed/slides/courses/3/documents/9", "slides"],
  ])("%s → %s", (path, key) => {
    expect(sectionForUrl(WEB, `${WEB}${path}`)?.key).toBe(key);
  });

  test.each([
    `${WEB}/embed/courses-archive`,
    `${WEB}/embed/handoff?next=/embed/slides`,
    `${WEB}/courses`,
    "https://evil.example/embed/courses",
    "about:blank",
    "geçersiz",
  ])("%s hiçbir bölüme ait değil", (url) => {
    expect(sectionForUrl(WEB, url)).toBeUndefined();
  });

  test("gizli bölüm seçilmez", () => {
    const sections = COURSE_SECTIONS.map((section) =>
      section.key === "communities" ? { ...section, available: false } : section,
    );
    expect(
      sectionForUrl(WEB, `${WEB}/embed/courses/3/community`, visibleSections(sections)),
    ).toBeUndefined();
  });
});
