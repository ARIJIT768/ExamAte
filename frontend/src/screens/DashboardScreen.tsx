import React, { useCallback, useEffect, useState } from "react";
import { Platform, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import {
  ArrowUp,
  BookOpen,
  ChevronRight,
  FileText,
  FolderUp,
  Layers,
  Printer,
  Wallet,
} from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import {
  AppButton,
  Badge,
  Card,
  LoadingBlock,
  PageHeader,
  ResponsiveGrid,
} from "../components/ui";
import { UploadDocumentModal } from "../components/UploadDocumentModal";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { api } from "../lib/api";
import type { Conversation, DocumentItem, UsageAccount } from "../types";
import type { RootStackParamList } from "../navigation/types";
import { RADIUS } from "../theme/colors";

export function DashboardScreen() {
  const { user } = useAuth();
  const { colors } = useTheme();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();

  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [chats, setChats] = useState<Conversation[]>([]);
  const [usage, setUsage] = useState<UsageAccount | null>(null);
  const [quickPrompt, setQuickPrompt] = useState("");
  const [loading, setLoading] = useState(true);
  const [uploadOpen, setUploadOpen] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [docList, chatList, usageSummary] = await Promise.all([
        api.getDocuments(),
        api.getConversations(),
        api.getUsageSummary().catch(() => null),
      ]);
      setDocs(docList);
      setChats(chatList);
      if (usageSummary) setUsage(usageSummary.account);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleQuickAsk = () => {
    const cleaned = quickPrompt.trim();
    if (!cleaned) {
      navigation.navigate("Chat", {});
      return;
    }
    setQuickPrompt("");
    navigation.navigate("Chat", { initialPrompt: cleaned });
  };

  const firstName = user?.full_name?.split(" ")[0] || "Student";

  return (
    <AppShell activeRoute="Dashboard">
      <PageHeader
        title={`Good to see you, ${firstName}`}
        subtitle={
          [
            user?.profile?.university_name,
            user?.profile?.course_name,
            user?.profile?.semester_name,
          ]
            .filter(Boolean)
            .join(" · ") || "Your personal semester study workspace"
        }
        right={
          <AppButton
            title="Upload Material"
            variant="outline"
            icon={<FolderUp size={15} color={colors.text} strokeWidth={1.65} />}
            onPress={() => setUploadOpen(true)}
          />
        }
      />

      <Card style={styles.quickAskCard}>
        <Text style={[styles.quickAskLabel, { color: colors.textMuted }]}>
          Ask your Study Assistant · 1 pt per question
        </Text>
        <View style={styles.quickAskRow}>
          <TextInput
            placeholder="Ask a 2-mark definition, 10-mark derivation, or summarize a chapter..."
            placeholderTextColor={colors.textMuted}
            value={quickPrompt}
            onChangeText={setQuickPrompt}
            onKeyPress={(e) => {
              if (Platform.OS === "web" && e.nativeEvent.key === "Enter") {
                e.preventDefault();
                handleQuickAsk();
              }
            }}
            style={[
              styles.quickAskInput,
              {
                backgroundColor: colors.bgElevated,
                borderColor: colors.border,
                color: colors.text,
              },
            ]}
          />
          <Pressable
            onPress={handleQuickAsk}
            style={[styles.quickAskSend, { backgroundColor: colors.accent }]}
            accessibilityLabel="Ask Study Assistant"
          >
            <ArrowUp size={17} color="#ffffff" strokeWidth={2.2} />
          </Pressable>
        </View>
      </Card>

      {loading ? (
        <LoadingBlock label="Loading your study workspace..." />
      ) : (
        <>
          <View
            style={[
              styles.statsStrip,
              { backgroundColor: colors.bgCard, borderColor: colors.border },
            ]}
          >
            <View style={styles.statCell}>
              <Text style={[styles.statValue, { color: colors.text }]}>{docs.length}</Text>
              <Text style={[styles.statLabel, { color: colors.textMuted }]}>Uploaded PDFs</Text>
            </View>
            <View style={[styles.statDivider, { backgroundColor: colors.border }]} />
            <View style={styles.statCell}>
              <Text style={[styles.statValue, { color: colors.text }]}>{chats.length}</Text>
              <Text style={[styles.statLabel, { color: colors.textMuted }]}>Study Chats</Text>
            </View>
            <View style={[styles.statDivider, { backgroundColor: colors.border }]} />
            <View style={styles.statCell}>
              <Text style={[styles.statValue, { color: colors.accent }]}>
                {usage ? usage.credits_remaining : "—"}
              </Text>
              <Text style={[styles.statLabel, { color: colors.textMuted }]}>
                Monthly Study Points Left
              </Text>
            </View>
          </View>

          <View style={styles.listSection}>
            <Text style={[styles.listSectionTitle, { color: colors.text }]}>Study Tools</Text>
            <View
              style={[
                styles.groupedRows,
                { backgroundColor: colors.bgCard, borderColor: colors.border },
              ]}
            >
              {[
                {
                  label: "Notes & Flashcards",
                  meta: "2–3 pts",
                  route: "StudyStudio" as const,
                  icon: Layers,
                  tint: colors.accentSoft,
                  fg: colors.accent,
                },
                {
                  label: "Printable Downloads",
                  meta: "1 PDF credit",
                  route: "Exports" as const,
                  icon: Printer,
                  tint: colors.skySoft,
                  fg: colors.sky,
                },
                {
                  label: "Subjects & Syllabus",
                  meta: "MAKAUT",
                  route: "Academics" as const,
                  icon: BookOpen,
                  tint: colors.successSoft,
                  fg: colors.success,
                },
                {
                  label: "Usage & Plans",
                  meta: usage ? `${usage.credits_remaining} pts left` : "",
                  route: "UsageAndPlans" as const,
                  icon: Wallet,
                  tint: colors.warningSoft,
                  fg: colors.warning,
                },
              ].map((item, idx, arr) => {
                const RowIcon = item.icon;
                return (
                  <Pressable
                    key={item.route}
                    onPress={() => navigation.navigate(item.route)}
                    style={[
                      styles.toolRow,
                      idx < arr.length - 1 && {
                        borderBottomWidth: 1,
                        borderBottomColor: colors.border,
                      },
                    ]}
                  >
                    <View style={[styles.toolIconBox, { backgroundColor: item.tint }]}>
                      <RowIcon size={15} color={item.fg} strokeWidth={1.8} />
                    </View>
                    <Text style={[styles.toolLabel, { color: colors.text }]}>{item.label}</Text>
                    {item.meta ? (
                      <Text style={[styles.toolMeta, { color: colors.textMuted }]}>
                        {item.meta}
                      </Text>
                    ) : null}
                    <ChevronRight size={16} color={colors.textMuted} strokeWidth={1.7} />
                  </Pressable>
                );
              })}
            </View>
          </View>

          <ResponsiveGrid minItemWidth={300}>
            <Card>
              <View style={styles.sectionHeader}>
                <Text style={[styles.sectionTitle, { color: colors.text }]}>Recent Chats</Text>
                <Pressable onPress={() => navigation.navigate("Conversations")}>
                  <Text style={[styles.linkText, { color: colors.accent }]}>View all</Text>
                </Pressable>
              </View>
              {chats.length === 0 ? (
                <Text style={[styles.emptyLine, { color: colors.textMuted }]}>
                  No chats yet. Ask a question above to begin your first session.
                </Text>
              ) : (
                chats.slice(0, 4).map((c) => (
                  <Pressable
                    key={c.id}
                    onPress={() => navigation.navigate("Chat", { conversationId: c.id })}
                    style={[styles.rowItem, { borderBottomColor: colors.border }]}
                  >
                    <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                      <Text style={[styles.rowTitle, { color: colors.text }]} numberOfLines={1}>
                        {c.title}
                      </Text>
                      <Text style={[styles.rowSub, { color: colors.textMuted }]} numberOfLines={1}>
                        {c.last_message_preview || `${c.message_count} messages`}
                      </Text>
                    </View>
                    {c.subject_code ? <Badge label={c.subject_code} tone="accent" /> : null}
                  </Pressable>
                ))
              )}
            </Card>

            <Card>
              <View style={styles.sectionHeader}>
                <Text style={[styles.sectionTitle, { color: colors.text }]}>
                  Recent Study PDFs
                </Text>
                <Pressable onPress={() => navigation.navigate("Documents")}>
                  <Text style={[styles.linkText, { color: colors.accent }]}>Manage</Text>
                </Pressable>
              </View>
              {docs.length === 0 ? (
                <Text style={[styles.emptyLine, { color: colors.textMuted }]}>
                  Upload lecture notes or past papers to ground answers in your class material.
                </Text>
              ) : (
                docs.slice(0, 4).map((doc) => (
                  <View key={doc.id} style={[styles.rowItem, { borderBottomColor: colors.border }]}>
                    <FileText size={16} color={colors.accent} strokeWidth={1.65} />
                    <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                      <Text style={[styles.rowTitle, { color: colors.text }]} numberOfLines={1}>
                        {doc.original_filename}
                      </Text>
                      <Text style={[styles.rowSub, { color: colors.textMuted }]}>
                        {doc.page_count} pages · {doc.processing_status}
                      </Text>
                    </View>
                    <Badge
                      label={doc.processing_status === "completed" ? "Ready" : doc.processing_status}
                      tone={doc.processing_status === "completed" ? "success" : "default"}
                    />
                  </View>
                ))
              )}
            </Card>
          </ResponsiveGrid>
        </>
      )}

      <UploadDocumentModal
        visible={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={() => void loadData()}
      />
    </AppShell>
  );
}

const styles = StyleSheet.create({
  quickAskCard: {
    gap: 8,
  },
  quickAskLabel: {
    fontSize: 12.5,
    fontWeight: "600",
  },
  quickAskRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  quickAskInput: {
    flex: 1,
    minWidth: 0,
    borderWidth: 1,
    borderRadius: RADIUS.lg,
    paddingHorizontal: 14,
    paddingVertical: 11,
    fontSize: 14,
  },
  quickAskSend: {
    width: 40,
    height: 40,
    borderRadius: RADIUS.pill,
    alignItems: "center",
    justifyContent: "center",
  },
  statLabel: {
    fontSize: 11.5,
    fontWeight: "500",
    textAlign: "center",
  },
  statValue: {
    fontSize: 22,
    fontWeight: "700",
    letterSpacing: -0.4,
  },
  statsStrip: {
    flexDirection: "row",
    alignItems: "center",
    borderRadius: RADIUS.lg,
    borderWidth: 1,
    paddingVertical: 14,
  },
  statCell: {
    flex: 1,
    minWidth: 0,
    alignItems: "center",
    gap: 3,
    paddingHorizontal: 6,
  },
  statDivider: {
    width: 1,
    height: 32,
  },
  listSection: {
    gap: 8,
  },
  listSectionTitle: {
    fontSize: 15,
    fontWeight: "600",
  },
  groupedRows: {
    borderRadius: RADIUS.lg,
    borderWidth: 1,
    overflow: "hidden",
  },
  toolRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    minHeight: 48,
  },
  toolIconBox: {
    width: 28,
    height: 28,
    borderRadius: 7,
    alignItems: "center",
    justifyContent: "center",
  },
  toolLabel: {
    flex: 1,
    fontSize: 14.5,
    fontWeight: "500",
  },
  toolMeta: {
    fontSize: 12.5,
  },
  shortcutCard: {
    height: "100%",
    borderRadius: RADIUS.lg,
    borderWidth: 1,
    padding: 15,
    gap: 7,
  },
  shortcutTitle: {
    fontSize: 14.5,
    fontWeight: "600",
  },
  shortcutDesc: {
    fontSize: 12.5,
    lineHeight: 18,
  },
  sectionHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 4,
  },
  sectionTitle: {
    fontSize: 15,
    fontWeight: "600",
  },
  linkText: {
    fontSize: 13,
    fontWeight: "600",
  },
  emptyLine: {
    fontSize: 13,
    lineHeight: 19,
    paddingVertical: 8,
  },
  rowItem: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingVertical: 10,
    borderBottomWidth: 1,
  },
  rowTitle: {
    fontSize: 13.5,
    fontWeight: "600",
  },
  rowSub: {
    fontSize: 12,
  },
});
