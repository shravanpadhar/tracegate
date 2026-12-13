import type { Config } from "tailwindcss";

const token = (name: string) => `rgb(var(--${name}) / <alpha-value>)`;

const config: Config = {
  content: ["./app/**/*.tsx", "./components/**/*.tsx"],
  theme: {
    extend: {
      colors: {
        bg: token("bg"), surface: token("surface"), border: token("border"), text: token("text"),
        muted: token("muted"), accent: token("accent"), pass: token("pass"), fail: token("fail"),
        warn: token("warn"), info: token("info"),
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      maxWidth: { content: "1200px" },
    },
  },
};

export default config;
