import type { FeatureRoute } from "../../app/types";
import { NewPetitionPage } from "./pages/NewPetitionPage";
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
];

export default routes;
