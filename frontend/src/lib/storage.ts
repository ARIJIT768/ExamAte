import { Platform } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";

const memoryCache = new Map<string, string>();
let hydrated = false;

const KNOWN_KEYS = [
  "exammate_access_token",
  "exammate_refresh_token",
  "exammate_device_fp",
  "exammate_theme",
  "exammate_cached_user",
];

function getWebStorage(): Storage | null {
  if (Platform.OS !== "web") return null;
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      return window.localStorage;
    }
  } catch {
    return null;
  }
  return null;
}

export async function hydrateStorage(): Promise<void> {
  if (hydrated) return;
  const webStorage = getWebStorage();
  if (webStorage) {
    for (const key of KNOWN_KEYS) {
      const val = webStorage.getItem(key);
      if (val !== null) memoryCache.set(key, val);
    }
    hydrated = true;
    return;
  }
  try {
    const entries = await AsyncStorage.multiGet(KNOWN_KEYS);
    for (const [key, val] of entries) {
      if (val !== null) memoryCache.set(key, val);
    }
  } catch {
    // Ignore storage bootstrap errors in headless/test environments
  }
  hydrated = true;
}

export function getItemSync(key: string): string | null {
  const webStorage = getWebStorage();
  if (webStorage) {
    return webStorage.getItem(key);
  }
  return memoryCache.get(key) ?? null;
}

export async function getItem(key: string): Promise<string | null> {
  const webStorage = getWebStorage();
  if (webStorage) {
    return webStorage.getItem(key);
  }
  if (memoryCache.has(key)) {
    return memoryCache.get(key) ?? null;
  }
  try {
    const val = await AsyncStorage.getItem(key);
    if (val !== null) memoryCache.set(key, val);
    return val;
  } catch {
    return null;
  }
}

export function setItemSync(key: string, value: string): void {
  memoryCache.set(key, value);
  const webStorage = getWebStorage();
  if (webStorage) {
    webStorage.setItem(key, value);
    return;
  }
  void AsyncStorage.setItem(key, value).catch(() => {});
}

export function removeItemSync(key: string): void {
  memoryCache.delete(key);
  const webStorage = getWebStorage();
  if (webStorage) {
    webStorage.removeItem(key);
    return;
  }
  void AsyncStorage.removeItem(key).catch(() => {});
}
