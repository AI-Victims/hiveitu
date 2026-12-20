import type { FeatureRoute } from "../types";

export type NavItem = FeatureRoute & { navLabel: string };

/** Menüdeki öğeler: etiketi olanlar, `navOrder`'a göre sıralı (#363). */
export function navItemsOf(routes: FeatureRoute[]): NavItem[] {
  return routes
    .filter((route): route is NavItem => Boolean(route.navLabel))
    .map((route, index) => ({ route, index }))
    .sort(
      (a, b) =>
        (a.route.navOrder ?? Number.MAX_SAFE_INTEGER) - (b.route.navOrder ?? Number.MAX_SAFE_INTEGER) ||
        a.index - b.index,
    )
    .map(({ route }) => route);
}

/**
 * Oturum durumuna ve rollere uyan öğeler: "Giriş" yalnızca oturumsuzken, yönetim ekranları
 * yalnızca yetkili rollere. Sayfaların kendi yetki kontrolü ayrıca sürer; bu yalnızca menüdür.
 */
export function visibleFor(
  items: NavItem[],
  signedIn: boolean,
  roles: readonly string[] = [],
): NavItem[] {
  return items.filter(
    (item) =>
      (!item.navAuth || (item.navAuth === "signedIn" ? signedIn : !signedIn)) &&
      (!item.navRoles || item.navRoles.some((role) => roles.includes(role))),
  );
}

/** Adres bu menü öğesinin sayfasında ya da alt sayfasında mı? */
export function isActivePath(pathname: string, path: string): boolean {
  const target = `/${path}`;
  return pathname === target || pathname.startsWith(`${target}/`);
}

/** "+" (Oluştur) menüsündeki eylemler. */
export const COMPOSE_ACTIONS = [
  { label: "İlan ver", to: "/listings/new" },
  { label: "Etkinlik oluştur", to: "/events/new" },
  { label: "Dilekçe yaz", to: "/petitions/new" },
] as const;
