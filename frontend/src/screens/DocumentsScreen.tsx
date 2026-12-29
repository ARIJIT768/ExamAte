import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import {
  Download,
  FileText,
  FolderUp,
  RefreshCw,
  ScanText,
  Share2,
  Trash2,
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
  InputField,
  LoadingBlock,
  PageHeader,
  ResponsiveGrid,
  SelectDropdown,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";
import type { DocumentItem, Subject } from "../types";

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

export function DocumentsScreen() {
  const { user } = useAuth();
  const { colors } = useTheme();
  const { showToast } = useToast();

  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [shareDoc, setShareDoc] = useState<DocumentItem | null>(null);
  const [deleteDocId, setDeleteDocId] = useState<string | null>(null);

  const loadDocs = useCallback(async () => {
    try {
      const [list, subjList] = await Promise.all([
        api.getDocuments({
          search: search.trim() || undefined,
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
    } finally {
      setLoading(false);
    }
  }, [category, search, subjectFilter, user?.profile?.current_semester]);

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
    <AppShell activeRoute="Documents">
      <PageHeader
        title="My Notes & PDFs"
        subtitle="Upload class notes, past question papers, and reference PDFs for your study sessions."
        right={
          <AppButton
            title="Upload Material"
            icon={<FolderUp size={15} color="#ffffff" strokeWidth={1.65} />}
            onPress={() => setUploadOpen(true)}
          />
        }
      />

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

      {loading ? (
        <LoadingBlock label="Loading your study materials..." />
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
});
