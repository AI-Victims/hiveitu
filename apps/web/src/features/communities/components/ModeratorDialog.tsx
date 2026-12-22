import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
} from "@mui/material";
import { useState } from "react";

import { type CommunityMember, useSetModeratorMutation } from "../api";
import { errorMessage } from "../errors";
import { wrapText } from "../paths";

interface Props {
  communityId: number;
  member: CommunityMember;
  onClose: () => void;
  onDone: (message: string) => void;
}

/** Moderatör atama ve kaldırma her zaman onaydan sonra gönderilir (FR-43). */
export function ModeratorDialog({ communityId, member, onClose, onDone }: Props) {
  const mutation = useSetModeratorMutation(communityId);
  const assign = !member.is_moderator;
  const action = assign ? "Moderatör yap" : "Moderatörlükten çıkar";

  function handleClose() {
    if (!mutation.isPending) onClose();
  }

  return (
    <Dialog open onClose={handleClose} aria-labelledby="moderator-title" fullWidth maxWidth="xs">
      <DialogTitle id="moderator-title">{action}</DialogTitle>
      <DialogContent>
        <DialogContentText color="text.primary" sx={wrapText}>
          {assign
            ? `${member.full_name} bu topluluğun moderatörü olsun mu?`
            : `${member.full_name} bu topluluğun moderatörlüğünden çıkarılsın mı?`}
        </DialogContentText>
        <DialogContentText variant="body2" sx={{ mt: 1 }}>
          {assign
            ? "Moderatör rolü yoksa birlikte verilir. Başka topluluklarda eski ataması varsa o da yeniden etkin olur."
            : "Topluluk moderatörü rolü kalır; rolü Kullanıcılar sayfasından kaldırabilirsiniz."}
        </DialogContentText>
        {mutation.isError && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {errorMessage(mutation.error)}
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={handleClose} disabled={mutation.isPending}>
          Vazgeç
        </Button>
        <Button
          variant="contained"
          color={assign ? "primary" : "error"}
          disabled={mutation.isPending}
          onClick={() =>
            mutation.mutate(
              { userId: member.id, assign },
              {
                onSuccess: () =>
                  onDone(
                    assign
                      ? `${member.full_name} artık bu topluluğun moderatörü.`
                      : `${member.full_name} artık bu topluluğun moderatörü değil.`,
                  ),
              },
            )
          }
        >
          {action}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
