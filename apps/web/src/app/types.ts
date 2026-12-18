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
  /** Bu route /embed/* altında shell olmadan da açılsın mı? */
  embed?: boolean;
}
