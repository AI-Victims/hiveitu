import Campaign from "@mui/icons-material/Campaign";
import CampaignOutlined from "@mui/icons-material/CampaignOutlined";

import type { FeatureRoute } from "../../app/types";
import { EditListingPage } from "./pages/EditListingPage";
import { ListingDetailPage } from "./pages/ListingDetailPage";
import { ListingsPage } from "./pages/ListingsPage";
import { NewListingPage } from "./pages/NewListingPage";

const routes: FeatureRoute[] = [
  {
    path: "listings",
    element: <ListingsPage />,
    navLabel: "İlanlar",
    navIcon: CampaignOutlined,
    navIconActive: Campaign,
    navOrder: 30,
    navTab: true,
  },
  {
    path: "listings/new",
    element: <NewListingPage />,
  },
  {
    path: "listings/:listingId",
    element: <ListingDetailPage />,
  },
  {
    path: "listings/:listingId/edit",
    element: <EditListingPage />,
  },
];

export default routes;
