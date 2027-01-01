import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  FlatList,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  useWindowDimensions,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useNavigation, useRoute, type RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import {
  ArrowUp,
  BookOpen,
  CheckSquare,
  FileSearch,
  FolderUp,
  Menu,
  PanelLeft,
  Search,
  SlidersHorizontal,
  Square,
  SquarePen,
  Trash2,
  X,
} from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import { BrandMark } from "../components/BrandMark";
import { ConfirmModal } from "../components/ConfirmModal";
import { MarkdownBlock } from "../components/MarkdownBlock";
import { SourceDetailModal } from "../components/SourceDetailModal";
import { UploadDocumentModal } from "../components/UploadDocumentModal";
import { ErrorState, LoadingBlock, ResponsiveGrid, SelectDropdown, type SelectOption } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api, peekApiList } from "../lib/api";
import { useReducedMotion } from "../lib/useReducedMotion";
import type { ChatMessage, Conversation, DocumentItem, ExamMode, MessageSource, Subject } from "../types";
import type { RootStackParamList } from "../navigation/types";
import { RADIUS, type ThemePalette } from "../theme/colors";

const SEARCH_MODES: Array<SelectOption & { value: ExamMode; cost: number }> = [
  {
    value: "normal",
    label: "Balanced Answer",
    description: "Clear, step-by-step explanation tailored to your notes.",
    badge: "1 pt",
    cost: 1,
  },
  {
    value: "exam_10",
    label: "10-Mark Exam Answer",
    description: "Detailed university long answer with structure and conclusion.",
    badge: "10M · 2 pts",
    cost: 2,
  },
  {
    value: "short_5",
    label: "5-Mark Answer",
    description: "Focused medium answer covering core steps and examples.",
    badge: "5M · 2 pts",
    cost: 2,
  },
  {
    value: "short_2",
    label: "2-Mark Definition",
    description: "Direct, concise definition or formula for short questions.",
    badge: "2M · 1 pt",
    cost: 1,
  },
  {
    value: "summary",
    label: "Chapter Summary",
    description: "Bullet-point recap for fast revision before an exam.",
    badge: "2 pts",
    cost: 2,
  },
  {
    value: "mcq",
    label: "Practice MCQs",
    description: "Multiple-choice practice questions with answers.",
    badge: "3 pts",
    cost: 3,
  },
  {
    value: "revision_notes",
    label: "Revision Sheet",
    description: "Key terms, formulas, and common exam pitfalls.",
    badge: "3 pts",
    cost: 3,
  },
  {
    value: "practice",
    label: "Probable Questions",
    description: "Likely exam questions organized by difficulty.",
    badge: "3 pts",
    cost: 3,
  },
  {
    value: "evaluate",
    label: "Check My Answer",
    description: "Compare your written draft against expected marking points.",
    badge: "2 pts",
    cost: 2,
  },
];

const MARK_OPTIONS: SelectOption[] = [
  { value: "2", label: "2 Marks" },
  { value: "5", label: "5 Marks" },
  { value: "10", label: "10 Marks" },
  { value: "15", label: "15 Marks" },
];

type SearchScope = "all" | "selected_docs";

function groundingBadge(status?: ChatMessage["grounding_status"]): {
  label: string;
  tone: "success" | "warning" | "default";
} {
  if (status === "grounded") return { label: "From your notes", tone: "success" };
  if (status === "partially_grounded") return { label: "Partially from notes", tone: "warning" };
  if (status === "insufficient_sources") return { label: "General syllabus", tone: "default" };
  return { label: "Verified", tone: "default" };
}

const ChatMessageRow = React.memo(function ChatMessageRow({
  msg,
  isWide,
  colors,
  onSelectSource,
}: {
  msg: ChatMessage;
  isWide: boolean;
  colors: ThemePalette;
  onSelectSource: (src: MessageSource) => void;
}) {
  const isUser = msg.sender === "user";
  const badge = groundingBadge(msg.grounding_status);

  if (isUser) {
    return (
      <View
        style={[
          styles.userBubble,
          {
            maxWidth: isWide ? "78%" : "86%",
            backgroundColor: colors.accentSoft,
            borderColor: colors.accentSoftStrong,
          },
        ]}
      >
        <Text selectable style={[styles.userMsgText, { color: colors.text }]}>
          {msg.content}
        </Text>
      </View>
    );
  }

  return (
    <View style={styles.assistantTurn}>
      <View style={styles.assistantHeader}>
        <Text style={[styles.assistantName, { color: colors.text }]}>ExamAte</Text>
        <Text style={[styles.assistantGrounding, { color: colors.textMuted }]}>
          {badge.label}
        </Text>
      </View>

      <View style={styles.assistantBody}>
        <MarkdownBlock content={msg.content} />
      </View>

      {msg.sources?.length > 0 ? (
        <View style={styles.citationsRow}>
          {msg.sources.map((src, idx) => (
            <Pressable
              key={idx}
              onPress={() => onSelectSource(src)}
              accessibilityRole="button"
              accessibilityLabel={`View source ${src.document_name} page ${src.page_number}`}
              style={({ pressed }) => [
                styles.citationPill,
                {
                  backgroundColor: pressed ? colors.accentSoft : colors.bgCard,
                  borderColor: pressed ? colors.accent : colors.border,
                },
              ]}
            >
              <FileSearch size={12} color={colors.accent} strokeWidth={1.7} />
              <Text style={[styles.citationText, { color: colors.textMuted }]}>
                {src.document_name} · p.{src.page_number}
              </Text>
            </Pressable>
          ))}
        </View>
      ) : null}
    </View>
  );
});

export function ChatScreen() {
  const route = useRoute<RouteProp<RootStackParamList, "Chat">>();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const { user } = useAuth();
  const { colors } = useTheme();
  const { showToast } = useToast();
  const { width } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const reducedMotion = useReducedMotion();
  const isWide = width >= 960;
  const isSheetMobile = width < 720;
  const listRef = useRef<FlatList<ChatMessage>>(null);
  const streamBufRef = useRef("");
  const streamFlushTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const justCreatedConvIdRef = useRef<string | null>(null);
  const lastSyncedConvIdRef = useRef<string | null>(null);
  const sendingRef = useRef(false);

  const cachedConvs = peekApiList<Conversation>("/chat/conversations/");
  const [conversations, setConversations] = useState<Conversation[]>(() => cachedConvs ?? []);
  const [activeConvId, setActiveConvId] = useState<string | null>(
    () => route.params?.conversationId || (!route.params?.initialPrompt ? cachedConvs?.[0]?.id ?? null : null)
  );
  const activeConvIdRef = useRef<string | null>(activeConvId);
  activeConvIdRef.current = activeConvId;

  const [messages, setMessages] = useState<ChatMessage[]>(() =>
    activeConvId ? peekApiList<ChatMessage>(`/chat/conversations/${activeConvId}/messages/`) ?? [] : []
  );
  const [subjects, setSubjects] = useState<Subject[]>(() =>
    peekApiList<Subject>(
      user?.profile?.current_semester
        ? `/academics/subjects/?semester=${user.profile.current_semester}`
        : "/academics/subjects/"
    ) ?? []
  );
  const [docs, setDocs] = useState<DocumentItem[]>(() => {
    const own = peekApiList<DocumentItem>("/documents/") ?? [];
    const shared = peekApiList<DocumentItem>("/documents/shared/") ?? [];
    return [...own, ...shared].filter((d) => d.processing_status === "completed");
  });
  const [selectedSubject, setSelectedSubject] = useState(route.params?.subjectId || "");
  const [searchScope, setSearchScope] = useState<SearchScope>("all");
  const [selectedDocs, setSelectedDocs] = useState<string[]>([]);
  const [mode, setMode] = useState<ExamMode>("normal");
  const [prompt, setPrompt] = useState(route.params?.initialPrompt || "");
  const [studentAnswer, setStudentAnswer] = useState("");
  const [maxMarks, setMaxMarks] = useState("10");
  const [liveReply, setLiveReply] = useState(true);
  const [streamingText, setStreamingText] = useState("");
  const [composerFocused, setComposerFocused] = useState(false);
  const [sending, setSending] = useState(false);
  const [failedTurn, setFailedTurn] = useState<{
    prompt: string;
    mode: ExamMode;
    error: string;
  } | null>(null);
  const [loading, setLoading] = useState(() => !cachedConvs);
  const [loadError, setLoadError] = useState("");
  const [historyOpen, setHistoryOpen] = useState(false);
  const [sourcesModalOpen, setSourcesModalOpen] = useState(false);
  const [sourceQuery, setSourceQuery] = useState("");
  const [activeSource, setActiveSource] = useState<MessageSource | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    setLoadError("");
    try {
      const [convList, subjList, ownDocs, sharedDocs] = await Promise.all([
        api.getConversations(),
        api.getSubjects(
          user?.profile?.current_semester
            ? { semester: user.profile.current_semester }
            : undefined
        ),
        api.getDocuments(),
        api.getSharedDocuments(),
      ]);
      setConversations(convList);
      setSubjects(subjList);
      const readyDocs = [...ownDocs, ...sharedDocs].filter(
        (d) => d.processing_status === "completed"
      );
      setDocs(readyDocs);
      if (route.params?.conversationId) {
        setActiveConvId(route.params.conversationId);
      } else if (convList[0] && !activeConvIdRef.current && !route.params?.initialPrompt) {
        setActiveConvId(convList[0].id);
      }
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load study assistant.");
    } finally {
      setLoading(false);
    }
  }, [
    route.params?.conversationId,
    route.params?.initialPrompt,
    user?.profile?.current_semester,
  ]);

  useEffect(() => {
    void loadWorkspace();
    return () => {
      if (streamFlushTimerRef.current) clearTimeout(streamFlushTimerRef.current);
    };
  }, [loadWorkspace]);

  useEffect(() => {
    if (route.params?.subjectId) {
      setSelectedSubject(route.params.subjectId);
    }
    if (route.params?.initialPrompt) {
      setActiveConvId(null);
      setMessages([]);
      setPrompt(route.params.initialPrompt);
    }
  }, [route.params?.initialPrompt, route.params?.subjectId]);

  useEffect(() => {
    if (!activeConvId) {
      setMessages([]);
      return;
    }
    if (justCreatedConvIdRef.current === activeConvId) {
      justCreatedConvIdRef.current = null;
      return;
    }
    const cachedMsgs = peekApiList<ChatMessage>(`/chat/conversations/${activeConvId}/messages/`);
    if (cachedMsgs) {
      setMessages(cachedMsgs);
    }
    api
      .getMessages(activeConvId)
      .then((msgs) => {
        setMessages(msgs);
        setTimeout(() => listRef.current?.scrollToEnd({ animated: false }), 40);
      })
      .catch(() => {});
  }, [activeConvId]);

  useEffect(() => {
    if (!activeConvId) {
      lastSyncedConvIdRef.current = null;
      return;
    }
    if (lastSyncedConvIdRef.current === activeConvId) {
      return;
    }
    const conv = conversations.find((c) => c.id === activeConvId);
    if (!conv) return;
    lastSyncedConvIdRef.current = activeConvId;
    if (justCreatedConvIdRef.current === activeConvId) {
      return;
    }
    setSelectedSubject(conv.subject || "");
    if (conv.selected_document_ids?.length) {
      setSelectedDocs(conv.selected_document_ids);
      setSearchScope("selected_docs");
    } else {
      setSelectedDocs([]);
      setSearchScope("all");
    }
  }, [activeConvId, conversations]);

  const starterPrompts = useMemo(() => {
    const primarySubj = subjects.find((s) => s.id === selectedSubject) || subjects[0];
    const subjLabel = primarySubj ? primarySubj.name : "my current subject";
    return [
      {
        title: `10-mark exam answer`,
        text: `Write a structured 10-mark exam answer on a core topic from ${subjLabel}.`,
        mode: "exam_10" as ExamMode,
      },
      {
        title: `Quick chapter summary`,
        text: `Summarize the most important definitions and formulas from ${subjLabel}.`,
        mode: "summary" as ExamMode,
      },
      {
        title: `Practice MCQs`,
        text: `Give me 5 university-level practice MCQs from ${subjLabel} with explanations.`,
        mode: "mcq" as ExamMode,
      },
      {
        title: `Likely exam questions`,
        text: `What are the high-weightage questions likely to appear in ${subjLabel}?`,
        mode: "practice" as ExamMode,
      },
    ];
  }, [selectedSubject, subjects]);

  const subjectOptions: SelectOption[] = useMemo(
    () => [
      { value: "", label: "All Subjects", description: "Search across your whole semester" },
      ...subjects.map((s) => ({
        value: s.id,
        label: `${s.code} · ${s.name}`,
        description: s.semester_name,
      })),
    ],
    [subjects]
  );

  const filteredDocs = useMemo(() => {
    const q = sourceQuery.trim().toLowerCase();
    if (!q) return docs;
    return docs.filter((d) => d.original_filename.toLowerCase().includes(q));
  }, [docs, sourceQuery]);

  const activeDocScope = searchScope === "selected_docs" ? selectedDocs : [];

  const handleNewChat = async () => {
    lastSyncedConvIdRef.current = null;
    justCreatedConvIdRef.current = null;
    setActiveConvId(null);
    setMessages([]);
    setFailedTurn(null);
    setStreamingText("");
    setHistoryOpen(false);
  };

  const handleDeleteConv = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteConversation(deleteTarget);
      const remaining = conversations.filter((c) => c.id !== deleteTarget);
      setConversations(remaining);
      if (activeConvId === deleteTarget) {
        setActiveConvId(remaining[0]?.id || null);
      }
      showToast("Chat deleted", "info");
    } catch {
      showToast("Failed to delete chat", "error");
    } finally {
      setDeleteTarget(null);
    }
  };

  const toggleDocScope = (docId: string) => {
    setSearchScope("selected_docs");
    setSelectedDocs((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    );
  };

  const handleSend = async (overridePrompt?: string, overrideMode?: ExamMode) => {
    const cleanPrompt = (overridePrompt ?? prompt).trim();
    const activeMode = overrideMode ?? mode;
    if (!cleanPrompt || sendingRef.current) return;

    if (activeMode === "evaluate" && !studentAnswer.trim()) {
      showToast("Paste your written practice answer above before checking it.", "error");
      return;
    }

    sendingRef.current = true;
    setSending(true);
    setFailedTurn(null);
    streamBufRef.current = "";
    setStreamingText("");

    let convId = activeConvId;
    let optimisticUser: ChatMessage | null = null;

    try {
      if (!convId) {
        const created = await api.createConversation({
          title: cleanPrompt.slice(0, 60),
          subject: selectedSubject || null,
          selected_document_ids: activeDocScope,
        });
        justCreatedConvIdRef.current = created.id;
        lastSyncedConvIdRef.current = created.id;
        setConversations((prev) => [created, ...prev]);
        convId = created.id;
        setActiveConvId(convId);
      }

      optimisticUser = {
        id: `tmp_${Date.now()}`,
        conversation: convId,
        sender: "user",
        content: cleanPrompt,
        mode: activeMode,
        ai_model: "",
        has_sufficient_context: true,
        sources: [],
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, optimisticUser!]);
      if (!overridePrompt) setPrompt("");
      setTimeout(() => listRef.current?.scrollToEnd({ animated: true }), 40);

      if (liveReply && activeMode !== "evaluate") {
        await api.streamMessage(
          convId,
          {
            prompt: cleanPrompt,
            mode: activeMode,
            subject_id: selectedSubject || null,
            selected_document_ids: activeDocScope,
          },
          {
            onToken: (tok) => {
              streamBufRef.current += tok;
              if (!streamFlushTimerRef.current) {
                streamFlushTimerRef.current = setTimeout(() => {
                  streamFlushTimerRef.current = null;
                  setStreamingText(streamBufRef.current);
                }, 55);
              }
            },
            onDone: (data) => {
              if (streamFlushTimerRef.current) {
                clearTimeout(streamFlushTimerRef.current);
                streamFlushTimerRef.current = null;
              }
              streamBufRef.current = "";
              setStreamingText("");
              setMessages((prev) => [
                ...prev.filter((m) => m.id !== optimisticUser?.id),
                data.user_message,
                data.assistant_message,
              ]);
              void api.getConversations().then(setConversations).catch(() => {});
            },
          }
        );
      } else {
        const res = await api.sendMessage(convId, {
          prompt: cleanPrompt,
          mode: activeMode,
          subject_id: selectedSubject || null,
          selected_document_ids: activeDocScope,
          student_answer: activeMode === "evaluate" ? studentAnswer : undefined,
          max_marks: activeMode === "evaluate" ? Number(maxMarks) || 10 : undefined,
        });
        setMessages((prev) => [
          ...prev.filter((m) => m.id !== optimisticUser?.id),
          res.user_message,
          res.assistant_message,
        ]);
        void api.getConversations().then(setConversations).catch(() => {});
      }
      setTimeout(() => listRef.current?.scrollToEnd({ animated: true }), 80);
    } catch (err) {
      if (streamFlushTimerRef.current) {
        clearTimeout(streamFlushTimerRef.current);
        streamFlushTimerRef.current = null;
      }
      streamBufRef.current = "";
      setStreamingText("");
      if (optimisticUser) {
        setMessages((prev) => prev.filter((m) => m.id !== optimisticUser?.id));
      }
      if (!overridePrompt) {
        setPrompt(cleanPrompt);
      }
      const errMsg = err instanceof Error ? err.message : "Could not send message";
      setFailedTurn({ prompt: cleanPrompt, mode: activeMode, error: errMsg });
      showToast(errMsg, "error");
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  };

  const activeConv = conversations.find((c) => c.id === activeConvId);
  const firstName = user?.full_name?.split(" ")[0] || "Student";
  const activeModeCost = SEARCH_MODES.find((m) => m.value === mode)?.cost ?? 1;

  const scopeSummaryLabel =
    searchScope === "selected_docs" && selectedDocs.length > 0
      ? `${selectedDocs.length} PDF${selectedDocs.length > 1 ? "s" : ""} focused`
      : "All Notes & Syllabus";

  const historyListContent = (
    <View
      style={[
        styles.historyPane,
        { backgroundColor: colors.bgSidebar, borderRightColor: colors.border },
      ]}
    >
      <View style={[styles.historyHeader, { borderBottomColor: colors.border }]}>
        <Text style={[styles.historyTitle, { color: colors.text }]}>Recent Chats</Text>
        {loading ? <ActivityIndicator size="small" color={colors.accent} /> : null}
      </View>

      <ScrollView contentContainerStyle={styles.historyScroll}>
        {conversations.length === 0 ? (
          <Text style={[styles.historyEmpty, { color: colors.textMuted }]}>
            No saved chats yet.
          </Text>
        ) : (
          conversations.map((c) => {
            const active = c.id === activeConvId;
            return (
              <View
                key={c.id}
                style={[
                  styles.convRow,
                  {
                    backgroundColor: active ? colors.accentSoft : "transparent",
                    borderColor: active ? colors.accentSoftStrong : "transparent",
                  },
                ]}
              >
                <Pressable
                  style={{ flex: 1, minWidth: 0 }}
                  onPress={() => {
                    setActiveConvId(c.id);
                    setHistoryOpen(false);
                  }}
                >
                  <Text
                    style={[
                      styles.convRowTitle,
                      { color: active ? colors.accent : colors.text },
                    ]}
                    numberOfLines={1}
                  >
                    {c.title}
                  </Text>
                  <Text style={[styles.convRowSub, { color: colors.textMuted }]} numberOfLines={1}>
                    {c.subject_code ? `${c.subject_code} · ` : ""}
                    {c.message_count} messages
                  </Text>
                </Pressable>
                <Pressable onPress={() => setDeleteTarget(c.id)} hitSlop={8}>
                  <Trash2 size={14} color={colors.textMuted} strokeWidth={1.65} />
                </Pressable>
              </View>
            );
          })
        )}
      </ScrollView>
    </View>
  );

  return (
    <AppShell
      activeRoute="Chat"
      noScroll
      renderMobileHeader={(openDrawer) => (
        <View
          style={[
            styles.mobileChatTopBar,
            { backgroundColor: colors.bg, borderBottomColor: colors.border },
          ]}
        >
          <View style={styles.topHeaderLeft}>
            <Pressable
              onPress={openDrawer}
              style={styles.mobileHeaderIconBtn}
              hitSlop={6}
              accessibilityLabel="Open navigation menu"
            >
              <Menu size={19} color={colors.text} strokeWidth={1.8} />
            </Pressable>
            <Pressable
              onPress={() => setHistoryOpen((v) => !v)}
              style={[
                styles.mobileHistoryBtn,
                { backgroundColor: colors.bgCard, borderColor: colors.border },
              ]}
              hitSlop={4}
              accessibilityLabel="Toggle recent chats"
            >
              <PanelLeft size={15} color={colors.text} strokeWidth={1.75} />
            </Pressable>
          </View>

          <View style={styles.topHeaderRight}>
            <SelectDropdown
              compact
              maxWidth={152}
              placeholder="Subject"
              options={subjectOptions}
              value={selectedSubject}
              onChange={setSelectedSubject}
              leadingIcon={<BookOpen size={13} color={colors.accent} strokeWidth={1.75} />}
            />
            <Pressable
              onPress={() => void handleNewChat()}
              style={[
                styles.mobileHistoryBtn,
                { backgroundColor: colors.bgCard, borderColor: colors.border },
              ]}
              hitSlop={4}
              accessibilityLabel="Start new chat"
            >
              <SquarePen size={15} color={colors.text} strokeWidth={1.75} />
            </Pressable>
          </View>
        </View>
      )}
    >
      <View style={styles.layout}>
        {isWide && historyOpen ? <View style={styles.historyRail}>{historyListContent}</View> : null}

        <KeyboardAvoidingView
          style={styles.mainStage}
          behavior={Platform.OS === "ios" ? "padding" : undefined}
          keyboardVerticalOffset={Platform.OS === "ios" ? 56 : 0}
        >
          {isWide ? (
            <View
              style={[
                styles.topHeader,
                {
                  borderBottomWidth: 1,
                  borderBottomColor: colors.border,
                  backgroundColor: colors.bg,
                  paddingHorizontal: 16,
                },
              ]}
            >
              <View style={styles.topHeaderLeft}>
                <Pressable
                  onPress={() => setHistoryOpen((v) => !v)}
                  style={[
                    styles.iconCircleBtn,
                    { backgroundColor: colors.bgCard, borderColor: colors.border },
                  ]}
                  accessibilityLabel="Toggle recent chats"
                >
                  <PanelLeft size={16} color={colors.text} strokeWidth={1.7} />
                </Pressable>
                <Text style={[styles.headerTitle, { color: colors.text }]} numberOfLines={1}>
                  {activeConv ? activeConv.title : "Study Assistant"}
                </Text>
              </View>

              <View style={styles.topHeaderRight}>
                <View
                  style={[
                    styles.autoPill,
                    { backgroundColor: colors.bgCard, borderColor: colors.border },
                  ]}
                >
                  <Text style={[styles.autoPillText, { color: colors.textMuted }]}>Auto</Text>
                </View>
                <SelectDropdown
                  compact
                  maxWidth={220}
                  placeholder="Subject"
                  options={subjectOptions}
                  value={selectedSubject}
                  onChange={setSelectedSubject}
                  leadingIcon={<BookOpen size={13} color={colors.accent} strokeWidth={1.75} />}
                />
                <Pressable
                  onPress={() => void handleNewChat()}
                  style={[
                    styles.iconCircleBtn,
                    { backgroundColor: colors.bgCard, borderColor: colors.border },
                  ]}
                  accessibilityLabel="Start new chat"
                >
                  <SquarePen size={16} color={colors.text} strokeWidth={1.7} />
                </Pressable>
              </View>
            </View>
          ) : null}

          {loadError && conversations.length === 0 && messages.length === 0 ? (
            <View style={[styles.threadScroll, styles.centerLoading, { paddingHorizontal: 16 }]}>
              <ErrorState message={loadError} onRetry={() => void loadWorkspace()} />
            </View>
          ) : loading && activeConvId && messages.length === 0 ? (
            <View style={[styles.threadScroll, styles.centerLoading]}>
              <LoadingBlock label="Loading study assistant..." />
            </View>
          ) : messages.length === 0 && !streamingText && !sending ? (
            <ScrollView
              style={styles.threadScroll}
              contentInsetAdjustmentBehavior="automatic"
              contentContainerStyle={[
                styles.threadContent,
                {
                  paddingHorizontal: isWide ? 16 : 12,
                  paddingVertical: isWide ? 20 : 12,
                },
              ]}
              keyboardShouldPersistTaps="handled"
            >
              <View style={styles.welcomeWrap}>
                <BrandMark size={isSheetMobile ? 34 : 28} color={colors.accent} />
                <Text
                  style={[
                    styles.welcomeHeading,
                    {
                      color: colors.text,
                      fontSize: isWide ? 24 : 20,
                      lineHeight: isWide ? 31 : 26,
                    },
                  ]}
                >
                  What would you like to study, {firstName}?
                </Text>
                {!isSheetMobile ? (
                  <Text style={[styles.welcomeSub, { color: colors.textMuted }]}>
                    Select an answer format or search specific PDFs from your library.
                  </Text>
                ) : null}

                {isSheetMobile ? (
                  <ScrollView
                    horizontal
                    showsHorizontalScrollIndicator={false}
                    style={styles.mobileStarterScroll}
                    contentContainerStyle={styles.mobileStarterRow}
                  >
                    {starterPrompts.map((item, idx) => (
                      <Pressable
                        key={idx}
                        onPress={() => {
                          setMode(item.mode);
                          setPrompt(item.text);
                        }}
                        style={({ pressed }) => [
                          styles.mobileStarterChip,
                          {
                            backgroundColor: colors.bgCard,
                            borderColor: pressed ? colors.accent : colors.border,
                          },
                        ]}
                      >
                        <Text style={[styles.mobileStarterText, { color: colors.text }]}>
                          {item.title}
                        </Text>
                      </Pressable>
                    ))}
                  </ScrollView>
                ) : (
                  <View style={styles.starterGridWrap}>
                    <ResponsiveGrid minItemWidth={260} maxColumns={2} gap={10}>
                      {starterPrompts.map((item, idx) => (
                        <Pressable
                          key={idx}
                          onPress={() => {
                            setMode(item.mode);
                            setPrompt(item.text);
                          }}
                          style={({ pressed }) => [
                            styles.starterCard,
                            {
                              backgroundColor: colors.bgCard,
                              borderColor: pressed ? colors.accent : colors.border,
                            },
                          ]}
                        >
                          <Text style={[styles.starterTitle, { color: colors.text }]}>
                            {item.title}
                          </Text>
                          <Text
                            style={[styles.starterText, { color: colors.textMuted }]}
                            numberOfLines={2}
                          >
                            {item.text}
                          </Text>
                        </Pressable>
                      ))}
                    </ResponsiveGrid>
                  </View>
                )}
              </View>
            </ScrollView>
          ) : (
            <FlatList
              ref={listRef}
              data={messages}
              keyExtractor={(item) => item.id}
              style={styles.threadScroll}
              contentInsetAdjustmentBehavior="automatic"
              contentContainerStyle={[
                styles.threadListContent,
                {
                  paddingHorizontal: isWide ? 16 : 12,
                  paddingVertical: isWide ? 20 : 12,
                },
              ]}
              keyboardShouldPersistTaps="handled"
              initialNumToRender={12}
              maxToRenderPerBatch={8}
              windowSize={9}
              renderItem={({ item }) => (
                <View style={styles.messageItemWrap}>
                  <ChatMessageRow
                    msg={item}
                    isWide={isWide}
                    colors={colors}
                    onSelectSource={setActiveSource}
                  />
                </View>
              )}
              ListFooterComponent={
                streamingText ? (
                  <View style={[styles.messageItemWrap, styles.assistantTurn]}>
                    <View style={styles.assistantHeader}>
                      <Text style={[styles.assistantName, { color: colors.accent }]}>
                        ExamAte · Writing answer...
                      </Text>
                    </View>
                    <View style={styles.assistantBody}>
                      <MarkdownBlock content={streamingText} />
                    </View>
                  </View>
                ) : sending ? (
                  <View style={[styles.messageItemWrap, styles.thinkingRow]}>
                    <ActivityIndicator size="small" color={colors.accent} />
                    <Text style={[styles.thinkingText, { color: colors.textMuted }]}>
                      ExamAte is preparing your answer...
                    </Text>
                  </View>
                ) : undefined
              }
            />
          )}

          <View
            style={[
              styles.composerOuter,
              {
                paddingHorizontal: isWide ? 16 : 10,
                paddingBottom: isWide ? 14 : 8,
              },
            ]}
          >
            {failedTurn ? (
              <View
                style={[
                  styles.retryBanner,
                  { backgroundColor: colors.dangerSoft, borderColor: colors.danger },
                ]}
              >
                <Text
                  selectable
                  style={[styles.retryText, { color: colors.danger }]}
                  numberOfLines={2}
                >
                  {failedTurn.error}
                </Text>
                <Pressable
                  onPress={() => void handleSend(failedTurn.prompt, failedTurn.mode)}
                  style={[styles.retryBtn, { backgroundColor: colors.danger }]}
                  accessibilityRole="button"
                  accessibilityLabel="Retry sending message"
                >
                  <Text style={styles.retryBtnText}>Retry</Text>
                </Pressable>
              </View>
            ) : null}

            <View
              style={[
                styles.composerBox,
                {
                  borderRadius: isSheetMobile ? 22 : 16,
                  backgroundColor: colors.bgCard,
                  borderColor: composerFocused ? colors.accent : colors.borderStrong,
                  borderWidth: composerFocused ? 1.5 : 1,
                  boxShadow:
                    colors.mode === "light" ? "0 2px 10px rgba(15, 23, 42, 0.06)" : undefined,
                },
              ]}
            >
              {mode === "evaluate" ? (
                <View style={[styles.evalBox, { borderBottomColor: colors.border }]}>
                  <TextInput
                    placeholder="Paste your written practice answer here to get feedback..."
                    placeholderTextColor={colors.textMuted}
                    multiline
                    value={studentAnswer}
                    onChangeText={setStudentAnswer}
                    style={[
                      styles.evalInput,
                      {
                        backgroundColor: colors.bgElevated,
                        borderColor: colors.border,
                        color: colors.text,
                      },
                    ]}
                  />
                  <View style={styles.evalMarksRow}>
                    <SelectDropdown
                      compact
                      options={MARK_OPTIONS}
                      value={maxMarks}
                      onChange={setMaxMarks}
                      searchable={false}
                    />
                  </View>
                </View>
              ) : null}

              <TextInput
                accessibilityLabel={
                  mode === "evaluate"
                    ? "Enter the exam question"
                    : "Ask anything from your notes, past papers, or syllabus"
                }
                placeholder={
                  mode === "evaluate"
                    ? "Enter the exam question..."
                    : "Ask anything from your notes, past papers, or syllabus..."
                }
                placeholderTextColor={colors.textMuted}
                value={prompt}
                onChangeText={setPrompt}
                onFocus={() => setComposerFocused(true)}
                onBlur={() => setComposerFocused(false)}
                multiline
                onKeyPress={(e) => {
                  if (
                    Platform.OS === "web" &&
                    e.nativeEvent.key === "Enter" &&
                    !(e.nativeEvent as unknown as { shiftKey?: boolean }).shiftKey
                  ) {
                    e.preventDefault();
                    void handleSend();
                  }
                }}
                style={[
                  styles.promptInput,
                  { color: colors.text },
                  Platform.OS === "web" ? ({ outlineStyle: "none" } as unknown as object) : null,
                ]}
              />

              <View style={styles.composerToolbar}>
                <View style={styles.toolbarLeft}>
                  <Pressable
                    onPress={() => setUploadOpen(true)}
                    style={({ pressed }) => [
                      styles.uploadPdfBtn,
                      {
                        backgroundColor: colors.bgElevated,
                        borderColor: pressed ? colors.accent : colors.border,
                      },
                    ]}
                    accessibilityLabel="Upload PDF"
                  >
                    <FolderUp size={13} color={colors.accent} strokeWidth={1.8} />
                    <Text style={[styles.uploadPdfText, { color: colors.text }]}>
                      Upload PDF
                    </Text>
                  </Pressable>

                  <SelectDropdown
                    compact
                    maxWidth={isWide ? 200 : 162}
                    label="Answer Mode"
                    options={SEARCH_MODES}
                    value={mode}
                    onChange={(val) => setMode(val as ExamMode)}
                    searchable={false}
                  />

                  <Pressable
                    onPress={() => setSourcesModalOpen(true)}
                    style={[
                      isSheetMobile ? styles.scopeIconBtn : styles.scopeBtn,
                      {
                        maxWidth: isWide ? 200 : 148,
                        backgroundColor:
                          searchScope === "selected_docs" && selectedDocs.length > 0
                            ? colors.accentSoft
                            : colors.bgElevated,
                        borderColor:
                          searchScope === "selected_docs" && selectedDocs.length > 0
                            ? colors.accent
                            : colors.border,
                      },
                    ]}
                    accessibilityLabel="Search scope and response options"
                  >
                    <SlidersHorizontal
                      size={13}
                      color={
                        searchScope === "selected_docs" && selectedDocs.length > 0
                          ? colors.accent
                          : colors.textMuted
                      }
                      strokeWidth={1.75}
                    />
                    {!isSheetMobile ? (
                      <Text
                        style={[
                          styles.scopeBtnText,
                          {
                            color:
                              searchScope === "selected_docs" && selectedDocs.length > 0
                                ? colors.accent
                                : colors.text,
                          },
                        ]}
                        numberOfLines={1}
                      >
                        {scopeSummaryLabel}
                      </Text>
                    ) : null}
                  </Pressable>
                </View>

                <View style={styles.toolbarRight}>
                  <Text style={[styles.costHint, { color: colors.textMuted }]}>
                    {activeModeCost} {activeModeCost === 1 ? "pt" : "pts"}
                  </Text>
                  {!isSheetMobile ? (
                    <Pressable
                      onPress={() => setLiveReply((v) => !v)}
                      accessibilityRole="button"
                      accessibilityLabel={liveReply ? "Live streaming enabled" : "Instant reply enabled"}
                      accessibilityState={{ selected: liveReply }}
                      hitSlop={6}
                      style={[
                        styles.liveToggle,
                        {
                          borderColor: liveReply ? colors.accentSoftStrong : colors.border,
                          backgroundColor: liveReply ? colors.accentSoft : "transparent",
                        },
                      ]}
                    >
                      <Text
                        style={[
                          styles.liveToggleText,
                          { color: liveReply ? colors.accent : colors.textMuted },
                        ]}
                      >
                        {liveReply ? "Live" : "Instant"}
                      </Text>
                    </Pressable>
                  ) : null}

                  <Pressable
                    onPress={() => void handleSend()}
                    disabled={!prompt.trim() || sending}
                    hitSlop={6}
                    accessibilityRole="button"
                    accessibilityState={{ disabled: !prompt.trim() || sending }}
                    style={[
                      styles.sendCircle,
                      {
                        backgroundColor:
                          !prompt.trim() || sending ? colors.borderStrong : colors.accent,
                      },
                    ]}
                    accessibilityLabel="Send question"
                  >
                    {sending ? (
                      <ActivityIndicator size="small" color="#ffffff" />
                    ) : (
                      <ArrowUp size={17} color="#ffffff" strokeWidth={2.2} />
                    )}
                  </Pressable>
                </View>
              </View>
            </View>
          </View>
        </KeyboardAvoidingView>
      </View>

      {!isWide && historyOpen ? (
        <Modal
          visible={historyOpen}
          transparent
          animationType={reducedMotion ? "none" : "fade"}
          onRequestClose={() => setHistoryOpen(false)}
        >
          <View style={styles.drawerBackdrop}>
            <View
              style={[
                styles.drawerPanel,
                {
                  backgroundColor: colors.bg,
                  paddingTop: Math.max(8, insets.top),
                  paddingBottom: Math.max(8, insets.bottom),
                },
              ]}
            >
              <Pressable
                onPress={() => setHistoryOpen(false)}
                accessibilityRole="button"
                accessibilityLabel="Close recent chats"
                hitSlop={10}
                style={styles.drawerClose}
              >
                <X size={18} color={colors.text} strokeWidth={1.75} />
              </Pressable>
              {historyListContent}
            </View>
            <Pressable style={{ flex: 1 }} onPress={() => setHistoryOpen(false)} />
          </View>
        </Modal>
      ) : null}

      {sourcesModalOpen ? (
        <Modal
          visible={sourcesModalOpen}
          transparent
          animationType={reducedMotion ? "none" : isSheetMobile ? "slide" : "fade"}
          onRequestClose={() => setSourcesModalOpen(false)}
        >
        <Pressable
          style={[styles.modalBackdrop, isSheetMobile && styles.modalBackdropMobile]}
          onPress={() => setSourcesModalOpen(false)}
        >
          <Pressable
            onPress={(e) => e.stopPropagation()}
            style={[
              styles.sourcesModal,
              isSheetMobile && [
                styles.sourcesModalMobile,
                { paddingBottom: Math.max(18, insets.bottom + 8) },
              ],
              { backgroundColor: colors.bgCard, borderColor: colors.border },
            ]}
          >
            <View style={[styles.sourcesHeader, { borderBottomColor: colors.border }]}>
              <Text style={[styles.sourcesTitle, { color: colors.text }]}>Search Scope</Text>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                <Pressable
                  onPress={() => setSourcesModalOpen(false)}
                  style={[styles.scopeDonePill, { backgroundColor: colors.accent }]}
                  accessibilityRole="button"
                  accessibilityLabel="Apply search scope"
                >
                  <Text style={styles.scopeDoneText}>Done</Text>
                </Pressable>
                <Pressable
                  onPress={() => setSourcesModalOpen(false)}
                  accessibilityRole="button"
                  accessibilityLabel="Close search scope"
                  hitSlop={10}
                >
                  <X size={18} color={colors.textMuted} strokeWidth={1.75} />
                </Pressable>
              </View>
            </View>

            <View style={styles.scopeChoices}>
              <Pressable
                onPress={() => setSearchScope("all")}
                style={[
                  styles.scopeChoiceCard,
                  {
                    backgroundColor:
                      searchScope === "all" ? colors.accentSoft : colors.bgElevated,
                    borderColor: searchScope === "all" ? colors.accent : colors.border,
                  },
                ]}
              >
                <Text style={[styles.scopeChoiceTitle, { color: colors.text }]}>
                  All Notes & Syllabus
                </Text>
                <Text style={[styles.scopeChoiceDesc, { color: colors.textMuted }]}>
                  Search across all your uploaded PDFs plus official university syllabus units.
                </Text>
              </Pressable>

              <Pressable
                onPress={() => setSearchScope("selected_docs")}
                style={[
                  styles.scopeChoiceCard,
                  {
                    backgroundColor:
                      searchScope === "selected_docs" ? colors.accentSoft : colors.bgElevated,
                    borderColor:
                      searchScope === "selected_docs" ? colors.accent : colors.border,
                  },
                ]}
              >
                <Text style={[styles.scopeChoiceTitle, { color: colors.text }]}>
                  Focus Specific PDFs ({selectedDocs.length} selected)
                </Text>
                <Text style={[styles.scopeChoiceDesc, { color: colors.textMuted }]}>
                  Restrict answers strictly to the documents you check below.
                </Text>
              </Pressable>
            </View>

            {docs.length > 0 ? (
              <>
                <View
                  style={[
                    styles.sourceSearchBox,
                    { backgroundColor: colors.bgElevated, borderColor: colors.border },
                  ]}
                >
                  <Search size={14} color={colors.textMuted} strokeWidth={1.75} />
                  <TextInput
                    placeholder="Filter your uploaded PDFs..."
                    placeholderTextColor={colors.textMuted}
                    value={sourceQuery}
                    onChangeText={setSourceQuery}
                    style={[styles.sourceSearchInput, { color: colors.text }]}
                  />
                </View>

                <FlatList
                  data={filteredDocs}
                  keyExtractor={(item) => item.id}
                  style={styles.docsChecklist}
                  keyboardShouldPersistTaps="handled"
                  renderItem={({ item: doc }) => {
                    const checked = selectedDocs.includes(doc.id);
                    return (
                      <Pressable
                        onPress={() => toggleDocScope(doc.id)}
                        style={[styles.docCheckRow, { borderBottomColor: colors.border }]}
                      >
                        {checked ? (
                          <CheckSquare size={17} color={colors.accent} strokeWidth={1.75} />
                        ) : (
                          <Square size={17} color={colors.textMuted} strokeWidth={1.75} />
                        )}
                        <View style={{ flex: 1, minWidth: 0 }}>
                          <Text
                            style={[styles.docCheckTitle, { color: colors.text }]}
                            numberOfLines={1}
                          >
                            {doc.original_filename}
                          </Text>
                          <Text style={[styles.docCheckMeta, { color: colors.textMuted }]}>
                            {doc.page_count} pages · {doc.document_category}
                          </Text>
                        </View>
                      </Pressable>
                    );
                  }}
                />
              </>
            ) : (
              <View style={{ gap: 10, paddingTop: 4 }}>
                <Text style={[styles.noDocsText, { color: colors.textMuted }]}>
                  No ready PDFs uploaded yet. Upload class notes or past papers to focus your
                  answers.
                </Text>
                <Pressable
                  onPress={() => {
                    setSourcesModalOpen(false);
                    setUploadOpen(true);
                  }}
                  style={[
                    styles.uploadPdfBtn,
                    {
                      alignSelf: "flex-start",
                      backgroundColor: colors.accentSoft,
                      borderColor: colors.accentSoftStrong,
                    },
                  ]}
                >
                  <FolderUp size={13} color={colors.accent} strokeWidth={1.8} />
                  <Text style={[styles.uploadPdfText, { color: colors.accent }]}>
                    Upload PDF
                  </Text>
                </Pressable>
              </View>
            )}
          </Pressable>
        </Pressable>
        </Modal>
      ) : null}

      <SourceDetailModal
        source={activeSource}
        onClose={() => setActiveSource(null)}
        onOpenDocuments={() => navigation.navigate("Documents")}
      />

      {uploadOpen ? (
        <UploadDocumentModal
          visible={uploadOpen}
          onClose={() => setUploadOpen(false)}
          onUploaded={() => void loadWorkspace()}
        />
      ) : null}

      <ConfirmModal
        visible={Boolean(deleteTarget)}
        title="Delete this chat?"
        message="All messages in this conversation will be permanently removed."
        confirmLabel="Delete"
        onConfirm={() => void handleDeleteConv()}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppShell>
  );
}

const styles = StyleSheet.create({
  layout: {
    flex: 1,
    flexDirection: "row",
    minWidth: 0,
    minHeight: 0,
    overflow: "hidden",
  },
  historyRail: {
    width: 248,
    height: "100%",
    minHeight: 0,
  },
  historyPane: {
    flex: 1,
    minHeight: 0,
    borderRightWidth: 1,
  },
  historyHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 14,
    paddingVertical: 12,
    borderBottomWidth: 1,
  },
  historyTitle: {
    fontSize: 13.5,
    fontWeight: "600",
  },
  iconPillBtn: {
    padding: 6,
    borderRadius: RADIUS.md,
    borderWidth: 1,
  },
  historyScroll: {
    padding: 8,
    gap: 4,
  },
  historyEmpty: {
    fontSize: 12.5,
    padding: 12,
  },
  convRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingHorizontal: 10,
    paddingVertical: 8,
    borderRadius: RADIUS.md,
    borderWidth: 1,
  },
  convRowTitle: {
    fontSize: 13,
    fontWeight: "500",
  },
  convRowSub: {
    fontSize: 11,
  },
  mainStage: {
    flex: 1,
    minWidth: 0,
    minHeight: 0,
    overflow: "hidden",
  },
  topHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderBottomWidth: 1,
    gap: 12,
  },
  mobileChatTopBar: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 10,
    height: 52,
    borderBottomWidth: 1,
    gap: 8,
  },
  mobileHeaderIconBtn: {
    width: 38,
    height: 38,
    borderRadius: 19,
    alignItems: "center",
    justifyContent: "center",
  },
  mobileHistoryBtn: {
    width: 34,
    height: 34,
    borderRadius: 17,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  topHeaderLeft: {
    flex: 1,
    minWidth: 0,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  topHeaderRight: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  autoPill: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: 9,
    paddingVertical: 5,
    borderRadius: RADIUS.md,
    borderWidth: 1,
    flexShrink: 0,
  },
  autoPillText: {
    fontSize: 12,
    fontWeight: "600",
  },
  iconCircleBtn: {
    width: 36,
    height: 36,
    borderRadius: 18,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  headerTitle: {
    flex: 1,
    minWidth: 0,
    fontSize: 14.5,
    fontWeight: "600",
  },
  threadScroll: {
    flex: 1,
    minHeight: 0,
  },
  centerLoading: {
    justifyContent: "center",
    alignItems: "center",
  },
  threadContent: {
    paddingHorizontal: 16,
    paddingVertical: 20,
    flexGrow: 1,
  },
  threadListContent: {
    flexGrow: 1,
    gap: 16,
  },
  messageItemWrap: {
    maxWidth: 820,
    width: "100%",
    alignSelf: "center",
  },
  thinkingRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingVertical: 6,
  },
  thinkingText: {
    fontSize: 13.5,
    fontWeight: "500",
  },
  welcomeWrap: {
    flex: 1,
    maxWidth: 720,
    width: "100%",
    alignSelf: "center",
    justifyContent: "center",
    alignItems: "center",
    gap: 12,
    paddingVertical: 24,
  },
  welcomeHeading: {
    fontSize: 24,
    fontWeight: "600",
    letterSpacing: -0.4,
    textAlign: "center",
  },
  welcomeSub: {
    fontSize: 14,
    textAlign: "center",
    maxWidth: 480,
    lineHeight: 20,
  },
  mobileStarterScroll: {
    flexGrow: 0,
    flexShrink: 0,
    width: "100%",
    maxHeight: 48,
  },
  mobileStarterRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingHorizontal: 4,
    paddingVertical: 4,
  },
  mobileStarterChip: {
    alignSelf: "center",
    borderWidth: 1,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 14,
    paddingVertical: 8,
  },
  mobileStarterText: {
    fontSize: 13,
    fontWeight: "500",
  },
  starterGridWrap: {
    width: "100%",
    marginTop: 10,
  },
  starterCard: {
    height: "100%",
    borderRadius: RADIUS.lg,
    borderWidth: 1,
    padding: 14,
    gap: 5,
  },
  starterTitle: {
    fontSize: 13.5,
    fontWeight: "600",
  },
  starterText: {
    fontSize: 12.5,
    lineHeight: 18,
  },
  messagesColumn: {
    maxWidth: 820,
    width: "100%",
    alignSelf: "center",
    gap: 18,
  },
  userBubble: {
    alignSelf: "flex-end",
    maxWidth: "80%",
    borderRadius: RADIUS.xl,
    borderCurve: "continuous",
    borderWidth: 1,
    paddingHorizontal: 16,
    paddingVertical: 11,
  },
  userMsgText: {
    fontSize: 14.5,
    lineHeight: 21,
  },
  assistantTurn: {
    gap: 8,
  },
  assistantHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 10,
  },
  assistantName: {
    fontSize: 13,
    fontWeight: "600",
  },
  assistantGrounding: {
    fontSize: 12,
    fontWeight: "500",
  },
  assistantBody: {
    paddingLeft: 0,
  },
  citationsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 6,
    paddingLeft: 0,
    marginTop: 2,
  },
  citationPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    borderWidth: 1,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 9,
    paddingVertical: 4,
  },
  citationText: {
    fontSize: 11.5,
    fontWeight: "500",
  },
  composerOuter: {
    paddingHorizontal: 16,
    paddingBottom: 14,
    paddingTop: 6,
  },
  composerBox: {
    maxWidth: 820,
    width: "100%",
    alignSelf: "center",
    borderRadius: 16,
    borderCurve: "continuous",
    borderWidth: 1,
    paddingHorizontal: 14,
    paddingTop: 10,
    paddingBottom: 10,
    gap: 8,
  },
  evalBox: {
    borderBottomWidth: 1,
    paddingBottom: 8,
    gap: 8,
  },
  evalInput: {
    borderWidth: 1,
    borderRadius: RADIUS.md,
    padding: 10,
    minHeight: 68,
    fontSize: 13.5,
    textAlignVertical: "top",
  },
  evalMarksRow: {
    flexDirection: "row",
    alignItems: "center",
  },
  promptInput: {
    fontSize: 14.5,
    lineHeight: 21,
    minHeight: 42,
    maxHeight: 140,
    paddingVertical: 4,
  },
  composerToolbar: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  toolbarLeft: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    gap: 7,
    flex: 1,
    minWidth: 0,
  },
  toolbarRight: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  costHint: {
    fontSize: 11.5,
    fontWeight: "600",
    fontVariant: ["tabular-nums"],
  },
  retryBanner: {
    maxWidth: 820,
    width: "100%",
    alignSelf: "center",
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 10,
    borderWidth: 1,
    borderRadius: RADIUS.md,
    paddingHorizontal: 12,
    paddingVertical: 8,
    marginBottom: 8,
  },
  retryText: {
    flex: 1,
    fontSize: 12.5,
    fontWeight: "500",
  },
  retryBtn: {
    borderRadius: RADIUS.sm,
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  retryBtnText: {
    color: "#ffffff",
    fontSize: 12.5,
    fontWeight: "600",
  },
  scopeDonePill: {
    borderRadius: RADIUS.pill,
    paddingHorizontal: 12,
    paddingVertical: 5,
  },
  scopeDoneText: {
    color: "#ffffff",
    fontSize: 12.5,
    fontWeight: "600",
  },
  uploadPdfBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    height: 32,
    borderRadius: RADIUS.pill,
    borderWidth: 1,
    paddingHorizontal: 11,
  },
  uploadPdfText: {
    fontSize: 12.5,
    fontWeight: "600",
  },
  scopeBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    borderWidth: 1,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 11,
    height: 32,
    maxWidth: 200,
  },
  scopeIconBtn: {
    width: 32,
    height: 32,
    borderWidth: 1,
    borderRadius: 16,
    alignItems: "center",
    justifyContent: "center",
  },
  scopeBtnText: {
    fontSize: 12.5,
    fontWeight: "600",
    flexShrink: 1,
  },
  liveToggle: {
    borderWidth: 1,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 10,
    height: 32,
    alignItems: "center",
    justifyContent: "center",
  },
  liveToggleText: {
    fontSize: 11.5,
    fontWeight: "600",
  },
  sendCircle: {
    width: 34,
    height: 34,
    borderRadius: RADIUS.pill,
    alignItems: "center",
    justifyContent: "center",
  },
  drawerBackdrop: {
    flex: 1,
    flexDirection: "row",
    backgroundColor: "rgba(15, 23, 42, 0.42)",
  },
  drawerPanel: {
    width: 280,
    height: "100%",
  },
  drawerClose: {
    alignSelf: "flex-end",
    padding: 10,
  },
  modalBackdrop: {
    flex: 1,
    backgroundColor: "rgba(15, 23, 42, 0.42)",
    justifyContent: "center",
    alignItems: "center",
    padding: 16,
  },
  modalBackdropMobile: {
    justifyContent: "flex-end",
    padding: 0,
  },
  sourcesModal: {
    width: "100%",
    maxWidth: 480,
    maxHeight: "82%",
    borderRadius: RADIUS.xl,
    borderWidth: 1,
    overflow: "hidden",
    paddingBottom: 12,
  },
  sourcesModalMobile: {
    maxWidth: "100%",
    borderBottomLeftRadius: 0,
    borderBottomRightRadius: 0,
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    paddingBottom: 18,
  },
  sourcesHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 16,
    paddingVertical: 13,
    borderBottomWidth: 1,
  },
  sourcesTitle: {
    fontSize: 15.5,
    fontWeight: "600",
  },
  scopeChoices: {
    padding: 12,
    gap: 8,
  },
  scopeChoiceCard: {
    borderWidth: 1,
    borderRadius: RADIUS.md,
    padding: 11,
    gap: 3,
  },
  scopeChoiceTitle: {
    fontSize: 13.5,
    fontWeight: "600",
  },
  scopeChoiceDesc: {
    fontSize: 12,
    lineHeight: 17,
  },
  sourceSearchBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    marginHorizontal: 12,
    marginBottom: 8,
    paddingHorizontal: 10,
    paddingVertical: 7,
    borderRadius: RADIUS.md,
    borderWidth: 1,
  },
  sourceSearchInput: {
    flex: 1,
    fontSize: 13,
    paddingVertical: 0,
  },
  docsChecklist: {
    paddingHorizontal: 12,
    maxHeight: 240,
  },
  docCheckRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingVertical: 10,
    borderBottomWidth: 1,
  },
  docCheckTitle: {
    fontSize: 13.5,
    fontWeight: "500",
  },
  docCheckMeta: {
    fontSize: 11.5,
  },
  noDocsText: {
    fontSize: 13,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
});
