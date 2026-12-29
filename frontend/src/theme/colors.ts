export interface ThemePalette {
  mode: "light" | "dark";
  bg: string;
  bgCard: string;
  bgElevated: string;
  bgSidebar: string;
  text: string;
  textMuted: string;
  border: string;
  borderStrong: string;
  accent: string;
  accentHover: string;
  accentSoft: string;
  accentSoftStrong: string;
  sky: string;
  skySoft: string;
  success: string;
  successSoft: string;
  warning: string;
  warningSoft: string;
  danger: string;
  dangerSoft: string;
}

export const LIGHT_THEME: ThemePalette = {
  mode: "light",
  bg: "#f8fafd",
  bgCard: "#ffffff",
  bgElevated: "#f1f5fb",
  bgSidebar: "#ffffff",
  text: "#0f172a",
  textMuted: "#52627a",
  border: "#e2e8f3",
  borderStrong: "#cbd5e1",
  accent: "#1d4ed8",
  accentHover: "#1e40af",
  accentSoft: "#eff6ff",
  accentSoftStrong: "#dbeafe",
  sky: "#0369a1",
  skySoft: "#f0f9ff",
  success: "#15803d",
  successSoft: "#f0fdf4",
  warning: "#b45309",
  warningSoft: "#fffbeb",
  danger: "#b91c1c",
  dangerSoft: "#fef2f2",
};

export const DARK_THEME: ThemePalette = {
  mode: "dark",
  bg: "#0b1120",
  bgCard: "#11192c",
  bgElevated: "#18233c",
  bgSidebar: "#0e1628",
  text: "#f1f6ff",
  textMuted: "#94a3b8",
  border: "#1e2d4a",
  borderStrong: "#2e4166",
  accent: "#3b82f6",
  accentHover: "#60a5fa",
  accentSoft: "rgba(59, 130, 246, 0.16)",
  accentSoftStrong: "rgba(59, 130, 246, 0.25)",
  sky: "#38bdf8",
  skySoft: "rgba(56, 189, 248, 0.12)",
  success: "#4ade80",
  successSoft: "rgba(74, 222, 128, 0.14)",
  warning: "#fbbf24",
  warningSoft: "rgba(251, 191, 36, 0.14)",
  danger: "#f87171",
  dangerSoft: "rgba(248, 113, 113, 0.14)",
};

export const RADIUS = {
  sm: 6,
  md: 8,
  lg: 12,
  xl: 16,
  pill: 999,
};
