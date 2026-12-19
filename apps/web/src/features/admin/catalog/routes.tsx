import LibraryBooks from "@mui/icons-material/LibraryBooks";
import LibraryBooksOutlined from "@mui/icons-material/LibraryBooksOutlined";

import type { FeatureRoute } from "../../../app/types";
import { AuthGate } from "./components/common";
import { CatalogPage } from "./pages/CatalogPage";

/** Yönetim yalnızca web'dedir (FR-43): embed modunda açılmaz. */
const catalogRoutes: FeatureRoute[] = [
  {
    path: "admin/catalog",
    element: (
      <AuthGate>
        <CatalogPage />
      </AuthGate>
    ),
    navLabel: "Ders kataloğu",
    navIcon: LibraryBooksOutlined,
    navIconActive: LibraryBooks,
    navOrder: 220,
    navAuth: "signedIn",
    navRoles: ["admin"],
  },
];

export default catalogRoutes;
