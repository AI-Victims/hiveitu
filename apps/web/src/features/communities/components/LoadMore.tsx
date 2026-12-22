import { Alert, Button } from "@mui/material";

import { errorMessage } from "../errors";

type PagedQuery = {
  error: unknown;
  isError: boolean;
  isFetching: boolean;
  isFetchingNextPage: boolean;
  isFetchNextPageError: boolean;
  hasNextPage: boolean;
  fetchNextPage: () => unknown;
  refetch: () => unknown;
};

/** Yüklü bir listenin altı: hata olursa liste kalır, yalnızca başarısız istek yinelenir. */
export function LoadMore({ query, listName }: { query: PagedQuery; listName: string }) {
  const retry = () => void (query.isFetchNextPageError ? query.fetchNextPage() : query.refetch());
  return (
    <>
      {query.isError ? (
        <Alert
          severity="error"
          action={
            <Button color="inherit" size="small" onClick={retry} disabled={query.isFetching}>
              Tekrar dene
            </Button>
          }
        >
          {errorMessage(query.error, "Liste yüklenemedi.")}
        </Alert>
      ) : null}
      {query.hasNextPage ? (
        <Button
          variant="outlined"
          aria-label={`Daha fazla yükle: ${listName}`}
          onClick={() => void query.fetchNextPage()}
          // Yenileme sürerken de kapalı: basmak onu iptal eder, eski sıra ekranda kalırdı.
          disabled={query.isFetching}
          sx={{ alignSelf: "center", minHeight: 44 }}
        >
          {query.isFetchingNextPage ? "Yükleniyor…" : "Daha fazla yükle"}
        </Button>
      ) : null}
    </>
  );
}
