import type { FeatureRoute } from "../../app/types";
import { CatalogPage } from "./pages/CatalogPage";
import { CourseDetailPage } from "./pages/CourseDetailPage";

const routes: FeatureRoute[] = [
  {
    path: "courses",
    element: <CatalogPage />,
    navLabel: "Ders Kataloğu",
    embed: true,
  },
  {
    path: "courses/:courseId",
    element: <CourseDetailPage />,
    embed: true,
  },
];

export default routes;
