/* @vitest-environment jsdom */
/** #422 eki: kartlarda içeriğin sahibi. */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { queueItem, uncheckedItem } from "../testUtils";
import { QueueItemCard } from "./QueueItemCard";
import { UncheckedItemCard } from "./UncheckedItemCard";

afterEach(cleanup);

type Author = ReturnType<typeof queueItem>["author"];

const cards: [string, (author: Author) => void][] = [
  [
    "queue card",
    (author) =>
      render(
        <QueueItemCard item={queueItem({ author })} busy={false} selected={false} onSelect={vi.fn()} onRemove={vi.fn()} onDismiss={vi.fn()} onCommunity={vi.fn()} />,
      ),
  ],
  [
    "unchecked card",
    (author) => render(<UncheckedItemCard item={uncheckedItem({ author })} busy={false} onQueue={vi.fn()} />),
  ],
];

describe.each(cards)("author on the %s", (_, show) => {
  it("shows the name and the email", () => {
    show({ id: 21, full_name: "Can Demir", email: "demirc@itu.edu.tr" });
    expect(screen.getByText("Yazan: Can Demir · demirc@itu.edu.tr")).toBeTruthy();
  });

  it("shows only the name without an email", () => {
    show({ id: 21, full_name: "Can Demir", email: null });
    expect(screen.getByText("Yazan: Can Demir")).toBeTruthy();
  });

  it("shows no line without an author", () => {
    show(null);
    expect(screen.queryByText(/Yazan/)).toBeNull();
  });
});
