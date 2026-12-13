// ESLint flat config (#201). packages/shared ile packages/tokens aynı kuralları kullanır.
import js from "@eslint/js";
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

export default defineConfig(
  { ignores: ["src/generated/**"] },
  js.configs.recommended,
  tseslint.configs.recommended,
);
