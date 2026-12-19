import Login from "@mui/icons-material/Login";
import LoginOutlined from "@mui/icons-material/LoginOutlined";
import ManageAccounts from "@mui/icons-material/ManageAccounts";
import ManageAccountsOutlined from "@mui/icons-material/ManageAccountsOutlined";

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
    navIcon: LoginOutlined,
    navIconActive: Login,
    navOrder: 5,
    navAuth: "signedOut",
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
    navIcon: ManageAccountsOutlined,
    navIconActive: ManageAccounts,
    navOrder: 100,
    navAuth: "signedIn",
  },
];

export default routes;
