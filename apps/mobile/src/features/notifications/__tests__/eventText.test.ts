import type { Notification } from "../api";
import { formatDateTime, notificationText } from "../eventText";

function make(overrides: Partial<Notification>): Notification {
  return {
    id: 1,
    event_type: "thread_reply",
    target_type: "thread",
    target_id: 10,
    target_title: "Final notları",
    actor: { id: 7, full_name: "Ayşe Yılmaz" },
    is_read: false,
    created_at: "2026-12-17T09:05:00Z",
    ...overrides,
  };
}

describe("notificationText", () => {
  const cases: [Partial<Notification>, string][] = [
    [{ event_type: "thread_reply" }, 'Ayşe Yılmaz "Final notları" konunuza yorum yaptı.'],
    [
      { event_type: "group_invitation", target_type: "study_group", target_title: "BLG 335" },
      'Ayşe Yılmaz sizi "BLG 335" çalışma grubuna davet etti.',
    ],
    [
      { event_type: "group_join_request", target_type: "study_group", target_title: "BLG 335" },
      'Ayşe Yılmaz "BLG 335" çalışma grubunuza katılmak istiyor.',
    ],
    [
      { event_type: "group_request_decision", target_type: "study_group", target_title: "BLG 335" },
      '"BLG 335" çalışma grubuna katılma isteğiniz yanıtlandı.',
    ],
    [
      { event_type: "group_request_accepted", target_type: "study_group", target_title: "BLG 335" },
      '"BLG 335" çalışma grubuna katılma isteğiniz kabul edildi.',
    ],
    [
      { event_type: "group_request_rejected", target_type: "study_group", target_title: "BLG 335" },
      '"BLG 335" çalışma grubuna katılma isteğiniz reddedildi.',
    ],
    [
      { event_type: "group_removed", target_type: "study_group", target_title: "BLG 335" },
      '"BLG 335" çalışma grubundan çıkarıldınız.',
    ],
    [
      {
        event_type: "petition_community_created",
        target_type: "community",
        target_title: "Yapay Zekâ Kulübü",
        actor: null,
      },
      'İmzaladığınız dilekçe yeterli imzaya ulaştı: "Yapay Zekâ Kulübü" topluluğu açıldı.',
    ],
    [
      { event_type: "listing_joined", target_type: "listing", target_title: "Halı saha" },
      'Ayşe Yılmaz "Halı saha" ilanınıza katıldı.',
    ],
    [
      { event_type: "listing_left", target_type: "listing", target_title: "Halı saha" },
      'Ayşe Yılmaz "Halı saha" ilanınızdan ayrıldı.',
    ],
    [
      { event_type: "listing_updated", target_type: "listing", target_title: "Halı saha" },
      'Katıldığınız "Halı saha" ilanı güncellendi.',
    ],
    [
      { event_type: "listing_cancelled", target_type: "listing", target_title: "Halı saha" },
      'Katıldığınız "Halı saha" ilanı iptal edildi.',
    ],
    [
      { event_type: "badge_earned", target_type: "badge", target_title: "Merkez Kütüphane", actor: null },
      '"Merkez Kütüphane" rozetini kazandınız.',
    ],
  ];

  test.each(cases)("%o", (overrides, expected) => {
    expect(notificationText(make(overrides))).toBe(expected);
  });

  test.each([
    ["thread", "Konunuz moderatör tarafından kaldırıldı."],
    ["comment", "Yorumunuz moderatör tarafından kaldırıldı."],
    ["answer", "Cevabınız moderatör tarafından kaldırıldı."],
    ["listing", "İlanınız moderatör tarafından kaldırıldı."],
  ] as const)("içerik kaldırma: %s", (targetType, expected) => {
    const n = make({ event_type: "content_removed", target_type: targetType, target_title: null, actor: null });
    expect(notificationText(n)).toBe(expected);
  });

  test("başlık silinmişse (moderasyon) genel ifade kullanılır", () => {
    expect(notificationText(make({ event_type: "thread_reply", target_title: null }))).toBe(
      "Ayşe Yılmaz konunuza yorum yaptı.",
    );
    expect(
      notificationText(make({ event_type: "listing_joined", target_type: "listing", target_title: null })),
    ).toBe("Ayşe Yılmaz ilanınıza katıldı.");
    expect(
      notificationText(make({ event_type: "listing_cancelled", target_type: "listing", target_title: null })),
    ).toBe("Katıldığınız bir ilan iptal edildi.");
    expect(
      notificationText(
        make({ event_type: "group_removed", target_type: "study_group", target_title: null }),
      ),
    ).toBe("Bir çalışma grubundan çıkarıldınız.");
  });

  test("işlemi yapan kişi yoksa 'Bir kullanıcı' yazılır", () => {
    expect(notificationText(make({ event_type: "thread_reply", actor: null }))).toBe(
      'Bir kullanıcı "Final notları" konunuza yorum yaptı.',
    );
  });

  test("bilinmeyen (yeni) bir olay türü genel metinle gösterilir", () => {
    const n = make({ event_type: "something_new" as Notification["event_type"] });
    expect(notificationText(n)).toBe("Yeni bir bildiriminiz var.");
  });
});

test("formatDateTime yerel saati gün.ay.yıl saat:dakika olarak yazar", () => {
  const iso = new Date(2026, 11, 7, 9, 5).toISOString();
  expect(formatDateTime(iso)).toBe("07.12.2026 09:05");
});

test("formatDateTime geçersiz tarihte boş döner", () => {
  expect(formatDateTime("geçersiz")).toBe("");
});
