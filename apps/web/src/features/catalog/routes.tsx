import School from "@mui/icons-material/School";
import SchoolOutlined from "@mui/icons-material/SchoolOutlined";

import type { FeatureRoute } from "../../app/types";
import { CatalogPage } from "./pages/CatalogPage";
import { CourseDetailPage } from "./pages/CourseDetailPage";

const routes: FeatureRoute[] = [
  {
    path: "courses",
    element: <CatalogPage />,
    navLabel: "Ders Kataloğu",
    navIcon: SchoolOutlined,
    navIconActive: School,
    navOrder: 20,
    navTab: true,
    embed: true,
  },
  {
    path: "courses/:courseId",
    element: <CourseDetailPage />,
    embed: true,
  },
];

export default routes;
