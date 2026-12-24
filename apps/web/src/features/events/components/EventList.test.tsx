/* @vitest-environment jsdom */
/** #465: etkinlik satırında kulüp rengi, baş harfleri ve simgeli bilgiler. */
import { ThemeProvider } from "@mui/material";
import { colorSchemes } from "@hiveitu/tokens";
import { cleanup, render, screen, within } from "@testing-library/react";
import type { ComponentProps } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it } from "vitest";

import { createAppTheme } from "../../../app/theme";
import { LIBRARY, localIso, makeEvent, toEventLocation } from "../testFixtures";
import { EventList } from "./EventList";

const CONCERT = makeEvent({
  title: "Kış konseri provası",
  starts_at: localIso(2026, 11, 24, 9, 30),
  ends_at: localIso(2026, 11, 24, 11, 0),
  club: { id: 7, name: "Müzik Kulübü" },
  location: toEventLocation(LIBRARY),
});

function renderList(
  props: Partial<ComponentProps<typeof EventList>> = {},
  scheme: Parameters<typeof createAppTheme>[0] = "kehribar-light",
) {
  render(
    <ThemeProvider theme={createAppTheme(scheme)}>
      <MemoryRouter>
        <EventList events={[CONCERT]} {...props} />
      </MemoryRouter>
    </ThemeProvider>,
  );
  return screen.getByRole("link");
}

afterEach(cleanup);

it("kulübün baş harflerini gösterir; ekran okuyucu yalnızca yazıyı okur", () => {
  const link = renderList();

  const badge = within(link).getByText("MK");
  expect(badge.getAttribute("aria-hidden")).toBe("true");
  expect(
    screen.getByRole("link", {
      name: "Kış konseri provası 09:30–11:00 Mustafa İnan Kütüphanesi Müzik Kulübü",
    }),
  ).toBe(link);
});

it.each(["light", "dark"] as const)("kutunun rengi kulüpten gelir, tonu temaya uyar: %s", (mode) => {
  const link = renderList({}, `arduvaz-${mode}`);

  const style = getComputedStyle(within(link).getByText("MK"));
  const tone = colorSchemes[`gulkurusu-${mode}`];
  expect(style.backgroundColor).toBe(tone.primary);
  expect(style.color).toBe(tone.primaryContrast);
});

it("kutu mobildeki gibi 48px; iki harf sığar", () => {
  const style = getComputedStyle(within(renderList()).getByText("MK"));

  expect([style.width, style.height]).toEqual(["48px", "48px"]);
});

it("harita panelinde tarih görünür, yer tekrarlanmaz", () => {
  const link = renderList({ withDate: true, showLocation: false });

  expect(link.textContent).toContain("24 Aralık");
  expect(link.textContent).toContain("Müzik Kulübü");
  expect(link.textContent).not.toContain("Mustafa İnan Kütüphanesi");
  expect(within(link).queryByTestId("PlaceOutlinedIcon")).toBeNull();
  expect(within(link).getByTestId("ScheduleIcon")).toBeTruthy();
});
