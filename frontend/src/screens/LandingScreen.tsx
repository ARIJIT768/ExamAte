import React, { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { SafeAreaView, useSafeAreaInsets } from "react-native-safe-area-context";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import {
  ArrowRight,
  BookOpen,
  FileCheck2,
  Layers,
  MessageSquare,
  Moon,
  Printer,
  Sun,
} from "lucide-react-native";
import { BrandMark } from "../components/BrandMark";
import { AppButton, Card } from "../components/ui";
import { useTheme } from "../context/ThemeContext";
import type { RootStackParamList } from "../navigation/types";
import { RADIUS } from "../theme/colors";

const PREVIEW_TABS = [
  {
    key: "assistant",
    label: "Study Assistant",
    title: "Ask questions across your own class notes",
    summary:
      "Get clear step-by-step answers shaped for 2-mark, 5-mark, and 10-mark exam questions, with exact page numbers from the PDFs you uploaded.",
    sampleQ: "Explain Dijkstra's shortest path algorithm for a 10-mark university answer.",
    sampleA:
      "Definition, relaxation rule, priority queue walkthrough on a sample weighted graph, and time complexity O((V + E) log V) — referenced from your Lecture 4 Notes (p. 12).",
    icon: MessageSquare,
  },
  {
    key: "mock",
    label: "Mock Exams",
    title: "Full question papers matching your syllabus pattern",
    summary:
      "Generate section-by-section mock papers tailored to your semester units, difficulty level, and official university marks split.",
    sampleQ: "PCC-CS404 Design & Analysis of Algorithms — 70 Marks Mock Paper",
    sampleA:
      "Group A: 10 short questions (10 marks) · Group B: 3 medium questions (15 marks) · Group C: 3 long problem-solving questions (45 marks), complete with model answers.",
    icon: FileCheck2,
  },
  {
    key: "flashcards",
    label: "Notes & Flashcards",
    title: "Turn heavy chapters into quick revision sheets and cards",
    summary:
      "Create crisp unit definitions, key formulas, and active-recall flashcards you can flip and mark mastered before exam week.",
    sampleQ: "Unit 3 · Dynamic Programming",
    sampleA:
      "12 flashcards created · Optimal substructure, memoization vs tabulation, 0/1 Knapsack recurrence, and matrix chain order.",
    icon: Layers,
  },
  {
    key: "exports",
    label: "Printable Downloads",
    title: "Clean exam-ready PDFs for offline revision",
    summary:
      "Download neatly typeset question papers, teacher-style answer keys, and revision notes ready to print or read on any tablet.",
    sampleQ: "Algorithms_Mock_Paper_Key.pdf",
    sampleA:
      "Formatted with clean question numbering, mark breakdowns, and step-by-step scoring guides.",
    icon: Printer,
  },
] as const;

export function LandingScreen() {
  const { colors, isDark, toggleTheme } = useTheme();
  const { width } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const isMobile = width < 720;
  const isWide = width >= 840;
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const [activeTab, setActiveTab] = useState<(typeof PREVIEW_TABS)[number]["key"]>("assistant");

  const currentTab = PREVIEW_TABS.find((t) => t.key === activeTab) ?? PREVIEW_TABS[0];

  if (isMobile) {
    return (
      <SafeAreaView style={[styles.root, { backgroundColor: colors.bg }]}>
        <View style={styles.mobileWrap}>
          <View style={styles.mobileTop}>
            <Pressable
              onPress={toggleTheme}
              style={[
                styles.mobileThemeBtn,
                { backgroundColor: colors.bgCard, borderColor: colors.border },
              ]}
              accessibilityLabel="Toggle theme"
            >
              {isDark ? (
                <Sun size={16} color={colors.text} strokeWidth={1.7} />
              ) : (
                <Moon size={16} color={colors.text} strokeWidth={1.7} />
              )}
            </Pressable>
          </View>

          <View style={styles.mobileCenter}>
            <BrandMark size={48} color={colors.accent} />
            <Text style={[styles.mobileWordmark, { color: colors.text }]}>ExamAte</Text>
            <Text style={[styles.mobileHeadline, { color: colors.text }]}>
              Study smarter, one concept at a time.
            </Text>
            <Text style={[styles.mobileTagline, { color: colors.textMuted }]}>
              Study from your own syllabus, class notes, and past papers with source-grounded AI.
            </Text>
          </View>

          <View
            style={[
              styles.mobileActions,
              { paddingBottom: Math.max(20, insets.bottom + 8) },
            ]}
          >
            <Pressable
              onPress={() => navigation.navigate("Register")}
              style={({ pressed }) => [
                styles.mobilePrimaryBtn,
                { backgroundColor: colors.accent, opacity: pressed ? 0.9 : 1 },
              ]}
            >
              <Text style={styles.mobilePrimaryText}>Get started</Text>
            </Pressable>
            <Pressable
              onPress={() => navigation.navigate("Login")}
              style={({ pressed }) => [
                styles.mobileSecondaryBtn,
                {
                  borderColor: colors.borderStrong,
                  backgroundColor: colors.bgCard,
                  opacity: pressed ? 0.85 : 1,
                },
              ]}
            >
              <Text style={[styles.mobileSecondaryText, { color: colors.text }]}>
                I already have an account
              </Text>
            </Pressable>
            <Text style={[styles.privacyNote, { color: colors.textMuted }]}>
              Your uploaded PDFs and study notes stay private to your workspace.
            </Text>
          </View>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={[styles.root, { backgroundColor: colors.bg }]}>
      <ScrollView
        contentContainerStyle={[
          styles.container,
          { paddingHorizontal: isWide ? 20 : 14 },
        ]}
      >
        <View style={[styles.navbar, { borderBottomColor: colors.border }]}>
          <View style={styles.brandRow}>
            <BrandMark size={28} color={colors.accent} />
            <Text style={[styles.brandName, { color: colors.text }]}>ExamAte</Text>
          </View>
          <View style={styles.navActions}>
            <Pressable
              onPress={toggleTheme}
              style={[
                styles.themeBtn,
                { borderColor: colors.border, backgroundColor: colors.bgCard },
              ]}
              accessibilityLabel="Toggle theme"
            >
              {isDark ? (
                <Sun size={15} color={colors.text} strokeWidth={1.65} />
              ) : (
                <Moon size={15} color={colors.text} strokeWidth={1.65} />
              )}
            </Pressable>
            <AppButton
              title="I already have an account"
              variant="outline"
              small
              onPress={() => navigation.navigate("Login")}
            />
          </View>
        </View>

        <View style={styles.hero}>
          <Text
            style={[
              styles.heroTitle,
              {
                color: colors.text,
                fontSize: isWide ? 32 : 24,
                lineHeight: isWide ? 40 : 31,
              },
            ]}
          >
            Study smarter, one concept at a time.
          </Text>
          <Text
            style={[
              styles.heroSub,
              {
                color: colors.textMuted,
                fontSize: isWide ? 16 : 14.5,
                lineHeight: isWide ? 24 : 21,
              },
            ]}
          >
            Study from your own syllabus, class notes, and past papers in one calm workspace.
            Upload PDFs, practice with university-pattern mock tests, and download clean study sheets.
          </Text>
          <View style={styles.heroButtons}>
            <AppButton
              title="Get started"
              icon={<ArrowRight size={15} color="#ffffff" strokeWidth={1.75} />}
              onPress={() => navigation.navigate("Register")}
            />
          </View>
        </View>

        <Card style={styles.previewCard}>
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            style={{ flexGrow: 0, flexShrink: 0 }}
            contentContainerStyle={styles.tabBar}
          >
            {PREVIEW_TABS.map((tab) => {
              const active = tab.key === activeTab;
              const Icon = tab.icon;
              return (
                <Pressable
                  key={tab.key}
                  onPress={() => setActiveTab(tab.key)}
                  style={[
                    styles.tabBtn,
                    {
                      backgroundColor: active ? colors.accentSoft : colors.bgElevated,
                      borderColor: active ? colors.accent : colors.border,
                    },
                  ]}
                >
                  <Icon
                    size={15}
                    color={active ? colors.accent : colors.textMuted}
                    strokeWidth={1.65}
                  />
                  <Text
                    style={[
                      styles.tabLabel,
                      { color: active ? colors.accent : colors.text },
                    ]}
                  >
                    {tab.label}
                  </Text>
                </Pressable>
              );
            })}
          </ScrollView>

          <View style={[styles.previewBody, isWide && styles.previewBodyWide]}>
            <View style={styles.previewCopy}>
              <Text style={[styles.previewTitle, { color: colors.text }]}>
                {currentTab.title}
              </Text>
              <Text style={[styles.previewSummary, { color: colors.textMuted }]}>
                {currentTab.summary}
              </Text>
            </View>
            <View
              style={[
                styles.sampleBox,
                { backgroundColor: colors.bgElevated, borderColor: colors.border },
              ]}
            >
              <Text style={[styles.sampleQ, { color: colors.text }]}>
                {currentTab.sampleQ}
              </Text>
              <Text style={[styles.sampleA, { color: colors.textMuted }]}>
                {currentTab.sampleA}
              </Text>
            </View>
          </View>
        </Card>

        <View style={[styles.pillars, isWide && styles.pillarsWide]}>
          <View style={[styles.pillarCard, { borderTopColor: colors.border }]}>
            <Text style={[styles.pillarTitle, { color: colors.text }]}>
              Grounded in your notes
            </Text>
            <Text style={[styles.pillarText, { color: colors.textMuted }]}>
              Every answer cites the exact file and page from your uploaded PDFs so you never
              have to guess where a point came from.
            </Text>
          </View>
          <View style={[styles.pillarCard, { borderTopColor: colors.border }]}>
            <Text style={[styles.pillarTitle, { color: colors.text }]}>
              Exam-length practice
            </Text>
            <Text style={[styles.pillarText, { color: colors.textMuted }]}>
              Switch between 2-mark definitions, 5-mark explanations, 10-mark derivations, and
              full timed mock papers.
            </Text>
          </View>
          <View style={[styles.pillarCard, { borderTopColor: colors.border }]}>
            <Text style={[styles.pillarTitle, { color: colors.text }]}>
              Ready to print or share
            </Text>
            <Text style={[styles.pillarText, { color: colors.textMuted }]}>
              Export revision guides and answer keys as clean PDFs, or share selected notes
              privately with study partners.
            </Text>
          </View>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  container: {
    paddingHorizontal: 20,
    paddingBottom: 40,
    maxWidth: 1080,
    width: "100%",
    alignSelf: "center",
    gap: 24,
  },
  navbar: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "space-between",
    alignItems: "center",
    paddingVertical: 14,
    borderBottomWidth: 1,
    gap: 12,
  },
  brandRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  brandName: {
    fontSize: 18,
    fontWeight: "700",
    letterSpacing: -0.3,
  },
  navActions: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    gap: 8,
  },
  themeBtn: {
    padding: 8,
    borderRadius: RADIUS.md,
    borderWidth: 1,
  },
  hero: {
    paddingTop: 12,
    gap: 12,
    maxWidth: 740,
  },
  heroTitle: {
    fontSize: 32,
    fontWeight: "700",
    lineHeight: 40,
    letterSpacing: -0.6,
  },
  heroSub: {
    fontSize: 16,
    lineHeight: 24,
  },
  heroButtons: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 10,
    marginTop: 6,
  },
  previewCard: {
    padding: 18,
    gap: 16,
  },
  tabBar: {
    flexDirection: "row",
    gap: 8,
  },
  tabBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 7,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: RADIUS.md,
    borderWidth: 1,
  },
  tabLabel: {
    fontSize: 13,
    fontWeight: "600",
  },
  previewBody: {
    gap: 16,
  },
  previewBodyWide: {
    flexDirection: "row",
    alignItems: "stretch",
  },
  previewCopy: {
    flex: 1,
    minWidth: 0,
    gap: 8,
    justifyContent: "center",
  },
  previewTitle: {
    fontSize: 18,
    fontWeight: "600",
  },
  previewSummary: {
    fontSize: 14,
    lineHeight: 21,
  },
  sampleBox: {
    flex: 1,
    minWidth: 0,
    borderRadius: RADIUS.md,
    borderWidth: 1,
    padding: 14,
    gap: 8,
  },
  sampleQ: {
    fontSize: 14,
    fontWeight: "600",
  },
  sampleA: {
    fontSize: 13.5,
    lineHeight: 20,
  },
  pillars: {
    gap: 20,
    paddingTop: 8,
  },
  pillarsWide: {
    flexDirection: "row",
  },
  pillarCard: {
    flex: 1,
    minWidth: 0,
    borderTopWidth: 1,
    paddingTop: 14,
    gap: 6,
  },
  pillarTitle: {
    fontSize: 15.5,
    fontWeight: "600",
  },
  pillarText: {
    fontSize: 13.5,
    lineHeight: 20,
  },
  mobileWrap: {
    flex: 1,
    paddingHorizontal: 24,
  },
  mobileTop: {
    alignItems: "flex-end",
    paddingTop: 10,
  },
  mobileThemeBtn: {
    width: 38,
    height: 38,
    borderRadius: 19,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  mobileCenter: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    gap: 12,
    paddingHorizontal: 12,
  },
  mobileWordmark: {
    fontSize: 22,
    fontWeight: "700",
    letterSpacing: -0.4,
    marginTop: 4,
  },
  mobileHeadline: {
    fontSize: 26,
    fontWeight: "700",
    lineHeight: 33,
    letterSpacing: -0.5,
    textAlign: "center",
    maxWidth: 320,
  },
  mobileTagline: {
    fontSize: 15,
    lineHeight: 22,
    textAlign: "center",
    maxWidth: 300,
  },
  privacyNote: {
    fontSize: 12,
    textAlign: "center",
    marginTop: 4,
  },
  mobileActions: {
    gap: 10,
    paddingTop: 12,
  },
  mobilePrimaryBtn: {
    height: 50,
    borderRadius: 999,
    alignItems: "center",
    justifyContent: "center",
  },
  mobilePrimaryText: {
    color: "#ffffff",
    fontSize: 15.5,
    fontWeight: "600",
  },
  mobileSecondaryBtn: {
    height: 50,
    borderRadius: 999,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  mobileSecondaryText: {
    fontSize: 15.5,
    fontWeight: "600",
  },
});
