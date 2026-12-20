import Gavel from "@mui/icons-material/Gavel";
import GavelOutlined from "@mui/icons-material/GavelOutlined";

import type { FeatureRoute } from "../../../app/types";
import { AuthGate } from "./components/common";
import { ModerationPage } from "./pages/ModerationPage";

/** Yönetim yalnızca web'dedir (FR-43): embed modunda açılmaz. */
const moderationRoutes: FeatureRoute[] = [
  {
    path: "moderation",
    element: (
      <AuthGate>
        <ModerationPage />
      </AuthGate>
    ),
    navLabel: "Moderasyon",
    navIcon: GavelOutlined,
    navIconActive: Gavel,
    navOrder: 200,
    navAuth: "signedIn",
    navRoles: ["community_moderator", "admin"],
  },
];

export default moderationRoutes;
