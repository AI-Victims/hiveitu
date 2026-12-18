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
  },
];

export default catalogRoutes;
