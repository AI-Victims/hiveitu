import type { FeatureRoute } from "../../app/types";
import { LoginPage } from "./pages/LoginPage";

const routes: FeatureRoute[] = [
  {
    path: "auth/login",
    element: <LoginPage />,
    navLabel: "Giriş",
  },
];

export default routes;
