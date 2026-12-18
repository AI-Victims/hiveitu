import { Alert, AlertTitle, Button } from "@mui/material";

import { errorStatus, getErrorMessage } from "../errors";

interface QueryErrorAlertProps {
  error: unknown;
  /** Durum koduna özgü başlık yoksa kullanılır. */
  title: string;
  onRetry?: () => void;
}

const TITLES: Record<number, string> = {
  401: "Giriş yapmanız gerekiyor",
  403: "Bu sayfaya erişiminiz yok",
  404: "Bulunamadı",
  503: "Hizmet şu an kullanılamıyor",
};

/** Liste ve detay sorgu hataları: 401/403/404'te tekrar dene yok, diğerlerinde var. */
export function QueryErrorAlert({ error, title, onRetry }: QueryErrorAlertProps) {
  const status = errorStatus(error);
  const retryable = status === null || status >= 500 || status === 0;
  return (
    <Alert
      severity={status === 401 || status === 403 ? "warning" : "error"}
      action={
        retryable && onRetry ? (
          <Button color="inherit" size="small" onClick={onRetry} sx={{ minHeight: 44 }}>
            Tekrar dene
          </Button>
        ) : undefined
      }
    >
      <AlertTitle>{(status !== null && TITLES[status]) || title}</AlertTitle>
      {getErrorMessage(error)}
    </Alert>
  );
}
