import React, { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useNavigation, useRoute, type RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import {
  ArrowLeft,
  BookOpen,
  FileCheck2,
  FileText,
  Layers,
  MessageSquare,
} from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import {
  AppButton,
  Badge,
  Card,
  EmptyState,
  ErrorState,
  LoadingBlock,
  SelectChips,
} from "../components/ui";
import { useTheme } from "../context/ThemeContext";
import { api } from "../lib/api";
import type { DocumentItem, Subject, Unit } from "../types";
import type { RootStackParamList } from "../navigation/types";
import { RADIUS } from "../theme/colors";

type DetailSection = "syllabus" | "materials" | "practice";

const SECTION_TABS = [
  { value: "syllabus", label: "Syllabus" },
  { value: "materials", label: "Materials" },
  { value: "practice", label: "Practice" },
];

export function SubjectDetailScreen() {
  const route = useRoute<RouteProp<RootStackParamList, "SubjectDetail">>();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const { colors } = useTheme();
  const { subjectId, initialTab } = route.params;

  const [subject, setSubject] = useState<Subject | null>(null);
  const [units, setUnits] = useState<Unit[]>([]);
  const [materials, setMaterials] = useState<DocumentItem[]>([]);
  const [section, setSection] = useState<DetailSection>(initialTab || "syllabus");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadSubject = useCallback(async () => {
    setError("");
    setLoading(true);
    try {
      const [detail, unitList, ownDocs, sharedDocs] = await Promise.all([
        api.getSubjectDetail(subjectId),
        api.getUnits(subjectId).catch(() => [] as Unit[]),
        api.getDocuments({ subject: subjectId }).catch(() => [] as DocumentItem[]),
        api.getSharedDocuments().catch(() => [] as DocumentItem[]),
      ]);
      setSubject(detail);
      setUnits(unitList.length > 0 ? unitList : detail.units || []);
      const matchingShared = sharedDocs.filter((d) => d.subject === subjectId);
      setMaterials([...ownDocs, ...matchingShared]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load subject details.");
    } finally {
      setLoading(false);
    }
  }, [subjectId]);

  useEffect(() => {
    void loadSubject();
  }, [loadSubject]);

  const askAboutUnit = (unit: Unit) => {
    const label = subject ? `${subject.code} (${subject.name})` : "this subject";
    navigation.navigate("Chat", {
      subjectId,
      initialPrompt: `Explain Unit ${unit.unit_number}: ${unit.title} from ${label} with exam-ready points.`,
    });
  };

  return (
    <AppShell
      activeRoute="Academics"
      renderMobileHeader={() => (
        <View
          style={[
            styles.mobileHeader,
            { backgroundColor: colors.bg, borderBottomColor: colors.border },
          ]}
        >
          <Pressable
            onPress={() => navigation.goBack()}
            style={styles.backBtn}
            hitSlop={8}
            accessibilityRole="button"
            accessibilityLabel="Back to Study"
          >
            <ArrowLeft size={20} color={colors.text} strokeWidth={1.85} />
          </Pressable>
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={[styles.mobileHeaderTitle, { color: colors.text }]} numberOfLines={1}>
              {subject ? `${subject.code} · ${subject.name}` : "Subject"}
            </Text>
          </View>
        </View>
      )}
    >
      {loading ? (
        <LoadingBlock label="Loading subject syllabus..." />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void loadSubject()} />
      ) : !subject ? (
        <EmptyState
          title="Subject not found"
          description="Return to the Study tab to pick a subject from your semester."
          actions={
            <AppButton title="Back to Study" onPress={() => navigation.goBack()} />
          }
        />
      ) : (
        <>
          <Card>
            <View style={styles.heroHeader}>
              <Pressable
                onPress={() => navigation.goBack()}
                style={[styles.desktopBackPill, { borderColor: colors.border }]}
                accessibilityLabel="Back to Study"
              >
                <ArrowLeft size={14} color={colors.textMuted} strokeWidth={1.8} />
                <Text style={[styles.desktopBackText, { color: colors.textMuted }]}>Study</Text>
              </Pressable>
              <Badge label={subject.code} tone="accent" />
              <Badge label={`${subject.credits} Credits`} />
            </View>
            <Text style={[styles.subjectTitle, { color: colors.text }]}>{subject.name}</Text>
            <Text style={[styles.subjectMeta, { color: colors.textMuted }]}>
              {[
                subject.course_name,
                subject.semester_name,
                subject.regulation_code,
              ]
                .filter(Boolean)
                .join(" · ")}
            </Text>
            {subject.description ? (
              <Text style={[styles.subjectDesc, { color: colors.textMuted }]}>
                {subject.description}
              </Text>
            ) : null}
          </Card>

          <SelectChips
            horizontal
            options={SECTION_TABS}
            value={section}
            onChange={(v) => setSection(v as DetailSection)}
          />

          {section === "syllabus" ? (
            units.length === 0 ? (
              <EmptyState
                title="No detailed units listed yet"
                description="Ask AI Tutor or upload your syllabus PDF to study this subject right away."
                actions={
                  <AppButton
                    title="Ask AI Tutor"
                    icon={<MessageSquare size={15} color="#ffffff" strokeWidth={1.75} />}
                    onPress={() =>
                      navigation.navigate("Chat", {
                        subjectId: subject.id,
                        initialPrompt: `Give me an exam overview of ${subject.name} (${subject.code}).`,
                      })
                    }
                  />
                }
              />
            ) : (
              <View style={styles.list}>
                {units.map((unit) => (
                  <Card key={unit.id}>
                    <View style={styles.unitTop}>
                      <View style={{ flex: 1, minWidth: 0, gap: 3 }}>
                        <Text style={[styles.unitNum, { color: colors.accent }]}>
                          Unit {unit.unit_number} · Official Syllabus
                        </Text>
                        <Text style={[styles.unitTitle, { color: colors.text }]}>
                          {unit.title}
                        </Text>
                      </View>
                      {unit.weightage_percent > 0 ? (
                        <Badge label={`${unit.weightage_percent}%`} tone="accent" />
                      ) : null}
                    </View>

                    {unit.topics?.length > 0 ? (
                      <Text style={[styles.topics, { color: colors.textMuted }]}>
                        {unit.topics.join(" · ")}
                      </Text>
                    ) : null}

                    <View style={styles.unitActions}>
                      <AppButton
                        title="Ask AI about this unit"
                        variant="secondary"
                        small
                        icon={<MessageSquare size={14} color={colors.accent} strokeWidth={1.75} />}
                        onPress={() => askAboutUnit(unit)}
                      />
                      <AppButton
                        title="Make notes"
                        variant="outline"
                        small
                        icon={<Layers size={14} color={colors.text} strokeWidth={1.75} />}
                        onPress={() =>
                          navigation.navigate("StudyStudio", {
                            tab: "notes",
                            subjectId: subject.id,
                          })
                        }
                      />
                    </View>
                  </Card>
                ))}
              </View>
            )
          ) : section === "materials" ? (
            materials.length === 0 ? (
              <EmptyState
                title="No uploaded PDFs for this subject yet"
                description="Upload your lecture notes or past papers in Library and tag them with this subject."
                actions={
                  <AppButton
                    title="Open Library"
                    onPress={() => navigation.navigate("Documents")}
                  />
                }
              />
            ) : (
              <View style={styles.list}>
                {materials.map((doc) => (
                  <Card key={doc.id}>
                    <View style={styles.docRow}>
                      <FileText size={18} color={colors.accent} strokeWidth={1.75} />
                      <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                        <Text style={[styles.unitTitle, { color: colors.text }]} numberOfLines={1}>
                          {doc.original_filename}
                        </Text>
                        <Text style={[styles.topics, { color: colors.textMuted }]}>
                          {doc.document_category} · {doc.page_count} pages ·{" "}
                          {doc.is_owner ? "Your upload" : "Verified / Shared"}
                        </Text>
                      </View>
                      <Badge
                        label={doc.processing_status === "completed" ? "Ready" : doc.processing_status}
                        tone={doc.processing_status === "completed" ? "success" : "default"}
                      />
                    </View>
                  </Card>
                ))}
              </View>
            )
          ) : (
            <View style={styles.list}>
              <Card>
                <Text style={[styles.unitTitle, { color: colors.text }]}>
                  Practice & Revision for {subject.code}
                </Text>
                <Text style={[styles.topics, { color: colors.textMuted }]}>
                  Generate a university-pattern mock question paper, create active-recall flashcards, or ask AI Tutor for probable questions.
                </Text>
                <View style={styles.unitActions}>
                  <AppButton
                    title="Start Mock Exam"
                    icon={<FileCheck2 size={15} color="#ffffff" strokeWidth={1.75} />}
                    onPress={() =>
                      navigation.navigate("MockExams", { subjectId: subject.id })
                    }
                  />
                  <AppButton
                    title="Flashcards & Notes"
                    variant="secondary"
                    icon={<BookOpen size={15} color={colors.accent} strokeWidth={1.75} />}
                    onPress={() =>
                      navigation.navigate("StudyStudio", {
                        tab: "flashcards",
                        subjectId: subject.id,
                      })
                    }
                  />
                </View>
              </Card>
            </View>
          )}
        </>
      )}
    </AppShell>
  );
}

const styles = StyleSheet.create({
  mobileHeader: {
    flexDirection: "row",
    alignItems: "center",
    height: 52,
    paddingHorizontal: 10,
    borderBottomWidth: 1,
    gap: 8,
  },
  backBtn: {
    width: 44,
    height: 44,
    alignItems: "center",
    justifyContent: "center",
  },
  mobileHeaderTitle: {
    fontSize: 16,
    fontWeight: "600",
  },
  heroHeader: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    gap: 8,
  },
  desktopBackPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: RADIUS.pill,
    borderWidth: 1,
  },
  desktopBackText: {
    fontSize: 12.5,
    fontWeight: "600",
  },
  subjectTitle: {
    fontSize: 21,
    fontWeight: "700",
    letterSpacing: -0.3,
  },
  subjectMeta: {
    fontSize: 13.5,
  },
  subjectDesc: {
    fontSize: 14,
    lineHeight: 20,
  },
  list: {
    gap: 12,
  },
  unitTop: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: 10,
  },
  unitNum: {
    fontSize: 12,
    fontWeight: "600",
  },
  unitTitle: {
    fontSize: 15.5,
    fontWeight: "600",
  },
  topics: {
    fontSize: 13.5,
    lineHeight: 20,
  },
  unitActions: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
    marginTop: 4,
  },
  docRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
});
