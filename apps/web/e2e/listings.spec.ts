import { expect, test } from "@playwright/test";

import { expectNoHorizontalOverflow, installApiMocks, signIn } from "./mock-api";

test("kullanıcı ilanları görür, yeni ilan oluşturur ve detayına gider", async ({ page }) => {
  const api = await installApiMocks(page);
  await signIn(page);

  await page.goto("/listings");
  await expect(page.getByRole("heading", { name: "Sosyal İlanlar" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Tenis maçı" })).toBeVisible();

  await page.getByRole("link", { name: "Yeni ilan" }).click();
  await expect(page.getByRole("heading", { name: "Yeni ilan oluştur" })).toBeVisible();

  await page.getByLabel("Kategori").click();
  await page.getByRole("option", { name: "Oyun" }).click();
  await page.getByLabel("Başlık").fill("Bahar turnuvası");
  await page.getByLabel("Yer").fill("İTÜ Stadyumu");
  await page.getByLabel("Başlangıç tarihi ve saati").fill("2030-07-10T16:00");
  await page.getByLabel("Kapasite (katılımcı sayısı)").fill("3");
  await page.getByLabel("Açıklama").fill("Hafta sonu maçı");
  await page.getByRole("button", { name: "İlanı yayımla" }).click();

  await expect(page).toHaveURL(/\/listings\/202$/);
  await expect(page.getByRole("heading", { name: "Bahar turnuvası" })).toBeVisible();
  await expect(page.getByText("Oyun", { exact: true })).toBeVisible();
  await expect(page.getByText("Açan: Ece Arıkan")).toBeVisible();
  await expect(page.getByText("Yer: İTÜ Stadyumu")).toBeVisible();
  await expect(page.getByText(/Başlangıç: .*2030.*16:00/)).toBeVisible();
  await expect(page.getByText("Doluluk: 0/3")).toBeVisible();

  await expectNoHorizontalOverflow(page);
  expect(api.unhandled).toEqual([]);
});
