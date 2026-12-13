import { render, screen } from "@testing-library/react-native";

import Index from "../app/index";

// İskelet testi: Jest, workspace paketlerini (@hiveitu/tokens) TS kaynağından derleyebiliyor.
test("açılış ekranı uygulama adını başlık olarak gösterir", async () => {
  await render(<Index />);
  expect(screen.getByRole("header")).toHaveTextContent("HiveITU");
});
