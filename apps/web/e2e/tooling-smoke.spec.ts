import { expect, test } from "@playwright/test";

test("uygulama açılır ve giriş ekranı görünür", async ({ page }) => {
  await page.goto("/auth/login");

  await expect(page.getByRole("heading", { name: "HiveITU'ya giriş" })).toBeVisible();
  await expect(page.getByLabel("ITU e-posta adresi")).toBeVisible();
  await expect(page.getByLabel("Şifre")).toBeVisible();
});
