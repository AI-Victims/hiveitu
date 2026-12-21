import Place from "@mui/icons-material/Place";
import PlaceOutlined from "@mui/icons-material/PlaceOutlined";

import type { FeatureRoute } from "../../../app/types";
import { AuthGate } from "../common/AdminOnly";
import { LocationsPage } from "./pages/LocationsPage";

/** Yönetim yalnızca web'dedir (FR-43, FR-45): embed modunda açılmaz. */
const locationsRoutes: FeatureRoute[] = [
  {
    path: "admin/locations",
    element: (
      <AuthGate>
        <LocationsPage />
      </AuthGate>
    ),
    navLabel: "Kampüs noktaları",
    navIcon: PlaceOutlined,
    navIconActive: Place,
    navOrder: 240,
    navAuth: "signedIn",
    navRoles: ["admin"],
  },
];

export default locationsRoutes;
