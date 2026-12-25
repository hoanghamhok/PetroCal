import next from "eslint-config-next/core-web-vitals";
import ts from "eslint-config-next/typescript";
const config = [
  ...next,
  ...ts,
  {
    ignores: [
      ".tmp/**",
      ".pg/**",
      ".next/**",
      ".venv/**",
      "data/**",
      "next-env.d.ts",
      "playwright-report/**",
    ],
  },
];

export default config;
