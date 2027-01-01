import React, { createContext, useContext, useEffect, useState } from "react";
import { Platform, useColorScheme } from "react-native";
import { DARK_THEME, LIGHT_THEME, ThemePalette } from "../theme/colors";
import { getItem, setItemSync } from "../lib/storage";
import { injectWebA11yAndMotionCss } from "../lib/useReducedMotion";

type ThemeMode = "light" | "dark";

interface ThemeContextValue {
  theme: ThemeMode;
  colors: ThemePalette;
  isDark: boolean;
  toggleTheme: () => void;
  setThemeMode: (mode: ThemeMode) => void;
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: "light",
  colors: LIGHT_THEME,
  isDark: false,
  toggleTheme: () => {},
  setThemeMode: () => {},
});

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const systemScheme = useColorScheme();
  const [theme, setTheme] = useState<ThemeMode>(systemScheme === "dark" ? "dark" : "light");

  useEffect(() => {
    void (async () => {
      const saved = await getItem("exammate_theme");
      if (saved === "light" || saved === "dark") {
        setTheme(saved);
      }
    })();
  }, []);

  useEffect(() => {
    if (Platform.OS === "web" && typeof document !== "undefined") {
      injectWebA11yAndMotionCss();
      const bg = theme === "dark" ? DARK_THEME.bg : LIGHT_THEME.bg;
      document.documentElement.setAttribute("data-theme", theme);
      document.documentElement.style.colorScheme = theme;
      document.body.style.backgroundColor = bg;

      const ensureMeta = (name: string, content: string) => {
        let el = document.querySelector(`meta[name="${name}"]`) as HTMLMetaElement | null;
        if (!el) {
          el = document.createElement("meta");
          el.name = name;
          document.head.appendChild(el);
        }
        el.content = content;
      };
      ensureMeta("theme-color", bg);
      ensureMeta("apple-mobile-web-app-capable", "yes");
      ensureMeta("apple-mobile-web-app-status-bar-style", theme === "dark" ? "black-translucent" : "default");
      const viewport = document.querySelector('meta[name="viewport"]') as HTMLMetaElement | null;
      if (viewport && !viewport.content.includes("viewport-fit=cover")) {
        viewport.content = `${viewport.content}, viewport-fit=cover`;
      }
    }
  }, [theme]);

  const setThemeMode = (mode: ThemeMode) => {
    setTheme(mode);
    setItemSync("exammate_theme", mode);
  };

  const toggleTheme = () => {
    setThemeMode(theme === "light" ? "dark" : "light");
  };

  const colors = theme === "dark" ? DARK_THEME : LIGHT_THEME;

  return (
    <ThemeContext.Provider
      value={{
        theme,
        colors,
        isDark: theme === "dark",
        toggleTheme,
        setThemeMode,
      }}
    >
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  return useContext(ThemeContext);
}
