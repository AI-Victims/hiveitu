/* @vitest-environment jsdom */
/** #457: internet yokken işlemler beklemeye alınmaz; kullanıcı hatayı hemen görür. */
import { onlineManager, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const send = vi.fn();
const load = vi.fn();

function Action() {
  const queryClient = useQueryClient();
  const list = useQuery({ queryKey: ["liste"], queryFn: load });
  const action = useMutation({
    mutationFn: send,
    // Dilekçe imzalama gibi: sonuç ne olursa olsun liste yenilenir ve yenileme beklenir.
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["liste"] }),
  });
  return (
    <>
      <p>{list.data as string}</p>
      <button disabled={action.isPending} onClick={() => action.mutate(undefined)}>
        Gönder
      </button>
      {action.error && <p role="alert">{action.error.message}</p>}
    </>
  );
}

async function pressOffline() {
  // Her test kendi QueryClient'ıyla başlasın; önceki testin işlemi ve önbelleği karışmasın.
  vi.resetModules();
  const { AppProviders } = await import("./providers");
  load.mockResolvedValue("Liste hazır");
  send.mockRejectedValue(new TypeError("Failed to fetch"));
  render(
    <AppProviders>
      <Action />
    </AppProviders>,
  );
  await screen.findByText("Liste hazır");
  act(() => onlineManager.setOnline(false));
  fireEvent.click(screen.getByRole("button", { name: "Gönder" }));
}

const button = () => screen.getByRole<HTMLButtonElement>("button", { name: "Gönder" });

describe("AppProviders: çevrimdışı işlemler", () => {
  afterEach(() => {
    cleanup();
    onlineManager.setOnline(true);
    vi.resetAllMocks();
  });

  it("hatayı hemen gösterir ve düğme yeniden kullanılabilir", async () => {
    await pressOffline();

    expect((await screen.findByRole("alert")).textContent).toBe("Failed to fetch");
    await waitFor(() => expect(button().disabled).toBe(false));
  });

  it("bağlantı gelince işlemi kendiliğinden göndermez", async () => {
    await pressOffline();
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 50));
    });
    const sentWhileOffline = send.mock.calls.length;

    act(() => onlineManager.setOnline(true));

    // Okuma sürer (liste yenilenir), yazma tekrarlanmaz.
    await waitFor(() => expect(load.mock.calls.length).toBeGreaterThan(1));
    expect(send).toHaveBeenCalledTimes(sentWhileOffline);
  });
});
