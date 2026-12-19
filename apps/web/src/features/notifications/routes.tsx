import Notifications from "@mui/icons-material/Notifications";
import NotificationsOutlined from "@mui/icons-material/NotificationsOutlined";

import type { FeatureRoute } from "../../app/types";
import { SessionGate } from "./components/SessionGate";
import { UnreadNavBadge } from "./components/UnreadNavBadge";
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
    navIcon: NotificationsOutlined,
    navIconActive: Notifications,
    navOrder: 40,
    navTab: true,
    navBadge: UnreadNavBadge,
  },
];

export default routes;
