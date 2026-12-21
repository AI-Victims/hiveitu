/* @vitest-environment jsdom */
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import type { components } from "@hiveitu/shared";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../../app/api";
import {
  ME,
  type Options,
  calls,
  fail,
  me,
  noContent,
  ok,
  page,
  renderRoutes,
  routeApi,
  signIn,
  signOut,
  takeUnexpected,
} from "../../common/testUtils";
import routes from "../routes";

vi.mock("../../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn(), DELETE: vi.fn() },
}));

type Location = components["schemas"]["LocationOut"];

const LIST = "/api/v1/locations";
const CREATE = "/api/v1/admin/locations";
const ONE = "/api/v1/admin/locations/{location_id}";
const FORBIDDEN_TEXT = "Bu sayfa yalnızca yöneticiler içindir.";
const RADIUS_TEXT = "10 ile 500 arasında bir tamsayı girin.";

afterEach(() => {
  cleanup();
  signOut();
  expect(takeUnexpected()).toEqual([]);
});
beforeEach(() => {
  vi.clearAllMocks();
  signIn();
});

const library: Location = {
  id: 7,
  code: "mustafa-inan-kutuphanesi",
  name: "Mustafa İnan Kütüphanesi",
  category: "library",
  latitude: 41.1045,
  longitude: 29.0228,
  checkin_radius_m: 50,
};

function setup({
  current = ok(me()),
  list = () => page([library]) as unknown,
  post = (o: Options) => ok({ id: 8, ...(o.body as object) }, 201) as unknown,
  patch = (o: Options) => ok({ ...library, ...(o.body as object) }) as unknown,
  del = () => noContent() as unknown,
}: {
  current?: unknown;
  list?: (options: Options) => unknown;
  post?: (options: Options) => unknown;
  patch?: (options: Options) => unknown;
  del?: (options: Options) => unknown;
} = {}) {
  routeApi(api.GET, { [ME]: () => current, [LIST]: list });
  routeApi(api.POST, { [CREATE]: post });
  routeApi(api.PATCH, { [ONE]: patch });
  routeApi(api.DELETE, { [ONE]: del });
  return renderRoutes(routes, "/admin/locations");
}

const row = (name = "Mustafa İnan Kütüphanesi") => screen.findByRole("listitem", { name });
const field = (dialog: HTMLElement, name: string) => within(dialog).getByRole("textbox", { name });
const type = (dialog: HTMLElement, name: string, value: string) =>
  fireEvent.change(field(dialog, name), { target: { value } });
const save = (dialog: HTMLElement) => within(dialog).getByRole("button", { name: "Kaydet" });

async function openCreate() {
  fireEvent.click(await screen.findByRole("button", { name: "Nokta ekle" }));
  return screen.findByRole("dialog", { name: "Kampüs noktası ekle" });
}

async function openEdit() {
  fireEvent.click(within(await row()).getByRole("button", { name: "Düzenle" }));
  return screen.findByRole("dialog", { name: "Kampüs noktasını düzenle" });
}

function fillValid(dialog: HTMLElement, radius = "75") {
  type(dialog, "Kısa ad (kod)", "merkez-yemekhane");
  type(dialog, "Ad", "Merkez Yemekhane");
  fireEvent.change(within(dialog).getByRole("combobox", { name: "Kategori" }), { target: { value: "dining" } });
  type(dialog, "Enlem", "41,1050");
  type(dialog, "Boylam", "29.0200");
  type(dialog, "Check-in yarıçapı (m)", radius);
}

describe("access", () => {
  it("asks for sign-in without a session and sends no request", async () => {
    signOut();
    setup();
    expect(await screen.findByRole("link", { name: "Giriş yap" })).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("shows the admin-only message to a non-admin and lists nothing", async () => {
    setup({ current: ok(me(["student"])) });
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
    expect(calls(api.GET, LIST)).toHaveLength(0);
    expect(screen.queryByRole("button", { name: "Nokta ekle" })).toBeNull();
  });

  it("returns to the admin-only message when a mutation answers 403", async () => {
    let n = 0;
    routeApi(api.GET, {
      [ME]: () => (n++ === 0 ? ok(me()) : ok(me(["student"]))),
      [LIST]: () => page([library]),
    });
    routeApi(api.DELETE, { [ONE]: () => fail(403, "FORBIDDEN") });
    renderRoutes(routes, "/admin/locations");
    fireEvent.click(within(await row()).getByRole("button", { name: "Kaldır" }));
    const dialog = await screen.findByRole("dialog", { name: "Kampüs noktasını kaldır" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaldır" }));
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
  });

  it("is admin-only in the menu and never in embed mode", () => {
    expect(routes).toHaveLength(1);
    expect(routes[0]).toMatchObject({ path: "admin/locations", navLabel: "Kampüs noktaları", navRoles: ["admin"] });
    expect(routes[0]?.embed).toBeFalsy();
  });
});

describe("list", () => {
  it("shows name, code, Turkish category, radius and coordinates", async () => {
    setup();
    const item = await row();
    expect(within(item).getByText("mustafa-inan-kutuphanesi")).toBeTruthy();
    expect(within(item).getByText("Kütüphane")).toBeTruthy();
    expect(within(item).getByText("Yarıçap: 50 m")).toBeTruthy();
    expect(within(item).getByText("41.10450, 29.02280")).toBeTruthy();
  });

  it("shows an empty state", async () => {
    setup({ list: () => page([]) });
    expect(await screen.findByText("Henüz kampüs noktası yok.")).toBeTruthy();
  });

  it("loads the next page with the cursor", async () => {
    setup({
      list: (o) =>
        o.params?.query?.cursor === "n2"
          ? page([{ ...library, id: 9, code: "stadyum", name: "Stadyum" }])
          : page([library], "n2"),
    });
    fireEvent.click(await screen.findByRole("button", { name: "Daha fazla yükle" }));
    expect(await row("Stadyum")).toBeTruthy();
  });
});

describe("create", () => {
  it("adds a location with parsed numbers and refreshes the list", async () => {
    setup();
    const dialog = await openCreate();
    fillValid(dialog);
    fireEvent.click(save(dialog));
    expect(await screen.findByText("“Merkez Yemekhane” eklendi.")).toBeTruthy();
    expect(calls(api.POST, CREATE)[0]?.body).toEqual({
      code: "merkez-yemekhane",
      name: "Merkez Yemekhane",
      category: "dining",
      latitude: 41.105,
      longitude: 29.02,
      checkin_radius_m: 75,
    });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(calls(api.GET, LIST).length).toBeGreaterThan(1));
  });

  it.each(["9", "501", "50.5", "abc"])("rejects radius %s", async (radius) => {
    setup();
    const dialog = await openCreate();
    fillValid(dialog, radius);
    expect(within(dialog).getByText(RADIUS_TEXT)).toBeTruthy();
    expect(save(dialog).hasAttribute("disabled")).toBe(true);
  });

  it.each([
    ["10", 10],
    ["500", 500],
  ])("accepts the boundary radius %s", async (radius, expected) => {
    setup();
    const dialog = await openCreate();
    fillValid(dialog, radius);
    expect(within(dialog).queryByText(RADIUS_TEXT)).toBeNull();
    fireEvent.click(save(dialog));
    await waitFor(() => expect(calls(api.POST, CREATE)).toHaveLength(1));
    expect((calls(api.POST, CREATE)[0]?.body as { checkin_radius_m: number }).checkin_radius_m).toBe(expected);
  });

  it("rejects an invalid code and out-of-range coordinates", async () => {
    setup();
    const dialog = await openCreate();
    fillValid(dialog);
    type(dialog, "Kısa ad (kod)", "Merkez Yemekhane");
    type(dialog, "Enlem", "91");
    type(dialog, "Boylam", "-181");
    expect(within(dialog).getByText("Küçük harf, rakam ve tire kullanın (ör. merkez-yemekhane).")).toBeTruthy();
    expect(within(dialog).getByText("-90 ile 90 arasında bir sayı girin.")).toBeTruthy();
    expect(within(dialog).getByText("-180 ile 180 arasında bir sayı girin.")).toBeTruthy();
    expect(save(dialog).hasAttribute("disabled")).toBe(true);
  });

  it("does not send an incomplete form", async () => {
    setup();
    const dialog = await openCreate();
    type(dialog, "Ad", "Yarım");
    expect(save(dialog).hasAttribute("disabled")).toBe(true);
    fireEvent.submit(field(dialog, "Ad").closest("form")!);
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("shows the server message for 422 and keeps the dialog open", async () => {
    setup({ post: () => fail(422, "VALIDATION_ERROR", "Gönderilen veriler geçersiz.") });
    const dialog = await openCreate();
    fillValid(dialog);
    fireEvent.click(save(dialog));
    expect(await within(dialog).findByText("Gönderilen veriler geçersiz.")).toBeTruthy();
  });

  it("shows the Turkish message for a taken code (409)", async () => {
    setup({ post: () => fail(409, "LOCATION_CODE_TAKEN", "x") });
    const dialog = await openCreate();
    fillValid(dialog);
    fireEvent.click(save(dialog));
    expect(await within(dialog).findByText("Bu kısa adla bir kampüs noktası zaten var.")).toBeTruthy();
  });
});

describe("edit", () => {
  it("prefills the form and locks the code", async () => {
    setup();
    const dialog = await openEdit();
    expect((field(dialog, "Ad") as HTMLInputElement).value).toBe("Mustafa İnan Kütüphanesi");
    expect(field(dialog, "Kısa ad (kod)").hasAttribute("disabled")).toBe(true);
    expect(save(dialog).hasAttribute("disabled")).toBe(true);
  });

  it("sends only the changed fields and never the code", async () => {
    setup();
    const dialog = await openEdit();
    type(dialog, "Check-in yarıçapı (m)", "500");
    type(dialog, "Ad", "Mustafa İnan Kütüphanesi");
    fireEvent.click(save(dialog));
    expect(await screen.findByText("“Mustafa İnan Kütüphanesi” güncellendi.")).toBeTruthy();
    const [request] = calls(api.PATCH, ONE);
    expect(request?.params?.path).toEqual({ location_id: 7 });
    expect(request?.body).toEqual({ checkin_radius_m: 500 });
  });

  it("rejects an out-of-range radius when editing", async () => {
    setup();
    const dialog = await openEdit();
    type(dialog, "Check-in yarıçapı (m)", "501");
    expect(within(dialog).getByText(RADIUS_TEXT)).toBeTruthy();
    expect(save(dialog).hasAttribute("disabled")).toBe(true);
  });

  it("shows 'not found' when the location was removed meanwhile (404)", async () => {
    setup({ patch: () => fail(404, "LOCATION_NOT_FOUND", "x") });
    const dialog = await openEdit();
    type(dialog, "Ad", "Yeni Ad");
    fireEvent.click(save(dialog));
    expect(await within(dialog).findByText("Kampüs noktası bulunamadı; liste yenilendi.")).toBeTruthy();
  });
});

describe("remove", () => {
  async function openRemove() {
    fireEvent.click(within(await row()).getByRole("button", { name: "Kaldır" }));
    return screen.findByRole("dialog", { name: "Kampüs noktasını kaldır" });
  }

  it("does nothing when cancelled", async () => {
    setup();
    const dialog = await openRemove();
    fireEvent.click(within(dialog).getByRole("button", { name: "Vazgeç" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(api.DELETE).not.toHaveBeenCalled();
  });

  it("removes after confirmation and refreshes the list", async () => {
    setup();
    const dialog = await openRemove();
    expect(within(dialog).getByText(/Mustafa İnan Kütüphanesi/)).toBeTruthy();
    expect(api.DELETE).not.toHaveBeenCalled();
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaldır" }));
    expect(await screen.findByText("“Mustafa İnan Kütüphanesi” kaldırıldı.")).toBeTruthy();
    expect(calls(api.DELETE, ONE)[0]?.params?.path).toEqual({ location_id: 7 });
    await waitFor(() => expect(calls(api.GET, LIST).length).toBeGreaterThan(1));
  });

  it("explains a conflict with upcoming events (409)", async () => {
    setup({ del: () => fail(409, "LOCATION_HAS_UPCOMING_EVENTS", "server text") });
    const dialog = await openRemove();
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaldır" }));
    expect(
      await within(dialog).findByText(
        "Bu noktada süren veya yaklaşan etkinlik var; önce etkinlikler taşınmalı ya da iptal edilmeli.",
      ),
    ).toBeTruthy();
  });
});
