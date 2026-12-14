import js from "@eslint/js";
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

const featureNames = [
  "auth",
  "catalog",
  "communities",
  "petitions",
  "study-groups",
  "slides",
  "listings",
  "events",
  "notifications",
  "profile",
  "admin",
];

const crossFeaturePatterns = featureNames.flatMap((feature) => [
  `../${feature}/*`,
  `../../${feature}/*`,
]);

export default defineConfig(
  { ignores: ["dist", "coverage"] },
  js.configs.recommended,
  tseslint.configs.recommended,
  {
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: [...crossFeaturePatterns, "**/features/*/*"],
              message:
                "Başka feature'ın iç dosyasını import etme; yalnızca features/<x>/index.ts kullan.",
            },
          ],
        },
      ],
    },
  },
);
