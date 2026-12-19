import type { SvgIconProps } from "@mui/material";
import type { ComponentType, ReactElement } from "react";

export interface FeatureRoute {
  path: string;
  element: ReactElement;
  navLabel?: string;
  /**
   * Menü öğesinde etiketin yanında çizilecek bileşen (ör. okunmamış sayısı rozeti).
   * Verisini kendisi çeker; gösterecek bir şey yoksa `null` döndürmelidir.
   * Ekran okuyucu için anlamlı bir metin de içermelidir (ör. "3 okunmamış").
   */
  navBadge?: ComponentType;
  /** Menü ikonu (çizgi). Seçiliyken `navIconActive` (dolu) çizilir (#363). */
  navIcon?: ComponentType<SvgIconProps>;
  navIconActive?: ComponentType<SvgIconProps>;
  /** Menüdeki sıra; küçük olan önce gelir. Verilmezse sona eklenir. */
  navOrder?: number;
  /** Dar ekranda (telefon tarayıcısı) alt sekme çubuğunda da gösterilsin mi? */
  navTab?: boolean;
  /** Yalnızca girişliyken (`signedIn`) ya da yalnızca oturumsuzken (`signedOut`) göster. */
  navAuth?: "signedIn" | "signedOut";
  /** Verilirse yalnızca bu rollerden birine sahip kullanıcıya gösterilir (ör. yönetim ekranları). */
  navRoles?: readonly string[];
  /** Bu route /embed/* altında shell olmadan da açılsın mı? */
  embed?: boolean;
}
