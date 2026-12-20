import Person from "@mui/icons-material/Person";
import PersonOutline from "@mui/icons-material/PersonOutline";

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
    navIcon: PersonOutline,
    navIconActive: Person,
    navOrder: 90,
    navAuth: "signedIn",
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
