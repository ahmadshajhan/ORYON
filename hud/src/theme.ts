export type ThemeName = "FORGE" | "VIRIDIAN" | "CRIMSON" | "CONTRAST";

export interface ThemePalette {
  name: ThemeName;
  bg: string;
  surface: string;
  primary: string;
  secondary: string;
  accent: string;
  alert: string;
  text: string;
  muted: string;
  ringGlow: string;
}

export const THEMES: Record<ThemeName, ThemePalette> = {
  FORGE: {
    name: "FORGE",
    bg: "#0A0806",
    surface: "#16110C",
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
