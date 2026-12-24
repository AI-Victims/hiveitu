/** #465: etkinlik satırında kulüp rengi, baş harfleri ve simgeli bilgiler. */
import { colorSchemes } from "@hiveitu/tokens";
import { render, screen, waitFor } from "@testing-library/react-native";

import { DEFAULT_THEME_PREFERENCE } from "@/lib/themePreference";
import { ThemeProvider } from "@/theme";

import type { CampusEvent } from "../api";
import { EventRow } from "../components/EventRow";

const NOW = new Date(2026, 11, 24, 10, 0);

const CONCERT: CampusEvent = {
  id: 1,
  title: "Kış konseri provası",
  description: "",
  starts_at: new Date(2026, 11, 24, 9, 30).toISOString(),
  ends_at: new Date(2026, 11, 24, 11, 0).toISOString(),
  status: "active",
  club: { id: 7, name: "Müzik Kulübü" },
  location: { id: 1, name: "Süleyman Demirel Kültür Merkezi", latitude: 41.1, longitude: 29.02 },
  can_manage: false,
  created_at: "2026-12-01T09:00:00Z",
  updated_at: "2026-12-01T09:00:00Z",
};

test("kulübün baş harflerini, adını, saati ve yeri ayrı satırlarda gösterir", async () => {
  await render(<EventRow event={CONCERT} now={NOW} />);

  expect(screen.getByText("MK")).toBeOnTheScreen();
  expect(screen.getByText("Müzik Kulübü")).toBeOnTheScreen();
  expect(screen.getByText("09:30–11:00")).toBeOnTheScreen();
  expect(screen.getByText("Süleyman Demirel Kültür Merkezi")).toBeOnTheScreen();
  expect(screen.getByText("Şu an")).toBeOnTheScreen();
});

test("kutudaki harfler büyük yazı ayarında büyümez; sabit boyutlu kutudan taşardı", async () => {
  await render(<EventRow event={CONCERT} now={NOW} />);

  expect(screen.getByText("MK")).toHaveProp("allowFontScaling", false);
});

test("ekran okuyucu kulübün adını okur, baş harflerini okumaz", async () => {
  await render(<EventRow event={CONCERT} now={NOW} />);

  expect(
    screen.getByLabelText(
      "Kış konseri provası. 09:30–11:00. Süleyman Demirel Kültür Merkezi · Müzik Kulübü. Şu an sürüyor",
    ),
  ).toBeOnTheScreen();
});

test("lokasyon panelinde yer tekrarlanmaz", async () => {
  await render(<EventRow event={CONCERT} now={NOW} showLocation={false} />);

  expect(screen.queryByText("Süleyman Demirel Kültür Merkezi")).toBeNull();
  expect(screen.getByText("Müzik Kulübü")).toBeOnTheScreen();
});

test.each(["light", "dark"] as const)("kutunun rengi kulüpten gelir, tonu temaya uyar: %s", async (mode) => {
  const store = {
    load: async () => ({ ...DEFAULT_THEME_PREFERENCE, palette: "arduvaz" as const, mode }),
    save: async () => undefined,
  };
  await render(
    <ThemeProvider store={store}>
      <EventRow event={CONCERT} now={NOW} />
    </ThemeProvider>,
  );

  const tone = colorSchemes[`gulkurusu-${mode}`];
  await waitFor(() => expect(screen.getByText("MK")).toHaveStyle({ color: tone.primaryContrast }));
  expect(screen.getByTestId("club-badge")).toHaveStyle({ backgroundColor: tone.primary });
});
