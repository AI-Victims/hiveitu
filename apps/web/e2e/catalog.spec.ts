import { expect, test } from "@playwright/test";

import { expectNoHorizontalOverflow, installApiMocks, signIn } from "./mock-api";

test.use({ viewport: { width: 1024, height: 768 } });

test("kullanıcı ders arar ve 'Almak istiyorum' listesine ekler", async ({ page }) => {
  const api = await installApiMocks(page);
  await signIn(page);

  await page.goto("/courses");
  await expect(page.getByText("Data Structures")).toBeVisible();
  await expect(page.getByText("Mathematics I")).toBeVisible();

  await page.getByLabel("Ders kodu veya adı ara").fill("BLG");
  await expect(page.getByText("Mathematics I")).toBeHidden();

  const row = page.getByRole("listitem").filter({ hasText: "BLG 223E" });
  await row.getByRole("button", { name: "Almak istiyorum" }).click();

  await expect(page.getByText("Ders listenize eklendi.")).toBeVisible();
  await expect(row.getByRole("button", { name: "Listemden çıkar" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Listem (1)" })).toBeVisible();
  expect(api.unhandled).toEqual([]);

  await expectNoHorizontalOverflow(page);
});
