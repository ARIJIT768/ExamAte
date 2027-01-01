import React, { useEffect, useState } from "react";
import {
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
} from "react-native";
import { SafeAreaView, useSafeAreaInsets } from "react-native-safe-area-context";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import {
  BookOpen,
  FileCheck2,
  FolderOpen,
  LayoutDashboard,
  Layers,
  LogOut,
  Menu,
  MessageSquare,
  Moon,
  Printer,
  Settings,
  ShieldCheck,
  Sun,
  Users,
  Wallet,
  X,
} from "lucide-react-native";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { api, peekApiCache } from "../lib/api";
import { useReducedMotion } from "../lib/useReducedMotion";
import type { UsageAccount, UsageSummaryResponse } from "../types";
import type { RootStackParamList, RouteName } from "../navigation/types";
import { RADIUS } from "../theme/colors";
import { BrandMark } from "./BrandMark";

interface NavItem {
  route: RouteName;
  label: string;
  group: "Study" | "Library" | "Account";
  icon: React.ComponentType<{ size?: number; color?: string; strokeWidth?: number }>;
  adminOnly?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { route: "Dashboard", label: "Home", group: "Study", icon: LayoutDashboard },
  { route: "Chat", label: "Study Assistant", group: "Study", icon: MessageSquare },
  { route: "MockExams", label: "Mock Exams", group: "Study", icon: FileCheck2 },
  { route: "StudyStudio", label: "Notes & Flashcards", group: "Study", icon: Layers },
  { route: "Exports", label: "Printable Downloads", group: "Study", icon: Printer },
  { route: "Documents", label: "My Notes & PDFs", group: "Library", icon: FolderOpen },
  { route: "Ingestion", label: "PDF Converter", group: "Library", icon: FileCheck2 },
  { route: "SharedDocuments", label: "Shared With Me", group: "Library", icon: Users },
  { route: "Academics", label: "Subjects & Syllabus", group: "Library", icon: BookOpen },
  { route: "UsageAndPlans", label: "Usage & Plans", group: "Account", icon: Wallet },
  { route: "Profile", label: "Profile & Settings", group: "Account", icon: Settings },
  {
    route: "AdminConsole",
    label: "Admin Console",
    group: "Account",
    icon: ShieldCheck,
    adminOnly: true,
  },
];

const GROUPS: Array<NavItem["group"]> = ["Study", "Library", "Account"];

const MOBILE_TABS: Array<{
  route: RouteName;
  label: string;
  icon: React.ComponentType<{ size?: number; color?: string; strokeWidth?: number }>;
}> = [
  { route: "Dashboard", label: "Home", icon: LayoutDashboard },
  { route: "Academics", label: "Study", icon: BookOpen },
  { route: "Chat", label: "AI Tutor", icon: MessageSquare },
  { route: "Documents", label: "Library", icon: FolderOpen },
];

export function AppShell({
  activeRoute,
  children,
  noScroll = false,
  mobileTitle,
  mobileRight,
  renderMobileHeader,
}: {
  activeRoute: RouteName;
  children: React.ReactNode;
  noScroll?: boolean;
  mobileTitle?: string;
  mobileRight?: React.ReactNode;
  renderMobileHeader?: (openDrawer: () => void) => React.ReactNode;
}) {
  const { width } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const isWide = width >= 960;
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [usage, setUsage] = useState<UsageAccount | null>(
    () => peekApiCache<UsageSummaryResponse>("/gateway/usage/")?.account ?? null
  );
  const { user, logout } = useAuth();
  const { colors, isDark, toggleTheme } = useTheme();
  const reducedMotion = useReducedMotion();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();

  useEffect(() => {
    let active = true;
    api
      .getUsageSummary()
      .then((res) => {
        if (active) setUsage(res.account);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const navigateTo = (route: RouteName) => {
    setDrawerOpen(false);
    if (route === activeRoute) {
      return;
    }
    if (
      Platform.OS === "web" &&
      typeof document !== "undefined" &&
      document.activeElement instanceof HTMLElement
    ) {
      document.activeElement.blur();
    }
    navigation.navigate(route as never);
  };

  const visibleNav = NAV_ITEMS.filter((item) => !item.adminOnly || user?.role === "admin");
  const usagePct = usage
    ? Math.min(
        100,
        Math.round((usage.credits_remaining / Math.max(1, usage.monthly_credits_limit)) * 100)
      )
    : 100;

  const sidebarContent = (
    <View
      style={[
        styles.sidebarInner,
        { backgroundColor: colors.bgSidebar, borderRightColor: colors.border },
      ]}
    >
      <View style={[styles.brandRow, { borderBottomColor: colors.border }]}>
        <Pressable onPress={() => navigateTo("Dashboard")} style={styles.brandBtn}>
          <BrandMark size={26} color={colors.accent} />
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={[styles.brandName, { color: colors.text }]} numberOfLines={1}>
              ExamAte
            </Text>
            <Text style={[styles.brandSub, { color: colors.textMuted }]} numberOfLines={1}>
              {user?.profile?.semester_name || user?.profile?.course_name || "Study Workspace"}
            </Text>
          </View>
        </Pressable>
        {!isWide ? (
          <Pressable
            onPress={() => setDrawerOpen(false)}
            accessibilityRole="button"
            accessibilityLabel="Close navigation menu"
            hitSlop={10}
          >
            <X size={18} color={colors.textMuted} strokeWidth={1.75} />
          </Pressable>
        ) : null}
      </View>

      <ScrollView style={styles.navList} contentContainerStyle={styles.navListContent}>
        {GROUPS.map((group) => {
          const items = visibleNav.filter((item) => item.group === group);
          if (items.length === 0) return null;
          return (
            <View key={group} style={styles.navGroup}>
              <Text style={[styles.navGroupLabel, { color: colors.textMuted }]}>{group}</Text>
              {items.map((item) => {
                const active = item.route === activeRoute;
                const Icon = item.icon;
                return (
                  <Pressable
                    key={item.route}
                    onPress={() => navigateTo(item.route)}
                    accessibilityRole="button"
                    accessibilityLabel={item.label}
                    accessibilityState={{ selected: active }}
                    style={({ pressed }) => [
                      styles.navItem,
                      active
                        ? {
                            backgroundColor: colors.accentSoft,
                            borderColor: colors.accentSoftStrong,
                          }
                        : pressed
                        ? { backgroundColor: colors.bgElevated }
                        : undefined,
                    ]}
                  >
                    <Icon
                      size={16}
                      color={active ? colors.accent : colors.textMuted}
                      strokeWidth={1.65}
                    />
                    <Text
                      style={[
                        styles.navLabel,
                        { color: active ? colors.accent : colors.text },
                        active && { fontWeight: "600" },
                      ]}
                      numberOfLines={1}
                    >
                      {item.label}
                    </Text>
                  </Pressable>
                );
              })}
            </View>
          );
        })}
      </ScrollView>

      <View style={[styles.sidebarFooter, { borderTopColor: colors.border }]}>
        {usage ? (
          <Pressable
            onPress={() => navigateTo("UsageAndPlans")}
            style={styles.usageBox}
          >
            <View style={styles.usageHeader}>
              <Text style={[styles.usagePlan, { color: colors.textMuted }]}>
                {usage.plan_tier === "free" ? "Free plan" : `${usage.plan_tier} plan`}
              </Text>
              <Text style={[styles.usagePts, { color: colors.text }]}>
                {usage.credits_remaining} / {usage.monthly_credits_limit}
              </Text>
            </View>
            <View style={[styles.progressTrack, { backgroundColor: colors.border }]}>
              <View
                style={[
                  styles.progressFill,
                  { backgroundColor: colors.accent, width: `${usagePct}%` },
                ]}
              />
            </View>
          </Pressable>
        ) : null}

        {user ? (
          <Pressable
            onPress={() => navigateTo("Profile")}
            style={styles.userLine}
          >
            <View style={[styles.avatarCircle, { backgroundColor: colors.accentSoft }]}>
              <Text style={[styles.avatarText, { color: colors.accent }]}>
                {(user.full_name?.[0] || user.email?.[0] || "S").toUpperCase()}
              </Text>
            </View>
            <View style={{ flex: 1, minWidth: 0 }}>
              <Text style={[styles.userName, { color: colors.text }]} numberOfLines={1}>
                {user.full_name}
              </Text>
              <Text style={[styles.userEmail, { color: colors.textMuted }]} numberOfLines={1}>
                {user.email}
              </Text>
            </View>
          </Pressable>
        ) : null}

        <View style={styles.footerActions}>
          <Pressable
            onPress={toggleTheme}
            accessibilityRole="button"
            accessibilityLabel={isDark ? "Switch to light mode" : "Switch to dark mode"}
            style={[
              styles.iconActionBtn,
              { borderColor: colors.border, backgroundColor: colors.bgCard },
            ]}
          >
            {isDark ? (
              <Sun size={15} color={colors.text} strokeWidth={1.65} />
            ) : (
              <Moon size={15} color={colors.text} strokeWidth={1.65} />
            )}
            <Text style={[styles.footerBtnText, { color: colors.text }]}>
              {isDark ? "Light" : "Dark"}
            </Text>
          </Pressable>
          <Pressable
            onPress={() => void logout()}
            accessibilityRole="button"
            accessibilityLabel="Sign out"
            style={[
              styles.iconActionBtn,
              { borderColor: colors.border, backgroundColor: colors.bgCard },
            ]}
          >
            <LogOut size={15} color={colors.danger} strokeWidth={1.65} />
            <Text style={[styles.footerBtnText, { color: colors.danger }]}>Sign out</Text>
          </Pressable>
        </View>
      </View>
    </View>
  );

  return (
    <SafeAreaView
      style={[styles.root, { backgroundColor: colors.bg }]}
      edges={isWide ? ["top", "bottom"] : ["top"]}
    >
      <View style={styles.shell}>
        {isWide ? <View style={styles.desktopSidebar}>{sidebarContent}</View> : null}

        <View style={styles.mainColumn}>
          {!isWide ? (
            renderMobileHeader ? (
              renderMobileHeader(() => setDrawerOpen(true))
            ) : (
              <View
                style={[
                  styles.mobileTopBar,
                  { backgroundColor: colors.bg, borderBottomColor: colors.border },
                ]}
              >
                <Pressable
                  onPress={() => setDrawerOpen(true)}
                  style={styles.menuButton}
                  hitSlop={6}
                  accessibilityLabel="Open navigation menu"
                >
                  <Menu size={20} color={colors.text} strokeWidth={1.8} />
                </Pressable>
                <View style={styles.mobileTitleRow}>
                  {mobileTitle ? (
                    <Text style={[styles.mobileScreenTitle, { color: colors.text }]} numberOfLines={1}>
                      {mobileTitle}
                    </Text>
                  ) : (
                    <>
                      <BrandMark size={20} color={colors.accent} />
                      <Text style={[styles.mobileBrandText, { color: colors.text }]}>ExamAte</Text>
                    </>
                  )}
                </View>
                <View style={styles.mobileRightSlot}>
                  {mobileRight || (
                    <Pressable
                      onPress={toggleTheme}
                      style={styles.menuButton}
                      hitSlop={6}
                      accessibilityLabel="Toggle color theme"
                    >
                      {isDark ? (
                        <Sun size={18} color={colors.text} strokeWidth={1.75} />
                      ) : (
                        <Moon size={18} color={colors.text} strokeWidth={1.75} />
                      )}
                    </Pressable>
                  )}
                </View>
              </View>
            )
          ) : null}

          {noScroll ? (
            <View style={styles.mainNoScroll}>{children}</View>
          ) : (
            <ScrollView
              style={styles.mainScroll}
              contentInsetAdjustmentBehavior="automatic"
              contentContainerStyle={[
                styles.mainContent,
                {
                  padding: isWide ? 20 : 14,
                  gap: isWide ? 16 : 12,
                },
              ]}
              keyboardShouldPersistTaps="handled"
            >
              {children}
            </ScrollView>
          )}

          {!isWide ? (
            <View
              style={[
                styles.mobileTabBar,
                {
                  backgroundColor: colors.bgCard,
                  borderTopColor: colors.border,
                  paddingBottom: Math.max(8, insets.bottom),
                  boxShadow:
                    colors.mode === "light" ? "0 -1px 8px rgba(15, 23, 42, 0.05)" : undefined,
                },
              ]}
            >
              {MOBILE_TABS.map((tab) => {
                const active = activeRoute === tab.route;
                const TabIcon = tab.icon;
                return (
                  <Pressable
                    key={tab.route}
                    onPress={() => navigateTo(tab.route)}
                    style={styles.mobileTabItem}
                    accessibilityRole="button"
                    accessibilityLabel={tab.label}
                    accessibilityState={{ selected: active }}
                  >
                    <View
                      style={[
                        styles.mobileTabPill,
                        active && { backgroundColor: colors.accentSoft },
                      ]}
                    >
                      <TabIcon
                        size={18}
                        color={active ? colors.accent : colors.textMuted}
                        strokeWidth={active ? 2.1 : 1.65}
                      />
                    </View>
                    <Text
                      style={[
                        styles.mobileTabLabel,
                        {
                          color: active ? colors.accent : colors.textMuted,
                          fontWeight: active ? "600" : "500",
                        },
                      ]}
                      numberOfLines={1}
                    >
                      {tab.label}
                    </Text>
                  </Pressable>
                );
              })}
            </View>
          ) : null}
        </View>
      </View>

      {!isWide && drawerOpen ? (
        <Modal
          visible={drawerOpen}
          transparent
          animationType={reducedMotion ? "none" : "fade"}
          onRequestClose={() => setDrawerOpen(false)}
        >
          <View style={styles.drawerBackdrop}>
            <View style={styles.drawerPanel}>{sidebarContent}</View>
            <Pressable style={styles.drawerDismiss} onPress={() => setDrawerOpen(false)} />
          </View>
        </Modal>
      ) : null}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  shell: {
    flex: 1,
    minHeight: 0,
    flexDirection: "row",
  },
  desktopSidebar: {
    width: 256,
    height: "100%",
    minHeight: 0,
  },
  sidebarInner: {
    flex: 1,
    minHeight: 0,
    borderRightWidth: 1,
  },
  brandRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 14,
    paddingVertical: 13,
    borderBottomWidth: 1,
    gap: 8,
  },
  brandBtn: {
    flex: 1,
    minWidth: 0,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  brandName: {
    fontSize: 16,
    fontWeight: "700",
    letterSpacing: -0.3,
  },
  brandSub: {
    fontSize: 11.5,
  },
  newChatWrap: {
    paddingHorizontal: 12,
    paddingTop: 12,
    paddingBottom: 4,
  },
  newChatBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 7,
    paddingVertical: 9,
    paddingHorizontal: 12,
    borderRadius: RADIUS.md,
    borderWidth: 1,
  },
  newChatText: {
    fontSize: 13,
    fontWeight: "600",
  },
  navList: {
    flex: 1,
  },
  navListContent: {
    paddingHorizontal: 10,
    paddingVertical: 8,
    gap: 12,
  },
  navGroup: {
    gap: 2,
  },
  navGroupLabel: {
    fontSize: 11,
    fontWeight: "600",
    textTransform: "uppercase",
    letterSpacing: 0.6,
    paddingHorizontal: 10,
    paddingBottom: 4,
  },
  navItem: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingHorizontal: 10,
    paddingVertical: 8.5,
    borderRadius: RADIUS.md,
    borderCurve: "continuous",
    borderWidth: 1,
    borderColor: "transparent",
  },
  navLabel: {
    flex: 1,
    fontSize: 13.5,
    fontWeight: "500",
  },
  sidebarFooter: {
    padding: 12,
    borderTopWidth: 1,
    gap: 10,
  },
  usageBox: {
    paddingHorizontal: 4,
    paddingVertical: 4,
    gap: 6,
  },
  usageHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  usagePlan: {
    fontSize: 12,
    fontWeight: "500",
    textTransform: "capitalize",
  },
  usagePts: {
    fontSize: 12,
    fontWeight: "600",
    fontVariant: ["tabular-nums"],
  },
  progressTrack: {
    height: 3,
    borderRadius: 999,
    overflow: "hidden",
  },
  progressFill: {
    height: "100%",
    borderRadius: 999,
  },
  userLine: {
    flexDirection: "row",
    alignItems: "center",
    gap: 9,
    paddingHorizontal: 2,
  },
  avatarCircle: {
    width: 30,
    height: 30,
    borderRadius: 999,
    alignItems: "center",
    justifyContent: "center",
  },
  avatarText: {
    fontSize: 13,
    fontWeight: "700",
  },
  userName: {
    fontSize: 13,
    fontWeight: "600",
  },
  userEmail: {
    fontSize: 11.5,
  },
  footerActions: {
    flexDirection: "row",
    gap: 8,
  },
  iconActionBtn: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    paddingVertical: 8,
    borderRadius: RADIUS.md,
    borderWidth: 1,
  },
  footerBtnText: {
    fontSize: 12.5,
    fontWeight: "600",
  },
  mainColumn: {
    flex: 1,
    minWidth: 0,
    minHeight: 0,
  },
  mainScroll: {
    flex: 1,
    minHeight: 0,
  },
  mainContent: {
    padding: 20,
    gap: 16,
    maxWidth: 1080,
    width: "100%",
    alignSelf: "center",
  },
  mainNoScroll: {
    flex: 1,
    minWidth: 0,
    minHeight: 0,
    width: "100%",
  },
  mobileTopBar: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 10,
    height: 52,
    borderBottomWidth: 1,
    gap: 8,
  },
  menuButton: {
    width: 40,
    height: 40,
    alignItems: "center",
    justifyContent: "center",
    borderRadius: 20,
  },
  mobileTitleRow: {
    flex: 1,
    minWidth: 0,
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  mobileRightSlot: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
  },
  mobileScreenTitle: {
    fontSize: 16.5,
    fontWeight: "600",
    letterSpacing: -0.2,
  },
  mobileBrandText: {
    fontSize: 16,
    fontWeight: "700",
  },
  drawerBackdrop: {
    flex: 1,
    flexDirection: "row",
    backgroundColor: "rgba(15, 23, 42, 0.45)",
  },
  drawerPanel: {
    width: 272,
    height: "100%",
  },
  drawerDismiss: {
    flex: 1,
  },
  mobileTabBar: {
    flexDirection: "row",
    alignItems: "center",
    borderTopWidth: 1,
    paddingHorizontal: 6,
    paddingTop: 6,
    gap: 2,
  },
  mobileTabItem: {
    flex: 1,
    minWidth: 0,
    alignItems: "center",
    justifyContent: "center",
    gap: 2,
    minHeight: 46,
  },
  mobileTabPill: {
    paddingHorizontal: 12,
    paddingVertical: 4,
    borderRadius: 999,
    alignItems: "center",
    justifyContent: "center",
  },
  mobileTabLabel: {
    fontSize: 10.5,
  },
});
