/* @vitest-environment jsdom */
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { community, doc, fail, ok, renderSlides, routeGet, signIn, signOut } from "../testUtils";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

afterEach(() => {
  cleanup();
  signOut();
});
beforeEach(() => {
  vi.clearAllMocks();
  signIn();
});

const DOCS = "/api/v1/slides/courses/{course_id}/documents";
const COURSE_COMMUNITY = "/api/v1/communities/courses/{course_id}";
const REPLACE = "/api/v1/slides/documents/{document_id}/file";
const REMOVE = "/api/v1/slides/documents/{document_id}";
const MB20 = 20 * 1024 * 1024;
const moderator = { ...community, can_moderate: true };

const calls = (path: string) =>
  (vi.mocked(api.GET).mock.calls as unknown[][]).filter(([p]) => p === path).length;

function setup(communityResult: unknown = ok(moderator), path = "/slides/courses/42") {
  routeGet(api.GET, {
    [COURSE_COMMUNITY]: () => communityResult,
    [DOCS]: () => ok({ items: [doc(5)], next_cursor: null }),
  });
  return renderSlides(path);
}

function pdf(name = "slayt.pdf", size?: number) {
  const file = new File(["%PDF-1.4"], name, { type: "application/pdf" });
  if (size !== undefined) Object.defineProperty(file, "size", { value: size });
  return file;
}

async function openAdd() {
  setup();
  fireEvent.click(await screen.findByRole("button", { name: "Doküman ekle" }));
  return screen.getByRole("dialog");
}

function fill(dialog: HTMLElement, { title = "Hafta 1", file = pdf() as File | null, consent = true } = {}) {
  fireEvent.change(within(dialog).getByRole("textbox", { name: /Başlık/ }), { target: { value: title } });
  if (file) fireEvent.change(within(dialog).getByLabelText("PDF dosyası"), { target: { files: [file] } });
  if (consent) fireEvent.click(within(dialog).getByRole("checkbox"));
}

const submit = (dialog: HTMLElement, name = "Ekle") =>
  fireEvent.click(within(dialog).getByRole("button", { name }));

type Sent = { params: { path: Record<string, number> }; body: FormData; headers?: unknown };
const sent = (mock: unknown, index = 0) =>
  (vi.mocked(mock as () => void).mock.calls[index] as unknown[])[1] as Sent;

describe("document management permissions", () => {
  it("shows no management buttons to a student", async () => {
    setup(ok(community));
    expect(await screen.findByRole("link", { name: /Hafta 5/ })).toBeTruthy();
    await waitFor(() => expect(calls(COURSE_COMMUNITY)).toBe(1));
    expect(screen.queryByRole("button", { name: "Doküman ekle" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Değiştir/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Kaldır/ })).toBeNull();
  });

  it("shows the buttons to a moderator, member or not", async () => {
    setup(ok({ ...moderator, is_member: false }));
    expect(await screen.findByRole("button", { name: "Doküman ekle" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Değiştir: Hafta 5: Taşıma Katmanı" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Kaldır: Hafta 5: Taşıma Katmanı" })).toBeTruthy();
  });

  it("hides the buttons when the community request fails but keeps the list", async () => {
    setup(fail(500, "INTERNAL_ERROR"));
    expect(await screen.findByRole("link", { name: /Hafta 5/ })).toBeTruthy();
    await waitFor(() => expect(calls(COURSE_COMMUNITY)).toBe(2));
    expect(screen.queryByRole("button", { name: "Doküman ekle" })).toBeNull();
  });

  it("hides the buttons under /embed", async () => {
    setup(ok(moderator), "/embed/slides/courses/42");
    expect(await screen.findByRole("link", { name: /Hafta 5/ })).toBeTruthy();
    await waitFor(() => expect(calls(COURSE_COMMUNITY)).toBe(1));
    expect(screen.queryByRole("button", { name: "Doküman ekle" })).toBeNull();
  });
});

describe("add document", () => {
  it("sends the trimmed title, consent and file as multipart and refreshes the list", async () => {
    vi.mocked(api.POST).mockResolvedValue(ok(doc(6)) as never);
    const dialog = await openAdd();
    const file = pdf();
    fill(dialog, { title: "  Hafta 1  ", file });
    submit(dialog);

    expect(await screen.findByText("Doküman eklendi.")).toBeTruthy();
    const options = sent(api.POST);
    expect(vi.mocked(api.POST).mock.calls[0]?.[0]).toBe(DOCS);
    expect(options.params.path).toEqual({ course_id: 42 });
    expect(options.body).toBeInstanceOf(FormData);
    expect(options.body.get("title")).toBe("Hafta 1");
    expect(options.body.get("share_consent")).toBe("true");
    expect((options.body.get("file") as File).name).toBe("slayt.pdf");
    expect(options.headers).toBeUndefined();
    expect(calls(DOCS)).toBe(2);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it.each([
    ["no consent", { consent: false }, /Devam etmek için paylaşım onayını işaretleyin/],
    ["no file", { file: null }, /Bir PDF dosyası seçin/],
    ["not a PDF", { file: pdf("notlar.docx") }, /Yalnızca PDF dosyası yüklenebilir/],
    ["over 20 MB", { file: pdf("buyuk.pdf", MB20 + 1) }, /20 MB'tan büyük olamaz/],
    ["empty title", { title: "   " }, /Başlık boş olamaz/],
  ])("does not send when there is %s", async (_case, input, message) => {
    const dialog = await openAdd();
    fill(dialog, input);
    submit(dialog);
    expect(await within(dialog).findByText(message)).toBeTruthy();
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("accepts an upper-case .PDF extension and exactly 20 MB", async () => {
    vi.mocked(api.POST).mockResolvedValue(ok(doc(6)) as never);
    const dialog = await openAdd();
    fill(dialog, { file: pdf("SLAYT.PDF", MB20) });
    submit(dialog);
    await waitFor(() => expect(api.POST).toHaveBeenCalledTimes(1));
  });

  it.each([
    [422, "SHARE_CONSENT_REQUIRED", /paylaşım onayı vermelisiniz/],
    [422, "DOCUMENT_NOT_PDF", /Yalnızca PDF dosyası yüklenebilir/],
    [422, "DOCUMENT_UNREADABLE", /PDF açılamadı/],
    [422, "DOCUMENT_NO_TEXT", /okunabilir metin bulunamadı/],
    [413, "DOCUMENT_TOO_LARGE", /20 MB'tan büyük olamaz/],
    [413, null, /20 MB'tan büyük olamaz/],
    [503, "SLIDES_INDEX_UNAVAILABLE", /Doküman şu an işlenemiyor/],
    [404, "DOCUMENT_NOT_FOUND", /Doküman bulunamadı/],
    [404, "COURSE_NOT_FOUND", /Ders bulunamadı/],
    [403, "NOT_COMMUNITY_MODERATOR", /topluluk moderatörü ya da yönetici olmalısınız/],
    [422, "VALIDATION_ERROR", /Başlığı \(1–200 karakter\), dosyayı ve onayı kontrol edin/],
  ])("shows the message for %s %s and keeps the form", async (status, code, message) => {
    vi.mocked(api.POST).mockResolvedValue(
      (code ? fail(status, code) : { response: { status } as Response }) as never,
    );
    const dialog = await openAdd();
    fill(dialog);
    submit(dialog);

    expect(await within(dialog).findByText(message)).toBeTruthy();
    expect(within(dialog).queryByText(/Soru geçerli değil/)).toBeNull();
    expect(within(dialog).getByRole<HTMLInputElement>("textbox", { name: /Başlık/ }).value).toBe("Hafta 1");
    expect(within(dialog).getByRole<HTMLInputElement>("checkbox").checked).toBe(true);
    expect(within(dialog).getByText(/slayt\.pdf/)).toBeTruthy();
  });

  it("refreshes the community after NOT_COMMUNITY_MODERATOR so the buttons can disappear", async () => {
    vi.mocked(api.POST).mockResolvedValue(fail(403, "NOT_COMMUNITY_MODERATOR") as never);
    const dialog = await openAdd();
    fill(dialog);
    submit(dialog);
    await waitFor(() => expect(calls(COURSE_COMMUNITY)).toBe(2));
  });

  it("sends a double click once and cannot be closed while sending", async () => {
    vi.mocked(api.POST).mockReturnValue(new Promise(() => {}) as never);
    const dialog = await openAdd();
    fill(dialog);
    // Düğme yeniden çizimden sonra devre dışı kalır; aynı anda gelen iki submit'i yalnızca kilit durdurur.
    const form = dialog.querySelector("form") as HTMLFormElement;
    fireEvent.submit(form);
    fireEvent.submit(form);
    expect(await within(dialog).findByText(/yükleniyor/)).toBeTruthy();
    expect(api.POST).toHaveBeenCalledTimes(1);
    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(screen.getByRole("dialog")).toBeTruthy();
    expect(within(dialog).getByRole<HTMLButtonElement>("button", { name: "İptal" }).disabled).toBe(true);
  });

  it("refreshes the list after a network error and warns the document may exist", async () => {
    vi.mocked(api.POST).mockRejectedValue(new TypeError("Failed to fetch"));
    const dialog = await openAdd();
    fill(dialog);
    submit(dialog);
    expect(await within(dialog).findByText(/doküman eklenmiş olabilir. Yeniden göndermeden önce listeyi kontrol edin/)).toBeTruthy();
    await waitFor(() => expect(calls(DOCS)).toBe(2));
    expect(api.POST).toHaveBeenCalledTimes(1);
  });

  it("clears only the error of the field that changes", async () => {
    const dialog = await openAdd();
    submit(dialog);
    expect(await within(dialog).findByText("Başlık boş olamaz.")).toBeTruthy();
    expect(within(dialog).getByText("Bir PDF dosyası seçin.")).toBeTruthy();
    expect(within(dialog).getByText("Devam etmek için paylaşım onayını işaretleyin.")).toBeTruthy();

    fireEvent.change(within(dialog).getByLabelText("PDF dosyası"), { target: { files: [pdf()] } });
    expect(within(dialog).queryByText("Bir PDF dosyası seçin.")).toBeNull();
    expect(within(dialog).getByText(/slayt\.pdf/)).toBeTruthy();
    expect(within(dialog).getByText("Başlık boş olamaz.")).toBeTruthy();
    expect(within(dialog).getByText("Devam etmek için paylaşım onayını işaretleyin.")).toBeTruthy();

    fireEvent.change(within(dialog).getByRole("textbox", { name: /Başlık/ }), { target: { value: "Hafta 1" } });
    expect(within(dialog).queryByText("Başlık boş olamaz.")).toBeNull();
    expect(within(dialog).getByText("Devam etmek için paylaşım onayını işaretleyin.")).toBeTruthy();

    fireEvent.click(within(dialog).getByRole("checkbox"));
    expect(within(dialog).queryByText("Devam etmek için paylaşım onayını işaretleyin.")).toBeNull();
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("starts clean each time the dialog opens", async () => {
    const dialog = await openAdd();
    fill(dialog, { title: "Eski başlık", file: null, consent: false });
    submit(dialog);
    expect(await within(dialog).findByText(/Bir PDF dosyası seçin/)).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "İptal" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());

    fireEvent.click(screen.getByRole("button", { name: "Doküman ekle" }));
    const again = screen.getByRole("dialog");
    expect(within(again).getByRole<HTMLInputElement>("textbox", { name: /Başlık/ }).value).toBe("");
    expect(within(again).queryByText(/Bir PDF dosyası seçin/)).toBeNull();
    expect(within(again).getByRole<HTMLInputElement>("checkbox").checked).toBe(false);
  });
});

describe("replace document", () => {
  async function openReplace() {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "Değiştir: Hafta 5: Taşıma Katmanı" }));
    return screen.getByRole("dialog");
  }

  it("prefills the title, warns about old answers and sends a PUT", async () => {
    vi.mocked(api.PUT).mockResolvedValue(ok({ ...doc(5), document_version: 2 }) as never);
    const dialog = await openReplace();
    const title = within(dialog).getByRole<HTMLInputElement>("textbox", { name: /Başlık/ });
    expect(title.value).toBe("Hafta 5: Taşıma Katmanı");
    expect(within(dialog).getByText(/artık kullanılmaz/)).toBeTruthy();

    fireEvent.change(within(dialog).getByLabelText("PDF dosyası"), { target: { files: [pdf("yeni.pdf")] } });
    fireEvent.click(within(dialog).getByRole("checkbox"));
    submit(dialog, "Değiştir");

    expect(await screen.findByText("Doküman değiştirildi.")).toBeTruthy();
    const options = sent(api.PUT);
    expect(vi.mocked(api.PUT).mock.calls[0]?.[0]).toBe(REPLACE);
    expect(options.params.path).toEqual({ document_id: 5 });
    expect(options.body.get("title")).toBe("Hafta 5: Taşıma Katmanı");
    expect(options.body.get("share_consent")).toBe("true");
    expect((options.body.get("file") as File).name).toBe("yeni.pdf");
    expect(calls(DOCS)).toBe(2);
  });

  it("requires a file and consent", async () => {
    const dialog = await openReplace();
    submit(dialog, "Değiştir");
    expect(await within(dialog).findByText(/Bir PDF dosyası seçin/)).toBeTruthy();
    expect(within(dialog).getByText(/Devam etmek için paylaşım onayını işaretleyin/)).toBeTruthy();
    expect(api.PUT).not.toHaveBeenCalled();
  });

  it("warns that resending after a network error opens a new version", async () => {
    vi.mocked(api.PUT).mockRejectedValue(new TypeError("Failed to fetch"));
    const dialog = await openReplace();
    fill(dialog, { title: "Hafta 5" });
    submit(dialog, "Değiştir");
    expect(await within(dialog).findByText(/doküman değiştirilmiş olabilir. Yeniden göndermek yeni bir sürüm açar; önce listeyi kontrol edin/)).toBeTruthy();
    await waitFor(() => expect(calls(DOCS)).toBe(2));
  });
});

describe("remove document", () => {
  async function openRemove() {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "Kaldır: Hafta 5: Taşıma Katmanı" }));
    return screen.getByRole("dialog");
  }

  it("asks for confirmation and cancelling sends nothing", async () => {
    const dialog = await openRemove();
    expect(within(dialog).getByText(/Hafta 5: Taşıma Katmanı/)).toBeTruthy();
    expect(within(dialog).getByText(/sorular ve cevapları da silinir/)).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "Vazgeç" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(api.DELETE).not.toHaveBeenCalled();
  });

  it("removes once on a double click and refreshes the list", async () => {
    vi.mocked(api.DELETE).mockResolvedValue({ response: { status: 204, ok: true } as Response } as never);
    const dialog = await openRemove();
    submit(dialog, "Kaldır");
    submit(dialog, "Kaldır");
    expect(await screen.findByText("Doküman kaldırıldı.")).toBeTruthy();
    expect(api.DELETE).toHaveBeenCalledTimes(1);
    expect(vi.mocked(api.DELETE).mock.calls[0]).toEqual([REMOVE, { params: { path: { document_id: 5 } } }]);
    expect(calls(DOCS)).toBe(2);
  });

  it("treats 404 as already removed and refreshes the list", async () => {
    vi.mocked(api.DELETE).mockResolvedValue(fail(404, "DOCUMENT_NOT_FOUND") as never);
    const dialog = await openRemove();
    submit(dialog, "Kaldır");
    expect(await screen.findByText("Doküman zaten kaldırılmış.")).toBeTruthy();
    expect(calls(DOCS)).toBe(2);
  });

  it("refreshes the list after a network error", async () => {
    vi.mocked(api.DELETE).mockRejectedValue(new TypeError("Failed to fetch"));
    const dialog = await openRemove();
    submit(dialog, "Kaldır");
    expect(await within(dialog).findByText(/doküman kaldırılmış olabilir/)).toBeTruthy();
    await waitFor(() => expect(calls(DOCS)).toBe(2));
  });
});
