import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import {
  Download,
  FileText,
  FolderUp,
  Layers,
  MessageSquare,
  Printer,
  RefreshCw,
  ScanText,
  Share2,
  SlidersHorizontal,
  Trash2,
  Users,
} from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import { ConfirmModal } from "../components/ConfirmModal";
import { ShareDocumentModal } from "../components/ShareDocumentModal";
import { UploadDocumentModal } from "../components/UploadDocumentModal";
import {
  AppButton,
  Badge,
  Card,
  EmptyState,
  ErrorState,
  InputField,
  LoadingBlock,
  OfflineBanner,
  PageHeader,
  ResponsiveGrid,
  SelectDropdown,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api, peekApiList } from "../lib/api";
import type { RootStackParamList } from "../navigation/types";
import type { DocumentItem, Subject } from "../types";
import { RADIUS } from "../theme/colors";

const CATEGORY_FILTERS = [
  { value: "", label: "All Material Types" },
  { value: "notes", label: "Class Notes" },
  { value: "pyq", label: "Past Papers" },
  { value: "university_paper", label: "University Exam Papers" },
  { value: "syllabus", label: "Syllabus Documents" },
  { value: "reference", label: "Reference Books" },
  { value: "assignment", label: "Assignments" },
];

const STATUS_FILTERS = [
  { value: "", label: "All Statuses" },
  { value: "completed", label: "Ready to Study" },
  { value: "scanned_unsupported", label: "Needs Page Scan" },
  { value: "processing", label: "Preparing" },
  { value: "failed", label: "Needs Attention" },
];

const MOBILE_STATUS_CHIPS = [
  { value: "", label: "All" },
  { value: "completed", label: "Ready" },
  { value: "scanned_unsupported", label: "Needs Scan" },
  { value: "processing", label: "Preparing" },
  { value: "failed", label: "Issues" },
];

export function DocumentsScreen() {
  const { user } = useAuth();
  const { colors } = useTheme();
  const { showToast } = useToast();
  const { width } = useWindowDimensions();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const isCompactMobile = width < 720;

  const cachedDocs = peekApiList<DocumentItem>("/documents/");
  const [docs, setDocs] = useState<DocumentItem[]>(() => cachedDocs ?? []);
  const [subjects, setSubjects] = useState<Subject[]>(() =>
    peekApiList<Subject>(
      user?.profile?.current_semester
        ? `/academics/subjects/?semester=${user.profile.current_semester}`
        : "/academics/subjects/"
    ) ?? []
  );
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [category, setCategory] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [moreFiltersOpen, setMoreFiltersOpen] = useState(false);
  const [loading, setLoading] = useState(() => !cachedDocs);
  const [loadError, setLoadError] = useState("");
  const [uploadOpen, setUploadOpen] = useState(false);
  const [shareDoc, setShareDoc] = useState<DocumentItem | null>(null);
  const [deleteDocId, setDeleteDocId] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search.trim());
    }, 250);
    return () => clearTimeout(timer);
  }, [search]);

  const loadDocs = useCallback(async () => {
    setLoadError("");
    try {
      const [list, subjList] = await Promise.all([
        api.getDocuments({
          search: debouncedSearch || undefined,
          category: category || undefined,
          subject: subjectFilter || undefined,
        }),
        api
          .getSubjects(
            user?.profile?.current_semester
              ? { semester: user.profile.current_semester }
              : undefined
          )
          .catch(() => [] as Subject[]),
      ]);
      setDocs(list);
      setSubjects(subjList);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load your library.");
    } finally {
      setLoading(false);
    }
  }, [category, debouncedSearch, subjectFilter, user?.profile?.current_semester]);

  useEffect(() => {
    void loadDocs();
  }, [loadDocs]);

  const visibleDocs = useMemo(() => {
    if (!statusFilter) return docs;
    if (statusFilter === "processing") {
      return docs.filter(
        (d) => d.processing_status === "processing" || d.processing_status === "pending"
      );
    }
    return docs.filter((d) => d.processing_status === statusFilter);
  }, [docs, statusFilter]);

  const handleScanText = async (doc: DocumentItem) => {
    try {
      await api.ocrDocument(doc.id);
      showToast("Scanning text from pages...", "info");
      void loadDocs();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not scan pages", "error");
    }
  };

  const handleRetry = async (doc: DocumentItem) => {
    try {
      await api.reprocessDocument(doc.id);
      showToast("Preparing file again...", "info");
      void loadDocs();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Retry failed", "error");
    }
  };

  const handleDownload = async (doc: DocumentItem) => {
    try {
      await api.downloadDocument(doc.id, doc.original_filename);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Download failed", "error");
    }
  };

  const handleDelete = async () => {
    if (!deleteDocId) return;
    try {
      await api.deleteDocument(deleteDocId);
      setDocs((prev) => prev.filter((d) => d.id !== deleteDocId));
      showToast("Material removed", "info");
    } catch {
      showToast("Could not remove material", "error");
    } finally {
      setDeleteDocId(null);
    }
  };

  return (
    <AppShell
      activeRoute="Documents"
      mobileTitle="Library"
      mobileRight={
        <Pressable
          onPress={() => setUploadOpen(true)}
          style={({ pressed }) => [
            styles.mobileUploadPill,
            {
              backgroundColor: colors.accent,
              opacity: pressed ? 0.88 : 1,
            },
          ]}
          hitSlop={6}
          accessibilityLabel="Upload Material"
        >
          <FolderUp size={14} color="#ffffff" strokeWidth={1.9} />
          <Text style={styles.mobileUploadText}>Upload</Text>
        </Pressable>
      }
    >
      <PageHeader
        title="My Notes & PDFs"
        subtitle="Upload class notes, past question papers, and reference PDFs for your study sessions."
        hideOnMobile
        right={
          <AppButton
            title="Upload Material"
            icon={<FolderUp size={15} color="#ffffff" strokeWidth={1.65} />}
            onPress={() => setUploadOpen(true)}
          />
        }
      />

      {isCompactMobile ? (
        <View style={styles.mobileFilterWrap}>
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            style={{ flexGrow: 0, flexShrink: 0 }}
            contentContainerStyle={styles.mobileChipRow}
          >
            {[
              { label: "Saved Notes", route: "StudyStudio" as const, icon: Layers },
              { label: "Printable PDFs", route: "Exports" as const, icon: Printer },
              { label: "Past Chats", route: "Conversations" as const, icon: MessageSquare },
              { label: "Shared Notes", route: "SharedDocuments" as const, icon: Users },
            ].map((hub) => {
              const HubIcon = hub.icon;
              return (
                <Pressable
                  key={hub.route}
                  onPress={() => navigation.navigate(hub.route)}
                  style={[
                    styles.hubChip,
                    { backgroundColor: colors.bgElevated, borderColor: colors.border },
                  ]}
                >
                  <HubIcon size={13} color={colors.accent} strokeWidth={1.8} />
                  <Text style={[styles.hubChipText, { color: colors.text }]}>{hub.label}</Text>
                </Pressable>
              );
            })}
          </ScrollView>

          <View style={styles.mobileSearchRow}>
            <View style={{ flex: 1, minWidth: 0 }}>
              <InputField
                placeholder="Search PDFs and notes..."
                value={search}
                onChangeText={setSearch}
              />
            </View>
            <Pressable
              onPress={() => setMoreFiltersOpen((v) => !v)}
              style={[
                styles.filterToggleBtn,
                {
                  backgroundColor:
                    moreFiltersOpen || category || subjectFilter
                      ? colors.accentSoft
                      : colors.bgCard,
                  borderColor:
                    moreFiltersOpen || category || subjectFilter
                      ? colors.accent
                      : colors.border,
                },
              ]}
              accessibilityLabel="Toggle category and subject filters"
            >
              <SlidersHorizontal
                size={16}
                color={
                  moreFiltersOpen || category || subjectFilter ? colors.accent : colors.text
                }
                strokeWidth={1.75}
              />
            </Pressable>
          </View>

          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            style={{ flexGrow: 0, flexShrink: 0 }}
            contentContainerStyle={styles.mobileChipRow}
          >
            {MOBILE_STATUS_CHIPS.map((chip) => {
              const active = statusFilter === chip.value;
              return (
                <Pressable
                  key={chip.value || "all"}
                  onPress={() => setStatusFilter(chip.value)}
                  style={[
                    styles.mobileChip,
                    {
                      backgroundColor: active ? colors.accentSoft : colors.bgCard,
                      borderColor: active ? colors.accent : colors.border,
                    },
                  ]}
                >
                  <Text
                    style={[
                      styles.mobileChipText,
                      { color: active ? colors.accent : colors.textMuted },
                    ]}
                  >
                    {chip.label}
                  </Text>
                </Pressable>
              );
            })}
          </ScrollView>

          {moreFiltersOpen ? (
            <Card>
              <SelectDropdown
                label="Material Type"
                options={CATEGORY_FILTERS}
                value={category}
                onChange={setCategory}
                searchable={false}
              />
              {subjects.length > 0 ? (
                <SelectDropdown
                  label="Subject"
                  options={[
                    { value: "", label: "All Subjects" },
                    ...subjects.map((s) => ({ value: s.id, label: `${s.code} · ${s.name}` })),
                  ]}
                  value={subjectFilter}
                  onChange={setSubjectFilter}
                  searchable
                />
              ) : null}
            </Card>
          ) : null}
        </View>
      ) : (
        <Card>
          <InputField
            label="Search Library"
            placeholder="Filter by file name or description..."
            value={search}
            onChangeText={setSearch}
          />
          <ResponsiveGrid minItemWidth={200}>
            <SelectDropdown
              label="Material Type"
              options={CATEGORY_FILTERS}
              value={category}
              onChange={setCategory}
              searchable={false}
            />
            {subjects.length > 0 ? (
              <SelectDropdown
                label="Subject"
                options={[
                  { value: "", label: "All Subjects" },
                  ...subjects.map((s) => ({ value: s.id, label: `${s.code} · ${s.name}` })),
                ]}
                value={subjectFilter}
                onChange={setSubjectFilter}
                searchable
              />
            ) : null}
            <SelectDropdown
              label="Preparation Status"
              options={STATUS_FILTERS}
              value={statusFilter}
              onChange={setStatusFilter}
              searchable={false}
            />
          </ResponsiveGrid>
        </Card>
      )}

      {loading ? (
        <LoadingBlock label="Loading your study materials..." />
      ) : loadError && docs.length === 0 ? (
        <ErrorState message={loadError} onRetry={() => void loadDocs()} />
      ) : visibleDocs.length === 0 ? (
        <EmptyState
          title="No study materials match these filters"
          description="Upload a PDF, DOCX, or TXT file so the Study Assistant and Mock Exams can reference your own notes."
          actions={
            <AppButton
              title="Upload Material"
              icon={<FolderUp size={15} color="#ffffff" strokeWidth={1.65} />}
              onPress={() => setUploadOpen(true)}
            />
          }
        />
      ) : (
        <View style={styles.list}>
          <OfflineBanner visible={Boolean(loadError)} />
          {visibleDocs.map((doc) => {
            const ready = doc.processing_status === "completed";
            const scanned = doc.processing_status === "scanned_unsupported";
            const failed = doc.processing_status === "failed";
            const badgeTone = ready
              ? "success"
              : scanned
              ? "warning"
              : failed
              ? "danger"
              : "accent";
            const statusText = ready
              ? "Ready"
              : scanned
              ? "Needs page scan"
              : failed
              ? "Issue"
              : "Preparing";

            return (
              <Card key={doc.id}>
                <View style={styles.rowTop}>
                  <FileText size={18} color={colors.accent} strokeWidth={1.65} />
                  <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                    <Text style={[styles.docTitle, { color: colors.text }]} numberOfLines={1}>
                      {doc.original_filename}
                    </Text>
                    <Text style={[styles.docMeta, { color: colors.textMuted }]}>
                      {doc.document_category} · {doc.page_count} pages ·{" "}
                      {Math.max(1, Math.round(doc.file_size / 1024))} KB
                      {doc.subject_code ? ` · ${doc.subject_code}` : ""}
                    </Text>
                  </View>
                  <Badge label={statusText} tone={badgeTone} />
                </View>

                {doc.description ? (
                  <Text style={[styles.desc, { color: colors.textMuted }]}>
                    {doc.description}
                  </Text>
                ) : null}

                {doc.processing_error ? (
                  <Text style={[styles.errText, { color: colors.danger }]}>
                    {doc.processing_error}
                  </Text>
                ) : null}

                <View style={styles.actionsRow}>
                  {scanned || failed ? (
                    <AppButton
                      title={`Scan Text (${doc.page_count || 1} OCR pg)`}
                      variant="secondary"
                      small
                      icon={<ScanText size={14} color={colors.accent} strokeWidth={1.65} />}
                      onPress={() => void handleScanText(doc)}
                    />
                  ) : null}
                  {failed ? (
                    <AppButton
                      title="Retry"
                      variant="outline"
                      small
                      icon={<RefreshCw size={14} color={colors.text} strokeWidth={1.65} />}
                      onPress={() => void handleRetry(doc)}
                    />
                  ) : null}
                  <AppButton
                    title="Share"
                    variant="outline"
                    small
                    icon={<Share2 size={14} color={colors.text} strokeWidth={1.65} />}
                    onPress={() => setShareDoc(doc)}
                  />
                  <AppButton
                    title="Download"
                    variant="outline"
                    small
                    icon={<Download size={14} color={colors.text} strokeWidth={1.65} />}
                    onPress={() => void handleDownload(doc)}
                  />
                  <Pressable onPress={() => setDeleteDocId(doc.id)} hitSlop={8}>
                    <Trash2 size={16} color={colors.textMuted} strokeWidth={1.65} />
                  </Pressable>
                </View>
              </Card>
            );
          })}
        </View>
      )}

      <UploadDocumentModal
        visible={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={() => void loadDocs()}
      />
      <ShareDocumentModal
        document={shareDoc}
        onClose={() => setShareDoc(null)}
        onUpdated={() => void loadDocs()}
      />
      <ConfirmModal
        visible={Boolean(deleteDocId)}
        title="Delete this material?"
        message="This file and its study index will be permanently removed from your account."
        confirmLabel="Delete"
        onConfirm={() => void handleDelete()}
        onCancel={() => setDeleteDocId(null)}
      />
    </AppShell>
  );
}

const styles = StyleSheet.create({
  list: {
    gap: 12,
  },
  rowTop: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  docTitle: {
    fontSize: 15,
    fontWeight: "600",
  },
  docMeta: {
    fontSize: 12.5,
  },
  desc: {
    fontSize: 13,
  },
  errText: {
    fontSize: 12.5,
  },
  actionsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    gap: 8,
  },
  mobileUploadPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    paddingHorizontal: 11,
    paddingVertical: 6,
    borderRadius: RADIUS.pill,
  },
  mobileUploadText: {
    color: "#ffffff",
    fontSize: 12.5,
    fontWeight: "600",
  },
  mobileFilterWrap: {
    gap: 8,
  },
  mobileSearchRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  filterToggleBtn: {
    width: 44,
    height: 44,
    borderRadius: RADIUS.md,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  mobileChipRow: {
    flexDirection: "row",
    gap: 8,
    paddingVertical: 2,
  },
  mobileChip: {
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: RADIUS.pill,
    borderWidth: 1,
  },
  mobileChipText: {
    fontSize: 12.5,
    fontWeight: "600",
  },
  hubChip: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    paddingHorizontal: 11,
    paddingVertical: 7,
    borderRadius: RADIUS.sm,
    borderWidth: 1,
  },
  hubChipText: {
    fontSize: 12.5,
    fontWeight: "600",
  },
});
