import { expect, test } from "@playwright/test";

import { expectNoHorizontalOverflow, installApiMocks } from "./mock-api";

test("kullanıcı ITU e-postasıyla kayıt olur ve doğrulama uyarısını görür", async ({ page }) => {
  const api = await installApiMocks(page);

  await page.goto("/auth/register");
  await expect(page.getByRole("heading", { name: "HiveITU hesabı oluştur" })).toBeVisible();

  await page.getByLabel(/Ad ve soyad/).fill("Yeni Öğrenci");
  await page.getByLabel(/ITU e-posta adresi/).fill("yeni.ogrenci@itu.edu.tr");
  await page.getByLabel(/^Şifre/).fill("correct-horse");
  await page.getByRole("button", { name: "Kayıt ol" }).click();

  await expect(
    page.getByText(
      /Hesabınız oluşturuldu\. Doğrulama linki e-postanıza gönderildi; gelen kutunuzda yoksa/,
    ),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: /Zaten hesabınız var mı\? Giriş yapın/ })).toBeVisible();
  expect(api.unhandled).toEqual([]);

  await expectNoHorizontalOverflow(page);
});
