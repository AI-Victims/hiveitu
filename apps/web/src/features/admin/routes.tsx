import type { FeatureRoute } from "../../app/types";
import catalogRoutes from "./catalog/routes";
import clubsRoutes from "./clubs/routes";
import locationsRoutes from "./locations/routes";
import moderationRoutes from "./moderation/routes";
import usersRoutes from "./users/routes";

/** Her yönetim ekranı kendi alt klasöründe; burada yalnızca route dizileri yayılır. */
const routes: FeatureRoute[] = [...moderationRoutes, ...usersRoutes, ...catalogRoutes, ...clubsRoutes, ...locationsRoutes];

export default routes;
