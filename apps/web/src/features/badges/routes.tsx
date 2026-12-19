import MilitaryTech from "@mui/icons-material/MilitaryTech";
import MilitaryTechOutlined from "@mui/icons-material/MilitaryTechOutlined";

import type { FeatureRoute } from "../../app/types";
import { SignedInOnly } from "./components/SignedInOnly";
import { BadgesPage } from "./pages/BadgesPage";

const routes: FeatureRoute[] = [
  {
    path: "badges",
    element: (
      <SignedInOnly>
        <BadgesPage />
      </SignedInOnly>
    ),
    navLabel: "Rozetlerim",
    navIcon: MilitaryTechOutlined,
    navIconActive: MilitaryTech,
    // Profil'in (90) hemen altında; mobildeki yan menüyle aynı sıra.
    navOrder: 91,
    navAuth: "signedIn",
  },
];

export default routes;
