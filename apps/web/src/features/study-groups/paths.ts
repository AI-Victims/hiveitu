import { useLocation } from "react-router-dom";

export function useIsEmbedMode(): boolean {
  const { pathname } = useLocation();
  return pathname === "/embed" || pathname.startsWith("/embed/");
}

export function useStudyGroupsBasePath(): string {
  return useIsEmbedMode() ? "/embed/study-groups" : "/study-groups";
}

export function studyGroupDetailPath(basePath: string, groupId: number): string {
  return `${basePath}/${groupId}`;
}
