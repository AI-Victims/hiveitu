import { fireEvent, render, screen } from "@testing-library/react-native";
import { Animated, Text } from "react-native";

import { PRESSED_SCALE, TabBarButton } from "../components/TabBarButton";

test("sekme düğmesi dalga efekti olmadan çizilir ve dokunuşu iletir (#366)", async () => {
  const onPress = jest.fn();
  const onPressIn = jest.fn();
  const onPressOut = jest.fn();
  await render(
    <TabBarButton
      onPress={onPress}
      onPressIn={onPressIn}
      onPressOut={onPressOut}
      aria-label="Keşfet"
      aria-selected
      role="tab"
      android_ripple={{ borderless: true }}
      pressOpacity={1}
    >
      <Text>ikon</Text>
    </TabBarButton>,
  );

  const button = screen.getByRole("tab", { name: "Keşfet" });
  expect(button.props.android_ripple).toBeUndefined();
  expect(button).toBeSelected();

  await fireEvent(button, "pressIn");
  await fireEvent.press(button);
  await fireEvent(button, "pressOut");
  expect(onPressIn).toHaveBeenCalledTimes(1);
  expect(onPress).toHaveBeenCalledTimes(1);
  expect(onPressOut).toHaveBeenCalledTimes(1);
});

test("basılınca ikon küçülür, bırakılınca eski boyutuna döner", async () => {
  const spring = jest.spyOn(Animated, "spring");
  await render(
    <TabBarButton aria-label="Dersler" role="tab">
      <Text>ikon</Text>
    </TabBarButton>,
  );
  const button = screen.getByRole("tab", { name: "Dersler" });

  await fireEvent(button, "pressIn");
  expect(spring).toHaveBeenLastCalledWith(
    expect.anything(),
    expect.objectContaining({ toValue: PRESSED_SCALE, useNativeDriver: true }),
  );
  await fireEvent(button, "pressOut");
  expect(spring).toHaveBeenLastCalledWith(
    expect.anything(),
    expect.objectContaining({ toValue: 1, useNativeDriver: true }),
  );
  spring.mockRestore();
});
