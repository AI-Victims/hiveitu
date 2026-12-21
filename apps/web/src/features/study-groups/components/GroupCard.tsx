import {
  Button,
  Card,
  CardContent,
  Link,
  Stack,
  Typography,
} from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import type { StudyGroup, StudyGroupMyStatus } from "../api";
import { studyGroupDetailPath } from "../paths";

interface GroupCardProps {
  group: StudyGroup;
  basePath: string;
  isBusy?: boolean;
  onJoin?: (groupId: number) => void;
  onRequestJoin?: (groupId: number) => void;
  onAcceptInvitation?: (groupId: number) => void;
  onDeclineInvitation?: (groupId: number) => void;
}

const STATUS_BADGE: Record<
  Exclude<StudyGroupMyStatus, "none">,
  { label: string; color: "primary" | "success" | "info" | "warning" | "error" }
> = {
  owner: { label: "Sahip", color: "primary" },
  member: { label: "Üye", color: "success" },
  invited: { label: "Davetli", color: "info" },
  requested: { label: "İstek beklemede", color: "warning" },
  removed: { label: "Çıkarıldı", color: "error" },
};

export function GroupCard({
  group,
  basePath,
  isBusy = false,
  onJoin,
  onRequestJoin,
  onAcceptInvitation,
  onDeclineInvitation,
}: GroupCardProps) {
  const detailPath = studyGroupDetailPath(basePath, group.id);
  const statusBadge =
    group.my_status === "none" ? null : STATUS_BADGE[group.my_status];

  return (
    <Card variant="outlined" data-testid={`group-card-${group.id}`}>
      <CardContent sx={{ p: 1.5, pb: 0.75 }}>
        <Stack spacing={1.5}>
          <Stack
            direction={{ xs: "column", sm: "row" }}
            justifyContent="space-between"
            alignItems={{ xs: "flex-start", sm: "center" }}
            spacing={1}
            sx={{ pl: 1 }}
          >
            <Link
              component={RouterLink}
              to={detailPath}
              underline="hover"
              variant="subtitle1"
              sx={{ fontWeight: 600, overflowWrap: "anywhere" }}
            >
              {group.name}
            </Link>
            <Stack direction="row" spacing={0.75} alignItems="center" useFlexGap flexWrap="wrap">
              <Typography
                component="span"
                sx={{
                  fontSize: 13,
                  fontWeight: 500,
                  color: group.visibility === "public" ? "text.secondary" : "warning.main",
                }}
              >
                {group.visibility === "public" ? "Açık" : "Özel"}
              </Typography>
              {statusBadge ? (
                <>
                  <Typography
                    component="span"
                    aria-hidden
                    sx={{ color: "text.secondary", fontSize: 13, lineHeight: 1 }}
                  >
                    ·
                  </Typography>
                  <Typography
                    component="span"
                    sx={{
                      fontSize: 13,
                      fontWeight: 600,
                      color: `${statusBadge.color}.main`,
                    }}
                  >
                    {statusBadge.label}
                  </Typography>
                </>
              ) : null}
            </Stack>
          </Stack>

          {group.description ? (
            <Typography
              variant="body2"
              color="text.secondary"
              sx={{ overflowWrap: "anywhere", pl: 1 }}
            >
              {group.description}
            </Typography>
          ) : null}

          <Typography variant="caption" color="text.secondary" sx={{ pl: 2 }}>
            Sahip: {group.owner.full_name} · {group.member_count} üye
          </Typography>

          <Stack
            direction={{ xs: "column", sm: "row" }}
            spacing={1}
            alignItems={{ xs: "stretch", sm: "center" }}
            flexWrap="wrap"
            useFlexGap
          >
            {group.my_status === "owner" || group.my_status === "member" ? (
              <Button
                component={RouterLink}
                to={detailPath}
                variant="contained"
                size="small"
                sx={{
                  minHeight: 36,
                  px: 2,
                  borderRadius: 1,
                  fontSize: 14,
                  fontWeight: 600,
                  alignSelf: "flex-start",
                  position: "relative",
                  top: "10px",
                  left: "4px",
                }}
              >
                Gruba git
              </Button>
            ) : null}

            {group.my_status === "invited" ? (
              <>
                <Button
                  variant="contained"
                  disabled={isBusy}
                  onClick={() => onAcceptInvitation?.(group.id)}
                >
                  Daveti kabul et
                </Button>
                <Button
                  variant="outlined"
                  disabled={isBusy}
                  onClick={() => onDeclineInvitation?.(group.id)}
                >
                  Reddet
                </Button>
                <Button component={RouterLink} to={detailPath} variant="text">
                  Detay
                </Button>
              </>
            ) : null}

            {group.my_status === "requested" ? (
              <>
                <Button variant="outlined" disabled>
                  İstek beklemede
                </Button>
                <Button component={RouterLink} to={detailPath} variant="text">
                  Detay
                </Button>
              </>
            ) : null}

            {group.my_status === "removed" && group.visibility === "public" ? (
              <>
                <Typography variant="body2" color="warning.main">
                  Gruptan çıkarıldınız; yalnızca sahibin davetiyle katılabilirsiniz.
                </Typography>
                <Button component={RouterLink} to={detailPath} variant="text">
                  Detay
                </Button>
              </>
            ) : null}

            {((group.my_status === "none" && group.visibility === "private") ||
              (group.my_status === "removed" && group.visibility === "private")) ? (
              <>
                <Button
                  variant="contained"
                  disabled={isBusy}
                  onClick={() => onRequestJoin?.(group.id)}
                >
                  Katılma isteği gönder
                </Button>
                <Button component={RouterLink} to={detailPath} variant="text">
                  Detay
                </Button>
              </>
            ) : null}

            {group.my_status === "none" && group.visibility === "public" ? (
              <>
                <Button
                  variant="contained"
                  disabled={isBusy}
                  onClick={() => onJoin?.(group.id)}
                >
                  Katıl
                </Button>
                <Button component={RouterLink} to={detailPath} variant="text">
                  Detay
                </Button>
              </>
            ) : null}
          </Stack>
        </Stack>
      </CardContent>
    </Card>
  );
}
