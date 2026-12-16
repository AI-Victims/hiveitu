import type { FeatureRoute } from "../../app/types";
import { AccountPage } from "./pages/AccountPage";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { VerifyEmailPage } from "./pages/VerifyEmailPage";

const routes: FeatureRoute[] = [
  {
    path: "auth/login",
    element: <LoginPage />,
    navLabel: "Giriş",
  },
  {
    path: "auth/register",
    element: <RegisterPage />,
  },
  {
    path: "verify-email",
    element: <VerifyEmailPage />,
  },
  {
    path: "auth/verify-email",
    element: <VerifyEmailPage />,
  },
  {
    path: "auth/account",
    element: <AccountPage />,
    navLabel: "Hesabım",
  },
];

export default routes;
