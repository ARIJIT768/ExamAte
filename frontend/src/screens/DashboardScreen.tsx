import React, { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import {
  ArrowRight,
  BookOpen,
  ChevronRight,
  FileCheck2,
  FileText,
  FolderUp,
  Layers,
  MessageSquare,
} from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import {
  AppButton,
  Badge,
  Card,
  ErrorState,
  LoadingBlock,
  OfflineBanner,
  PageHeader,
  ResponsiveGrid,
  SearchInput,
} from "../components/ui";
import { UploadDocumentModal } from "../components/UploadDocumentModal";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { api, peekApiCache, peekApiList } from "../lib/api";
import type { Conversation, DocumentItem, Subject, UsageAccount, UsageSummaryResponse } from "../types";
import type { RootStackParamList } from "../navigation/types";
import { RADIUS } from "../theme/colors";

export function DashboardScreen() {
  const { user } = useAuth();
  const { colors } = useTheme();
  const { width } = useWindowDimensions();
  const isMobile = width < 960;
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();

  const cachedDocs = peekApiList<DocumentItem>("/documents/");
  const cachedChats = peekApiList<Conversation>("/chat/conversations/");
  const cachedUsage = peekApiCache<UsageSummaryResponse>("/gateway/usage/")?.account ?? null;
  const subjectCachePath = user?.profile?.current_semester
    ? `/academics/subjects/?semester=${user.profile.current_semester}`
    : "/academics/subjects/";
  const cachedSubjects = peekApiList<Subject>(subjectCachePath);

  const [docs, setDocs] = useState<DocumentItem[]>(() => cachedDocs ?? []);
  const [chats, setChats] = useState<Conversation[]>(() => cachedChats ?? []);
  const [subjects, setSubjects] = useState<Subject[]>(() => cachedSubjects ?? []);
  const [usage, setUsage] = useState<UsageAccount | null>(() => cachedUsage);
  const [quickPrompt, setQuickPrompt] = useState("");
  const [loading, setLoading] = useState(() => !cachedDocs && !cachedChats);
  const [loadError, setLoadError] = useState("");
  const [uploadOpen, setUploadOpen] = useState(false);

  const loadData = useCallback(async () => {
    setLoadError("");
    try {
      const [docList, chatList, subjList, usageSummary] = await Promise.all([
        api.getDocuments(),
        api.getConversations(),
        api
          .getSubjects(
            user?.profile?.current_semester
              ? { semester: user.profile.current_semester }
              : undefined
          )
          .catch(() => [] as Subject[]),
        api.getUsageSummary().catch(() => null),
      ]);
      setDocs(docList);
      setChats(chatList);
      setSubjects(subjList);
      if (usageSummary) setUsage(usageSummary.account);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load your study workspace.");
    } finally {
      setLoading(false);
    }
  }, [user?.profile?.current_semester]);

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
  const initialLetter = (user?.full_name?.[0] || user?.email?.[0] || "S").toUpperCase();
  const latestChat = chats[0] || null;
  const latestReadyDoc = docs.find((d) => d.processing_status === "completed") || docs[0] || null;

  return (
    <AppShell
      activeRoute="Dashboard"
      mobileTitle="Home"
      mobileRight={
        <Pressable
          onPress={() => navigation.navigate("Profile")}
          style={[
            styles.avatarBtn,
            { backgroundColor: colors.accentSoft, borderColor: colors.accentSoftStrong },
          ]}
          hitSlop={6}
          accessibilityRole="button"
          accessibilityLabel="Open profile and settings"
        >
          <Text style={[styles.avatarBtnText, { color: colors.accent }]}>{initialLetter}</Text>
        </Pressable>
      }
    >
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
          !isMobile ? (
            <AppButton
              title="Upload Material"
              variant="outline"
              icon={<FolderUp size={15} color={colors.text} strokeWidth={1.65} />}
              onPress={() => setUploadOpen(true)}
            />
          ) : undefined
        }
      />

      <View style={styles.searchRow}>
        <View style={{ flex: 1, minWidth: 0 }}>
          <SearchInput
            placeholder="Search a subject, topic or question"
            value={quickPrompt}
            onChangeText={setQuickPrompt}
            onSubmitEditing={handleQuickAsk}
          />
        </View>
        <AppButton
          title="Ask"
          onPress={handleQuickAsk}
          style={styles.searchAskBtn}
        />
      </View>

      {loading ? (
        <LoadingBlock label="Loading your study workspace..." />
      ) : loadError && docs.length === 0 && chats.length === 0 && subjects.length === 0 ? (
        <ErrorState message={loadError} onRetry={() => void loadData()} />
      ) : (
        <>
          <OfflineBanner visible={Boolean(loadError)} />
          <Card>
            <View style={styles.sectionHeader}>
              <Text style={[styles.sectionTitle, { color: colors.text }]}>
                Continue studying
              </Text>
              {usage ? (
                <Pressable onPress={() => navigation.navigate("UsageAndPlans")}>
                  <Badge
                    label={`${usage.credits_remaining} / ${usage.monthly_credits_limit} pts`}
                    tone="accent"
                  />
                </Pressable>
              ) : null}
            </View>
            {latestChat ? (
              <View style={styles.continueRow}>
                <View style={{ flex: 1, minWidth: 0, gap: 3 }}>
                  <Text style={[styles.continueTitle, { color: colors.text }]} numberOfLines={1}>
                    {latestChat.title}
                  </Text>
                  <Text style={[styles.rowSub, { color: colors.textMuted }]} numberOfLines={1}>
                    {latestChat.subject_code ? `${latestChat.subject_code} · ` : ""}
                    {latestChat.last_message_preview || `${latestChat.message_count} messages`}
                  </Text>
                </View>
                <AppButton
                  title="Continue"
                  small
                  icon={<ArrowRight size={14} color="#ffffff" strokeWidth={1.8} />}
                  onPress={() => navigation.navigate("Chat", { conversationId: latestChat.id })}
                />
              </View>
            ) : latestReadyDoc ? (
              <View style={styles.continueRow}>
                <View style={{ flex: 1, minWidth: 0, gap: 3 }}>
                  <Text style={[styles.continueTitle, { color: colors.text }]} numberOfLines={1}>
                    {latestReadyDoc.original_filename}
                  </Text>
                  <Text style={[styles.rowSub, { color: colors.textMuted }]} numberOfLines={1}>
                    {latestReadyDoc.page_count} pages · {latestReadyDoc.document_category}
                  </Text>
                </View>
                <AppButton
                  title="Continue"
                  small
                  icon={<ArrowRight size={14} color="#ffffff" strokeWidth={1.8} />}
                  onPress={() => navigation.navigate("Documents")}
                />
              </View>
            ) : (
              <View style={styles.continueRow}>
                <Text style={[styles.rowSub, { color: colors.textMuted, flex: 1 }]}>
                  Open a subject to start your first study session.
                </Text>
                <AppButton
                  title="Browse subjects"
                  variant="secondary"
                  small
                  onPress={() => navigation.navigate("Academics")}
                />
              </View>
            )}
          </Card>

          <View style={styles.listSection}>
            <Text style={[styles.listSectionTitle, { color: colors.text }]}>Quick actions</Text>
            <View style={styles.quickGrid}>
              {[
                {
                  label: "Ask AI Tutor",
                  meta: "1–3 pts",
                  route: "Chat" as const,
                  icon: MessageSquare,
                  tint: colors.accentSoft,
                  fg: colors.accent,
                },
                {
                  label: "Practise PYQs",
                  meta: "6 pts",
                  route: "MockExams" as const,
                  icon: FileCheck2,
                  tint: colors.skySoft,
                  fg: colors.sky,
                },
                {
                  label: "Make revision notes",
                  meta: "3 pts",
                  route: "StudyStudio" as const,
                  icon: Layers,
                  tint: colors.successSoft,
                  fg: colors.success,
                },
                {
                  label: "Browse subjects",
                  meta: "Syllabus",
                  route: "Academics" as const,
                  icon: BookOpen,
                  tint: colors.warningSoft,
                  fg: colors.warning,
                },
              ].map((item) => {
                const TileIcon = item.icon;
                return (
                  <Pressable
                    key={item.route}
                    onPress={() => navigation.navigate(item.route)}
                    style={({ pressed }) => [
                      styles.quickTile,
                      {
                        backgroundColor: colors.bgCard,
                        borderColor: pressed ? colors.accent : colors.border,
                      },
                    ]}
                  >
                    <View style={[styles.toolIconBox, { backgroundColor: item.tint }]}>
                      <TileIcon size={16} color={item.fg} strokeWidth={1.8} />
                    </View>
                    <Text style={[styles.quickTileLabel, { color: colors.text }]} numberOfLines={1}>
                      {item.label}
                    </Text>
                    <Text style={[styles.toolMeta, { color: colors.textMuted }]}>{item.meta}</Text>
                  </Pressable>
                );
              })}
            </View>
          </View>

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

          {subjects.length > 0 ? (
            <Card>
              <View style={styles.sectionHeader}>
                <Text style={[styles.sectionTitle, { color: colors.text }]}>My subjects</Text>
                <Pressable onPress={() => navigation.navigate("Academics")}>
                  <Text style={[styles.linkText, { color: colors.accent }]}>View all</Text>
                </Pressable>
              </View>
              {subjects.slice(0, 4).map((sub, idx, arr) => (
                <Pressable
                  key={sub.id}
                  onPress={() => navigation.navigate("SubjectDetail", { subjectId: sub.id })}
                  style={[
                    styles.rowItem,
                    idx === arr.length - 1 && { borderBottomWidth: 0 },
                    { borderBottomColor: colors.border },
                  ]}
                >
                  <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                    <Text style={[styles.rowTitle, { color: colors.text }]} numberOfLines={1}>
                      {sub.code} · {sub.name}
                    </Text>
                    <Text style={[styles.rowSub, { color: colors.textMuted }]} numberOfLines={1}>
                      {sub.semester_name} · {sub.units?.length || 0} units
                    </Text>
                  </View>
                  <ChevronRight size={16} color={colors.textMuted} strokeWidth={1.7} />
                </Pressable>
              ))}
            </Card>
          ) : null}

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
    fontSize: 11,
    lineHeight: 14,
    fontWeight: "500",
    textAlign: "center",
  },
  statValue: {
    fontSize: 21,
    fontWeight: "700",
    letterSpacing: -0.4,
    fontVariant: ["tabular-nums"],
  },
  avatarBtn: {
    width: 34,
    height: 34,
    borderRadius: 17,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  avatarBtnText: {
    fontSize: 13.5,
    fontWeight: "700",
  },
  searchRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  searchAskBtn: {
    minHeight: 46,
    paddingHorizontal: 16,
  },
  continueRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 12,
  },
  continueTitle: {
    fontSize: 15,
    fontWeight: "600",
  },
  quickGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 10,
  },
  quickTile: {
    width: "48%",
    flexGrow: 1,
    minWidth: 145,
    borderRadius: RADIUS.lg,
    borderCurve: "continuous",
    borderWidth: 1,
    padding: 14,
    gap: 6,
  },
  quickTileLabel: {
    fontSize: 14,
    fontWeight: "600",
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
