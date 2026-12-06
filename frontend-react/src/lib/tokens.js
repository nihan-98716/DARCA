/**
 * DARCA Design Tokens Reference
 * Calm, precise, editorial-meets-instrument-panel
 */
export const TOKENS = {
  colors: {
    light: {
      canvas: "#F7F6F3",
      surface: "#FFFFFF",
      sunken: "#EFEDE8",
      line: "#E3E0D8",
      ink: "#16181D",
      ink2: "#4A4F5A",
      ink3: "#6B7080",
      accent: "#0F5C5A",
      accentHover: "#0B4947",
      accentTint: "#E4EFEE",
      success: "#1F7A4D",
      warning: "#B26A00",
      danger: "#B3261E",
    },
    dark: {
      canvas: "#0F1114",
      surface: "#16191E",
      sunken: "#0B0D0F",
      line: "#262A31",
      ink: "#ECEDEF",
      ink2: "#A8ADB8",
      ink3: "#8A909C",
      accent: "#4FB3AE",
      accentHover: "#67C7C2",
      accentTint: "#142827",
      success: "#2E9E66",
      warning: "#D98918",
      danger: "#E04841",
    },
  },
  typography: {
    ui: "'IBM Plex Sans', -apple-system, BlinkMacSystemFont, sans-serif",
    mono: "'JetBrains Mono', monospace",
    display: "'Newsreader', Georgia, serif",
  },
  spacing: 4, // 4px base: 4, 8, 12, 16, 24, 32, 48, 64, 96
  radius: {
    sm: "4px",
    md: "4px",
    lg: "8px",
  },
  elevation: {
    shadow: "0 8px 24px rgba(22,24,29,0.08)",
  },
  motion: {
    duration: "140ms",
    easing: "cubic-bezier(0.2, 0, 0, 1)",
  },
};
