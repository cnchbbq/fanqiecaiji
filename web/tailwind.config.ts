import type { Config } from "tailwindcss";
const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0d1117",
        panel: "#161b22",
        edge: "#21262d",
        txt: "#cdd9e5",
        muted: "#8b98a5",
        female: "#ff7eb6",
        male: "#22d3ee",
        accent: "#a78bfa",
        // 涨跌语义色（中国习惯：涨红跌绿），与 lib/charts.ts 的 CH.up/CH.down 一致
        up: "#f87171",
        down: "#34d399",
      },
    },
  },
  plugins: [],
};
export default config;
