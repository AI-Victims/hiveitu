import type { FeatureRoute } from "../../app/types";
import { EditEventPage } from "./pages/EditEventPage";
import { EventDetailPage } from "./pages/EventDetailPage";
import { EventsPage } from "./pages/EventsPage";
import { NewEventPage } from "./pages/NewEventPage";

const routes: FeatureRoute[] = [
  {
    path: "events",
    element: <EventsPage />,
    navLabel: "Etkinlikler",
  },
  {
    path: "events/new",
    element: <NewEventPage />,
  },
  {
    path: "events/:eventId",
    element: <EventDetailPage />,
  },
  {
    path: "events/:eventId/edit",
    element: <EditEventPage />,
  },
];

export default routes;
