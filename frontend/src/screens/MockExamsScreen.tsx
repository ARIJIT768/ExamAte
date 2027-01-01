import React, { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { useNavigation, useRoute, type RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { Eye, EyeOff, FileCheck2, Printer, Trash2 } from "lucide-react-native";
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
  SelectDropdown,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api, peekApiList } from "../lib/api";
import type { ExamPattern, QuestionPaper, Subject } from "../types";
import type { RootStackParamList } from "../navigation/types";
import { RADIUS } from "../theme/colors";

const DIFFICULTIES = [
  { value: "easy", label: "Easy — Concept Check" },
  { value: "medium", label: "Standard — Balanced Mix" },
  { value: "hard", label: "Challenging — Analytical" },
  { value: "university", label: "University Exam Level" },
];

export function MockExamsScreen() {
  const { user } = useAuth();
  const { colors } = useTheme();
  const { showToast } = useToast();
  const { width } = useWindowDimensions();
  const isWide = width >= 960;
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const route = useRoute<RouteProp<RootStackParamList, "MockExams">>();

  const [subjects, setSubjects] = useState<Subject[]>(() =>
    peekApiList<Subject>(
      user?.profile?.current_semester
        ? `/academics/subjects/?semester=${user.profile.current_semester}`
        : "/academics/subjects/"
    ) ?? []
  );
  const cachedPapers = peekApiList<QuestionPaper>("/generators/question-papers/");
  const [patterns, setPatterns] = useState<ExamPattern[]>(() =>
    peekApiList<ExamPattern>(
      user?.profile?.university
        ? `/academics/exam-patterns/?university=${user.profile.university}`
        : "/academics/exam-patterns/"
    ) ?? []
  );
  const [papers, setPapers] = useState<QuestionPaper[]>(() => cachedPapers ?? []);
  const [selectedPaper, setSelectedPaper] = useState<QuestionPaper | null>(
    () => cachedPapers?.[0] ?? null
  );

  const [subjectId, setSubjectId] = useState(route.params?.subjectId || "");
  const [patternId, setPatternId] = useState("");
  const [title, setTitle] = useState("");
  const [difficulty, setDifficulty] = useState<"easy" | "medium" | "hard" | "university">("university");
  const [showAnswers, setShowAnswers] = useState(false);
  const [mobileSection, setMobileSection] = useState<"saved" | "create">(() =>
    cachedPapers && cachedPapers.length > 0 ? "saved" : "create"
  );
  const [generating, setGenerating] = useState(false);
  const [loading, setLoading] = useState(() => !cachedPapers);
  const [loadError, setLoadError] = useState("");
  const [deleteId, setDeleteId] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoadError("");
    try {
      const [subjList, patList, paperList] = await Promise.all([
        api.getSubjects(
          user?.profile?.current_semester
            ? { semester: user.profile.current_semester }
            : undefined
        ),
        api.getExamPatterns(user?.profile?.university || undefined),
        api.getQuestionPapers(),
      ]);
      setSubjects(subjList);
      setPatterns(patList);
      setPapers(paperList);
      if (subjList[0]) setSubjectId((prev) => prev || subjList[0].id);
      if (patList[0]) setPatternId((prev) => prev || patList[0].id);
      if (paperList[0]) {
        setSelectedPaper((prev) => prev || paperList[0]);
        setMobileSection("saved");
      }
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load mock exams.");
    } finally {
      setLoading(false);
    }
  }, [user?.profile?.current_semester, user?.profile?.university]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const created = await api.generateQuestionPaper({
        subject_id: subjectId || null,
        exam_pattern_id: patternId || null,
        title: title.trim() || undefined,
        difficulty,
      });
      setPapers((prev) => [created, ...prev]);
      setSelectedPaper(created);
      setMobileSection("saved");
      setTitle("");
      showToast("Mock exam created", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not generate mock exam", "error");
    } finally {
      setGenerating(false);
    }
  };

  const handleExportPdf = async (exportType: "question_paper" | "answer_key") => {
    if (!selectedPaper) return;
    try {
      await api.createExport({
        export_type: exportType,
        question_paper: selectedPaper.id,
        title:
          exportType === "answer_key"
            ? `${selectedPaper.title} — Answer Key`
            : selectedPaper.title,
      });
      showToast("PDF added to Printable Downloads", "success");
      navigation.navigate("Exports");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not create PDF", "error");
    }
  };

  const handleDelete = async () => {
    if (!deleteId) return;
    try {
      await api.deleteQuestionPaper(deleteId);
      const next = papers.filter((p) => p.id !== deleteId);
      setPapers(next);
      if (selectedPaper?.id === deleteId) setSelectedPaper(next[0] || null);
      showToast("Mock exam removed", "info");
    } catch {
      showToast("Failed to delete mock exam", "error");
    } finally {
      setDeleteId(null);
    }
  };

  return (
    <AppShell
      activeRoute="MockExams"
      mobileTitle="Mock Exams"
      mobileRight={
        <Pressable
          onPress={() => setMobileSection((s) => (s === "create" ? "saved" : "create"))}
          style={[
            styles.mobileTogglePill,
            { backgroundColor: colors.accentSoft, borderColor: colors.accentSoftStrong },
          ]}
          hitSlop={6}
        >
          <Text style={[styles.mobileToggleText, { color: colors.accent }]}>
            {mobileSection === "create" ? `Saved (${papers.length})` : "+ New"}
          </Text>
        </Pressable>
      }
    >
      <PageHeader
        title="Mock Exams"
        subtitle="Create full semester question papers matched to your university mark split."
        hideOnMobile
      />

      {!isWide && !loading ? (
        <View
          style={[
            styles.mobileSegmentWrap,
            { backgroundColor: colors.bgElevated, borderColor: colors.border },
          ]}
        >
          {(
            [
              { key: "saved", label: `Saved Papers (${papers.length})` },
              { key: "create", label: "Create New Paper" },
            ] as const
          ).map((seg) => {
            const active = mobileSection === seg.key;
            return (
              <Pressable
                key={seg.key}
                onPress={() => setMobileSection(seg.key)}
                style={[
                  styles.mobileSegmentBtn,
                  active && { backgroundColor: colors.bgCard, borderColor: colors.border },
                ]}
              >
                <Text
                  style={[
                    styles.mobileSegmentText,
                    { color: active ? colors.accent : colors.textMuted },
                  ]}
                >
                  {seg.label}
                </Text>
              </Pressable>
            );
          })}
        </View>
      ) : null}

      {loading ? (
        <LoadingBlock label="Loading exam patterns and saved papers..." />
      ) : loadError && papers.length === 0 ? (
        <ErrorState message={loadError} onRetry={() => void loadData()} />
      ) : (
        <View style={[styles.layout, isWide && styles.layoutWide]}>
          {isWide || mobileSection === "create" ? (
          <View style={isWide ? styles.leftCol : styles.fullCol}>
            <Card>
              <Text style={[styles.cardTitle, { color: colors.text }]}>
                Paper Configuration
              </Text>
              <InputField
                label="Paper Title (optional)"
                placeholder="e.g., End-Sem Practice Set 1"
                value={title}
                onChangeText={setTitle}
              />
              {subjects.length > 0 ? (
                <SelectDropdown
                  label="Subject"
                  options={subjects.map((s) => ({
                    value: s.id,
                    label: `${s.code} · ${s.name}`,
                    description: s.semester_name,
                  }))}
                  value={subjectId}
                  onChange={setSubjectId}
                  searchable
                />
              ) : null}
              {patterns.length > 0 ? (
                <SelectDropdown
                  label="Exam Format"
                  options={patterns.map((p) => ({
                    value: p.id,
                    label: `${p.name} (${p.total_marks} Marks)`,
                    description: `${p.duration_minutes} mins`,
                  }))}
                  value={patternId}
                  onChange={setPatternId}
                  searchable={false}
                />
              ) : null}
              <SelectDropdown
                label="Difficulty"
                options={DIFFICULTIES}
                value={difficulty}
                onChange={(v) => setDifficulty(v as typeof difficulty)}
                searchable={false}
              />
              <AppButton
                title={generating ? "Building paper..." : "Generate Mock Paper"}
                loading={generating}
                icon={<FileCheck2 size={15} color="#ffffff" strokeWidth={1.65} />}
                onPress={() => void handleGenerate()}
              />
              <Text style={[styles.muted, { color: colors.textMuted }]}>
                Uses 6 study points per paper
              </Text>
            </Card>
          </View>
          ) : null}

          {isWide || mobileSection === "saved" ? (
          <View style={isWide ? styles.rightCol : styles.fullCol}>
            {papers.length > 0 ? (
            <Card>
              <Text style={[styles.cardTitle, { color: colors.text }]}>
                Saved Papers ({papers.length})
              </Text>
              {papers.map((paper) => {
                  const active = selectedPaper?.id === paper.id;
                  return (
                    <View
                      key={paper.id}
                      style={[
                        styles.paperListItem,
                        {
                          backgroundColor: active ? colors.accentSoft : "transparent",
                          borderColor: active ? colors.accent : colors.border,
                        },
                      ]}
                    >
                      <Pressable
                        style={{ flex: 1, minWidth: 0, gap: 2 }}
                        onPress={() => setSelectedPaper(paper)}
                      >
                        <Text
                          style={[
                            styles.paperTitle,
                            { color: active ? colors.accent : colors.text },
                          ]}
                          numberOfLines={1}
                        >
                          {paper.title}
                        </Text>
                        <Text style={[styles.paperMeta, { color: colors.textMuted }]}>
                          {paper.maximum_marks} Marks · {paper.duration_minutes} mins
                        </Text>
                      </Pressable>
                      <Pressable onPress={() => setDeleteId(paper.id)} hitSlop={8}>
                        <Trash2 size={15} color={colors.textMuted} strokeWidth={1.65} />
                      </Pressable>
                    </View>
                  );
                })}
            </Card>
            ) : null}

            {!selectedPaper ? (
              <EmptyState
                title="No mock paper selected"
                description="Use Paper Configuration to generate a complete semester exam paper with model answers and marking guides."
                actions={
                  !isWide ? (
                    <AppButton
                      title="Create New Paper"
                      onPress={() => setMobileSection("create")}
                    />
                  ) : undefined
                }
              />
            ) : (
              <Card>
                <View style={styles.paperHeader}>
                  <View style={{ flex: 1, minWidth: 0, gap: 4 }}>
                    <Text style={[styles.viewerTitle, { color: colors.text }]}>
                      {selectedPaper.title}
                    </Text>
                    <Text style={[styles.muted, { color: colors.textMuted }]}>
                      {selectedPaper.subject_code ? `${selectedPaper.subject_code} · ` : ""}
                      Max Marks: {selectedPaper.maximum_marks} · Duration:{" "}
                      {selectedPaper.duration_minutes} min
                    </Text>
                  </View>
                  <Badge
                    label={selectedPaper.source_grounded ? "Matched to notes" : "Syllabus aligned"}
                    tone={selectedPaper.source_grounded ? "success" : "accent"}
                  />
                </View>

                <View style={styles.viewerActions}>
                  <AppButton
                    title={showAnswers ? "Hide Model Answers" : "Show Model Answers"}
                    variant="secondary"
                    small
                    icon={
                      showAnswers ? (
                        <EyeOff size={14} color={colors.accent} strokeWidth={1.65} />
                      ) : (
                        <Eye size={14} color={colors.accent} strokeWidth={1.65} />
                      )
                    }
                    onPress={() => setShowAnswers((v) => !v)}
                  />
                  <AppButton
                    title="Export Question Paper PDF"
                    variant="outline"
                    small
                    icon={<Printer size={14} color={colors.text} strokeWidth={1.65} />}
                    onPress={() => void handleExportPdf("question_paper")}
                  />
                  <AppButton
                    title="Export Answer Key PDF"
                    variant="outline"
                    small
                    icon={<Printer size={14} color={colors.text} strokeWidth={1.65} />}
                    onPress={() => void handleExportPdf("answer_key")}
                  />
                </View>
                <Text style={[styles.muted, { color: colors.textMuted }]}>
                  PDF exports use 1 printable PDF credit (0 study points)
                </Text>

                <View style={styles.questionsList}>
                  {selectedPaper.items.map((item) => (
                    <View
                      key={item.id}
                      style={[
                        styles.questionBox,
                        { backgroundColor: colors.bgElevated, borderColor: colors.border },
                      ]}
                    >
                      <View style={styles.questionTop}>
                        <Text style={[styles.questionNum, { color: colors.accent }]}>
                          {item.section_name} · Q{item.question_number}
                        </Text>
                        <Badge label={`${item.marks} Marks`} />
                      </View>
                      <Text style={[styles.questionText, { color: colors.text }]}>
                        {item.question_text}
                      </Text>

                      {item.options?.length > 0 ? (
                        <View style={styles.optionsList}>
                          {item.options.map((opt, idx) => (
                            <Text key={idx} style={[styles.optionText, { color: colors.textMuted }]}>
                              {opt}
                            </Text>
                          ))}
                        </View>
                      ) : null}

                      {showAnswers ? (
                        <View style={[styles.answerBox, { borderTopColor: colors.border }]}>
                          <Text style={[styles.answerHeading, { color: colors.success }]}>
                            Model Answer
                          </Text>
                          <Text style={[styles.answerText, { color: colors.text }]}>
                            {item.correct_answer || "See marking checklist below."}
                          </Text>
                          {item.marking_rubric?.length > 0 ? (
                            <View style={styles.rubricList}>
                              <Text style={[styles.rubricLabel, { color: colors.textMuted }]}>
                                Key points examiners look for:
                              </Text>
                              {item.marking_rubric.map((pt, j) => (
                                <Text key={j} style={[styles.rubricItem, { color: colors.textMuted }]}>
                                  • {pt}
                                </Text>
                              ))}
                            </View>
                          ) : null}
                        </View>
                      ) : null}
                    </View>
                  ))}
                </View>
              </Card>
            )}
          </View>
          ) : null}
        </View>
      )}

      <ConfirmModal
        visible={Boolean(deleteId)}
        title="Delete mock exam?"
        message="This will remove the saved question paper and its answer key."
        confirmLabel="Delete"
        onConfirm={() => void handleDelete()}
        onCancel={() => setDeleteId(null)}
      />
    </AppShell>
  );
}

const styles = StyleSheet.create({
  layout: {
    gap: 16,
  },
  layoutWide: {
    flexDirection: "row",
    alignItems: "flex-start",
  },
  fullCol: {
    width: "100%",
    gap: 14,
  },
  leftCol: {
    width: 330,
    gap: 14,
  },
  rightCol: {
    flex: 1,
    minWidth: 0,
  },
  cardTitle: {
    fontSize: 16,
    fontWeight: "600",
  },
  muted: {
    fontSize: 13,
  },
  paperListItem: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    padding: 10,
    borderRadius: RADIUS.md,
    borderWidth: 1,
  },
  paperTitle: {
    fontSize: 13.5,
    fontWeight: "600",
  },
  paperMeta: {
    fontSize: 12,
  },
  paperHeader: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: 10,
  },
  viewerTitle: {
    fontSize: 18,
    fontWeight: "600",
  },
  viewerActions: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  questionsList: {
    gap: 12,
  },
  questionBox: {
    borderRadius: RADIUS.md,
    borderWidth: 1,
    padding: 14,
    gap: 8,
  },
  questionTop: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  questionNum: {
    fontSize: 12.5,
    fontWeight: "700",
  },
  questionText: {
    fontSize: 14,
    lineHeight: 21,
  },
  optionsList: {
    gap: 4,
    paddingLeft: 8,
  },
  optionText: {
    fontSize: 13.5,
  },
  answerBox: {
    borderTopWidth: 1,
    paddingTop: 10,
    marginTop: 4,
    gap: 6,
  },
  answerHeading: {
    fontSize: 12.5,
    fontWeight: "700",
  },
  answerText: {
    fontSize: 13.5,
    lineHeight: 20,
  },
  rubricList: {
    gap: 3,
    marginTop: 4,
  },
  rubricLabel: {
    fontSize: 12,
    fontWeight: "600",
  },
  rubricItem: {
    fontSize: 12.5,
    lineHeight: 18,
  },
  mobileTogglePill: {
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: RADIUS.pill,
    borderWidth: 1,
  },
  mobileToggleText: {
    fontSize: 12.5,
    fontWeight: "600",
  },
  mobileSegmentWrap: {
    flexDirection: "row",
    borderRadius: RADIUS.lg,
    borderWidth: 1,
    padding: 3,
    gap: 4,
  },
  mobileSegmentBtn: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingVertical: 8,
    borderRadius: RADIUS.md,
    borderWidth: 1,
    borderColor: "transparent",
  },
  mobileSegmentText: {
    fontSize: 13,
    fontWeight: "600",
  },
});
