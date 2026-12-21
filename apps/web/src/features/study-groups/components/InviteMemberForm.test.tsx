/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import type { ComponentProps } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  createMockStudyGroupsClient,
  errorResponse,
  makeCommunityMember,
  okResponse,
} from "../testData";
import { InviteMemberForm } from "./InviteMemberForm";

const MEMBERS_PATH = "/api/v1/communities/{community_id}/members";
const DEBOUNCE_MS = 300;

type FormProps = ComponentProps<typeof InviteMemberForm>;

function renderForm(overrides: Partial<FormProps> = {}) {
  const mock = createMockStudyGroupsClient();
  mock.GET.mockResolvedValue(okResponse({ items: [], next_cursor: null }));
  const onInvite = vi.fn<FormProps["onInvite"]>().mockResolvedValue(true);
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={queryClient}>
      <InviteMemberForm
        client={mock.client}
        communityId={7}
        ownerId={100}
        memberIds={new Set([100, 200])}
        onInvite={onInvite}
        isInviting={false}
        {...overrides}
      />
    </QueryClientProvider>,
  );
  return { ...mock, onInvite: overrides.onInvite ?? onInvite };
}

const searchBox = () =>
  screen.getByRole<HTMLInputElement>("combobox", { name: "Topluluk üyesi ara" });
const inviteButton = () =>
  screen.getByRole<HTMLButtonElement>("button", { name: "Davet et" });

/** `index` sırasındaki öneri; yoksa test burada düşer. */
function optionAt(index: number): HTMLElement {
  const option = screen.getAllByRole("option")[index];
  if (!option) throw new Error(`Öneri yok: ${index}`);
  return option;
}

function type(text: string) {
  fireEvent.change(searchBox(), { target: { value: text } });
}

async function wait(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

async function search(text: string) {
  type(text);
  await wait(DEBOUNCE_MS);
  await wait(0);
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("InviteMemberForm", () => {
  it("asks for a name instead of a user ID", () => {
    renderForm();

    expect(searchBox()).toBeTruthy();
    expect(screen.queryByLabelText("Kullanıcı ID")).toBeNull();
    expect(screen.queryByRole("spinbutton")).toBeNull();
    expect(inviteButton().disabled).toBe(true);
  });

  it("searches the group's community with the trimmed name", async () => {
    const { GET } = renderForm();

    await search("  Ali   Veli ");

    expect(GET).toHaveBeenCalledTimes(1);
    expect(GET).toHaveBeenCalledWith(MEMBERS_PATH, {
      params: { path: { community_id: 7 }, query: { q: "Ali Veli", limit: 20 } },
    });
  });

  it("does not search below two letters", async () => {
    const { GET } = renderForm();

    await search(" a ");

    expect(GET).not.toHaveBeenCalled();
    expect(screen.getByText("En az 2 harf yazın.")).toBeTruthy();
    expect(
      screen.queryByText("Bu adla bir topluluk üyesi bulunamadı."),
    ).toBeNull();
  });

  it("sends a single request while typing quickly", async () => {
    const { GET } = renderForm();

    type("al");
    await wait(100);
    type("ali");
    await wait(100);
    await search("ali v");

    expect(GET).toHaveBeenCalledTimes(1);
    expect(GET.mock.calls[0]?.[1].params.query.q).toBe("ali v");
  });

  it("invites the selected person, clears the box and marks them as invited", async () => {
    const { GET, onInvite } = renderForm();
    // Aynı adlı iki kişi: seçilenin kimliği gitmeli.
    GET.mockResolvedValue(
      okResponse({
        items: [
          makeCommunityMember(301, "Işıl Ak"),
          makeCommunityMember(302, "Işıl Ak"),
        ],
        next_cursor: null,
      }),
    );

    // Sunucu `ı`/`i` eşler; istemci sonuçları yeniden süzmemeli.
    await search("isil");
    fireEvent.click(optionAt(1));
    expect(searchBox().value).toBe("Işıl Ak");

    // Seçilen ad kutuya yazılınca yeni arama yapılmaz.
    await wait(DEBOUNCE_MS * 2);
    expect(GET).toHaveBeenCalledTimes(1);

    fireEvent.click(inviteButton());
    await waitFor(() => expect(searchBox().value).toBe(""));
    expect(onInvite).toHaveBeenCalledTimes(1);
    expect(onInvite).toHaveBeenCalledWith(302);
    expect(inviteButton().disabled).toBe(true);

    await search("isil");
    const [first, second] = [optionAt(0), optionAt(1)];
    expect(first.getAttribute("aria-disabled")).toBe("false");
    expect(second.getAttribute("aria-disabled")).toBe("true");
    expect(within(second).getByText("Davet edildi")).toBeTruthy();
  });

  it("drops the selection when the text is edited", async () => {
    const { GET } = renderForm();
    GET.mockResolvedValue(
      okResponse({ items: [makeCommunityMember(301, "Ali Veli")], next_cursor: null }),
    );

    await search("ali");
    fireEvent.click(screen.getByRole("option", { name: "Ali Veli" }));
    expect(inviteButton().disabled).toBe(false);

    type("Ali Vel");
    expect(searchBox().value).toBe("Ali Vel");
    expect(inviteButton().disabled).toBe(true);
  });

  it("clears the selected person with the clear button", async () => {
    const { GET } = renderForm();
    GET.mockResolvedValue(
      okResponse({ items: [makeCommunityMember(301, "Ali Veli")], next_cursor: null }),
    );

    await search("ali");
    fireEvent.click(screen.getByRole("option", { name: "Ali Veli" }));
    fireEvent.click(screen.getByLabelText("Temizle"));
    expect(searchBox().value).toBe("");
    expect(inviteButton().disabled).toBe(true);
  });

  it("keeps the selection when the invitation fails", async () => {
    const onInvite = vi.fn<FormProps["onInvite"]>().mockResolvedValue(false);
    const { GET } = renderForm({
      onInvite,
      feedback: { severity: "error", message: "Kullanıcı zaten grubun üyesi." },
    });
    GET.mockResolvedValue(
      okResponse({ items: [makeCommunityMember(301, "Ali Veli")], next_cursor: null }),
    );

    await search("ali");
    fireEvent.click(screen.getByRole("option", { name: "Ali Veli" }));
    fireEvent.click(inviteButton());
    await wait(0);

    expect(onInvite).toHaveBeenCalledWith(301);
    expect(screen.getByText("Kullanıcı zaten grubun üyesi.")).toBeTruthy();
    expect(searchBox().value).toBe("Ali Veli");
    expect(inviteButton().disabled).toBe(false);
  });

  it("shows the owner and group members with the reason but does not let them be picked", async () => {
    const { GET, onInvite } = renderForm();
    GET.mockResolvedValue(
      okResponse({
        items: [
          makeCommunityMember(100, "Ayşe Yılmaz"),
          makeCommunityMember(200, "Zeynep Yılmaz"),
          makeCommunityMember(301, "Ali Yılmaz"),
        ],
        next_cursor: null,
      }),
    );

    await search("yılmaz");
    const [self, member, other] = [optionAt(0), optionAt(1), optionAt(2)];
    expect(within(self).getByText("Siz")).toBeTruthy();
    expect(self.getAttribute("aria-disabled")).toBe("true");
    expect(within(member).getByText("Zaten üye")).toBeTruthy();
    expect(member.getAttribute("aria-disabled")).toBe("true");
    expect(other.getAttribute("aria-disabled")).toBe("false");

    fireEvent.click(member);
    expect(inviteButton().disabled).toBe(true);
    expect(onInvite).not.toHaveBeenCalled();
  });

  it("shows loading, then the empty result text", async () => {
    const { GET } = renderForm();
    let resolve: (value: unknown) => void = () => undefined;
    GET.mockReturnValue(new Promise((r) => (resolve = r)));

    type("yok");
    expect(screen.getByText("Üyeler aranıyor…")).toBeTruthy();
    await wait(DEBOUNCE_MS);
    expect(screen.getByText("Üyeler aranıyor…")).toBeTruthy();

    resolve(okResponse({ items: [], next_cursor: null }));
    expect(
      await screen.findByText("Bu adla bir topluluk üyesi bulunamadı."),
    ).toBeTruthy();
    expect(screen.queryByText("Üyeler aranıyor…")).toBeNull();
  });

  it("shows the search error instead of the empty result text", async () => {
    const { GET } = renderForm();
    GET.mockResolvedValue(errorResponse(403, "COMMUNITY_MEMBERS_ONLY", "raw"));

    await search("ali");

    expect(
      await screen.findByText("Bu içeriği görmek için topluluğa katılın."),
    ).toBeTruthy();
    expect(
      screen.queryByText("Bu adla bir topluluk üyesi bulunamadı."),
    ).toBeNull();
  });

  it("asks for a more specific name when there are more results", async () => {
    const { GET } = renderForm();
    GET.mockResolvedValue(
      okResponse({ items: [makeCommunityMember(301, "Ali Veli")], next_cursor: "c1" }),
    );

    await search("ali");

    expect(
      await screen.findByText(
        "İlk 20 sonuç gösteriliyor. Adı daha ayrıntılı yazın.",
      ),
    ).toBeTruthy();
  });
});
