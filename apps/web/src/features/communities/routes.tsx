import Groups from "@mui/icons-material/Groups";
import GroupsOutlined from "@mui/icons-material/GroupsOutlined";

import type { FeatureRoute } from "../../app/types";
import { AuthGate } from "./components/AuthGate";
import { CommunitiesPage } from "./pages/CommunitiesPage";
import { CommunityPage } from "./pages/CommunityPage";
import { ThreadPage } from "./pages/ThreadPage";

const routes: FeatureRoute[] = [
  {
    path: "communities",
    element: (
      <AuthGate>
        <CommunitiesPage />
      </AuthGate>
    ),
    navLabel: "Topluluklar",
    navIcon: GroupsOutlined,
    navIconActive: Groups,
    navOrder: 50,
    embed: true,
  },
  {
    path: "courses/:courseId/community",
    element: (
      <AuthGate>
        <CommunityPage />
      </AuthGate>
    ),
    embed: true,
  },
  {
    path: "communities/:communityId",
    element: (
      <AuthGate>
        <CommunityPage />
      </AuthGate>
    ),
    embed: true,
  },
  {
    path: "communities/:communityId/threads/:threadId",
    element: (
      <AuthGate>
        <ThreadPage />
      </AuthGate>
    ),
    embed: true,
  },
];

export default routes;
