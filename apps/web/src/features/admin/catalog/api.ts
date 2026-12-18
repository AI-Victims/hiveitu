import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { components } from "@hiveitu/shared";

import { api } from "../../../app/api";
import { AdminCatalogApiError, NETWORK_ERROR, toAdminCatalogApiError } from "./errors";
import { multipart } from "./multipart";

export type ImportReport = components["schemas"]["CourseImportReport"];
export type Threshold = components["schemas"]["PetitionThresholdOut"];
export type ThresholdSource = components["schemas"]["ThresholdSource"];
type ThresholdUpdate = components["schemas"]["PetitionThresholdUpdateOut"];
type ImportBody = components["schemas"]["Body_admin_import_courses"];
type User = components["schemas"]["UserOut"];

/** Sunucunun sınırları (courses `MAX_CSV_BYTES`, admin `THRESHOLD_MAX`, `TERM_*_MAX`). */
export const MAX_CSV_BYTES = 2 * 1024 * 1024;
export const THRESHOLD_MIN = 1;
export const THRESHOLD_MAX = 100_000;
export const TERM_CODE_MAX = 32;
export const TERM_NAME_MAX = 64;

export const catalogKeys = {
  me: ["admin", "catalog", "me"] as const,
  threshold: ["admin", "catalog", "petition-threshold"] as const,
};

interface ApiResult<T> {
  data?: T;
  error?: unknown;
  response?: Response;
}

async function unwrap<T>(call: () => Promise<ApiResult<T>>): Promise<T> {
  let result: ApiResult<T>;
  try {
    result = await call();
  } catch {
    throw new AdminCatalogApiError(null, NETWORK_ERROR);
  }
  if (result.error !== undefined || result.data === undefined) {
    throw toAdminCatalogApiError(result.error, result.response?.status);
  }
  return result.data;
}

/** Yalnızca görünürlük için; yetkiyi her zaman sunucu denetler. */
export function isAdmin(user: User | undefined): boolean {
  return Boolean(user?.roles.includes("admin"));
}

export function useMe() {
  return useQuery({
    queryKey: catalogKeys.me,
    staleTime: 60_000,
    queryFn: () => unwrap<User>(() => api.GET("/api/v1/users/me")),
  });
}

export function useThreshold(enabled: boolean) {
  return useQuery({
    queryKey: catalogKeys.threshold,
    enabled,
    queryFn: () => unwrap<Threshold>(() => api.GET("/api/v1/admin/petition-threshold")),
  });
}

export function useSetThreshold() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (threshold: number) =>
      unwrap<ThresholdUpdate>(() => api.PUT("/api/v1/admin/petition-threshold", { body: { threshold } })),
    onSuccess: ({ threshold, source }) =>
      queryClient.setQueryData<Threshold>(catalogKeys.threshold, { threshold, source }),
  });
}

export interface CourseImport {
  file: File;
  termCode: string;
  termName: string;
  makeCurrent: boolean;
}

export function useImportCourses() {
  return useMutation({
    mutationFn: ({ file, termCode, termName, makeCurrent }: CourseImport) =>
      unwrap<ImportReport>(() =>
        api.POST("/api/v1/admin/courses/import", {
          body: multipart<ImportBody>({
            file,
            term_code: termCode,
            term_name: termName,
            make_current: makeCurrent ? "true" : "false",
          }),
        }),
      ),
  });
}
