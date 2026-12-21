import type { components } from "@hiveitu/shared";
import {
  type QueryClient,
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api } from "../../app/api";
import { shouldRetry, toApiError } from "./errors";

export { PetitionApiError } from "./errors";

export type Petition = components["schemas"]["PetitionOut"];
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

export const courseSearchKey = (q: string) => ["courses", "search", q] as const;

/** Bugünkü kalan AI hakkı (#403); slayt asistanı da aynı anahtarı kullanır. */
export const aiQuotaKey = ["ai-usage", "me"] as const;

export function petitionListOptions(
  client: PetitionsApi,
  type: PetitionType | null,
  courseId: number | null = null,
) {
  return queryOptions({
    queryKey: petitionKeys.list(type, courseId),
    retry: shouldRetry,
    queryFn: async () => {
      const query = { type: type ?? undefined, limit: 50 };
      const { data, error, response } = await client.GET("/api/v1/petitions", {
        params: { query: courseId === null ? query : { ...query, course_id: courseId } },
      });
      if (data === undefined) throw toApiError(error, response);
      return data;
    },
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

export function courseSearchOptions(client: PetitionsApi, q: string) {
  return queryOptions({
    queryKey: courseSearchKey(q),
    enabled: q.trim().length >= 2,
    queryFn: async () => {
      const { data, error, response } = await client.GET("/api/v1/courses", {
        params: { query: { q: q.trim(), limit: 10 } },
      });
      if (data === undefined) throw toApiError(error, response);
      return data.items;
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

/** İmza, geri çekme ve yeni dilekçeden sonra tüm dilekçe listeleri tazelenir. */
export function refreshPetitions(queryClient: QueryClient) {
  return queryClient.invalidateQueries({ queryKey: petitionKeys.all });
}

export function usePetitions(type: PetitionType | null, courseId: number | null = null) {
  return useQuery(petitionListOptions(api, type, courseId));
}

export function usePetition(petitionId: number) {
  return useQuery(petitionDetailOptions(api, petitionId));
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
