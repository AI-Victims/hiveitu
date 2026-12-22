import { expect, test } from "@playwright/test";

import { expectNoHorizontalOverflow, installApiMocks, signIn } from "./mock-api";

test("kullanıcı dilekçeyi imzalar", async ({ page }) => {
  const api = await installApiMocks(page);
  await signIn(page);

  await page.goto("/petitions/1");
  await expect(
    page.getByRole("heading", { name: "BLG 223E kontenjanı artırılsın" }),
  ).toBeVisible();
  await expect(page.getByText(/7\s+imza/)).toBeVisible();

  await page.getByRole("button", { name: "İmzala", exact: true }).click();

  await expect(page.getByText("Siz imzaladınız")).toBeVisible();
  await expect(page.getByText(/8\s+imza/)).toBeVisible();
  await expect(page.getByRole("button", { name: "İmzayı geri çek" })).toBeVisible();
  expect(api.unhandled).toEqual([]);

  await expectNoHorizontalOverflow(page);
});
