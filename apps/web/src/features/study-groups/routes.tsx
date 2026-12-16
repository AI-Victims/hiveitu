import type { FeatureRoute } from "../../app/types";
import { StudyGroupDetailPage } from "./pages/StudyGroupDetailPage";
import { StudyGroupsPage } from "./pages/StudyGroupsPage";

const routes: FeatureRoute[] = [
  {
    path: "study-groups",
    element: <StudyGroupsPage />,
    navLabel: "Çalışma Grupları",
    embed: true,
  },
  {
    path: "study-groups/:groupId",
    element: <StudyGroupDetailPage />,
    embed: true,
  },
];

export default routes;
