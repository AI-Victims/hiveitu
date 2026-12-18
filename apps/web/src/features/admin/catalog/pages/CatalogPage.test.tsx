/* @vitest-environment jsdom */
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../../app/api";
import { EXPECTED_COLUMNS } from "../errors";
import routes from "../routes";
import {
  IMPORT,
  ME,
  THRESHOLD,
  type Options,
  calls,
  csv,
  fail,
  me,
  ok,
  renderCatalog,
  report,
  routeApi,
  signIn,
  signOut,
  takeUnexpected,
} from "../testUtils";

vi.mock("../../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn() },
}));

afterEach(() => {
  cleanup();
  signOut();
  expect(takeUnexpected()).toEqual([]);
});
beforeEach(() => {
  vi.clearAllMocks();
  signIn();
});

const FORBIDDEN_TEXT = "Bu sayfa yalnızca yöneticiler içindir.";
const GENERIC_TEXT = "İşlem tamamlanamadı. Lütfen tekrar deneyin.";
const MB = 1024 * 1024;

function setup({
  current = ok(me()),
  threshold = () => ok({ threshold: 25, source: "admin" }) as unknown,
  post = () => ok(report()) as unknown,
  put = (options: Options) =>
    ok({ ...(options.body as { threshold: number }), source: "admin", opened_communities: 0 }) as unknown,
}: {
  current?: unknown;
  threshold?: (options: Options) => unknown;
  post?: (options: Options) => unknown;
  put?: (options: Options) => unknown;
} = {}) {
  routeApi(api.GET, { [ME]: () => current, [THRESHOLD]: threshold });
  routeApi(api.POST, { [IMPORT]: post });
  routeApi(api.PUT, { [THRESHOLD]: put });
  return renderCatalog();
}

const importSection = () => screen.findByRole("region", { name: "Ders listesi yükle" });
const thresholdSection = () => screen.findByRole("region", { name: "Dilekçe imza eşiği" });

async function fillImport({
  file = csv() as File | null,
  code = "2026-2027-bahar",
  name = "2026–2027 Bahar",
  makeCurrent = false,
} = {}) {
  const section = await importSection();
  if (file) fireEvent.change(within(section).getByLabelText("CSV dosyası"), { target: { files: [file] } });
  fireEvent.change(within(section).getByRole("textbox", { name: /Dönem kodu/ }), { target: { value: code } });
  fireEvent.change(within(section).getByRole("textbox", { name: /Dönem adı/ }), { target: { value: name } });
  if (makeCurrent) fireEvent.click(within(section).getByRole("checkbox", { name: "Güncel dönem yap" }));
  return section;
}

const upload = (section: HTMLElement) => fireEvent.click(within(section).getByRole("button", { name: "Yükle" }));

const sentForm = () => calls(api.POST, IMPORT)[0]?.body as FormData;

async function typeThreshold(value: string) {
  const section = await thresholdSection();
  await within(section).findByText("Yönetici");
  fireEvent.change(within(section).getByRole("spinbutton", { name: /Yeni eşik/ }), { target: { value } });
  return section;
}

const save = (section: HTMLElement) => fireEvent.click(within(section).getByRole("button", { name: "Kaydet" }));

describe("route", () => {
  it("registers admin/catalog with a Turkish nav label and no embed mode", () => {
    expect(routes).toHaveLength(1);
    expect(routes[0]).toMatchObject({ path: "admin/catalog", navLabel: "Ders kataloğu" });
    expect(routes[0]?.embed).toBeFalsy();
  });
});

describe("access", () => {
  it("asks for sign-in without a session and sends no request", async () => {
    signOut();
    setup();
    expect(await screen.findByRole("link", { name: "Giriş yap" })).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("shows the admin-only message to a non-admin and reads no threshold", async () => {
    setup({ current: ok(me(["student", "community_moderator"])) });
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
    expect(calls(api.GET, THRESHOLD)).toHaveLength(0);
    expect(screen.queryByRole("button", { name: "Yükle" })).toBeNull();
  });

  it("shows the admin-only message when the server answers 403", async () => {
    setup({ threshold: () => fail(403, "FORBIDDEN") });
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Yükle" })).toBeNull();
  });
});

describe("course import", () => {
  it("sends the file and term fields as multipart form data", async () => {
    setup();
    const file = csv();
    const section = await fillImport({ file, code: "  2026-2027-bahar  ", makeCurrent: true });
    upload(section);

    await within(section).findByRole("heading", { name: "Yükleme raporu" });
    expect(calls(api.POST, IMPORT)).toHaveLength(1);
    const form = sentForm();
    expect(form).toBeInstanceOf(FormData);
    expect((form.get("file") as File).name).toBe("dersler.csv");
    expect(form.get("term_code")).toBe("2026-2027-bahar");
    expect(form.get("term_name")).toBe("2026–2027 Bahar");
    expect(form.get("make_current")).toBe("true");
  });

  it("sends make_current=false when the box is left unticked", async () => {
    setup();
    upload(await fillImport());
    await waitFor(() => expect(calls(api.POST, IMPORT)).toHaveLength(1));
    expect(sentForm().get("make_current")).toBe("false");
  });

  it("shows the loaded and deactivated counts and the skipped rows with reasons", async () => {
    setup({
      post: () =>
        ok(
          report({
            skipped_rows: [
              { line: 4, reason: "CRN sayı olmalı." },
              { line: 9, reason: "Ders adı boş." },
            ],
          }),
        ),
    });
    const section = await fillImport();
    upload(section);

    await within(section).findByRole("heading", { name: "Yükleme raporu" });
    expect(within(section).getByText("Yüklenen ders: 12")).toBeTruthy();
    expect(within(section).getByText("Yüklenen şube: 30")).toBeTruthy();
    expect(within(section).getByText("Pasifleşen ders: 1")).toBeTruthy();
    expect(within(section).getByText("Pasifleşen şube: 2")).toBeTruthy();
    const table = within(section).getByRole("table", { name: "Atlanan satırlar" });
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(3);
    expect(within(rows[1]!).getByText("4")).toBeTruthy();
    expect(within(rows[1]!).getByText("CRN sayı olmalı.")).toBeTruthy();
    expect(within(rows[2]!).getByText("9")).toBeTruthy();
    expect(within(rows[2]!).getByText("Ders adı boş.")).toBeTruthy();
  });

  it("says so when no row was skipped", async () => {
    setup();
    const section = await fillImport();
    upload(section);
    expect(await within(section).findByText("Atlanan satır yok.")).toBeTruthy();
    expect(within(section).queryByRole("table")).toBeNull();
  });

  it("explains that courses and sections missing from the file are deactivated", async () => {
    setup();
    const section = await importSection();
    expect(
      within(section).getByText(/Bu dönemde dosyada olmayan dersler ve şubeler pasifleşir\./),
    ).toBeTruthy();
  });

  const NOTHING_LOADED = "Geçerli satır olmadığı için hiçbir şey yüklenmedi; katalog değişmedi.";

  it.each([false, true])(
    "says nothing was loaded when no course was loaded (makeCurrent=%s)",
    async (makeCurrent) => {
      setup({ post: () => ok(report({ courses_loaded: 0, sections_loaded: 0, courses_deactivated: 0 })) });
      const section = await fillImport({ makeCurrent });
      upload(section);
      expect(await within(section).findByText(NOTHING_LOADED)).toBeTruthy();
    },
  );

  it("does not say nothing was loaded when courses were loaded", async () => {
    setup();
    const section = await fillImport();
    upload(section);
    await within(section).findByRole("heading", { name: "Yükleme raporu" });
    expect(within(section).queryByText(NOTHING_LOADED)).toBeNull();
  });

  it("highlights deactivated courses as a warning", async () => {
    setup({ post: () => ok(report({ courses_deactivated: 3, sections_deactivated: 7 })) });
    const section = await fillImport();
    upload(section);
    const line = await within(section).findByText("Pasifleşen ders: 3");
    expect(line.closest('[role="alert"]')).not.toBeNull();
    expect(within(section).getByText("Pasifleşen şube: 7").closest('[role="alert"]')).not.toBeNull();
  });

  it("highlights deactivated sections as a warning even when no course was deactivated", async () => {
    setup({ post: () => ok(report({ courses_deactivated: 0, sections_deactivated: 4 })) });
    const section = await fillImport();
    upload(section);
    const line = await within(section).findByText("Pasifleşen şube: 4");
    expect(line.closest('[role="alert"]')).not.toBeNull();
    expect(within(section).getByText("Pasifleşen ders: 0").closest('[role="alert"]')).not.toBeNull();
  });

  it("does not highlight when nothing was deactivated", async () => {
    setup({ post: () => ok(report({ courses_deactivated: 0, sections_deactivated: 0 })) });
    const section = await fillImport();
    upload(section);
    const line = await within(section).findByText("Pasifleşen ders: 0");
    expect(line.closest('[role="alert"]')).toBeNull();
  });

  it("lists the expected columns in the form description", async () => {
    setup();
    const section = await importSection();
    expect(within(section).getByText(new RegExp(`Sütunlar: ${EXPECTED_COLUMNS.join(", ")}\\.`))).toBeTruthy();
  });

  it("clears the file input on click so the same file can be chosen again", async () => {
    setup();
    const section = await fillImport();
    const input = within(section).getByLabelText("CSV dosyası") as HTMLInputElement;
    const assigned: string[] = [];
    Object.defineProperty(input, "value", {
      configurable: true,
      get: () => "",
      set: (value: string) => assigned.push(value),
    });
    fireEvent.click(input);
    expect(assigned).toEqual([""]);
  });

  it("warns that the term was not made current when no course was loaded", async () => {
    setup({ post: () => ok(report({ courses_loaded: 0, sections_loaded: 0 })) });
    const section = await fillImport({ makeCurrent: true });
    upload(section);
    expect(
      await within(section).findByText("Geçerli satır olmadığı için dönem güncel yapılmadı."),
    ).toBeTruthy();
  });

  it.each([
    { makeCurrent: false, loaded: 0 },
    { makeCurrent: true, loaded: 12 },
  ])("shows no term warning when makeCurrent=$makeCurrent and $loaded courses loaded", async ({ makeCurrent, loaded }) => {
    setup({ post: () => ok(report({ courses_loaded: loaded })) });
    const section = await fillImport({ makeCurrent });
    upload(section);
    await within(section).findByRole("heading", { name: "Yükleme raporu" });
    expect(within(section).queryByText("Geçerli satır olmadığı için dönem güncel yapılmadı.")).toBeNull();
  });

  it("disables the upload button while the upload is in flight", async () => {
    let resolve: (value: unknown) => void = () => {};
    setup({ post: () => new Promise((r) => (resolve = r)) });
    const section = await fillImport();
    upload(section);

    await waitFor(() =>
      expect(within(section).getByRole("button", { name: "Yükle" }).hasAttribute("disabled")).toBe(true),
    );
    resolve(ok(report()));
    await within(section).findByRole("heading", { name: "Yükleme raporu" });
    expect(within(section).getByRole("button", { name: "Yükle" }).hasAttribute("disabled")).toBe(false);
  });

  it("lists the expected columns on CSV_INVALID without the server text", async () => {
    setup({
      post: () =>
        fail(422, "CSV_INVALID", { expected_columns: ["course_code", "course_name", "crn", "instructor"] }),
    });
    const section = await fillImport();
    upload(section);

    expect(
      await within(section).findByText(
        "Dosya okunamadı ya da sütunları yanlış. Dosya UTF-8 CSV olmalı; beklenen sütunlar: course_code, course_name, crn, instructor",
      ),
    ).toBeTruthy();
    expect(within(section).queryByText(/server:/)).toBeNull();
  });

  it("shows a Turkish message on CATALOG_IMPORT_CONFLICT", async () => {
    setup({ post: () => fail(409, "CATALOG_IMPORT_CONFLICT") });
    const section = await fillImport();
    upload(section);
    expect(
      await within(section).findByText(
        "Bu dönem için aynı anda başka bir yükleme yapıldı. Biraz bekleyip tekrar deneyin.",
      ),
    ).toBeTruthy();
  });

  it("shows a generic message for an unknown error code", async () => {
    setup({ post: () => fail(422, "VALIDATION_ERROR") });
    const section = await fillImport();
    upload(section);
    expect(await within(section).findByText(GENERIC_TEXT)).toBeTruthy();
    expect(within(section).queryByText(/server:/)).toBeNull();
  });

  it("rejects a file over 2 MB in the browser and sends no request", async () => {
    setup();
    const section = await fillImport({ file: csv("dersler.csv", 2 * MB + 1) });
    expect(within(section).getByText("Dosya en fazla 2 MB olabilir.")).toBeTruthy();
    upload(section);
    expect(calls(api.POST, IMPORT)).toHaveLength(0);
  });

  it("accepts a file of exactly 2 MB", async () => {
    setup();
    upload(await fillImport({ file: csv("dersler.csv", 2 * MB) }));
    await waitFor(() => expect(calls(api.POST, IMPORT)).toHaveLength(1));
  });

  it("rejects a file that is not .csv and sends no request", async () => {
    setup();
    const section = await fillImport({ file: csv("dersler.xlsx") });
    expect(within(section).getByText(".csv uzantılı bir dosya seçin.")).toBeTruthy();
    upload(section);
    expect(calls(api.POST, IMPORT)).toHaveLength(0);
  });

  it("sends no request without a file or with blank term fields", async () => {
    setup();
    const section = await fillImport({ file: null });
    upload(section);
    fireEvent.change(within(section).getByLabelText("CSV dosyası"), { target: { files: [csv()] } });
    fireEvent.change(within(section).getByRole("textbox", { name: /Dönem kodu/ }), { target: { value: "   " } });
    upload(section);
    expect(calls(api.POST, IMPORT)).toHaveLength(0);
  });
});

describe("petition threshold", () => {
  it("shows the current value and a Turkish source label", async () => {
    setup({ threshold: () => ok({ threshold: 40, source: "config" }) });
    const section = await thresholdSection();
    expect(await within(section).findByText("Sunucu ayarı")).toBeTruthy();
    expect(within(section).getByText("40")).toBeTruthy();
  });

  it("shows 'Belirlenmemiş' when no threshold is set", async () => {
    setup({ threshold: () => ok({ threshold: null, source: "unset" }) });
    const section = await thresholdSection();
    expect(await within(section).findByText("Belirlenmemiş")).toBeTruthy();
  });

  it("saves a raised threshold without confirmation and reports opened communities", async () => {
    setup({
      put: (options) =>
        ok({ ...(options.body as { threshold: number }), source: "admin", opened_communities: 0 }),
    });
    const section = await typeThreshold("30");
    save(section);

    expect(await within(section).findByText("Eşik 30 olarak kaydedildi.")).toBeTruthy();
    expect(calls(api.PUT, THRESHOLD).map((c) => c.body)).toEqual([{ threshold: 30 }]);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("asks for confirmation when lowering and then shows how many communities opened", async () => {
    setup({ put: () => ok({ threshold: 10, source: "admin", opened_communities: 3 }) });
    const section = await typeThreshold("10");
    save(section);

    const dialog = await screen.findByRole("dialog", { name: "Eşik kaydedilsin mi?" });
    expect(within(dialog).getByText(/toplulukları hemen açılır/)).toBeTruthy();
    expect(calls(api.PUT, THRESHOLD)).toHaveLength(0);
    fireEvent.click(within(dialog).getByRole("button", { name: "Onayla" }));

    expect(await within(section).findByText("Eşik 10 olarak kaydedildi. 3 topluluk açıldı.")).toBeTruthy();
    expect(calls(api.PUT, THRESHOLD).map((c) => c.body)).toEqual([{ threshold: 10 }]);
  });

  it("sends nothing when the lowering is cancelled", async () => {
    setup();
    const section = await typeThreshold("5");
    save(section);
    const dialog = await screen.findByRole("dialog", { name: "Eşik kaydedilsin mi?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Vazgeç" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(calls(api.PUT, THRESHOLD)).toHaveLength(0);
  });

  it("asks for confirmation when no threshold is set yet", async () => {
    setup({ threshold: () => ok({ threshold: null, source: "unset" }) });
    const section = await thresholdSection();
    await within(section).findByText("Belirlenmemiş");
    fireEvent.change(within(section).getByRole("spinbutton", { name: /Yeni eşik/ }), { target: { value: "50" } });
    save(section);
    expect(await screen.findByRole("dialog", { name: "Eşik kaydedilsin mi?" })).toBeTruthy();
  });

  it.each(["0", "100001", "-3", "2.5", ""])("sends no request for out-of-range value %j", async (value) => {
    setup();
    const section = await typeThreshold(value);
    if (value !== "") expect(within(section).getByText("1 ile 100000 arasında bir tamsayı girin.")).toBeTruthy();
    expect(within(section).getByRole("button", { name: "Kaydet" }).hasAttribute("disabled")).toBe(true);
    save(section);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(calls(api.PUT, THRESHOLD)).toHaveLength(0);
  });

  it("accepts the bounds 1 and 100000", async () => {
    setup();
    const section = await typeThreshold("100000");
    save(section);
    await waitFor(() => expect(calls(api.PUT, THRESHOLD)).toHaveLength(1));
    fireEvent.change(within(section).getByRole("spinbutton", { name: /Yeni eşik/ }), { target: { value: "1" } });
    expect(within(section).getByRole("button", { name: "Kaydet" }).hasAttribute("disabled")).toBe(false);
  });

  it("shows the admin-only message when saving answers 403", async () => {
    setup({ put: () => fail(403, "FORBIDDEN") });
    const section = await typeThreshold("30");
    save(section);
    expect(await within(section).findByText(FORBIDDEN_TEXT)).toBeTruthy();
  });
});
