/* @vitest-environment jsdom */
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { Markdown } from "./Markdown";

afterEach(cleanup);

describe("Markdown", () => {
  it("renders bold, code, bullet and numbered lists as elements", () => {
    const { container } = render(
      <Markdown text={"Giriş **önemli** ve `syn` paketi.\n\n- birinci\n- ikinci\n\n1. adım\n2. adım"} />,
    );
    expect(container.querySelector("strong")?.textContent).toBe("önemli");
    expect(container.querySelector("code")?.textContent).toBe("syn");
    expect([...container.querySelectorAll("ul > li")].map((li) => li.textContent)).toEqual([
      "birinci",
      "ikinci",
    ]);
    expect([...container.querySelectorAll("ol > li")].map((li) => li.textContent)).toEqual([
      "adım",
      "adım",
    ]);
  });

  it("keeps the source numbers when a sub-item or paragraph splits a numbered list", () => {
    const { container } = render(
      <Markdown text={"1. Bir\n   - alt\n2. İki\n\nAçıklama\n\n3. Üç"} />,
    );
    const items = [...container.querySelectorAll("ol > li")] as HTMLLIElement[];
    expect(items.map((li) => li.textContent)).toEqual(["Bir", "İki", "Üç"]);
    expect(items.map((li) => li.value)).toEqual([1, 2, 3]);
  });

  it("keeps HTML as visible text", () => {
    const html = '<img src=x onerror="alert(1)"><script>alert(2)</script>';
    const { container } = render(<Markdown text={html} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("script")).toBeNull();
    expect(container.textContent).toContain(html);
  });

  it("shows unknown syntax as plain text", () => {
    const { container } = render(<Markdown text={"# Başlık ve **kapanmamış"} />);
    expect(container.querySelector("h1")).toBeNull();
    expect(container.querySelector("strong")).toBeNull();
    expect(container.textContent).toBe("# Başlık ve **kapanmamış");
  });
});
