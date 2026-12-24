import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, renderRouter, screen, waitFor } from "expo-router/testing-library";
import type { ReactNode } from "react";
import { Keyboard, Text } from "react-native";

import { DEFAULT_THEME_PREFERENCE, type ThemeMode } from "@/lib/themePreference";
import { ThemeProvider } from "@/theme";

import type { Listing } from "../api";
import NewListingScreen from "../screens/NewListingScreen";

const mockClient = { GET: jest.fn(), POST: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

// Testte native seçici yok: her seçici, seçimi dışarıdan tetiklenebilen bir kap olur.
jest.mock("@react-native-community/datetimepicker", () => {
  const React = jest.requireActual<typeof import("react")>("react");
  const { View } = jest.requireActual<typeof import("react-native")>("react-native");
  const Picker = (props: { mode: string; minimumDate?: Date; maximumDate?: Date }) =>
    React.createElement(View, { ...props, testID: `picker-${props.mode}` });
  return { __esModule: true, default: Picker };
});

type Result = { data?: unknown; error?: unknown; response: { status: number } };

const NOW = new Date(2026, 11, 18, 9, 30);

function created(overrides: Partial<Listing> = {}): Listing {
  return {
    id: 42,
    category: "game",
    title: "Satranç",
    description: "",
    place: "Kütüphane",
    starts_at: new Date(2026, 11, 20, 18, 30).toISOString(),
    capacity: 4,
    participant_count: 0,
    status: "active",
    is_removed: false,
    author: { id: 7, full_name: "Ayşe Yılmaz" },
    can_manage: true,
    is_participant: false,
    participants: [],
    created_at: NOW.toISOString(),
    updated_at: NOW.toISOString(),
    ...overrides,
  };
}

function fail(status: number, code: string, message = "Sunucu mesajı"): Result {
  return { error: { error: { code, message, details: {} } }, response: { status } };
}

let queryClient: QueryClient;

function Detail() {
  return <Text>detay ekranı</Text>;
}

async function renderScreen(mode: ThemeMode = "system") {
  const store = {
    load: async () => ({ ...DEFAULT_THEME_PREFERENCE, mode }),
    save: async () => undefined,
  };
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <ThemeProvider store={store}>
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    </ThemeProvider>
  );
  return renderRouter(
    { "listings/new": NewListingScreen, "listings/[id]": Detail },
    { initialUrl: "/listings/new", wrapper },
  );
}

/** Seçicinin `onValueChange`'ini native seçim yapılmış gibi çağırır. */
async function pick(mode: "date" | "time", value: Date) {
  const picker = await screen.findByTestId(`picker-${mode}`);
  await act(async () => {
    picker.props.onValueChange({ nativeEvent: { timestamp: value.getTime(), utcOffset: 0 } }, value);
  });
}

async function fillValidForm() {
  await fireEvent.press(await screen.findByRole("radio", { name: "Oyun" }));
  await fireEvent.changeText(screen.getByLabelText("Başlık"), "  Satranç ");
  await fireEvent.changeText(screen.getByLabelText("Yer"), " Kütüphane ");
  await fireEvent.changeText(screen.getByLabelText("Kapasite"), "4");
  await fireEvent.press(screen.getByRole("button", { name: "Tarih seç" }));
  await pick("date", new Date(2026, 11, 20, 0, 0));
  await fireEvent.press(screen.getByRole("button", { name: "Saat seç" }));
  await pick("time", new Date(2026, 11, 18, 18, 30));
}

beforeEach(() => {
  jest.clearAllMocks();
  jest.useFakeTimers({ now: NOW, advanceTimers: true });
});

afterEach(() => {
  queryClient.clear();
  jest.useRealTimers();
});

test("formu doldurunca ilanı açar ve yeni ilanın detayına gider", async () => {
  mockClient.POST.mockResolvedValue({ data: created(), response: { status: 201 } });
  await renderScreen();

  await fillValidForm();
  expect(screen.getByText("20 Aralık Pazar 18:30")).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole("button", { name: "İlanı yayımla" }));

  await waitFor(() =>
    expect(mockClient.POST).toHaveBeenCalledWith("/api/v1/listings", {
      body: {
        category: "game",
        title: "Satranç",
        place: "Kütüphane",
        description: "",
        capacity: 4,
        starts_at: new Date(2026, 11, 20, 18, 30).toISOString(),
      },
    }),
  );
  await waitFor(() => expect(screen).toHavePathname("/listings/42"));
});

test("iOS sayı klavyesinde Bitti olmadığı için form kaydırılınca klavye kapanır", async () => {
  await renderScreen();

  expect(await screen.findByTestId("new-listing-form")).toHaveProp("keyboardDismissMode", "on-drag");
});

test("kategori varsayılan olarak Spor seçili", async () => {
  await renderScreen();

  expect(await screen.findByRole("radio", { name: "Spor" })).toBeChecked();
  expect(screen.getByRole("radio", { name: "Oyun" })).not.toBeChecked();
});

test("iOS'ta seçici kaydırılmadan Tamam'a basılırsa önerilen saat seçilir ve seçici kapanır", async () => {
  await renderScreen();

  await fireEvent.press(await screen.findByRole("button", { name: "Tarih seç" }));
  await fireEvent.press(await screen.findByRole("button", { name: "Seçimi bitir" }));

  expect(await screen.findByText("Bugün 10:00")).toBeOnTheScreen();
  expect(screen.queryByTestId("picker-date")).toBeNull();
});

test("tarih seçici geçmiş günü seçtirmez", async () => {
  await renderScreen();

  await fireEvent.press(await screen.findByRole("button", { name: "Tarih seç" }));

  const picker = await screen.findByTestId("picker-date");
  expect((picker.props.minimumDate as Date).getTime()).toBeLessThanOrEqual(NOW.getTime());
  expect((picker.props.minimumDate as Date).getDate()).toBe(18);
});

test("tarih seçici 2100'den sonrasını seçtirmez (sunucu sınırı, #270)", async () => {
  await renderScreen();

  await fireEvent.press(await screen.findByRole("button", { name: "Tarih seç" }));

  const max = (await screen.findByTestId("picker-date")).props.maximumDate as Date;
  expect([max.getFullYear(), max.getMonth(), max.getDate()]).toEqual([2100, 11, 31]);
});

test.each([
  ["dark", "Tarih seç", "picker-date"],
  ["dark", "Saat seç", "picker-time"],
  ["light", "Tarih seç", "picker-date"],
  ["light", "Saat seç", "picker-time"],
] as const)("uygulama %s temadayken %s aynı temayla açılır (#492)", async (mode, button, picker) => {
  await renderScreen(mode);

  await fireEvent.press(await screen.findByRole("button", { name: button }));

  expect(await screen.findByTestId(picker)).toHaveProp("themeVariant", mode);
});

test.each(["Tarih seç", "Saat seç"])("%s açık klavyeyi kapatır (#492)", async (name) => {
  const dismiss = jest.spyOn(Keyboard, "dismiss");
  await renderScreen();
  await fireEvent.changeText(await screen.findByLabelText("Kapasite"), "4");
  expect(dismiss).not.toHaveBeenCalled();

  await fireEvent.press(screen.getByRole("button", { name }));

  expect(dismiss).toHaveBeenCalledTimes(1);
  dismiss.mockRestore();
});

test("eksik alanlarda hataları gösterir ve istek göndermez", async () => {
  await renderScreen();

  await fireEvent.press(await screen.findByRole("button", { name: "İlanı yayımla" }));

  expect(await screen.findByText("Başlık girin.")).toBeOnTheScreen();
  expect(screen.getByText("Yer bilgisi girin.")).toBeOnTheScreen();
  expect(screen.getByText("Kapasite 1 ile 100 arasında bir tam sayı olmalı.")).toBeOnTheScreen();
  expect(screen.getByText("Başlangıç tarihi ve saati seçin.")).toBeOnTheScreen();
  expect(mockClient.POST).not.toHaveBeenCalled();
});

test("bugün geçmiş bir saat seçilirse istek göndermez", async () => {
  await renderScreen();
  await fireEvent.changeText(await screen.findByLabelText("Başlık"), "Maç");
  await fireEvent.changeText(screen.getByLabelText("Yer"), "Saha");
  await fireEvent.changeText(screen.getByLabelText("Kapasite"), "5");
  await fireEvent.press(screen.getByRole("button", { name: "Tarih seç" }));
  await pick("date", new Date(2026, 11, 18, 0, 0));
  await fireEvent.press(screen.getByRole("button", { name: "Saat seç" }));
  await pick("time", new Date(2026, 11, 18, 8, 0));

  await fireEvent.press(screen.getByRole("button", { name: "İlanı yayımla" }));

  expect(await screen.findByText("İlanın zamanı gelecekte olmalı.")).toBeOnTheScreen();
  expect(mockClient.POST).not.toHaveBeenCalled();
});

test.each([
  ["LISTING_IN_PAST", 422, "İlanın zamanı gelecekte olmalı."],
  ["VALIDATION_ERROR", 422, "Girdiğiniz bilgiler geçerli değil. Alanları kontrol edin."],
])("sunucu %s dönerse Türkçe mesaj gösterir ve ekranda kalır", async (code, status, message) => {
  mockClient.POST.mockResolvedValue(fail(status, code));
  await renderScreen();

  await fillValidForm();
  await fireEvent.press(screen.getByRole("button", { name: "İlanı yayımla" }));

  expect(await screen.findByText(message)).toBeOnTheScreen();
  expect(screen).toHavePathname("/listings/new");
});

test("gönderim sürerken düğme pasif; ikinci basış ikinci istek göndermez", async () => {
  let resolve: (value: Result) => void = () => undefined;
  mockClient.POST.mockReturnValue(new Promise<Result>((done) => (resolve = done)));
  await renderScreen();

  await fillValidForm();
  // İki dokunuş aynı karede gelirse düğme henüz pasifleşmemiştir.
  const submit = screen.getByRole("button", { name: "İlanı yayımla" });
  await act(async () => {
    void fireEvent.press(submit);
    void fireEvent.press(submit);
  });

  expect(screen.getByRole("button", { name: "İlanı yayımla" })).toBeDisabled();
  expect(mockClient.POST).toHaveBeenCalledTimes(1);
  await act(async () => resolve({ data: created(), response: { status: 201 } }));
});
