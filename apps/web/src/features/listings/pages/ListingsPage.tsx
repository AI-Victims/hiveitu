import AddIcon from "@mui/icons-material/Add";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Container,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useSearchParams } from "react-router-dom";

import { EmptyState } from "../../../components/EmptyState";
import {
  isStudentUser,
  useCurrentUserQuery,
  useJoinListingMutation,
  useLeaveListingMutation,
  useListingsQuery,
} from "../api";
import { ListingCard } from "../components/ListingCard";
import { SessionGate } from "../components/SessionGate";
import { errorMessage, extractErrorCode } from "../errors";
import { CATEGORY_OPTIONS, isListingCategory, type ListingCategory } from "../form";

const REFRESH_CONFLICT_CODES = new Set([
  "LISTING_FULL",
  "LISTING_CANCELLED",
  "LISTING_STARTED",
  "ITEM_REMOVED",
]);

function ListingsContent() {
  const [searchParams, setSearchParams] = useSearchParams();
  const rawCategory = searchParams.get("category");
  const category: ListingCategory | null = isListingCategory(rawCategory) ? rawCategory : null;

  const [actionError, setActionError] = useState("");
  const [pendingAction, setPendingAction] = useState<{
    id: number;
    action: "join" | "leave";
  } | null>(null);

  const userQuery = useCurrentUserQuery(true);
  const listingsQuery = useListingsQuery(category, true);
  const joinMutation = useJoinListingMutation();
  const leaveMutation = useLeaveListingMutation();

  const isStudent = isStudentUser(userQuery.data);
  const items = listingsQuery.data?.pages.flatMap((page) => page.items) ?? [];

  function selectCategory(next: ListingCategory | null) {
    setActionError("");
    if (next === null) {
      setSearchParams({}, { replace: true });
    } else {
      setSearchParams({ category: next }, { replace: true });
    }
  }

  async function handleJoin(listingId: number) {
    setActionError("");
    setPendingAction({ id: listingId, action: "join" });
    try {
      await joinMutation.mutateAsync(listingId);
    } catch (error) {
      setActionError(errorMessage(error, "İlana katılınamadı."));
      const code = extractErrorCode(error);
      if (code && REFRESH_CONFLICT_CODES.has(code)) {
        void listingsQuery.refetch();
      }
    } finally {
      setPendingAction(null);
    }
  }

  async function handleLeave(listingId: number) {
    setActionError("");
    setPendingAction({ id: listingId, action: "leave" });
    try {
      await leaveMutation.mutateAsync(listingId);
    } catch (error) {
      setActionError(errorMessage(error, "İlandan ayrılınamadı."));
      const code = extractErrorCode(error);
      if (code && REFRESH_CONFLICT_CODES.has(code)) {
        void listingsQuery.refetch();
      }
    } finally {
      setPendingAction(null);
    }
  }

  return (
    <Container maxWidth="lg" sx={{ py: { xs: 1, md: 2 } }}>
      <Stack spacing={3}>
        <Stack
          direction={{ xs: "column", sm: "row" }}
          justifyContent="space-between"
          alignItems={{ xs: "stretch", sm: "center" }}
          gap={2}
        >
          <Box>
            <Typography variant="h4" component="h1">
              Sosyal İlanlar
            </Typography>
            <Typography color="text.secondary" variant="body2">
              Spor, oyun ve diğer kampüs aktiviteleri için ilanları inceleyin veya yeni bir ilan
              açın.
            </Typography>
          </Box>
          {userQuery.isSuccess && isStudent ? (
            <Button
              component={RouterLink}
              to="/listings/new"
              variant="contained"
              startIcon={<AddIcon />}
              sx={{ alignSelf: { xs: "stretch", sm: "center" } }}
            >
              Yeni ilan
            </Button>
          ) : null}
        </Stack>

        {userQuery.isSuccess && !isStudent ? (
          <Alert severity="info">
            Bu hesap türüyle ilanları görüntüleyebilirsiniz; yeni ilan açma ve ilanlara katılma
            işlemleri yalnızca öğrenci hesaplarına açıktır.
          </Alert>
        ) : null}

        <Stack
          direction="row"
          flexWrap="wrap"
          gap={1}
          role="group"
          aria-label="Kategori filtresi"
        >
          <Button
            type="button"
            variant={category === null ? "contained" : "outlined"}
            aria-pressed={category === null}
            onClick={() => selectCategory(null)}
          >
            Tümü
          </Button>
          {CATEGORY_OPTIONS.map((option) => (
            <Button
              key={option.value}
              type="button"
              variant={category === option.value ? "contained" : "outlined"}
              aria-pressed={category === option.value}
              onClick={() => selectCategory(option.value)}
            >
              {option.label}
            </Button>
          ))}
        </Stack>

        {actionError ? <Alert severity="error">{actionError}</Alert> : null}

        {listingsQuery.isPending ? (
          <Stack direction="row" spacing={1.5} alignItems="center" sx={{ py: 4 }}>
            <CircularProgress size={22} />
            <Typography color="text.secondary">İlanlar yükleniyor…</Typography>
          </Stack>
        ) : listingsQuery.isError ? (
          <Alert
            severity="error"
            action={
              <Button color="inherit" size="small" onClick={() => void listingsQuery.refetch()}>
                Tekrar dene
              </Button>
            }
          >
            {errorMessage(listingsQuery.error, "İlanlar yüklenemedi.")}
          </Alert>
        ) : items.length === 0 ? (
          <EmptyState
            // Boş süzgeçler arasında metin aynı kalabilir; anahtar yeniden duyurulmasını sağlar.
            key={category ?? "all"}
            illustration="listings"
            title={category ? "Bu kategoride yaklaşan ilan yok" : "Henüz yaklaşan ilan yok"}
            description={
              isStudent ? "Maç, oyun ya da buluşma için ilk ilanı siz açabilirsiniz." : undefined
            }
            action={
              isStudent ? (
                <Button component={RouterLink} to="/listings/new" variant="contained">
                  İlan ver
                </Button>
              ) : undefined
            }
          />
        ) : (
          <Stack spacing={3}>
            <Box
              sx={{
                display: "grid",
                gridTemplateColumns: { xs: "1fr", md: "repeat(2, minmax(0, 1fr))" },
                gap: 2,
              }}
            >
              {items.map((listing) => (
                <ListingCard
                  key={listing.id}
                  listing={listing}
                  canParticipate={userQuery.isSuccess && isStudent}
                  pendingAction={pendingAction?.id === listing.id ? pendingAction.action : null}
                  onJoin={handleJoin}
                  onLeave={handleLeave}
                />
              ))}
            </Box>

            {listingsQuery.hasNextPage ? (
              <Box sx={{ display: "flex", justifyContent: "center" }}>
                <Button
                  type="button"
                  variant="outlined"
                  disabled={listingsQuery.isFetchingNextPage}
                  onClick={() => void listingsQuery.fetchNextPage()}
                >
                  {listingsQuery.isFetchingNextPage ? "Yükleniyor…" : "Daha fazla yükle"}
                </Button>
              </Box>
            ) : null}
          </Stack>
        )}
      </Stack>
    </Container>
  );
}

export function ListingsPage() {
  return (
    <SessionGate>
      <ListingsContent />
    </SessionGate>
  );
}
