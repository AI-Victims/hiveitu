import type { components } from "@hiveitu/shared";
import {
  type InfiniteData,
  type QueryClient,
  infiniteQueryOptions,
  queryOptions,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api } from "../../app/api";
import { postToApp } from "../../embed/bridge";
import { shouldRetry, toApiError } from "./errors";

export { PetitionApiError } from "./errors";

export type Petition = components["schemas"]["PetitionOut"];
export type PetitionPage = components["schemas"]["Page_PetitionOut_"];
export type PetitionType = Petition["type"];
export type PetitionCreate = components["schemas"]["PetitionCreate"];
export type PetitionDraftIn = components["schemas"]["PetitionDraftIn"];
export type PetitionDraft = components["schemas"]["PetitionDraftOut"];
export type CourseSummary = components["schemas"]["CourseSummaryOut"];
export type DailyQuota = components["schemas"]["DailyQuotaOut"];

/** Testlerde sahte istemci verebilmek için yalnızca kullanılan yüzey. */
export type PetitionsApi = Pick<typeof api, "GET" | "POST" | "PUT" | "DELETE">;

export const PETITION_TYPE_LABELS: Record<PetitionType, string> = {
  quota_increase: "Kontenjan artırma",
  new_section: "Yeni şube açılması",
  unoffered_course: "Açılmayan ders",
};

export const petitionKeys = {
  all: ["petitions"] as const,
  list: (type: PetitionType | null, courseId: number | null = null) =>
    courseId === null
      ? (["petitions", "list", type ?? "all"] as const)
      : (["petitions", "list", type ?? "all", { courseId }] as const),
  detail: (petitionId: number) => ["petitions", "detail", petitionId] as const,
};

/** Bundan kısa aramada istek gitmez. */
export const MIN_SEARCH_LENGTH = 2;

export const courseSearchKey = (q: string) => ["courses", "search", q] as const;

/** Bugünkü kalan AI hakkı (#403); slayt asistanı da aynı anahtarı kullanır. */
export const aiQuotaKey = ["ai-usage", "me"] as const;

/** Yüklenen sayfalar tek liste olarak okunur. */
const joinPages = (data: InfiniteData<PetitionPage>) => ({
  items: data.pages.flatMap((page) => page.items),
});

export function petitionListOptions(
  client: PetitionsApi,
  type: PetitionType | null,
  courseId: number | null = null,
) {
  return infiniteQueryOptions({
    queryKey: petitionKeys.list(type, courseId),
    retry: shouldRetry,
    initialPageParam: null as string | null,
    queryFn: async ({ pageParam }): Promise<PetitionPage> => {
      const { data, error, response } = await client.GET("/api/v1/petitions", {
        params: {
          query: {
            type: type ?? undefined,
            limit: 50,
            ...(courseId === null ? {} : { course_id: courseId }),
            ...(pageParam === null ? {} : { cursor: pageParam }),
          },
        },
      });
      if (data === undefined) throw toApiError(error, response);
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor,
    select: joinPages,
  });
}

export function petitionDetailOptions(client: PetitionsApi, petitionId: number) {
  return queryOptions({
    queryKey: petitionKeys.detail(petitionId),
    retry: shouldRetry,
    queryFn: async () => {
      const { data, error, response } = await client.GET("/api/v1/petitions/{petition_id}", {
        params: { path: { petition_id: petitionId } },
      });
      if (data === undefined) throw toApiError(error, response);
      return data;
    },
  });
}

/**
 * Aynı ders ve türdeki dilekçeler; iki kayıt "bir mi, birden çok mu" ayrımına yeter (#440).
 * Anahtar bilerek `petitionKeys.all` altında değil: yayımlayınca tazelenseydi kullanıcı bir an
 * kendi yeni dilekçesi için uyarı görürdü.
 */
export function existingPetitionsOptions(
  client: PetitionsApi,
  type: PetitionType,
  courseId: number,
) {
  return queryOptions({
    queryKey: ["petitions-existing", type, courseId] as const,
    retry: shouldRetry,
    queryFn: async () => {
      const { data, error, response } = await client.GET("/api/v1/petitions", {
        params: { query: { type, course_id: courseId, limit: 2 } },
      });
      if (data === undefined) throw toApiError(error, response);
      return data.items;
    },
  });
}

export function courseSearchOptions(client: PetitionsApi, q: string) {
  return queryOptions({
    queryKey: courseSearchKey(q),
    enabled: q.trim().length >= MIN_SEARCH_LENGTH,
    queryFn: async () => {
      const { data, error, response } = await client.GET("/api/v1/courses", {
        params: { query: { q: q.trim(), limit: 10 } },
      });
      if (data === undefined) throw toApiError(error, response);
      return data.items;
    },
  });
}

/** Katalogda olmayan derslerin dilekçeleri: kodda ve ders adında arar (#444). */
export function unofferedSearchOptions(client: PetitionsApi, q: string) {
  return queryOptions({
    queryKey: [...petitionKeys.all, "search", q.trim()] as const,
    retry: shouldRetry,
    queryFn: async () => {
      const { data, error, response } = await client.GET("/api/v1/petitions", {
        params: { query: { type: "unoffered_course", q: q.trim(), limit: 10 } },
      });
      if (data === undefined) throw toApiError(error, response);
      return data.items;
    },
  });
}

/** Backend'in unique anahtarı gibi: boşluk, harf büyüklüğü ve aksan (`İ`/`I`) fark etmez. */
function foldCourseCode(code: string): string {
  return code.normalize("NFD").replace(/[\p{M}\s]/gu, "").toUpperCase();
}

/**
 * Aynı kodla açılmış "açılmayan ders" dilekçesi; yoksa `null`. Anahtar `existingPetitionsOptions`
 * ile aynı nedenle `petitionKeys.all` altında değil.
 */
export function existingUnofferedOptions(client: PetitionsApi, courseCode: string) {
  const code = foldCourseCode(courseCode);
  return queryOptions({
    queryKey: ["petitions-existing", "unoffered_course", code] as const,
    retry: shouldRetry,
    queryFn: async (): Promise<Petition | null> => {
      const { data, error, response } = await client.GET("/api/v1/petitions", {
        params: { query: { type: "unoffered_course", q: code, limit: 100 } },
      });
      if (data === undefined) throw toApiError(error, response);
      return data.items.find((petition) => foldCourseCode(petition.course_code) === code) ?? null;
    },
  });
}

/** Hata gelirse satır gizlenir; tekrar denemeye gerek yok. */
export function aiQuotaOptions(client: PetitionsApi) {
  return queryOptions({
    queryKey: aiQuotaKey,
    queryFn: async (): Promise<DailyQuota> => {
      const { data, error, response } = await client.GET("/api/v1/ai-usage/me");
      if (data === undefined) throw toApiError(error, response);
      return data;
    },
    retry: false,
  });
}

export async function createPetition(client: PetitionsApi, body: PetitionCreate) {
  const { data, error, response } = await client.POST("/api/v1/petitions", { body });
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function draftPetition(client: PetitionsApi, body: PetitionDraftIn) {
  const { data, error, response } = await client.POST("/api/v1/petitions/draft", { body });
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function signPetition(client: PetitionsApi, petitionId: number) {
  const { data, error, response } = await client.PUT("/api/v1/petitions/{petition_id}/signature", {
    params: { path: { petition_id: petitionId } },
  });
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function withdrawSignature(client: PetitionsApi, petitionId: number) {
  const { error, response } = await client.DELETE("/api/v1/petitions/{petition_id}/signature", {
    params: { path: { petition_id: petitionId } },
  });
  if (!response.ok) throw toApiError(error, response);
}

const PDF_FILENAME_FALLBACK = (petitionId: number) => `dilekce-${petitionId}.pdf`;

/** `Content-Disposition` başlığından dosya adı (`filename*` önce); yoksa `null`. */
export function parseContentDispositionFilename(header: string | null): string | null {
  if (!header) return null;
  const encoded = /filename\*\s*=\s*(?:UTF-8|utf-8)''([^;]+)/.exec(header);
  if (encoded?.[1]) {
    try {
      const name = decodeURIComponent(encoded[1].trim());
      if (name) return name;
    } catch {
      // Bozuk kodlama: düz `filename`'e düş.
    }
  }
  const plain = /filename\s*=\s*(?:"([^"]*)"|([^;]+))/.exec(header);
  const name = (plain?.[1] ?? plain?.[2] ?? "").trim();
  return name === "" ? null : name;
}

export interface PetitionPdf {
  blob: Blob;
  filename: string;
}

/** Dilekçenin PDF'ini auth başlığıyla alır (FR-16); yalnızca imzalayan alır, PDF onun nüshasıdır. */
export async function fetchPetitionPdf(
  client: PetitionsApi,
  petitionId: number,
): Promise<PetitionPdf> {
  const { data, error, response } = await client.GET("/api/v1/petitions/{petition_id}/pdf", {
    params: { path: { petition_id: petitionId } },
    parseAs: "blob",
  });
  if (data === undefined || !response.ok) throw toApiError(error, response);
  return {
    blob: data as unknown as Blob,
    filename:
      parseContentDispositionFilename(response.headers.get("Content-Disposition")) ??
      PDF_FILENAME_FALLBACK(petitionId),
  };
}

/** Blob'u geçici bir bağlantıyla tarayıcıya indirtir ve bağlantıyı hemen serbest bırakır. */
export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  try {
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.rel = "noopener";
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    URL.revokeObjectURL(url);
  }
}

/**
 * PDF'i tarayıcıya indirtir. Mobil uygulamanın WebView'ı `blob:` adresini açamadığı için orada
 * indirmeyi uygulama üstlenir (#452).
 */
export async function downloadPetitionPdf(client: PetitionsApi, petitionId: number) {
  if (postToApp({ type: "petition-pdf", petitionId })) return;
  const { blob, filename } = await fetchPetitionPdf(client, petitionId);
  saveBlob(blob, filename);
}

const PDF_URL_LIFETIME_MS = 60_000;

/**
 * PDF'i yeni sekmede açar (#499). Sekme istekten önce açılır: tarayıcılar tıklamadan sonra
 * beklenerek açılan sekmeyi engeller. Adres, sekme PDF'i yükleyebilsin diye hemen bırakılmaz.
 */
export async function viewPetitionPdf(client: PetitionsApi, petitionId: number) {
  const tab = globalThis.open("", "_blank");
  if (!tab) {
    throw new Error(
      "Tarayıcı yeni sekmeyi engelledi. Bu site için açılır pencerelere izin verin ya da PDF'i indirin.",
    );
  }
  tab.opener = null;
  try {
    const { blob } = await fetchPetitionPdf(client, petitionId);
    const url = URL.createObjectURL(blob);
    tab.location.href = url;
    setTimeout(() => URL.revokeObjectURL(url), PDF_URL_LIFETIME_MS);
  } catch (error) {
    tab.close();
    throw error;
  }
}

/** İmza, geri çekme ve yeni dilekçeden sonra tüm dilekçe listeleri tazelenir. */
export function refreshPetitions(queryClient: QueryClient) {
  return queryClient.invalidateQueries({ queryKey: petitionKeys.all });
}

export function usePetitions(type: PetitionType | null, courseId: number | null = null) {
  return useInfiniteQuery(petitionListOptions(api, type, courseId));
}

export function usePetition(petitionId: number) {
  return useQuery(petitionDetailOptions(api, petitionId));
}

export function useExistingPetitions(type: PetitionType, courseId: number) {
  return useQuery(existingPetitionsOptions(api, type, courseId));
}

export function useExistingUnoffered(courseCode: string) {
  return useQuery(existingUnofferedOptions(api, courseCode));
}

export function useUnofferedSearch(q: string) {
  return useQuery(unofferedSearchOptions(api, q));
}

export function useCourseSearch(q: string) {
  return useQuery(courseSearchOptions(api, q));
}

export function useCreatePetition() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: PetitionCreate) => createPetition(api, body),
    onSuccess: () => refreshPetitions(queryClient),
  });
}

export function useAiQuota() {
  return useQuery(aiQuotaOptions(api));
}

export function usePetitionDraft() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: PetitionDraftIn) => draftPetition(api, body),
    // Taslak da 429 da bugünkü hakkı değiştirmiş olabilir (#403). Promise döndürülmez: taslak,
    // kalan hak sorgusunu beklemeden görünür (#414).
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: aiQuotaKey });
    },
  });
}

/** Oturumdaki kullanıcı; aşağıdaki iki hook aynı isteği paylaşır. */
const currentUserOptions = queryOptions({
  queryKey: ["users", "me", "petitions"] as const,
  staleTime: 60_000,
  queryFn: async () => {
    const { data, error, response } = await api.GET("/api/v1/users/me");
    if (data === undefined) throw toApiError(error, response);
    return data;
  },
});

export function useCurrentUserId() {
  return useQuery({ ...currentUserOptions, select: (user) => user.id });
}

/** Dilekçeyi yalnızca öğrenciler açabilir; API diğer rolleri reddeder. */
export function useIsStudent() {
  return useQuery({ ...currentUserOptions, select: (user) => user.roles.includes("student") });
}

export function usePetitionPdfDownload() {
  return useMutation({
    // Varsayılan kip çevrimdışıyken isteği bekletir; düğme takılı kalır ve hata görünmezdi.
    networkMode: "always",
    mutationFn: (petitionId: number) => downloadPetitionPdf(api, petitionId),
  });
}

export function usePetitionPdfView() {
  return useMutation({
    networkMode: "always",
    mutationFn: (petitionId: number) => viewPetitionPdf(api, petitionId),
  });
}

export function useSignPetition() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (petitionId: number) => signPetition(api, petitionId),
    onSettled: () => refreshPetitions(queryClient),
  });
}

export function useWithdrawSignature() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (petitionId: number) => withdrawSignature(api, petitionId),
    onSettled: () => refreshPetitions(queryClient),
  });
}
