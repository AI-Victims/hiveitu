import { fireEvent, render, screen } from "@testing-library/react-native";
import { ScrollView } from "react-native";

import { SectionTabs } from "../components/SectionTabs";
import { COURSE_SECTIONS } from "../sections";

const BAR_WIDTH = 360;
const TAB_WIDTH = 120;

const scrollTo = jest.fn();

function layout(x: number, width: number) {
  return { nativeEvent: { layout: { x, y: 0, width, height: 44 } } };
}

function tabs(selectedKey: string) {
  return (
    <SectionTabs
      sections={COURSE_SECTIONS}
      selectedKey={selectedKey}
      disabled={false}
      onSelect={jest.fn()}
    />
  );
}

/** Beş sekme 600 px tutar, çubuk 360 px gösterir: en çok 240 px kaydırılabilir. */
async function measure() {
  const bar = screen.getByTestId("section-tabs");
  await fireEvent(bar, "layout", layout(0, BAR_WIDTH));
  await fireEvent(bar, "contentSizeChange", TAB_WIDTH * COURSE_SECTIONS.length, 44);
  for (const [index, section] of COURSE_SECTIONS.entries()) {
    const tab = screen.getByRole("tab", { name: section.label });
    await fireEvent(tab, "layout", layout(index * TAB_WIDTH, TAB_WIDTH));
  }
}

function lastScrollX(): number | undefined {
  return scrollTo.mock.lastCall?.[0]?.x;
}

beforeEach(() => {
  scrollTo.mockClear();
  jest.spyOn(ScrollView.prototype, "scrollTo").mockImplementation(scrollTo);
});

test("seçim değişince seçili sekme görünür alana kaydırılır (#472)", async () => {
  await render(tabs("catalog"));
  await measure();

  await screen.rerender(tabs("petitions"));
  expect(lastScrollX()).toBe(120);
  await screen.rerender(tabs("slides"));
  expect(lastScrollX()).toBe(240);
  await screen.rerender(tabs("catalog"));
  expect(lastScrollX()).toBe(0);
});

test("ekran sondaki bölümle açılınca sekmesi görünür (#472)", async () => {
  await render(tabs("slides"));
  await measure();
  expect(lastScrollX()).toBe(240);
});
