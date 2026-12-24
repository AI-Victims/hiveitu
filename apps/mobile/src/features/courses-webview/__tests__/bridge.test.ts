import { parseBridgeMessage } from "../bridge";

const WEB = "http://192.168.1.10:5173";
const PAGE = `${WEB}/embed/petitions/5`;
const message = (value: unknown) => ({ data: JSON.stringify(value), url: PAGE });

test("web'in PDF isteğini okur (#452)", () => {
  expect(parseBridgeMessage(WEB, message({ type: "petition-pdf", petitionId: 5 }))).toEqual({
    type: "petition-pdf",
    petitionId: 5,
  });
});

test.each([WEB, `${WEB}/`])("Android yalnızca kökeni bildirir (%s): istek okunur (#493)", (url) => {
  const data = JSON.stringify({ type: "petition-pdf", petitionId: 5 });
  expect(parseBridgeMessage(WEB, { data, url })).toEqual({ type: "petition-pdf", petitionId: 5 });
});

test.each([
  ["yabancı köken", "https://evil.example/embed/petitions/5"],
  ["yabancı kökenin yalnız kendisi", "https://evil.example"],
  ["farklı port", "http://192.168.1.10:8000"],
  ["kökeni olmayan sayfa", "null"],
  ["embed dışı sayfa", `${WEB}/petitions/5`],
  ["bozuk adres", "adres değil"],
])("%s: mesaj yok sayılır", (_name, url) => {
  const data = JSON.stringify({ type: "petition-pdf", petitionId: 5 });
  expect(parseBridgeMessage(WEB, { data, url })).toBeNull();
});

test.each([
  ["bilinmeyen tür", { type: "baska", petitionId: 5 }],
  ["numara yok", { type: "petition-pdf" }],
  ["metin numara", { type: "petition-pdf", petitionId: "5" }],
  ["sıfır", { type: "petition-pdf", petitionId: 0 }],
  ["negatif", { type: "petition-pdf", petitionId: -1 }],
  ["kesirli", { type: "petition-pdf", petitionId: 1.5 }],
  ["null", null],
])("%s: mesaj yok sayılır", (_name, value) => {
  expect(parseBridgeMessage(WEB, message(value))).toBeNull();
});

test("JSON olmayan mesaj yok sayılır", () => {
  expect(parseBridgeMessage(WEB, { data: "merhaba", url: PAGE })).toBeNull();
});
