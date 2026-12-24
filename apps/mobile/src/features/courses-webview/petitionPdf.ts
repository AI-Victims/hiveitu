/**
 * Dilekçe PDF'i (FR-16, #452, #499). WebView PDF gösteremez ve tarayıcıda oturum yoktur: uygulama
 * kendi oturumuyla kısa ömürlü bir anahtar alır ve web'in PDF sayfasını telefonun tarayıcısında açar.
 * Dosyanın kendi adresi açılmaz: Android Chrome PDF'i göstermeyip indirir.
 */
import { Linking } from "react-native";

import { getApi } from "@/lib/api";

import { NETWORK_ERROR_MESSAGE } from "./api";
import { buildPetitionPdfUrl, getWebBaseUrl } from "./embedUrl";

export const PDF_ERROR_MESSAGE = "Bir sorun oluştu. Lütfen tekrar deneyin.";
export const PDF_NETWORK_ERROR_MESSAGE = NETWORK_ERROR_MESSAGE;

async function createPdfLink(petitionId: number): Promise<string> {
  const { data, error } = await getApi()
    .POST("/api/v1/petitions/{petition_id}/pdf-link", {
      params: { path: { petition_id: petitionId } },
    })
    .catch(() => {
      throw new Error(PDF_NETWORK_ERROR_MESSAGE);
    });
  if (data === undefined) {
    const message = (error as { error?: { message?: unknown } } | undefined)?.error?.message;
    throw new Error(typeof message === "string" && message ? message : PDF_ERROR_MESSAGE);
  }
  return buildPetitionPdfUrl(getWebBaseUrl(), data.token);
}

/** Hata mesajları kullanıcıya gösterilebilir (Türkçe). */
export async function openPetitionPdf(petitionId: number): Promise<void> {
  const url = await createPdfLink(petitionId);
  try {
    await Linking.openURL(url);
  } catch {
    throw new Error(PDF_ERROR_MESSAGE);
  }
}
