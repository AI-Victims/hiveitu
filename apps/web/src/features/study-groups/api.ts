import type { components } from "@hiveitu/shared";
import {
  type QueryClient,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api } from "../../app/api";
import { isInvitationNotFound, isJoinRequestNotFound, toApiError } from "./errors";

export type StudyGroup = components["schemas"]["GroupOut"];
export type StudyGroupCreate = components["schemas"]["GroupCreate"];
export type StudyGroupVisibility = StudyGroup["visibility"];
export type StudyGroupMyStatus = StudyGroup["my_status"];
export type StudyGroupInvitation = components["schemas"]["GroupInvitationOut"];
export type StudyGroupMember = components["schemas"]["GroupMemberOut"];
export type StudyGroupJoinRequest = components["schemas"]["GroupJoinRequestOut"];
export type StudyGroupMessage = components["schemas"]["GroupMessageOut"];
export type StudyGroupMessagePage = components["schemas"]["GroupMessagePage"];
export type Community = components["schemas"]["CommunityOut"];
export type CommunityMember = components["schemas"]["CommunityMemberOut"];

export type StudyGroupsApi = Pick<typeof api, "GET" | "POST" | "PUT" | "DELETE">;

export const COMMUNITY_MEMBER_SEARCH_LIMIT = 20;
export const COMMUNITY_MEMBER_SEARCH_MIN_LENGTH = 2;

export const studyGroupKeys = {
  all: ["study-groups"] as const,
  communities: ["study-groups", "communities"] as const,
  community: (communityId: number) =>
    ["study-groups", "community-detail", communityId] as const,
  communityMembers: (communityId: number, q: string) =>
    ["study-groups", "community-members", communityId, q] as const,
  mine: ["study-groups", "mine"] as const,
  invitations: ["study-groups", "invitations"] as const,
  byCommunityPrefix: ["study-groups", "by-community"] as const,
  byCommunity: (communityId: number) =>
    ["study-groups", "by-community", communityId] as const,
  detail: (groupId: number) => ["study-groups", "detail", groupId] as const,
  members: (groupId: number) => ["study-groups", "members", groupId] as const,
  joinRequests: (groupId: number) =>
    ["study-groups", "join-requests", groupId] as const,
  messages: (groupId: number) => ["study-groups", "messages", groupId] as const,
};

export async function listMyCommunities(
  client: StudyGroupsApi = api,
  cursor?: string,
) {
  const { data, error, response } = await client.GET("/api/v1/communities/mine", {
    params: { query: { cursor, limit: 50 } },
  });
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function getCommunity(
  client: StudyGroupsApi = api,
  communityId: number,
) {
  const { data, error, response } = await client.GET(
    "/api/v1/communities/{community_id}",
    {
      params: { path: { community_id: communityId } },
    },
  );
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function searchCommunityMembers(
  client: StudyGroupsApi = api,
  communityId: number,
  q: string,
) {
  const { data, error, response } = await client.GET(
    "/api/v1/communities/{community_id}/members",
    {
      params: {
        path: { community_id: communityId },
        query: { q, limit: COMMUNITY_MEMBER_SEARCH_LIMIT },
      },
    },
  );
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function listMyGroups(client: StudyGroupsApi = api, cursor?: string) {
  const { data, error, response } = await client.GET("/api/v1/study-groups/mine", {
    params: { query: { cursor, limit: 20 } },
  });
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function listCommunityGroups(
  client: StudyGroupsApi = api,
  communityId: number,
  cursor?: string,
) {
  const { data, error, response } = await client.GET("/api/v1/study-groups", {
    params: { query: { community_id: communityId, cursor, limit: 20 } },
  });
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function listMyInvitations(
  client: StudyGroupsApi = api,
  cursor?: string,
) {
  const { data, error, response } = await client.GET(
    "/api/v1/study-groups/invitations",
    {
      params: { query: { cursor, limit: 20 } },
    },
  );
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function getGroup(client: StudyGroupsApi = api, groupId: number) {
  const { data, error, response } = await client.GET(
    "/api/v1/study-groups/{group_id}",
    {
      params: { path: { group_id: groupId } },
    },
  );
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function createGroup(
  client: StudyGroupsApi = api,
  body: StudyGroupCreate,
) {
  const { data, error, response } = await client.POST("/api/v1/study-groups", {
    body: {
      community_id: body.community_id,
      name: body.name,
      description: body.description,
      visibility: body.visibility,
    },
  });
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function joinGroup(client: StudyGroupsApi = api, groupId: number) {
  const { data, error, response } = await client.PUT(
    "/api/v1/study-groups/{group_id}/membership",
    {
      params: { path: { group_id: groupId } },
    },
  );
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function leaveGroup(client: StudyGroupsApi = api, groupId: number) {
  const { error, response } = await client.DELETE(
    "/api/v1/study-groups/{group_id}/membership",
    {
      params: { path: { group_id: groupId } },
    },
  );
  if (error !== undefined || !response.ok) throw toApiError(error, response);
}

export async function requestToJoin(
  client: StudyGroupsApi = api,
  groupId: number,
) {
  const { error, response } = await client.POST(
    "/api/v1/study-groups/{group_id}/join-requests",
    {
      params: { path: { group_id: groupId } },
    },
  );
  if (error !== undefined || !response.ok) throw toApiError(error, response);
}

export async function listJoinRequests(
  client: StudyGroupsApi = api,
  groupId: number,
  cursor?: string,
) {
  const { data, error, response } = await client.GET(
    "/api/v1/study-groups/{group_id}/join-requests",
    {
      params: { path: { group_id: groupId }, query: { cursor, limit: 20 } },
    },
  );
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function decideJoinRequest(
  client: StudyGroupsApi = api,
  groupId: number,
  userId: number,
  accept: boolean,
): Promise<{ alreadyDecided: boolean }> {
  const result = accept
    ? await client.POST(
        "/api/v1/study-groups/{group_id}/join-requests/{user_id}/accept",
        { params: { path: { group_id: groupId, user_id: userId } } },
      )
    : await client.POST(
        "/api/v1/study-groups/{group_id}/join-requests/{user_id}/reject",
        { params: { path: { group_id: groupId, user_id: userId } } },
      );
  if (result.error !== undefined || !result.response.ok) {
    const apiError = toApiError(result.error, result.response);
    if (isJoinRequestNotFound(apiError)) {
      return { alreadyDecided: true };
    }
    throw apiError;
  }
  return { alreadyDecided: false };
}

export async function inviteMember(
  client: StudyGroupsApi = api,
  groupId: number,
  userId: number,
) {
  const { error, response } = await client.POST(
    "/api/v1/study-groups/{group_id}/invitations",
    {
      params: { path: { group_id: groupId } },
      body: { user_id: userId },
    },
  );
  if (error !== undefined || !response.ok) throw toApiError(error, response);
}

/**
 * Davete yanıt verir (`accept` veya `decline`).
 * `#135` API notu: eşzamanlı ikinci istek `404 INVITATION_NOT_FOUND` alır;
 * hata fırlatmak yerine `alreadyAnswered: true` döndürerek arayüzün listeleri tazelemesini sağlar.
 */
export async function answerInvitation(
  client: StudyGroupsApi = api,
  groupId: number,
  accept: boolean,
): Promise<{ alreadyAnswered: boolean }> {
  const result = accept
    ? await client.POST("/api/v1/study-groups/{group_id}/invitation/accept", {
        params: { path: { group_id: groupId } },
      })
    : await client.POST("/api/v1/study-groups/{group_id}/invitation/decline", {
        params: { path: { group_id: groupId } },
      });
  if (result.error !== undefined || !result.response.ok) {
    const apiError = toApiError(result.error, result.response);
    if (isInvitationNotFound(apiError)) {
      return { alreadyAnswered: true };
    }
    throw apiError;
  }
  return { alreadyAnswered: false };
}

export async function listMembers(
  client: StudyGroupsApi = api,
  groupId: number,
  cursor?: string,
) {
  const { data, error, response } = await client.GET(
    "/api/v1/study-groups/{group_id}/members",
    {
      params: { path: { group_id: groupId }, query: { cursor, limit: 20 } },
    },
  );
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function removeMember(
  client: StudyGroupsApi = api,
  groupId: number,
  userId: number,
) {
  const { error, response } = await client.DELETE(
    "/api/v1/study-groups/{group_id}/members/{user_id}",
    {
      params: { path: { group_id: groupId, user_id: userId } },
    },
  );
  if (error !== undefined || !response.ok) throw toApiError(error, response);
}

export async function transferOwnership(
  client: StudyGroupsApi = api,
  groupId: number,
  userId: number,
) {
  const { data, error, response } = await client.PUT(
    "/api/v1/study-groups/{group_id}/owner",
    {
      params: { path: { group_id: groupId } },
      body: { user_id: userId },
    },
  );
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function listMessages(
  client: StudyGroupsApi = api,
  groupId: number,
  params?: { since?: string; cursor?: string; limit?: number },
) {
  const { data, error, response } = await client.GET(
    "/api/v1/study-groups/{group_id}/messages",
    {
      params: {
        path: { group_id: groupId },
        query: {
          since: params?.since,
          cursor: params?.cursor,
          limit: params?.limit ?? 30,
        },
      },
    },
  );
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function postMessage(
  client: StudyGroupsApi = api,
  groupId: number,
  body: string,
) {
  const { data, error, response } = await client.POST(
    "/api/v1/study-groups/{group_id}/messages",
    {
      params: { path: { group_id: groupId } },
      body: { body },
    },
  );
  if (data === undefined) throw toApiError(error, response);
  return data;
}

export async function invalidateStudyGroupMembershipQueries(
  queryClient: QueryClient,
  groupId?: number,
) {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: studyGroupKeys.mine }),
    queryClient.invalidateQueries({ queryKey: studyGroupKeys.invitations }),
    queryClient.invalidateQueries({ queryKey: studyGroupKeys.byCommunityPrefix }),
    ...(groupId !== undefined
      ? [
          queryClient.invalidateQueries({ queryKey: studyGroupKeys.detail(groupId) }),
          queryClient.invalidateQueries({ queryKey: studyGroupKeys.members(groupId) }),
          queryClient.invalidateQueries({
            queryKey: studyGroupKeys.joinRequests(groupId),
          }),
        ]
      : []),
  ]);
}

export function useMyCommunities(client: StudyGroupsApi = api, enabled = true) {
  return useInfiniteQuery({
    queryKey: studyGroupKeys.communities,
    initialPageParam: undefined as string | undefined,
    enabled,
    queryFn: ({ pageParam }) => listMyCommunities(client, pageParam),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useCommunity(
  communityId: number | null,
  client: StudyGroupsApi = api,
) {
  return useQuery({
    queryKey: studyGroupKeys.community(communityId ?? 0),
    enabled: communityId !== null && communityId > 0,
    queryFn: () => getCommunity(client, communityId as number),
  });
}

export function useCommunityMemberSearch(
  communityId: number,
  q: string,
  client: StudyGroupsApi = api,
) {
  return useQuery({
    queryKey: studyGroupKeys.communityMembers(communityId, q),
    enabled: q.length >= COMMUNITY_MEMBER_SEARCH_MIN_LENGTH,
    queryFn: () => searchCommunityMembers(client, communityId, q),
  });
}

export function useMyGroups(client: StudyGroupsApi = api, enabled = true) {
  return useInfiniteQuery({
    queryKey: studyGroupKeys.mine,
    initialPageParam: undefined as string | undefined,
    enabled,
    queryFn: ({ pageParam }) => listMyGroups(client, pageParam),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useCommunityGroups(
  communityId: number | null,
  client: StudyGroupsApi = api,
) {
  return useInfiniteQuery({
    queryKey: studyGroupKeys.byCommunity(communityId ?? 0),
    initialPageParam: undefined as string | undefined,
    enabled: communityId !== null && communityId > 0,
    queryFn: ({ pageParam }) =>
      listCommunityGroups(client, communityId as number, pageParam),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useMyInvitations(client: StudyGroupsApi = api, enabled = true) {
  return useInfiniteQuery({
    queryKey: studyGroupKeys.invitations,
    initialPageParam: undefined as string | undefined,
    enabled,
    queryFn: ({ pageParam }) => listMyInvitations(client, pageParam),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useGroup(groupId: number, client: StudyGroupsApi = api) {
  return useQuery({
    queryKey: studyGroupKeys.detail(groupId),
    enabled: Number.isInteger(groupId) && groupId > 0,
    queryFn: () => getGroup(client, groupId),
  });
}

export function useMembers(
  groupId: number,
  enabled: boolean,
  client: StudyGroupsApi = api,
) {
  return useInfiniteQuery({
    queryKey: studyGroupKeys.members(groupId),
    initialPageParam: undefined as string | undefined,
    enabled: enabled && Number.isInteger(groupId) && groupId > 0,
    queryFn: ({ pageParam }) => listMembers(client, groupId, pageParam),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useJoinRequests(
  groupId: number,
  enabled: boolean,
  client: StudyGroupsApi = api,
) {
  return useInfiniteQuery({
    queryKey: studyGroupKeys.joinRequests(groupId),
    initialPageParam: undefined as string | undefined,
    enabled: enabled && Number.isInteger(groupId) && groupId > 0,
    queryFn: ({ pageParam }) => listJoinRequests(client, groupId, pageParam),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useCreateGroup(client: StudyGroupsApi = api) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: StudyGroupCreate) => createGroup(client, body),
    onSuccess: (created) =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: studyGroupKeys.mine }),
        queryClient.invalidateQueries({
          queryKey: studyGroupKeys.byCommunity(created.community_id),
        }),
      ]),
  });
}

export function useJoinGroup(client: StudyGroupsApi = api) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (groupId: number) => joinGroup(client, groupId),
    onSuccess: (group) =>
      invalidateStudyGroupMembershipQueries(queryClient, group.id),
  });
}

export function useLeaveGroup(client: StudyGroupsApi = api) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (groupId: number) => leaveGroup(client, groupId),
    onSuccess: (_, groupId) =>
      invalidateStudyGroupMembershipQueries(queryClient, groupId),
  });
}

export function useRequestToJoin(client: StudyGroupsApi = api) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (groupId: number) => requestToJoin(client, groupId),
    onSuccess: (_, groupId) =>
      invalidateStudyGroupMembershipQueries(queryClient, groupId),
  });
}

export function useDecideJoinRequest(
  groupId: number,
  client: StudyGroupsApi = api,
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ userId, accept }: { userId: number; accept: boolean }) =>
      decideJoinRequest(client, groupId, userId, accept),
    onSuccess: () => invalidateStudyGroupMembershipQueries(queryClient, groupId),
  });
}

export function useInviteMember(groupId: number, client: StudyGroupsApi = api) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: number) => inviteMember(client, groupId, userId),
    onSuccess: () => invalidateStudyGroupMembershipQueries(queryClient, groupId),
  });
}

export function useAnswerInvitation(client: StudyGroupsApi = api) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ groupId, accept }: { groupId: number; accept: boolean }) =>
      answerInvitation(client, groupId, accept),
    onSuccess: (_, { groupId }) =>
      invalidateStudyGroupMembershipQueries(queryClient, groupId),
  });
}

export function useRemoveMember(groupId: number, client: StudyGroupsApi = api) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: number) => removeMember(client, groupId, userId),
    onSuccess: () => invalidateStudyGroupMembershipQueries(queryClient, groupId),
  });
}

export function useTransferOwnership(
  groupId: number,
  client: StudyGroupsApi = api,
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: number) => transferOwnership(client, groupId, userId),
    onSuccess: () => invalidateStudyGroupMembershipQueries(queryClient, groupId),
  });
}

export function usePostMessage(groupId: number, client: StudyGroupsApi = api) {
  return useMutation({
    mutationFn: (body: string) => postMessage(client, groupId, body),
  });
}
