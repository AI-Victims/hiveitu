import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import type { components } from "@hiveitu/shared";

import { api } from "../../../app/api";
import { PAGE_SIZE, recheckAdminOnForbidden, unwrap, unwrapEmpty } from "../common/api";
import { AdminApiError } from "../common/errors";
import type { Location, LocationCreate, LocationUpdate } from "./validation";

type LocationsPage = components["schemas"]["Page_LocationOut_"];

export const locationsKeys = {
  all: ["admin", "locations"] as const,
  list: () => [...locationsKeys.all, "list"] as const,
};

export function useLocations() {
  return useInfiniteQuery({
    queryKey: locationsKeys.list(),
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      unwrap<LocationsPage>(() =>
        api.GET("/api/v1/locations", {
          params: { query: { limit: PAGE_SIZE, ...(pageParam ? { cursor: pageParam } : {}) } },
        }),
      ),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

function useLocationMutation<V, R>(mutationFn: (value: V) => Promise<R>) {
  const queryClient = useQueryClient();
  const refresh = () => void queryClient.invalidateQueries({ queryKey: locationsKeys.list() });
  return useMutation({
    mutationFn,
    onSuccess: refresh,
    onError: (error) => {
      recheckAdminOnForbidden(queryClient, error);
      // Nokta bu arada kaldırıldıysa liste güncellensin.
      if (error instanceof AdminApiError && error.status === 404) refresh();
    },
  });
}

export function useCreateLocation() {
  return useLocationMutation((body: LocationCreate) =>
    unwrap<Location>(() => api.POST("/api/v1/admin/locations", { body })),
  );
}

export function useUpdateLocation() {
  return useLocationMutation(({ id, body }: { id: number; body: LocationUpdate }) =>
    unwrap<Location>(() =>
      api.PATCH("/api/v1/admin/locations/{location_id}", { params: { path: { location_id: id } }, body }),
    ),
  );
}

export function useRemoveLocation() {
  return useLocationMutation((id: number) =>
    unwrapEmpty(() => api.DELETE("/api/v1/admin/locations/{location_id}", { params: { path: { location_id: id } } })),
  );
}
