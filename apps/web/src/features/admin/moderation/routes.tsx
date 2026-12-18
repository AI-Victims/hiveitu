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
  },
];

export default moderationRoutes;
