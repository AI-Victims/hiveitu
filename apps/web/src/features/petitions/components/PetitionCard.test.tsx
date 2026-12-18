import { Children, isValidElement, type ReactElement, type ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { makePetition } from "../testData";
import { PetitionCard } from "./PetitionCard";

type ButtonProps = { onClick?: () => void; children?: ReactNode; disabled?: boolean };

/** DOM olmadan: bileşen ağacında metni verilen düğmeyi bulur. */
function findButton(node: ReactNode, text: string): ReactElement<ButtonProps> | null {
  if (!isValidElement<ButtonProps>(node)) return null;
  if (node.props.onClick && node.props.children === text) return node;
  for (const child of Children.toArray(node.props.children)) {
    const found = findButton(child, text);
    if (found) return found;
  }
  return null;
}

describe("PetitionCard", () => {
  it("imzalanmamış dilekçede tek tık imzalar", () => {
    const onSign = vi.fn();
    const onWithdraw = vi.fn();
    const tree = PetitionCard({ petition: makePetition({ id: 9 }), detailPath: "/petitions/9", busy: false, onSign, onWithdraw });

    findButton(tree, "İmzala")?.props.onClick?.();

    expect(onSign).toHaveBeenCalledWith(9);
    expect(onWithdraw).not.toHaveBeenCalled();
  });

  it("imzalanmış dilekçede tek tık imzayı geri çeker", () => {
    const onSign = vi.fn();
    const onWithdraw = vi.fn();
    const tree = PetitionCard({
      petition: makePetition({ id: 9, my_signature: true }),
      detailPath: "/petitions/9", busy: false, onSign,
      onWithdraw,
    });

    findButton(tree, "İmzayı geri çek")?.props.onClick?.();

    expect(onWithdraw).toHaveBeenCalledWith(9);
    expect(onSign).not.toHaveBeenCalled();
  });

  it("işlem sürerken düğme devre dışıdır", () => {
    const tree = PetitionCard({ petition: makePetition(), detailPath: "/petitions/9", busy: true, onSign: vi.fn(), onWithdraw: vi.fn() });

    expect(findButton(tree, "İmzala")?.props.disabled).toBe(true);
  });
});
