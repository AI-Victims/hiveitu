import type { components } from "@hiveitu/shared";
import {
  type QueryClient,
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api } from "../../app/api";

export type Petition = components["schemas"]["PetitionOut"];
export type PetitionType = Petition["type"];
export type PetitionCreate = components["schemas"]["PetitionCreate"];
export type PetitionDraftIn = components["schemas"]["PetitionDraftIn"];
export type PetitionDraft = components["schemas"]["PetitionDraftOut"];
export type CourseSummary = components["schemas"]["CourseSummaryOut"];
type ApiErrorBody = components["schemas"]["ErrorResponse"];

/** Testlerde sahte istemci verebilmek için yalnızca kullanılan yüzey. */
export type PetitionsApi = Pick<typeof api, "GET" | "POST" | "PUT" | "DELETE">;

export const PETITION_TYPE_LABELS: Record<PetitionType, string> = {
  quota_increase: "Kontenjan artırma",
  new_section: "Yeni şube açılması",
  unoffered_course: "Açılmayan ders",
};

export const petitionKeys = {
  all: ["petitions"] as const,
  list: (type: PetitionType | null) => ["petitions", "list", type ?? "all"] as const,
};

export const courseSearchKey = (q: string) => ["courses", "search", q] as const;

/** API hatasını kullanıcıya gösterilecek Türkçe mesaja çevirir. */
export class PetitionApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string | null,
    readonly details: Record<string, unknown> | null = null,
  ) {
    super(message);
    this.name = "PetitionApiError";
  }
}

function toError(error: unknown, response: Response): PetitionApiError {
  const body = error as Partial<ApiErrorBody> | undefined;
  const message = body?.error?.message ?? "İşlem tamamlanamadı. Lütfen tekrar deneyin.";
  return new PetitionApiError(
    message,
    response.status,
    body?.error?.code ?? null,
    body?.error?.details ?? null,
  );
}

export function petitionListOptions(client: PetitionsApi, type: PetitionType | null) {
  return queryOptions({
    queryKey: petitionKeys.list(type),
    queryFn: async () => {
      const { data, error, response } = await client.GET("/api/v1/petitions", {
        params: { query: { type: type ?? undefined, limit: 50 } },
      });
      if (data === undefined) throw toError(error, response);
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
      if (data === undefined) throw toError(error, response);
      return data.items;
    },
  });
}

export async function createPetition(client: PetitionsApi, body: PetitionCreate) {
  const { data, error, response } = await client.POST("/api/v1/petitions", { body });
  if (data === undefined) throw toError(error, response);
  return data;
}

export async function draftPetition(client: PetitionsApi, body: PetitionDraftIn) {
  const { data, error, response } = await client.POST("/api/v1/petitions/draft", { body });
  if (data === undefined) throw toError(error, response);
  return data;
}

export async function signPetition(client: PetitionsApi, petitionId: number) {
  const { data, error, response } = await client.PUT("/api/v1/petitions/{petition_id}/signature", {
    params: { path: { petition_id: petitionId } },
  });
  if (data === undefined) throw toError(error, response);
  return data;
}

export async function withdrawSignature(client: PetitionsApi, petitionId: number) {
  const { error, response } = await client.DELETE("/api/v1/petitions/{petition_id}/signature", {
    params: { path: { petition_id: petitionId } },
  });
  if (!response.ok) throw toError(error, response);
}

/** İmza, geri çekme ve yeni dilekçeden sonra tüm dilekçe listeleri tazelenir. */
export function refreshPetitions(queryClient: QueryClient) {
  return queryClient.invalidateQueries({ queryKey: petitionKeys.all });
}

export function usePetitions(type: PetitionType | null) {
  return useQuery(petitionListOptions(api, type));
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

export function usePetitionDraft() {
  return useMutation({
    mutationFn: (body: PetitionDraftIn) => draftPetition(api, body),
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
