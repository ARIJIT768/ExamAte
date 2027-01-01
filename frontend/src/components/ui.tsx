import React, { useMemo, useState } from "react";
import {
  ActivityIndicator,
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  useWindowDimensions,
  View,
  type TextInputProps,
  type ViewStyle,
} from "react-native";
import { Check, ChevronDown, Search, X } from "lucide-react-native";
import { useTheme } from "../context/ThemeContext";
import { useReducedMotion } from "../lib/useReducedMotion";
import { RADIUS } from "../theme/colors";

export function Card({
  children,
  style,
}: {
  children: React.ReactNode;
  style?: ViewStyle | ViewStyle[];
}) {
  const { colors } = useTheme();
  return (
    <View
      style={[
        styles.card,
        { backgroundColor: colors.bgCard, borderColor: colors.border },
        style,
      ]}
    >
      {children}
    </View>
  );
}

export function ResponsiveGrid({
  children,
  minItemWidth = 240,
  maxColumns = 4,
  gap = 12,
}: {
  children: React.ReactNode;
  minItemWidth?: number;
  maxColumns?: number;
  gap?: number;
}) {
  const { width } = useWindowDimensions();
  const [measuredWidth, setMeasuredWidth] = useState<number>(0);
  const fallbackWidth = width >= 960 ? Math.max(280, width - 300) : Math.max(280, width - 28);
  const availableWidth = measuredWidth > 0 ? measuredWidth : fallbackWidth;
  const cols = Math.max(
    1,
    Math.min(maxColumns, Math.floor((availableWidth + gap) / (minItemWidth + gap)))
  );
  const items = React.Children.toArray(children);

  return (
    <View
      style={{ gap, width: "100%" }}
      onLayout={(e) => {
        const w = e.nativeEvent.layout.width;
        if (Math.abs(w - measuredWidth) > 8) {
          setMeasuredWidth(w);
        }
      }}
    >
      {cols <= 1
        ? items
        : Array.from({ length: Math.ceil(items.length / cols) }).map((_, rIdx) => {
            const row = items.slice(rIdx * cols, (rIdx + 1) * cols);
            return (
              <View key={rIdx} style={{ flexDirection: "row", gap, alignItems: "stretch" }}>
                {row.map((child, cIdx) => (
                  <View key={cIdx} style={{ flex: 1, minWidth: 0 }}>
                    {child}
                  </View>
                ))}
                {row.length < cols
                  ? Array.from({ length: cols - row.length }).map((__, emptyIdx) => (
                      <View key={`empty-${emptyIdx}`} style={{ flex: 1, minWidth: 0 }} />
                    ))
                  : null}
              </View>
            );
          })}
    </View>
  );
}

export function PageHeader({
  title,
  subtitle,
  right,
}: {
  title: string;
  subtitle?: string;
  right?: React.ReactNode;
}) {
  const { colors } = useTheme();
  return (
    <View style={styles.pageHeader}>
      <View style={styles.pageHeaderText}>
        <Text style={[styles.pageTitle, { color: colors.text }]}>{title}</Text>
        {subtitle ? (
          <Text style={[styles.pageSubtitle, { color: colors.textMuted }]}>{subtitle}</Text>
        ) : null}
      </View>
      {right ? <View style={styles.pageHeaderRight}>{right}</View> : null}
    </View>
  );
}

type ButtonVariant = "primary" | "secondary" | "outline" | "danger" | "ghost";

export function AppButton({
  title,
  onPress,
  variant = "primary",
  disabled = false,
  loading = false,
  icon,
  small = false,
  style,
}: {
  title: string;
  onPress: () => void;
  variant?: ButtonVariant;
  disabled?: boolean;
  loading?: boolean;
  icon?: React.ReactNode;
  small?: boolean;
  style?: ViewStyle;
}) {
  const { colors } = useTheme();
  const reducedMotion = useReducedMotion();
  const isDisabled = disabled || loading;

  const bg =
    variant === "primary"
      ? colors.accent
      : variant === "secondary"
      ? colors.accentSoft
      : variant === "danger"
      ? colors.danger
      : variant === "outline"
      ? colors.bgCard
      : "transparent";

  const borderColor =
    variant === "primary"
      ? colors.accent
      : variant === "secondary"
      ? colors.accentSoftStrong
      : variant === "danger"
      ? colors.danger
      : variant === "outline"
      ? colors.border
      : "transparent";

  const textColor =
    variant === "primary" || variant === "danger"
      ? "#ffffff"
      : variant === "secondary"
      ? colors.accent
      : colors.text;

  return (
    <Pressable
      onPress={onPress}
      disabled={isDisabled}
      accessibilityRole="button"
      accessibilityLabel={title}
      accessibilityState={{ disabled: isDisabled, busy: loading }}
      hitSlop={small ? 4 : 0}
      style={({ pressed }) => [
        styles.btn,
        small && styles.btnSmall,
        {
          backgroundColor: bg,
          borderColor,
          opacity: isDisabled ? 0.55 : pressed ? 0.86 : 1,
          transform: !reducedMotion && pressed && !isDisabled ? [{ scale: 0.985 }] : undefined,
        },
        style,
      ]}
    >
      {loading ? <ActivityIndicator size="small" color={textColor} /> : icon}
      <Text
        style={[
          styles.btnText,
          small && styles.btnTextSmall,
          { color: textColor },
        ]}
        numberOfLines={1}
      >
        {title}
      </Text>
    </Pressable>
  );
}

export function Badge({
  label,
  tone = "default",
}: {
  label: string;
  tone?: "default" | "accent" | "success" | "warning" | "danger";
}) {
  const { colors } = useTheme();
  const bg =
    tone === "accent"
      ? colors.accentSoft
      : tone === "success"
      ? colors.successSoft
      : tone === "warning"
      ? colors.warningSoft
      : tone === "danger"
      ? colors.dangerSoft
      : colors.bgElevated;
  const fg =
    tone === "accent"
      ? colors.accent
      : tone === "success"
      ? colors.success
      : tone === "warning"
      ? colors.warning
      : tone === "danger"
      ? colors.danger
      : colors.textMuted;

  return (
    <View style={[styles.badge, { backgroundColor: bg }]}>
      <Text style={[styles.badgeText, { color: fg }]}>{label}</Text>
    </View>
  );
}

export function InputField({
  label,
  hint,
  error,
  style,
  ...props
}: TextInputProps & {
  label?: string;
  hint?: string;
  error?: string;
}) {
  const { colors } = useTheme();
  return (
    <View style={styles.field}>
      {label ? <Text style={[styles.label, { color: colors.text }]}>{label}</Text> : null}
      <TextInput
        accessibilityLabel={label || props.placeholder}
        placeholderTextColor={colors.textMuted}
        {...props}
        style={[
          styles.input,
          {
            backgroundColor: colors.bgCard,
            borderColor: error ? colors.danger : colors.border,
            color: colors.text,
          },
          props.multiline && styles.textarea,
          style,
        ]}
      />
      {hint ? <Text style={[styles.hint, { color: colors.textMuted }]}>{hint}</Text> : null}
      {error ? <Text style={[styles.errorText, { color: colors.danger }]}>{error}</Text> : null}
    </View>
  );
}

export interface SelectOption {
  value: string;
  label: string;
  description?: string;
  badge?: string;
}

export function SelectDropdown({
  label,
  placeholder = "Choose an option...",
  options,
  value,
  onChange,
  searchable,
  compact = false,
  maxWidth,
  leadingIcon,
  disabled = false,
}: {
  label?: string;
  placeholder?: string;
  options: SelectOption[];
  value: string;
  onChange: (value: string) => void;
  searchable?: boolean;
  compact?: boolean;
  maxWidth?: number;
  leadingIcon?: React.ReactNode;
  disabled?: boolean;
}) {
  const { colors } = useTheme();
  const reducedMotion = useReducedMotion();
  const { width } = useWindowDimensions();
  const isSheetMobile = width < 720;
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");

  const selected = options.find((opt) => opt.value === value);
  const showSearch = searchable ?? options.length > 6;

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter(
      (opt) =>
        opt.label.toLowerCase().includes(q) ||
        (opt.description && opt.description.toLowerCase().includes(q))
    );
  }, [options, query]);

  return (
    <View style={compact ? undefined : styles.field}>
      {!compact && label ? <Text style={[styles.label, { color: colors.text }]}>{label}</Text> : null}
      <Pressable
        onPress={() => {
          if (!disabled) {
            setQuery("");
            setOpen(true);
          }
        }}
        disabled={disabled}
        accessibilityRole="button"
        accessibilityLabel={label || placeholder}
        accessibilityState={{ expanded: open, disabled }}
        hitSlop={compact ? 6 : 0}
        style={({ pressed }) => [
          compact ? styles.dropdownTriggerCompact : styles.dropdownTrigger,
          compact && maxWidth ? { maxWidth } : null,
          {
            backgroundColor: compact ? colors.bgElevated : colors.bgCard,
            borderColor: open ? colors.accent : colors.border,
            opacity: disabled ? 0.5 : pressed ? 0.85 : 1,
          },
        ]}
      >
        {leadingIcon}
        <Text
          style={[
            compact ? styles.dropdownTextCompact : styles.dropdownText,
            { color: selected ? colors.text : colors.textMuted },
          ]}
          numberOfLines={1}
        >
          {selected ? selected.label : placeholder}
        </Text>
        <ChevronDown size={15} color={colors.textMuted} strokeWidth={1.75} />
      </Pressable>

      <Modal
        visible={open}
        transparent
        animationType={reducedMotion ? "none" : isSheetMobile ? "slide" : "fade"}
        onRequestClose={() => setOpen(false)}
      >
        <Pressable
          style={[styles.dropdownBackdrop, isSheetMobile && styles.dropdownBackdropMobile]}
          onPress={() => setOpen(false)}
        >
          <Pressable
            onPress={(e) => e.stopPropagation()}
            style={[
              styles.dropdownSheet,
              isSheetMobile && styles.dropdownSheetMobile,
              { backgroundColor: colors.bgCard, borderColor: colors.border },
            ]}
          >
            <View style={[styles.dropdownHeader, { borderBottomColor: colors.border }]}>
              <Text style={[styles.dropdownHeaderTitle, { color: colors.text }]}>
                {label || placeholder}
              </Text>
              <Pressable onPress={() => setOpen(false)} hitSlop={8}>
                <X size={18} color={colors.textMuted} strokeWidth={1.75} />
              </Pressable>
            </View>

            {showSearch ? (
              <View
                style={[
                  styles.dropdownSearchBox,
                  { backgroundColor: colors.bgElevated, borderColor: colors.border },
                ]}
              >
                <Search size={15} color={colors.textMuted} strokeWidth={1.75} />
                <TextInput
                  placeholder="Filter options..."
                  placeholderTextColor={colors.textMuted}
                  value={query}
                  onChangeText={setQuery}
                  style={[styles.dropdownSearchInput, { color: colors.text }]}
                />
              </View>
            ) : null}

            <ScrollView style={styles.dropdownList} keyboardShouldPersistTaps="handled">
              {filtered.length === 0 ? (
                <Text style={[styles.dropdownEmpty, { color: colors.textMuted }]}>
                  No matching options
                </Text>
              ) : (
                filtered.map((opt) => {
                  const active = opt.value === value;
                  return (
                    <Pressable
                      key={opt.value}
                      onPress={() => {
                        onChange(opt.value);
                        setOpen(false);
                      }}
                      style={({ pressed }) => [
                        styles.dropdownItem,
                        {
                          backgroundColor: active
                            ? colors.accentSoft
                            : pressed
                            ? colors.bgElevated
                            : "transparent",
                        },
                      ]}
                    >
                      <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                        <View style={styles.dropdownItemTop}>
                          <Text
                            style={[
                              styles.dropdownItemLabel,
                              { color: active ? colors.accent : colors.text },
                              active && { fontWeight: "600" },
                            ]}
                          >
                            {opt.label}
                          </Text>
                          {opt.badge ? <Badge label={opt.badge} tone="accent" /> : null}
                        </View>
                        {opt.description ? (
                          <Text style={[styles.dropdownItemDesc, { color: colors.textMuted }]}>
                            {opt.description}
                          </Text>
                        ) : null}
                      </View>
                      {active ? (
                        <Check size={16} color={colors.accent} strokeWidth={2} />
                      ) : null}
                    </Pressable>
                  );
                })
              )}
            </ScrollView>
          </Pressable>
        </Pressable>
      </Modal>
    </View>
  );
}

export function SelectChips({
  label,
  options,
  value,
  onChange,
  horizontal = false,
}: {
  label?: string;
  options: SelectOption[];
  value: string;
  onChange: (value: string) => void;
  horizontal?: boolean;
}) {
  const { colors } = useTheme();
  const content = options.map((opt) => {
    const active = opt.value === value;
    return (
      <Pressable
        key={opt.value}
        onPress={() => onChange(opt.value)}
        style={[
          styles.chip,
          {
            backgroundColor: active ? colors.accentSoft : colors.bgCard,
            borderColor: active ? colors.accent : colors.border,
          },
        ]}
      >
        <Text
          style={[
            styles.chipText,
            { color: active ? colors.accent : colors.textMuted },
          ]}
        >
          {opt.label}
        </Text>
      </Pressable>
    );
  });

  return (
    <View style={styles.field}>
      {label ? <Text style={[styles.label, { color: colors.text }]}>{label}</Text> : null}
      {horizontal ? (
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chipRow}>
          {content}
        </ScrollView>
      ) : (
        <View style={styles.chipWrap}>{content}</View>
      )}
    </View>
  );
}

export function EmptyState({
  title,
  description,
  actions,
}: {
  title: string;
  description: string;
  actions?: React.ReactNode;
}) {
  const { colors } = useTheme();
  return (
    <Card style={styles.emptyCard}>
      <Text style={[styles.emptyTitle, { color: colors.text }]}>{title}</Text>
      <Text style={[styles.emptyDesc, { color: colors.textMuted }]}>{description}</Text>
      {actions ? <View style={styles.emptyActions}>{actions}</View> : null}
    </Card>
  );
}

export function LoadingBlock({ label = "Loading..." }: { label?: string }) {
  const { colors } = useTheme();
  return (
    <View style={styles.loadingBlock}>
      <ActivityIndicator size="small" color={colors.accent} />
      <Text style={[styles.loadingText, { color: colors.textMuted }]}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: RADIUS.lg,
    borderCurve: "continuous",
    borderWidth: 1,
    padding: 16,
    gap: 12,
    minWidth: 0,
  },
  pageHeader: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: 12,
    marginBottom: 4,
  },
  pageHeaderText: {
    flex: 1,
    minWidth: 220,
    gap: 4,
  },
  pageTitle: {
    fontSize: 22,
    fontWeight: "600",
    letterSpacing: -0.3,
  },
  pageSubtitle: {
    fontSize: 13.5,
    lineHeight: 19,
  },
  pageHeaderRight: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
    alignItems: "center",
  },
  btn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 7,
    minHeight: 44,
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: RADIUS.md,
    borderCurve: "continuous",
    borderWidth: 1,
  },
  btnSmall: {
    minHeight: 36,
    paddingHorizontal: 10,
    paddingVertical: 7,
  },
  btnText: {
    fontSize: 13.5,
    fontWeight: "600",
  },
  btnTextSmall: {
    fontSize: 12.5,
  },
  badge: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: RADIUS.pill,
    alignSelf: "flex-start",
  },
  badgeText: {
    fontSize: 11.5,
    fontWeight: "600",
  },
  field: {
    gap: 6,
    minWidth: 0,
  },
  label: {
    fontSize: 13,
    fontWeight: "600",
  },
  input: {
    borderWidth: 1,
    borderRadius: RADIUS.md,
    borderCurve: "continuous",
    minHeight: 44,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
  },
  textarea: {
    minHeight: 88,
    textAlignVertical: "top",
  },
  hint: {
    fontSize: 12,
  },
  errorText: {
    fontSize: 12.5,
    fontWeight: "500",
  },
  dropdownTrigger: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    borderWidth: 1,
    borderRadius: RADIUS.md,
    paddingHorizontal: 12,
    paddingVertical: 10,
    minHeight: 44,
  },
  dropdownTriggerCompact: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    borderWidth: 1,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 11,
    height: 32,
    maxWidth: 220,
  },
  dropdownText: {
    flex: 1,
    minWidth: 0,
    fontSize: 14,
  },
  dropdownTextCompact: {
    fontSize: 12.5,
    fontWeight: "600",
    flexShrink: 1,
  },
  dropdownBackdrop: {
    flex: 1,
    backgroundColor: "rgba(15, 23, 42, 0.42)",
    justifyContent: "center",
    alignItems: "center",
    padding: 16,
  },
  dropdownBackdropMobile: {
    justifyContent: "flex-end",
    padding: 0,
  },
  dropdownSheet: {
    width: "100%",
    maxWidth: 460,
    maxHeight: "78%",
    borderRadius: RADIUS.xl,
    borderCurve: "continuous",
    borderWidth: 1,
    overflow: "hidden",
    boxShadow: "0 4px 12px rgba(15, 23, 42, 0.08)",
  },
  dropdownSheetMobile: {
    maxWidth: "100%",
    maxHeight: "82%",
    borderBottomLeftRadius: 0,
    borderBottomRightRadius: 0,
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    paddingBottom: 12,
  },
  dropdownHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 16,
    paddingVertical: 13,
    borderBottomWidth: 1,
  },
  dropdownHeaderTitle: {
    fontSize: 15,
    fontWeight: "600",
  },
  dropdownSearchBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    margin: 12,
    marginBottom: 4,
    paddingHorizontal: 11,
    paddingVertical: 8,
    borderRadius: RADIUS.md,
    borderCurve: "continuous",
    borderWidth: 1,
  },
  dropdownSearchInput: {
    flex: 1,
    fontSize: 13.5,
    paddingVertical: 0,
  },
  dropdownList: {
    padding: 8,
  },
  dropdownEmpty: {
    textAlign: "center",
    fontSize: 13.5,
    paddingVertical: 20,
  },
  dropdownItem: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderRadius: RADIUS.md,
  },
  dropdownItemTop: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    flexWrap: "wrap",
  },
  dropdownItemLabel: {
    fontSize: 14,
  },
  dropdownItemDesc: {
    fontSize: 12,
    lineHeight: 17,
  },
  chipRow: {
    flexDirection: "row",
    gap: 8,
    paddingVertical: 2,
  },
  chipWrap: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  chip: {
    paddingHorizontal: 11,
    paddingVertical: 7,
    borderRadius: RADIUS.md,
    borderCurve: "continuous",
    borderWidth: 1,
  },
  chipText: {
    fontSize: 12.5,
    fontWeight: "500",
  },
  emptyCard: {
    alignItems: "center",
    paddingVertical: 28,
    paddingHorizontal: 20,
    gap: 10,
  },
  emptyTitle: {
    fontSize: 16,
    fontWeight: "600",
    textAlign: "center",
  },
  emptyDesc: {
    fontSize: 13.5,
    lineHeight: 20,
    textAlign: "center",
    maxWidth: 420,
  },
  emptyActions: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 10,
    marginTop: 6,
    justifyContent: "center",
  },
  loadingBlock: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 10,
    paddingVertical: 32,
  },
  loadingText: {
    fontSize: 13.5,
  },
});
