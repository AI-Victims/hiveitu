import { useLocation } from "react-router-dom";

export function parseId(value: string | undefined): number | null {
  if (!value || !/^[1-9]\d*$/.test(value)) return null;
  const id = Number(value);
  return Number.isSafeInteger(id) ? id : null;
}

export function useEmbedPrefix(): string {
  const { pathname } = useLocation();
  return pathname === "/embed" || pathname.startsWith("/embed/") ? "/embed" : "";
}

export const wrapText = { overflowWrap: "anywhere", wordBreak: "break-word" } as const;

export function communityPath(prefix: string, communityId: number): string {
  return `${prefix}/communities/${communityId}`;
}

export function threadPath(prefix: string, communityId: number, threadId: number): string {
  return `${prefix}/communities/${communityId}/threads/${threadId}`;
}

export function courseCommunityPath(prefix: string, courseId: number): string {
  return `${prefix}/courses/${courseId}/community`;
}

export function slidesCoursePath(prefix: string, courseId: number): string {
  return `${prefix}/slides/courses/${courseId}`;
}

export function studyGroupsPath(prefix: string, communityId: number): string {
  return `${prefix}/study-groups?communityId=${communityId}`;
}
