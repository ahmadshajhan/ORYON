export type ThemeName = "FROST" | "POLAR_NIGHT" | "FORGE" | "VIRIDIAN" | "CRIMSON" | "CONTRAST";

export interface ThemePalette {
  name: ThemeName;
  isLight?: boolean;
  bg: string;
  surface: string;
  glassBg: string;
  btnBg: string;
  edgeLight: string;
  primary: string;
  secondary: string;
  accent: string;
  alert: string;
  text: string;
  muted: string;
  ringGlow: string;
}

export const THEMES: Record<ThemeName, ThemePalette> = {
  POLAR_NIGHT: {
    name: "POLAR_NIGHT",
    isLight: false,
    bg: "#02050B",
    surface: "#070D18",
    glassBg: "rgba(4, 8, 16, 0.72)",
    btnBg: "rgba(8, 16, 30, 0.85)",
    edgeLight: "rgba(103, 232, 249, 0.24)",
    primary: "#38BDF8",
    secondary: "#BAE6FD",
    accent: "#FBBF24",
    alert: "#F87171",
    text: "#F1F5F9",
    muted: "#94A3B8",
    ringGlow: "rgba(56, 189, 248, 0.38)"
  },
  FROST: {
    name: "FROST",
    isLight: true,
    bg: "#E6F3FF",
    surface: "#FFFFFF",
    glassBg: "rgba(255, 255, 255, 0.80)",
    btnBg: "rgba(240, 249, 255, 0.90)",
    edgeLight: "rgba(14, 165, 233, 0.34)",
    primary: "#0284C7",
    secondary: "#38BDF8",
    accent: "#10B981",
    alert: "#E11D48",
    text: "#0F172A",
    muted: "#475569",
    ringGlow: "rgba(56, 189, 248, 0.40)"
  },
  FORGE: {
    name: "FORGE",
    bg: "#0A0806",
    surface: "#16110C",
    glassBg: "rgba(18, 13, 9, 0.78)",
    btnBg: "rgba(28, 20, 14, 0.88)",
    edgeLight: "rgba(255, 194, 71, 0.28)",
    primary: "#FF6B1A",
    secondary: "#FFC247",
    accent: "#35E08A",
    alert: "#FF3B3B",
    text: "#F4EDE4",
    muted: "#9A9086",
    ringGlow: "rgba(255, 107, 26, 0.35)"
  },
  VIRIDIAN: {
    name: "VIRIDIAN",
    bg: "#0A0806",
    surface: "#0F1510",
    glassBg: "rgba(12, 18, 13, 0.78)",
    btnBg: "rgba(18, 28, 20, 0.88)",
    edgeLight: "rgba(53, 224, 138, 0.28)",
    primary: "#35E08A",
    secondary: "#B6F23C",
    accent: "#FFC247",
    alert: "#FF3B3B",
    text: "#F4EDE4",
    muted: "#8D968E",
    ringGlow: "rgba(53, 224, 138, 0.35)"
  },
  CRIMSON: {
    name: "CRIMSON",
    bg: "#0A0806",
    surface: "#180C0B",
    glassBg: "rgba(22, 11, 10, 0.78)",
    btnBg: "rgba(32, 15, 14, 0.88)",
    edgeLight: "rgba(255, 107, 26, 0.28)",
    primary: "#FF3B3B",
    secondary: "#FF6B1A",
    accent: "#FFC247",
    alert: "#FF3B3B",
    text: "#F4EDE4",
    muted: "#9E8D8B",
    ringGlow: "rgba(255, 59, 59, 0.35)"
  },
  CONTRAST: {
    name: "CONTRAST",
    bg: "#000000",
    surface: "#120F0A",
    glassBg: "rgba(12, 12, 12, 0.88)",
    btnBg: "rgba(24, 20, 14, 0.94)",
    edgeLight: "rgba(255, 229, 102, 0.42)",
    primary: "#FFA51F",
    secondary: "#FFE566",
    accent: "#4AF699",
    alert: "#FF4D4D",
    text: "#FFFFFF",
    muted: "#D4CBC0",
    ringGlow: "rgba(255, 165, 31, 0.55)"
  }
};

export function getTimeGreeting(hour: number): { phase: string; greeting: string; greetingMl: string } {
  if (hour >= 5 && hour < 12) {
    return { phase: "DAWN WATCH", greeting: "Good morning, Ahmad", greetingMl: "സുപ്രഭാതം, അഹ്മദ്" };
  }
  if (hour >= 12 && hour < 17) {
    return { phase: "SOLAR DAY", greeting: "Good afternoon, Ahmad", greetingMl: "ശുഭ മദ്ധ്യാഹ്നം, അഹ്മദ്" };
  }
  if (hour >= 17 && hour < 21) {
    return { phase: "TWILIGHT", greeting: "Good evening, Ahmad", greetingMl: "ശുഭ സന്ധ്യ, അഹ്മദ്" };
  }
  return { phase: "NIGHT WATCH", greeting: "Night watch, Ahmad", greetingMl: "രാത്രി നിരീക്ഷണം, അഹ്മദ്" };
}
