// https://docs.expo.dev/guides/using-eslint/
const { defineConfig } = require("eslint/config");
const expoConfig = require("eslint-config-expo/flat");

const SECURE_STORE_RULE = {
  name: "expo-secure-store",
  message: "Token saklama yalnızca src/lib/secureStore.ts içindedir.",
};

module.exports = defineConfig([
  expoConfig,
  {
    ignores: ["dist/*", ".expo/*"],
  },
  {
    // Token'lar için tek yer: secureStore.ts (ve testleri).
    files: ["**/*.{ts,tsx,js}"],
    ignores: ["src/lib/secureStore.ts", "src/lib/__tests__/**", "jest.setup.*"],
    rules: { "no-restricted-imports": ["error", { paths: [SECURE_STORE_RULE] }] },
  },
  {
    // Feature izolasyonu: başka feature'dan yalnızca features/<x>/index.ts.
    // app/ dosyaları ekranı feature'dan re-export eder; bu kural yalnızca src/features/** içindir.
    files: ["src/features/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          paths: [SECURE_STORE_RULE],
          patterns: [
            {
              group: ["@/features/*/*", "**/features/*/*", "../../*/*", "../../../*/*"],
              message:
                "Başka feature'ın iç dosyasını import etme; yalnızca features/<x>/index.ts kullan.",
            },
          ],
        },
      ],
    },
  },
]);
