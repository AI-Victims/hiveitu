import { Navigate, createBrowserRouter } from "react-router-dom";

import { EmbedHome } from "../embed/EmbedHome";
import { HandoffPage } from "../embed/HandoffPage";
import { EmbedLayout } from "../embed/EmbedLayout";
import { AppShell } from "./AppShell";
import { embedRoutes, featureRoutes } from "./featureRoutes";
import { NotFound } from "./NotFound";

export const router = createBrowserRouter([
  {
    path: "/embed",
    element: <EmbedLayout />,
    children: [
      { index: true, element: <EmbedHome /> },
      { path: "handoff", element: <HandoffPage /> },
      ...embedRoutes(featureRoutes).map((route) => ({
        path: route.path,
        element: route.element,
      })),
      { path: "*", element: <NotFound /> },
    ],
  },
  {
    path: "/",
    element: <AppShell />,
    children: [
      { index: true, element: <Navigate to="/auth/login" replace /> },
      ...featureRoutes.map((route) => ({
        path: route.path,
        element: route.element,
      })),
      { path: "*", element: <NotFound /> },
    ],
  },
]);
