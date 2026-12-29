import React, { createContext, useContext, useEffect, useState } from "react";
import { Platform, useColorScheme } from "react-native";
import { DARK_THEME, LIGHT_THEME, ThemePalette } from "../theme/colors";
import { getItem, setItemSync } from "../lib/storage";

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
      document.documentElement.setAttribute("data-theme", theme);
      document.body.style.backgroundColor = theme === "dark" ? DARK_THEME.bg : LIGHT_THEME.bg;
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
