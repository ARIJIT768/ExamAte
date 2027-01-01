export interface ThemePalette {
  mode: "light" | "dark";
  bg: string;
  bgCard: string;
  bgElevated: string;
  bgSidebar: string;
  text: string;
  textMuted: string;
  textDisabled: string;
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
  overlay: string;
}

export const LIGHT_THEME: ThemePalette = {
  mode: "light",
  bg: "#F7F8FC",
  bgCard: "#FFFFFF",
  bgElevated: "#F0F2F8",
  bgSidebar: "#FFFFFF",
  text: "#182235",
  textMuted: "#657087",
  textDisabled: "#9099AA",
  border: "#E6E9F0",
  borderStrong: "#CFD5E3",
  accent: "#4F46E5",
  accentHover: "#4338CA",
  accentSoft: "#EEF0FF",
  accentSoftStrong: "#DCE0FE",
  sky: "#0E7490",
  skySoft: "#ECFEFF",
  success: "#16865B",
  successSoft: "#E8F7F0",
  warning: "#B7791F",
  warningSoft: "#FFF6E5",
  danger: "#C84444",
  dangerSoft: "#FDECEC",
  overlay: "rgba(15, 23, 42, 0.45)",
};

export const DARK_THEME: ThemePalette = {
  mode: "dark",
  bg: "#0F1422",
  bgCard: "#161D2F",
  bgElevated: "#1E273D",
  bgSidebar: "#121829",
  text: "#F1F5FF",
  textMuted: "#9AA6BE",
  textDisabled: "#64748B",
  border: "#25304A",
  borderStrong: "#364568",
  accent: "#6366F1",
  accentHover: "#818CF8",
  accentSoft: "rgba(99, 102, 241, 0.16)",
  accentSoftStrong: "rgba(99, 102, 241, 0.28)",
  sky: "#38BDF8",
  skySoft: "rgba(56, 189, 248, 0.14)",
  success: "#34D399",
  successSoft: "rgba(52, 211, 153, 0.14)",
  warning: "#FBBF24",
  warningSoft: "rgba(251, 191, 36, 0.14)",
  danger: "#F87171",
  dangerSoft: "rgba(248, 113, 113, 0.14)",
  overlay: "rgba(2, 6, 23, 0.65)",
};

export const SPACING = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
  xxxl: 32,
  section: 40,
} as const;

export const RADIUS = {
  sm: 10,
  md: 12,
  lg: 16,
  xl: 24,
  pill: 999,
} as const;

export const TYPOGRAPHY = {
  display: { fontSize: 30, fontWeight: "700" as const, letterSpacing: -0.6 },
  h1: { fontSize: 26, fontWeight: "700" as const, letterSpacing: -0.4 },
  h2: { fontSize: 20, fontWeight: "700" as const, letterSpacing: -0.3 },
  h3: { fontSize: 17, fontWeight: "600" as const, letterSpacing: -0.2 },
  body: { fontSize: 15, fontWeight: "400" as const, lineHeight: 22 },
  bodyStrong: { fontSize: 15, fontWeight: "600" as const, lineHeight: 22 },
  caption: { fontSize: 12.5, fontWeight: "400" as const, lineHeight: 18 },
  tiny: { fontSize: 11.5, fontWeight: "500" as const, lineHeight: 15 },
} as const;
