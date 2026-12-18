import type { FeatureRoute } from "../../app/types";
import { SessionGate } from "./components/SessionGate";
import { ProfilePage } from "./pages/ProfilePage";

const routes: FeatureRoute[] = [
  {
    path: "profile",
    element: (
      <SessionGate>
        <ProfilePage />
      </SessionGate>
    ),
    navLabel: "Profil",
  },
  {
    path: "profile/:userId",
    element: (
      <SessionGate>
        <ProfilePage />
      </SessionGate>
    ),
  },
];

export default routes;
