import type { ReactElement } from "react";

export interface FeatureRoute {
  path: string;
  element: ReactElement;
  navLabel?: string;
  /** Bu route /embed/* altında shell olmadan da açılsın mı? */
  embed?: boolean;
}
