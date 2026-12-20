import AutoAwesome from "@mui/icons-material/AutoAwesome";
import AutoAwesomeOutlined from "@mui/icons-material/AutoAwesomeOutlined";

import type { FeatureRoute } from "../../app/types";
import { AuthGate } from "./components/AuthGate";
import { AskPage } from "./pages/AskPage";
import { CommunitiesPage } from "./pages/CommunitiesPage";
import { DocumentsPage } from "./pages/DocumentsPage";

const routes: FeatureRoute[] = [
  {
    path: "slides",
    element: (
      <AuthGate>
        <CommunitiesPage />
      </AuthGate>
    ),
    navLabel: "Slayt Asistanı",
    navIcon: AutoAwesomeOutlined,
    navIconActive: AutoAwesome,
    navOrder: 80,
    embed: true,
  },
  {
    path: "slides/courses/:courseId",
    element: (
      <AuthGate>
        <DocumentsPage />
      </AuthGate>
    ),
    embed: true,
  },
  {
    path: "slides/courses/:courseId/documents/:documentId",
    element: (
      <AuthGate>
        <AskPage />
      </AuthGate>
    ),
    embed: true,
  },
];

export default routes;
