import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import type { ComponentProps } from "react";

export type QuickAccessIconName = ComponentProps<typeof MaterialCommunityIcons>["name"];

export interface QuickAccessLink {
  label: string;
  icon: QuickAccessIconName;
  pathname:
    | "/"
    | "/courses"
    | "/listings"
    | "/notifications"
    | "/profile"
    | "/profile/badges"
    | "/profile/check-in";
  section?: string;
}

/** Ana bölümler; Dersler bağlantıları bölüm parametresiyle aynı sekmeyi açar. */
export const QUICK_ACCESS_LINKS: readonly QuickAccessLink[] = [
  { label: "Etkinlikler", icon: "calendar-blank-outline", pathname: "/" },
  { label: "Dersler", icon: "school-outline", pathname: "/courses", section: "catalog" },
  { label: "İlanlar", icon: "bullhorn-outline", pathname: "/listings" },
  { label: "Bildirimler", icon: "bell-outline", pathname: "/notifications" },
  { label: "Topluluklar", icon: "forum-outline", pathname: "/courses", section: "communities" },
  {
    label: "Dilekçeler",
    icon: "file-document-outline",
    pathname: "/courses",
    section: "petitions",
  },
  {
    label: "Çalışma Grupları",
    icon: "account-group-outline",
    pathname: "/courses",
    section: "study-groups",
  },
  {
    label: "Slayt Asistanı",
    icon: "creation-outline",
    pathname: "/courses",
    section: "slides",
  },
  { label: "Profil", icon: "account-outline", pathname: "/profile" },
  { label: "Rozetlerim", icon: "medal-outline", pathname: "/profile/badges" },
  { label: "Check-in", icon: "map-marker-check-outline", pathname: "/profile/check-in" },
];

export function handleOf(email: string | undefined): string {
  return email ? `@${email.split("@")[0]}` : "";
}
