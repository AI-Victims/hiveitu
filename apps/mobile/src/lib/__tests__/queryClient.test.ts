import { focusManager } from "@tanstack/react-query";
import { AppState, type AppStateStatus, type NativeEventSubscription } from "react-native";

import { connectAppFocus, createQueryClient } from "../queryClient";

test("sorgular bir kez yeniden denenir, kısa süre taze kalır", () => {
  const defaults = createQueryClient().getDefaultOptions();
  expect(defaults.queries?.retry).toBe(1);
  expect(defaults.queries?.staleTime).toBe(30_000);
});

test("değişiklik istekleri (mutation) yeniden denenmez", () => {
  expect(createQueryClient().getDefaultOptions().mutations?.retry).toBe(0);
});

test("her çağrı ayrı bir istemci döner (testler önbellek paylaşmaz)", () => {
  expect(createQueryClient()).not.toBe(createQueryClient());
});

describe("uygulama ön plan durumu (ADR-0009 §2.3)", () => {
  type Handler = (state: AppStateStatus) => void;
  let handlers: Set<Handler>;
  let removed: number;

  beforeEach(() => {
    handlers = new Set();
    removed = 0;
    // jest-expo'da `addEventListener` zaten bir `jest.fn`; önceki testlerin çağrıları sayılmasın.
    const spy = jest.spyOn(AppState, "addEventListener");
    spy.mockClear();
    spy.mockImplementation((type, handler) => {
      expect(type).toBe("change");
      handlers.add(handler as Handler);
      return {
        remove: () => {
          removed += 1;
          handlers.delete(handler as Handler);
        },
      } as NativeEventSubscription;
    });
  });

  afterEach(() => {
    focusManager.setFocused(undefined);
    jest.restoreAllMocks();
  });

  function emit(state: AppStateStatus) {
    for (const handler of [...handlers]) handler(state);
  }

  test("arka plana geçince sorgular odak dışı, öne gelince odakta sayılır", () => {
    createQueryClient();
    expect(handlers.size).toBe(1);

    emit("background");
    expect(focusManager.isFocused()).toBe(false);

    emit("active");
    expect(focusManager.isFocused()).toBe(true);

    emit("inactive");
    expect(focusManager.isFocused()).toBe(false);
  });

  test("öne gelince odak dinleyicileri bilgilendirilir (eskimiş sorgular yenilenir)", () => {
    createQueryClient();
    const listener = jest.fn();
    const unsubscribe = focusManager.subscribe(listener);
    emit("background");
    emit("active");
    unsubscribe();

    expect(listener).toHaveBeenLastCalledWith(true);
  });

  test("birden çok kez kurulsa da tek AppState aboneliği kalır", () => {
    createQueryClient();
    createQueryClient();

    expect(handlers.size).toBe(1);
    expect(removed).toBe(1);
  });

  test("web'de AppState'e bağlanmaz", () => {
    connectAppFocus("web");

    expect(AppState.addEventListener).not.toHaveBeenCalled();
  });
});
