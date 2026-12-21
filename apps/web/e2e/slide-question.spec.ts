import { expect, test } from "@playwright/test";

import { expectNoHorizontalOverflow, installApiMocks, signIn } from "./mock-api";

test("kullanıcı dokümana soru sorar ve kaynak slaytları görür", async ({ page }) => {
  const api = await installApiMocks(page);
  await signIn(page);

  await page.goto("/slides/courses/102/documents/501");
  await expect(page.getByRole("heading", { name: "Hafta 1: Giriş" })).toBeVisible();

  await page.getByLabel("Sorunuz").fill("TCP bağlantısı nasıl kurulur?");
  await page.getByRole("button", { name: "Sor", exact: true }).click();

  await expect(page.getByText("üçlü el sıkışma")).toBeVisible();
  await expect(page.getByText("Slayt 12", { exact: true })).toBeVisible();
  await expect(page.getByText("Slayt 14", { exact: true })).toBeVisible();
  expect(api.unhandled).toEqual([]);

  await expectNoHorizontalOverflow(page);
});
