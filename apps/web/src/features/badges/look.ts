/** Rozetlerin rengi ve simgesi; mobildeki `features/badges/look.ts` ile aynı eşleme (#463). */
import AccountBalance from "@mui/icons-material/AccountBalance";
import DirectionsBus from "@mui/icons-material/DirectionsBus";
import DirectionsRun from "@mui/icons-material/DirectionsRun";
import DirectionsWalk from "@mui/icons-material/DirectionsWalk";
import EmojiEvents from "@mui/icons-material/EmojiEvents";
import Flag from "@mui/icons-material/Flag";
import Groups from "@mui/icons-material/Groups";
import LocalLibrary from "@mui/icons-material/LocalLibrary";
import MilitaryTech from "@mui/icons-material/MilitaryTech";
import Place from "@mui/icons-material/Place";
import Restaurant from "@mui/icons-material/Restaurant";
import School from "@mui/icons-material/School";
import Science from "@mui/icons-material/Science";
import TravelExplore from "@mui/icons-material/TravelExplore";
import type { SvgIconComponent } from "@mui/icons-material";
import type { ThemePaletteName } from "@hiveitu/tokens";

import type { Badge } from "./api";

type Category = NonNullable<Badge["category"]>;

export interface BadgeLook {
  /** Rengin alındığı tema paleti: açık ve koyu tonu, üstündeki yazıyla kontrastı hazırdır. */
  palette: ThemePaletteName;
  Icon: SvgIconComponent;
}

const CATEGORY_LOOK: Record<Category, BadgeLook> = {
  academic: { palette: "civit", Icon: School },
  library: { palette: "murdum", Icon: LocalLibrary },
  dining: { palette: "kiremit", Icon: Restaurant },
  sports: { palette: "adacayi", Icon: DirectionsRun },
  social: { palette: "gulkurusu", Icon: Groups },
  administration: { palette: "tas", Icon: AccountBalance },
  transport: { palette: "kiyi", Icon: DirectionsBus },
  research: { palette: "zeytin", Icon: Science },
};

const ACTIVITY_ICON: Record<number, SvgIconComponent> = {
  1: Flag,
  5: DirectionsWalk,
  10: TravelExplore,
  23: EmojiEvents,
};

export function badgeLook(badge: Badge): BadgeLook {
  if (badge.kind === "activity") {
    return {
      palette: "kehribar",
      Icon: ACTIVITY_ICON[badge.threshold ?? 0] ?? MilitaryTech,
    };
  }
  return badge.category
    ? CATEGORY_LOOK[badge.category]
    : { palette: "kehribar", Icon: Place };
}
