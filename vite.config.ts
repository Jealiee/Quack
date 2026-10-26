import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  clearScreen: false,
  server: {
    strictPort: true,
    watch: {
      // Rust is intentionally kept on the project drive in this environment;
      // it is a toolchain, not frontend source, and must not be traversed by Vite.
      ignored: ["**/.rust-toolchain/**", "**/src-tauri/target/**"]
    }
  },
  envPrefix: ["VITE_", "TAURI_"],
  test: {
    include: ["src/**/*.test.ts"]
  }
});
