import { createQueryClient } from "../queryClient";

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
