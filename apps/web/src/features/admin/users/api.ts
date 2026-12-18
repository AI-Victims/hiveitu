import {
  type InfiniteData,
  type QueryClient,
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import type { components } from "@hiveitu/shared";

import { api } from "../../../app/api";
import { AdminUsersApiError, NETWORK_ERROR, isForbidden, toAdminUsersApiError } from "./errors";

export type AdminUser = components["schemas"]["AdminUserOut"];
export type UserStatus = components["schemas"]["UserStatus"];
export type Role = components["schemas"]["Role"];
type User = components["schemas"]["UserOut"];
type UsersPage = components["schemas"]["Page_AdminUserOut_"];

export const usersKeys = {
  all: ["admin", "users"] as const,
  me: ["admin", "users", "me"] as const,
  lists: () => [...usersKeys.all, "list"] as const,
  list: (q: string) => [...usersKeys.lists(), q] as const,
};

const PAGE_SIZE = 20;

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
    throw new AdminUsersApiError(null, NETWORK_ERROR);
  }
  if (result.error !== undefined || result.data === undefined) {
    throw toAdminUsersApiError(result.error, result.response?.status);
  }
  return result.data;
}

/** Yalnızca görünürlük için; yetkiyi her zaman sunucu denetler. */
export function isAdmin(user: User | undefined): boolean {
  return Boolean(user?.roles.includes("admin"));
}

export function useMe() {
  return useQuery({
    queryKey: usersKeys.me,
    staleTime: 60_000,
    queryFn: () => unwrap<User>(() => api.GET("/api/v1/users/me")),
  });
}

export function useUsers(q: string, enabled: boolean) {
  return useInfiniteQuery({
    queryKey: usersKeys.list(q),
    enabled,
    // Yeni arama yüklenirken önceki sonuçlar ekranda kalır.
    placeholderData: keepPreviousData,
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      unwrap<UsersPage>(() =>
        api.GET("/api/v1/admin/users", {
          params: {
            query: {
              limit: PAGE_SIZE,
              ...(q ? { q } : {}),
              ...(pageParam ? { cursor: pageParam } : {}),
            },
          },
        }),
      ),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

/** Sunucunun döndürdüğü kullanıcıyı açık tüm listelerde yerine koyar. */
function syncUser(queryClient: QueryClient, updated: AdminUser): void {
  queryClient.setQueriesData<InfiniteData<UsersPage>>({ queryKey: usersKeys.lists() }, (current) =>
    current
      ? {
          ...current,
          pages: current.pages.map((p) => ({
            ...p,
            items: p.items.map((item) => (item.id === updated.id ? updated : item)),
          })),
        }
      : current,
  );
}

function useUserMutation<V>(
  call: (userId: number, value: V) => Promise<ApiResult<AdminUser>>,
  afterSync?: (queryClient: QueryClient, updated: AdminUser) => void,
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ userId, value }: { userId: number; value: V }) => unwrap(() => call(userId, value)),
    onSuccess: (updated) => {
      syncUser(queryClient, updated);
      afterSync?.(queryClient, updated);
    },
    // İşlem sırasında yönetici yetkisi kalktıysa sayfa `users/me`'yi yeniden okuyup yetki mesajına geçer.
    onError: (error) => {
      if (isForbidden(error)) void queryClient.invalidateQueries({ queryKey: usersKeys.me, exact: true });
    },
  });
}

export function useSetRoles() {
  return useUserMutation<Role[]>(
    (userId, roles) =>
      api.PUT("/api/v1/admin/users/{user_id}/roles", {
        params: { path: { user_id: userId } },
        body: { roles },
      }),
    // Kendi rolleri değiştiyse `users/me` da eskidi (görünürlük kararları ondan okunur).
    (queryClient, updated) => {
      if (queryClient.getQueryData<User>(usersKeys.me)?.id === updated.id) {
        void queryClient.invalidateQueries({ queryKey: usersKeys.me, exact: true });
      }
    },
  );
}

export function useSetStatus() {
  return useUserMutation<UserStatus>((userId, status) =>
    api.PUT("/api/v1/admin/users/{user_id}/status", {
      params: { path: { user_id: userId } },
      body: { status },
    }),
  );
}

export function useSetDemo() {
  return useUserMutation<boolean>((userId, isDemo) =>
    api.PUT("/api/v1/admin/users/{user_id}/demo", {
      params: { path: { user_id: userId } },
      body: { is_demo: isDemo },
    }),
  );
}
