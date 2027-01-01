import React from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { CheckCircle2, AlertCircle, Info, X } from "lucide-react-native";
import { useToast } from "../context/ToastContext";
import { useTheme } from "../context/ThemeContext";
import { RADIUS } from "../theme/colors";

export function ToastBanner() {
  const { toasts, dismissToast } = useToast();
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();

  if (toasts.length === 0) return null;

  return (
    <View
      style={[styles.container, { top: Math.max(14, insets.top + 8) }]}
      pointerEvents="box-none"
    >
      {toasts.map((toast) => {
        const isSuccess = toast.type === "success";
        const isError = toast.type === "error";
        const borderColor = isSuccess
          ? colors.success
          : isError
          ? colors.danger
          : colors.accent;
        const iconColor = borderColor;

        return (
          <View
            key={toast.id}
            accessibilityRole="alert"
            accessibilityLiveRegion={isError ? "assertive" : "polite"}
            style={[
              styles.toast,
              {
                backgroundColor: colors.bgCard,
                borderColor: colors.border,
                borderLeftColor: borderColor,
              },
            ]}
          >
            {isSuccess ? (
              <CheckCircle2 size={16} color={iconColor} strokeWidth={1.75} />
            ) : isError ? (
              <AlertCircle size={16} color={iconColor} strokeWidth={1.75} />
            ) : (
              <Info size={16} color={iconColor} strokeWidth={1.75} />
            )}
            <Text style={[styles.text, { color: colors.text }]} numberOfLines={3}>
              {toast.message}
            </Text>
            <Pressable
              onPress={() => dismissToast(toast.id)}
              accessibilityRole="button"
              accessibilityLabel="Dismiss notification"
              style={styles.dismissBtn}
              hitSlop={8}
            >
              <X size={15} color={colors.textMuted} strokeWidth={1.75} />
            </Pressable>
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    position: "absolute",
    top: 16,
    right: 16,
    left: 16,
    zIndex: 999,
    alignItems: "flex-end",
    gap: 8,
  },
  toast: {
    maxWidth: 420,
    width: "100%",
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingHorizontal: 14,
    paddingVertical: 11,
    borderRadius: RADIUS.lg,
    borderWidth: 1,
    borderLeftWidth: 4,
    shadowColor: "#0f172a",
    shadowOpacity: 0.08,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 4 },
    elevation: 4,
  },
  text: {
    flex: 1,
    fontSize: 13.5,
    fontWeight: "500",
    lineHeight: 19,
  },
  dismissBtn: {
    minWidth: 32,
    minHeight: 32,
    alignItems: "center",
    justifyContent: "center",
  },
});
