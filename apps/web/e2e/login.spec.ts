import { expect, test } from "@playwright/test";

import { TEST_USER, expectNoHorizontalOverflow, installApiMocks } from "./mock-api";

test("kullanıcı giriş yapar ve hesabına yönlendirilir", async ({ page }) => {
  const api = await installApiMocks(page);

  await page.goto("/auth/login");
  await page.getByLabel("ITU e-posta adresi").fill(TEST_USER.email);
  await page.getByLabel("Şifre").fill("hive-demo");
  await page.getByRole("button", { name: "Giriş yap" }).click();

  await expect(page).toHaveURL(/\/auth\/account$/);
  await expect(page.getByRole("heading", { name: "Hesabım" })).toBeVisible();
  await expect(page.getByText(TEST_USER.email)).toBeVisible();
  await expect(page.getByText(TEST_USER.full_name).first()).toBeVisible();
  expect(await page.evaluate(() => window.localStorage.getItem("hiveitu.access_token"))).toBe(
    "test-access-token",
  );
  expect(api.unhandled).toEqual([]);

  await expectNoHorizontalOverflow(page);
});
