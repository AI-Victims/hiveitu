import type { FeatureRoute } from "../../app/types";
import { NewPetitionPage } from "./pages/NewPetitionPage";
import { PetitionDetailPage } from "./pages/PetitionDetailPage";
import { PetitionsPage } from "./pages/PetitionsPage";

const routes: FeatureRoute[] = [
  {
    path: "petitions",
    element: <PetitionsPage />,
    navLabel: "Dilekçeler",
    embed: true,
  },
  {
    path: "petitions/new",
    element: <NewPetitionPage />,
    embed: true,
  },
  {
    path: "petitions/:petitionId",
    element: <PetitionDetailPage />,
    embed: true,
  },
];

export default routes;
