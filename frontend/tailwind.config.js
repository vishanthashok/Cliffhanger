/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx}",
    "./components/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#070809",
          900: "#0c0e10",
          800: "#14181c",
          700: "#1c2228",
        },
        signal: {
          DEFAULT: "#3dffa8",
          dim: "#1a6b4a",
        },
        cliff: {
          DEFAULT: "#ff3b4a",
          soft: "#ff3b4a33",
        },
      },
      fontFamily: {
        display: ['"Syne"', "sans-serif"],
        body: ['"DM Sans"', "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};
