import { Alert, Button, Stack } from "@mui/material";

import { useJoinCourseCommunity } from "../api";
import { errorMessage } from "../errors";
import { wrapText } from "./common";

/** Üye olmayana doküman bilgisi göstermeden topluluğa katılmayı önerir (FR-27, UC-08 E1). */
export function JoinPrompt({ courseId, onJoined }: { courseId: number; onJoined?: () => void }) {
  const join = useJoinCourseCommunity(courseId);
  return (
    <Stack spacing={2}>
      <Alert severity="warning" sx={wrapText}>
        Bu dersin dokümanlarını ve slayt asistanını yalnızca dersin topluluğundaki üyeler kullanabilir.
        Topluluğa katılarak devam edebilirsin.
      </Alert>
      <Button
        variant="contained"
        disabled={join.isPending}
        onClick={() => join.mutate(undefined, { onSuccess: onJoined })}
        sx={{ alignSelf: "flex-start" }}
      >
        Topluluğa katıl
      </Button>
      {join.isError && (
        <Alert severity="error" sx={wrapText}>
          {errorMessage(join.error)}
        </Alert>
      )}
    </Stack>
  );
}
