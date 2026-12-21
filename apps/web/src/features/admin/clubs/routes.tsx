import Groups from "@mui/icons-material/Groups";
import GroupsOutlined from "@mui/icons-material/GroupsOutlined";

import type { FeatureRoute } from "../../../app/types";
import { AuthGate } from "../common/AdminOnly";
import { ClubDetailPage } from "./pages/ClubDetailPage";
import { ClubsPage } from "./pages/ClubsPage";

/** Yönetim yalnızca web'dedir (FR-43, FR-47): embed modunda açılmaz. */
const clubsRoutes: FeatureRoute[] = [
  {
    path: "admin/clubs",
    element: (
      <AuthGate>
        <ClubsPage />
      </AuthGate>
    ),
    navLabel: "Kulüpler",
    navIcon: GroupsOutlined,
    navIconActive: Groups,
    navOrder: 230,
    navAuth: "signedIn",
    navRoles: ["admin"],
  },
  {
    // Menüde yok; kulüp listesindeki "Temsilciler" bağlantısıyla açılır.
    path: "admin/clubs/:clubId",
    element: (
      <AuthGate>
        <ClubDetailPage />
      </AuthGate>
    ),
  },
];

export default clubsRoutes;
