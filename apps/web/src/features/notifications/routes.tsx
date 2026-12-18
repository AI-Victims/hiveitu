import type { FeatureRoute } from "../../app/types";
import { SessionGate } from "./components/SessionGate";
import { NotificationsPage } from "./pages/NotificationsPage";

const routes: FeatureRoute[] = [
  {
    path: "notifications",
    element: (
      <SessionGate>
        <NotificationsPage />
      </SessionGate>
    ),
    navLabel: "Bildirimler",
  },
];

export default routes;
