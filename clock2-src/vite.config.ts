import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { resolve } from "node:path";
export default defineConfig({ base: "/clock2/", plugins: [react(), tailwindcss()], resolve: { alias: { "@": resolve(__dirname, "src") } }, build: { outDir: "../clock2", emptyOutDir: true } });
