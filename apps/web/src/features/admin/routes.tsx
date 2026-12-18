import type { FeatureRoute } from "../../app/types";
import moderationRoutes from "./moderation/routes";
import usersRoutes from "./users/routes";

/** Her yönetim ekranı kendi alt klasöründe; burada yalnızca route dizileri yayılır. */
const routes: FeatureRoute[] = [...moderationRoutes, ...usersRoutes];

export default routes;
