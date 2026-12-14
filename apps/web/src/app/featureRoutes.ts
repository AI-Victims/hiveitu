import type { FeatureRoute } from "./types";

/**
 * Her `features/<feature>/routes.tsx` dosyası kendi route dizisini dışa aktarır.
 * Yeni ekran eklemek için merkezi router'a dokunmak gerekmez.
 */
const modules = import.meta.glob<{ default: FeatureRoute[] }>("../features/*/routes.tsx", {
  eager: true,
});

export const featureRoutes: FeatureRoute[] = Object.values(modules).flatMap(
  (module) => module.default,
);

/** Embed modunda açılacak feature route'ları; router /embed altına otomatik ekler. */
export function embedRoutes(routes: FeatureRoute[]): FeatureRoute[] {
  return routes.filter((route) => route.embed);
}
