import React, { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { Download, Plus, Printer, Trash2 } from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import { ConfirmModal } from "../components/ConfirmModal";
import {
  AppButton,
  Badge,
  Card,
  EmptyState,
  ErrorState,
  InputField,
  LoadingBlock,
  PageHeader,
  ResponsiveGrid,
  SelectDropdown,
} from "../components/ui";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api, peekApiList } from "../lib/api";
import type { ExportJob, GeneratedNote, QuestionPaper } from "../types";
import type { RootStackParamList } from "../navigation/types";
import { RADIUS } from "../theme/colors";

const EXPORT_TYPES = [
  {
    value: "question_paper",
    label: "Mock Question Paper",
    description: "Formatted exam paper with sections and marks.",
  },
  {
    value: "answer_key",
    label: "Teacher Answer Key",
    description: "Model answers and key scoring points.",
  },
  {
    value: "revision_notes",
    label: "Revision Notes Sheet",
    description: "Definitions, formulas, and exam tips.",
  },
];

export function ExportsScreen() {
  const { colors } = useTheme();
  const { showToast } = useToast();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();

  const cachedExports = peekApiList<ExportJob>("/exports/");
  const cachedPapers = peekApiList<QuestionPaper>("/generators/question-papers/");
  const cachedNotes = peekApiList<GeneratedNote>("/generators/notes/");

  const [exportsList, setExportsList] = useState<ExportJob[]>(() => cachedExports ?? []);
  const [papers, setPapers] = useState<QuestionPaper[]>(() => cachedPapers ?? []);
  const [notes, setNotes] = useState<GeneratedNote[]>(() => cachedNotes ?? []);
  const [loading, setLoading] = useState(() => !cachedExports);
  const [loadError, setLoadError] = useState("");
  const [creating, setCreating] = useState(false);

  const [exportType, setExportType] = useState<"question_paper" | "answer_key" | "revision_notes">(
    "question_paper"
  );
  const [selectedSourceId, setSelectedSourceId] = useState("");
  const [customTitle, setCustomTitle] = useState("");
  const [deleteId, setDeleteId] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoadError("");
    try {
      const [jobs, paperList, noteList] = await Promise.all([
        api.getExports(),
        api.getQuestionPapers().catch(() => [] as QuestionPaper[]),
        api.getNotes().catch(() => [] as GeneratedNote[]),
      ]);
      setExportsList(jobs);
      setPapers(paperList);
      setNotes(noteList);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load printable downloads.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (exportType === "revision_notes") {
      setSelectedSourceId(notes[0]?.id || "");
    } else {
      setSelectedSourceId(papers[0]?.id || "");
    }
  }, [exportType, papers, notes]);

  const sourceOptions =
    exportType === "revision_notes"
      ? notes.map((n) => ({ value: n.id, label: n.title }))
      : papers.map((p) => ({
          value: p.id,
          label: `${p.title} (${p.maximum_marks}M)`,
        }));

  const handleCreateExport = async () => {
    if (!selectedSourceId) {
      showToast(
        exportType === "revision_notes"
          ? "Create a revision note first in Notes & Flashcards"
          : "Create a mock paper first in Mock Exams",
        "error"
      );
      return;
    }
    setCreating(true);
    try {
      await api.createExport({
        export_type: exportType,
        question_paper: exportType !== "revision_notes" ? selectedSourceId : null,
        generated_note: exportType === "revision_notes" ? selectedSourceId : null,
        title: customTitle.trim() || undefined,
      });
      setCustomTitle("");
      showToast("Printable PDF created", "success");
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not generate PDF", "error");
    } finally {
      setCreating(false);
    }
  };

  const handleDownload = async (job: ExportJob) => {
    try {
      const safeName = `${job.title.replace(/[^a-zA-Z0-9_-]+/g, "_")}.pdf`;
      await api.downloadExport(job.id, safeName);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Download failed", "error");
    }
  };

  const handleDelete = async () => {
    if (!deleteId) return;
    try {
      await api.deleteExport(deleteId);
      setExportsList((prev) => prev.filter((j) => j.id !== deleteId));
      showToast("Download deleted", "info");
    } catch {
      showToast("Could not delete download", "error");
    } finally {
      setDeleteId(null);
    }
  };

  return (
    <AppShell activeRoute="Exports" mobileTitle="Downloads">
      <PageHeader
        title="Printable Downloads"
        subtitle="Create and download neatly formatted PDFs from your mock papers, answer keys, and revision notes."
        hideOnMobile
      />

      <Card>
        <Text style={[styles.cardTitle, { color: colors.text }]}>Create a New PDF</Text>

        <ResponsiveGrid minItemWidth={240}>
          <SelectDropdown
            label="Document Format"
            options={EXPORT_TYPES}
            value={exportType}
            onChange={(v) => setExportType(v as typeof exportType)}
            searchable={false}
          />

          {sourceOptions.length > 0 ? (
            <SelectDropdown
              label={
                exportType === "revision_notes" ? "Select Revision Sheet" : "Select Mock Paper"
              }
              options={sourceOptions}
              value={selectedSourceId}
              onChange={setSelectedSourceId}
              searchable
            />
          ) : (
            <View style={{ justifyContent: "flex-end" }}>
              <View
                style={[
                  styles.noticeBox,
                  { backgroundColor: colors.bgElevated, borderColor: colors.border },
                ]}
              >
                <Text style={[styles.noticeText, { color: colors.textMuted }]}>
                  {exportType === "revision_notes"
                    ? "No saved revision notes yet."
                    : "No saved mock papers yet."}
                </Text>
                <AppButton
                  title={
                    exportType === "revision_notes"
                      ? "Go to Notes & Flashcards"
                      : "Go to Mock Exams"
                  }
                  variant="secondary"
                  small
                  onPress={() =>
                    navigation.navigate(
                      exportType === "revision_notes" ? "StudyStudio" : "MockExams"
                    )
                  }
                />
              </View>
            </View>
          )}
        </ResponsiveGrid>

        <InputField
          label="PDF Title (optional)"
          placeholder="Leave blank to use the paper or note title"
          value={customTitle}
          onChangeText={setCustomTitle}
        />

        <View style={styles.createFooter}>
          <AppButton
            title={creating ? "Preparing PDF..." : "Create Printable PDF"}
            loading={creating}
            disabled={!selectedSourceId}
            icon={<Plus size={15} color="#ffffff" strokeWidth={1.75} />}
            onPress={() => void handleCreateExport()}
          />
          <Text style={[styles.costNote, { color: colors.textMuted }]}>
            Uses 1 printable PDF credit · 0 study points
          </Text>
        </View>
      </Card>

      {loading ? (
        <LoadingBlock label="Loading your printable PDFs..." />
      ) : loadError && exportsList.length === 0 ? (
        <ErrorState message={loadError} onRetry={() => void loadData()} />
      ) : exportsList.length === 0 ? (
        <EmptyState
          title="No printable downloads yet"
          description="Use the form above to turn any Mock Exam or Revision Note into a clean, print-ready PDF."
        />
      ) : (
        <View style={styles.list}>
          {exportsList.map((job) => {
            const tone =
              job.status === "completed"
                ? "success"
                : job.status === "failed"
                ? "danger"
                : "accent";
            return (
              <Card key={job.id}>
                <View style={styles.jobRow}>
                  <Printer size={18} color={colors.accent} strokeWidth={1.65} />
                  <View style={{ flex: 1, minWidth: 0, gap: 3 }}>
                    <Text style={[styles.jobTitle, { color: colors.text }]}>{job.title}</Text>
                    <Text style={[styles.jobMeta, { color: colors.textMuted }]}>
                      {job.export_type.replace("_", " ")} ·{" "}
                      {job.file_size > 0 ? `${Math.round(job.file_size / 1024)} KB` : "Preparing"}{" "}
                      · Downloaded {job.download_count} times
                    </Text>
                  </View>
                  <Badge
                    label={job.status === "completed" ? "Ready" : job.status}
                    tone={tone}
                  />
                </View>

                {job.status === "failed" && job.error_message ? (
                  <View
                    style={[
                      styles.errorBanner,
                      { backgroundColor: colors.dangerSoft, borderColor: colors.danger },
                    ]}
                  >
                    <Text style={[styles.errorText, { color: colors.danger }]}>
                      {job.error_message}
                    </Text>
                  </View>
                ) : null}

                <View style={styles.jobActions}>
                  <AppButton
                    title="Download PDF"
                    variant="secondary"
                    small
                    disabled={job.status !== "completed"}
                    icon={<Download size={14} color={colors.accent} strokeWidth={1.65} />}
                    onPress={() => void handleDownload(job)}
                  />
                  <Pressable onPress={() => setDeleteId(job.id)} hitSlop={8}>
                    <Trash2 size={16} color={colors.textMuted} strokeWidth={1.65} />
                  </Pressable>
                </View>
              </Card>
            );
          })}
        </View>
      )}

      <ConfirmModal
        visible={Boolean(deleteId)}
        title="Delete printable PDF?"
        message="You can always create a fresh PDF from the original mock paper or note."
        confirmLabel="Delete"
        onConfirm={() => void handleDelete()}
        onCancel={() => setDeleteId(null)}
      />
    </AppShell>
  );
}

const styles = StyleSheet.create({
  cardTitle: {
    fontSize: 16,
    fontWeight: "600",
  },
  noticeBox: {
    borderRadius: RADIUS.md,
    borderWidth: 1,
    padding: 11,
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  noticeText: {
    fontSize: 13,
  },
  createFooter: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    gap: 12,
  },
  costNote: {
    fontSize: 12.5,
  },
  list: {
    gap: 12,
  },
  jobRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
  },
  jobTitle: {
    fontSize: 15,
    fontWeight: "600",
  },
  jobMeta: {
    fontSize: 12.5,
  },
  errorBanner: {
    borderRadius: RADIUS.md,
    borderWidth: 1,
    padding: 10,
  },
  errorText: {
    fontSize: 12.5,
  },
  jobActions: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 10,
  },
});
