/**
 * Dilekçe PDF'i (FR-16, #452, #499). WebView PDF gösteremez ve tarayıcıda oturum yoktur: uygulama
 * kendi oturumuyla kısa ömürlü bir bağlantı alır ve telefonun tarayıcısında açar.
 */
import { Linking } from "react-native";

import { getApi, getApiBaseUrl } from "@/lib/api";

import { NETWORK_ERROR_MESSAGE } from "./api";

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
  return `${getApiBaseUrl().replace(/\/+$/, "")}${data.path}`;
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
