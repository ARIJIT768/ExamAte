import { useEffect } from "react";
import { Platform } from "react-native";
import * as Updates from "expo-updates";
import { useToast } from "../context/ToastContext";

/**
 * Checks for EAS Over-The-Air JS/UI updates in production native builds.
 * Safely no-ops in Expo Go, local dev (__DEV__), web builds, or before EAS linking.
 */
export function useOtaUpdates() {
  const { showToast } = useToast();

  useEffect(() => {
    if (Platform.OS === "web" || __DEV__ || !Updates.isEnabled) {
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        const result = await Updates.checkForUpdateAsync();
        if (!result.isAvailable || cancelled) return;
        await Updates.fetchUpdateAsync();
        if (!cancelled) {
          showToast(
            "An ExamAte update was downloaded and will apply next time you open the app.",
            "info"
          );
        }
      } catch {
        // Silently ignore OTA network/linking errors so offline study is never disrupted.
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [showToast]);
}
