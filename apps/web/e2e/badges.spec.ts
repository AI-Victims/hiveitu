import { expect, test } from "@playwright/test";

import { expectNoHorizontalOverflow, installApiMocks, signIn } from "./mock-api";

test("kullanıcı rozet koleksiyonunu ilerlemeleriyle görür", async ({ page }) => {
  const api = await installApiMocks(page);
  await signIn(page);

  await page.goto("/badges");
  await expect(page.getByRole("heading", { name: "Rozetlerim" })).toBeVisible();
  await expect(page.getByText(/Lokasyon rozetleri kampüste check-in yaparak kazanılır/)).toBeVisible();

  const activity = page.getByRole("region", { name: "Aktivite rozetleri (0/1)" });
  await expect(activity.getByText("2/5 lokasyon")).toBeVisible();

  const location = page.getByRole("region", { name: "Lokasyon rozetleri (1/2)" });
  await expect(location.getByText("Kütüphane · Kazanıldı · 12.12.2026")).toBeVisible();
  await expect(location.getByText("Spor · Henüz check-in yapılmadı")).toBeVisible();
  await expect(page.getByRole("button", { name: /check-in/i })).toHaveCount(0);

  await expectNoHorizontalOverflow(page);
  expect(api.unhandled).toEqual([]);
});
