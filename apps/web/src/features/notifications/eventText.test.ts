import { describe, expect, it } from "vitest";

import type { Notification } from "./api";
import { notificationTarget, notificationText } from "./eventText";

function make(overrides: Partial<Notification>): Notification {
  return {
    id: 1,
    event_type: "thread_reply",
    target_type: "thread",
    target_id: 7,
    target_title: "Ödev 3",
    actor: { id: 2, full_name: "Ahmet Yılmaz" },
    is_read: false,
    created_at: "2026-12-18T10:00:00Z",
    ...overrides,
  };
}

describe("notificationText", () => {
  it("aktörü ve başlığı kullanır", () => {
    expect(notificationText(make({}))).toBe('Ahmet Yılmaz "Ödev 3" konunuza yorum yaptı.');
  });

  it("başlık silindiyse genel ifadeye, aktör yoksa 'Bir kullanıcı'ya düşer", () => {
    expect(notificationText(make({ target_title: null, actor: null }))).toBe(
      "Bir kullanıcı konunuza yorum yaptı.",
    );
  });

  it("kaldırılan içerikte hedef türüne göre özne seçer", () => {
    expect(
      notificationText(make({ event_type: "content_removed", target_type: "comment", actor: null })),
    ).toBe("Yorumunuz moderatör tarafından kaldırıldı.");
  });

  it("rozet bildirimini yazar", () => {
    expect(
      notificationText(
        make({ event_type: "badge_earned", target_type: "badge", target_title: "Kütüphane" }),
      ),
    ).toBe('"Kütüphane" rozetini kazandınız.');
  });
});

describe("notificationTarget", () => {
  it("hedef türünü web adresine çevirir", () => {
    expect(
      notificationTarget(make({ event_type: "listing_joined", target_type: "listing", target_id: 5 })),
    ).toEqual({ kind: "path", to: "/listings/5" });
    expect(
      notificationTarget(
        make({ event_type: "group_invitation", target_type: "study_group", target_id: 9 }),
      ),
    ).toEqual({ kind: "path", to: "/study-groups/9" });
    expect(
      notificationTarget(
        make({ event_type: "petition_community_created", target_type: "community", target_id: 3 }),
      ),
    ).toEqual({ kind: "path", to: "/communities/3" });
    expect(notificationTarget(make({ event_type: "badge_earned", target_type: "badge" }))).toEqual({
      kind: "path",
      to: "/profile",
    });
  });

  it("konu için topluluk kimliğinin sorulmasını ister", () => {
    expect(notificationTarget(make({}))).toEqual({ kind: "thread", threadId: 7 });
  });

  it("kaldırılan içerik ve gruptan çıkarılma için hedef vermez", () => {
    expect(notificationTarget(make({ event_type: "content_removed", target_type: "thread" }))).toBe(
      null,
    );
    expect(
      notificationTarget(make({ event_type: "group_removed", target_type: "study_group" })),
    ).toBe(null);
  });
});
