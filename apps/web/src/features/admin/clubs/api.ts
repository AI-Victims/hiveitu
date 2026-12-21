import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import type { components } from "@hiveitu/shared";

import { api } from "../../../app/api";
import { type AdminUser, PAGE_SIZE, recheckAdminOnForbidden, unwrap, unwrapEmpty } from "../common/api";

export type Club = components["schemas"]["ClubOut"];
type ClubRef = components["schemas"]["ClubRef"];
type ClubsPage = components["schemas"]["Page_ClubOut_"];
type UsersPage = components["schemas"]["Page_AdminUserOut_"];
export type { AdminUser };

export const clubsKeys = {
  all: ["admin", "clubs"] as const,
  list: () => [...clubsKeys.all, "list"] as const,
  representatives: (clubId: number) => [...clubsKeys.all, clubId, "representatives"] as const,
  userSearch: (q: string) => [...clubsKeys.all, "user-search", q] as const,
};

const nextCursor = (page: { next_cursor?: string | null }) => page.next_cursor ?? undefined;
const cursorQuery = (cursor: string | null) => ({ limit: PAGE_SIZE, ...(cursor ? { cursor } : {}) });

export function useClubs() {
  return useInfiniteQuery({
    queryKey: clubsKeys.list(),
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      unwrap<ClubsPage>(() => api.GET("/api/v1/clubs", { params: { query: cursorQuery(pageParam) } })),
    getNextPageParam: nextCursor,
  });
}

export function useRepresentatives(clubId: number | null) {
  return useInfiniteQuery({
    queryKey: clubsKeys.representatives(clubId ?? -1),
    enabled: clubId !== null,
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      unwrap<UsersPage>(() =>
        api.GET("/api/v1/admin/clubs/{club_id}/representatives", {
          params: { path: { club_id: clubId! }, query: cursorQuery(pageParam) },
        }),
      ),
    getNextPageParam: nextCursor,
  });
}

/** Temsilci adayları; boş aramada istek atılmaz (tüm kullanıcılar listelenmesin). */
export function useUserSearch(q: string) {
  return useInfiniteQuery({
    queryKey: clubsKeys.userSearch(q),
    enabled: q !== "",
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      unwrap<UsersPage>(() =>
        api.GET("/api/v1/admin/users", { params: { query: { ...cursorQuery(pageParam), q } } }),
      ),
    getNextPageParam: nextCursor,
  });
}

export function useCreateClub() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (name: string) =>
      unwrap<ClubRef>(() => api.POST("/api/v1/admin/clubs", { body: { name } })),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: clubsKeys.list() }),
    onError: (error) => recheckAdminOnForbidden(queryClient, error),
  });
}

type RepresentativeArgs = { clubId: number; userId: number };

function useRepresentativeMutation(call: (args: RepresentativeArgs) => Promise<unknown>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (args: RepresentativeArgs) => unwrapEmpty(() => call(args) as never),
    // Rol değişti: temsilciler ve arama sonuçlarındaki roller yeniden okunur.
    onSuccess: (_, { clubId }) => {
      void queryClient.invalidateQueries({ queryKey: clubsKeys.representatives(clubId) });
      void queryClient.invalidateQueries({ queryKey: [...clubsKeys.all, "user-search"] });
    },
    onError: (error) => recheckAdminOnForbidden(queryClient, error),
  });
}

const repPath = ({ clubId, userId }: RepresentativeArgs) => ({
  params: { path: { club_id: clubId, user_id: userId } },
});

export function useAssignRepresentative() {
  return useRepresentativeMutation((args) =>
    api.PUT("/api/v1/admin/clubs/{club_id}/representatives/{user_id}", repPath(args)),
  );
}

export function useRevokeRepresentative() {
  return useRepresentativeMutation((args) =>
    api.DELETE("/api/v1/admin/clubs/{club_id}/representatives/{user_id}", repPath(args)),
  );
}
