import type { FeatureRoute } from "../../../app/types";
import { AuthGate } from "./components/common";
import { UsersPage } from "./pages/UsersPage";

/** Yönetim yalnızca web'dedir (FR-43): embed modunda açılmaz. */
const usersRoutes: FeatureRoute[] = [
  {
    path: "admin/users",
    element: (
      <AuthGate>
        <UsersPage />
      </AuthGate>
    ),
    navLabel: "Kullanıcılar",
  },
];

export default usersRoutes;
