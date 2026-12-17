import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Container,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";

import { isStudentUser, useCreateListingMutation, useCurrentUserQuery } from "../api";
import { ListingForm } from "../components/ListingForm";
import { SessionGate } from "../components/SessionGate";
import { errorMessage } from "../errors";
import { defaultCreateFormValues, toCreatePayload, type ListingFormValues } from "../form";

function NewListingContent() {
  const navigate = useNavigate();
  const [serverError, setServerError] = useState("");
  const userQuery = useCurrentUserQuery(true);
  const createMutation = useCreateListingMutation();

  async function handleSubmit(values: ListingFormValues) {
    setServerError("");
    try {
      const created = await createMutation.mutateAsync(toCreatePayload(values));
      navigate(`/listings/${created.id}`, { replace: true });
    } catch (error) {
      setServerError(errorMessage(error, "İlan oluşturulamadı."));
    }
  }

  return (
    <Container maxWidth="sm" sx={{ py: { xs: 1, md: 2 } }}>
      <Stack spacing={3}>
        <Box>
          <Button component={RouterLink} to="/listings" startIcon={<ArrowBackIcon />}>
            İlanlara dön
          </Button>
        </Box>

        <Paper variant="outlined" sx={{ p: { xs: 2, md: 3 } }}>
          <Stack spacing={2.5}>
            <Box>
              <Typography variant="h4" component="h1" gutterBottom>
                Yeni ilan oluştur
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Başlık, yer, gelecek bir tarih ve katılımcı kapasitesi belirleyin. İlanı açan kişi
                kapasiteye dahil değildir.
              </Typography>
            </Box>

            {userQuery.isPending ? (
              <Stack direction="row" spacing={1.5} alignItems="center">
                <CircularProgress size={22} />
                <Typography color="text.secondary">Hesap bilgileri kontrol ediliyor…</Typography>
              </Stack>
            ) : userQuery.isError ? (
              <Alert
                severity="error"
                action={
                  <Button color="inherit" size="small" onClick={() => void userQuery.refetch()}>
                    Tekrar dene
                  </Button>
                }
              >
                {errorMessage(userQuery.error, "Kullanıcı bilgileri alınamadı.")}
              </Alert>
            ) : !isStudentUser(userQuery.data) ? (
              <Alert severity="info">
                Yalnızca öğrenci hesapları yeni ilan oluşturabilir.
              </Alert>
            ) : (
              <ListingForm
                mode="create"
                initialValues={defaultCreateFormValues()}
                submitting={createMutation.isPending}
                serverError={serverError}
                cancelTo="/listings"
                onSubmit={handleSubmit}
              />
            )}
          </Stack>
        </Paper>
      </Stack>
    </Container>
  );
}

export function NewListingPage() {
  return (
    <SessionGate>
      <NewListingContent />
    </SessionGate>
  );
}
