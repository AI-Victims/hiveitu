/**
 * Dilekçe PDF'i (FR-16, #452). WebView dosya indiremediği için PDF'i uygulama kendi oturumuyla
 * alır, önbellek klasörüne yazar ve telefonun paylaş/kaydet penceresini açar.
 */
import { File, Paths } from "expo-file-system";
import * as Sharing from "expo-sharing";

import { getApi } from "@/lib/api";

import { NETWORK_ERROR_MESSAGE } from "./api";

export const PDF_ERROR_MESSAGE = "Bir sorun oluştu. Lütfen tekrar deneyin.";
export const PDF_NETWORK_ERROR_MESSAGE = NETWORK_ERROR_MESSAGE;
export const SHARING_UNAVAILABLE_MESSAGE = "Bu cihazda dosya kaydetme veya paylaşma desteklenmiyor.";

async function fetchPetitionPdf(petitionId: number): Promise<Uint8Array> {
  const result = await getApi()
    .GET("/api/v1/petitions/{petition_id}/pdf", {
      params: { path: { petition_id: petitionId } },
      parseAs: "arrayBuffer",
    })
    .catch(() => {
      throw new Error(PDF_NETWORK_ERROR_MESSAGE);
    });
  if (!result.response.ok || result.data === undefined) {
    const message = (result.error as { error?: { message?: unknown } } | undefined)?.error?.message;
    throw new Error(typeof message === "string" && message ? message : PDF_ERROR_MESSAGE);
  }
  return new Uint8Array(result.data as unknown as ArrayBuffer);
}

/** Hata mesajları kullanıcıya gösterilebilir (Türkçe). Kullanıcı pencereyi kapatırsa hata olmaz. */
export async function sharePetitionPdf(petitionId: number): Promise<void> {
  if (!(await Sharing.isAvailableAsync())) throw new Error(SHARING_UNAVAILABLE_MESSAGE);
  const content = await fetchPetitionPdf(petitionId);
  try {
    // Ad sunucudan alınmaz; aynı dilekçe yeniden indirilince dosyanın üzerine yazılır.
    const file = new File(Paths.cache, `dilekce-${petitionId}.pdf`);
    file.create({ overwrite: true });
    await file.write(content);
    await Sharing.shareAsync(file.uri, {
      mimeType: "application/pdf",
      UTI: "com.adobe.pdf",
      dialogTitle: "Dilekçe PDF'i",
    });
  } catch {
    throw new Error(PDF_ERROR_MESSAGE);
  }
}
