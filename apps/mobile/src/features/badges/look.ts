/** Rozetlerin rengi ve simgesi; web'deki `features/badges/look.ts` ile aynı eşleme (#463). */
import type MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import type { ThemePaletteName } from "@hiveitu/tokens";
import type { ComponentProps } from "react";

import type { Badge } from "./api";

type IconName = ComponentProps<typeof MaterialCommunityIcons>["name"];
type Category = NonNullable<Badge["category"]>;

export interface BadgeLook {
  /** Rengin alındığı tema paleti: açık ve koyu tonu, üstündeki yazıyla kontrastı hazırdır. */
  palette: ThemePaletteName;
  icon: IconName;
}

const CATEGORY_LOOK: Record<Category, BadgeLook> = {
  academic: { palette: "civit", icon: "school" },
  library: { palette: "murdum", icon: "bookshelf" },
  dining: { palette: "kiremit", icon: "silverware-fork-knife" },
  sports: { palette: "adacayi", icon: "run" },
  social: { palette: "gulkurusu", icon: "account-group" },
  administration: { palette: "tas", icon: "town-hall" },
  transport: { palette: "kiyi", icon: "bus" },
  research: { palette: "zeytin", icon: "flask" },
};

const ACTIVITY_ICON: Record<number, IconName> = {
  1: "shoe-print",
  5: "walk",
  10: "map-search",
  23: "crown",
};

export function badgeLook(badge: Badge): BadgeLook {
  if (badge.kind === "activity") {
    return { palette: "kehribar", icon: ACTIVITY_ICON[badge.threshold ?? 0] ?? "medal" };
  }
  return badge.category ? CATEGORY_LOOK[badge.category] : { palette: "kehribar", icon: "map-marker" };
}
