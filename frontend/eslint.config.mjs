import nextCoreWebVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";

const eslintConfig = [
  { ignores: [".next/**", "node_modules/**", "out/**", "coverage/**", "public/draco/**"] },
  ...nextCoreWebVitals,
  ...nextTypescript,
  // Supplied 3D modules, kept as delivered.
  { files: ["src/three/*.js"], rules: { "@typescript-eslint/no-unused-expressions": "off" } },
];

export default eslintConfig;
