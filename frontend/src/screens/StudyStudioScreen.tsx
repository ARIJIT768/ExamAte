import React, { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useNavigation, useRoute, type RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { CheckCircle2, Layers, Printer, RotateCw, Trash2 } from "lucide-react-native";
import { AppShell } from "../components/AppShell";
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
  SelectChips,
  SelectDropdown,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api, peekApiList } from "../lib/api";
import type { AnswerEvaluation, FlashcardSet, GeneratedNote, Subject } from "../types";
import type { RootStackParamList } from "../navigation/types";
import { RADIUS } from "../theme/colors";

type StudioTab = "notes" | "flashcards" | "check";

const STUDIO_TABS = [
  { value: "notes", label: "Revision Notes" },
  { value: "flashcards", label: "Flashcards" },
  { value: "check", label: "Check Practice Answer" },
];

const DECK_SIZES = [
  { value: "5", label: "5 Cards — Quick Drill" },
  { value: "8", label: "8 Cards — Standard Deck" },
  { value: "12", label: "12 Cards — Full Unit" },
  { value: "15", label: "15 Cards — Deep Review" },
];

const MARKS_OPTIONS = [
  { value: "2", label: "2 Marks" },
  { value: "5", label: "5 Marks" },
  { value: "10", label: "10 Marks" },
  { value: "15", label: "15 Marks" },
];

export function StudyStudioScreen() {
  const { user } = useAuth();
  const { colors } = useTheme();
  const { showToast } = useToast();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const route = useRoute<RouteProp<RootStackParamList, "StudyStudio">>();

  const [tab, setTab] = useState<StudioTab>(route.params?.tab || "notes");
  const cachedNotes = peekApiList<GeneratedNote>("/generators/notes/");
  const cachedSets = peekApiList<FlashcardSet>("/generators/flashcards/");
  const cachedEvals = peekApiList<AnswerEvaluation>("/generators/evaluations/");
  const [subjects, setSubjects] = useState<Subject[]>(() =>
    peekApiList<Subject>(
      user?.profile?.current_semester
        ? `/academics/subjects/?semester=${user.profile.current_semester}`
        : "/academics/subjects/"
    ) ?? []
  );
  const [subjectId, setSubjectId] = useState(route.params?.subjectId || "");
  const [topic, setTopic] = useState("");
  const [loading, setLoading] = useState(() => !cachedNotes && !cachedSets);
  const [loadError, setLoadError] = useState("");
  const [working, setWorking] = useState(false);

  // Notes state
  const [notes, setNotes] = useState<GeneratedNote[]>(() => cachedNotes ?? []);
  const [activeNote, setActiveNote] = useState<GeneratedNote | null>(() => cachedNotes?.[0] ?? null);

  // Flashcards state
  const [sets, setSets] = useState<FlashcardSet[]>(() => cachedSets ?? []);
  const [activeSet, setActiveSet] = useState<FlashcardSet | null>(() => cachedSets?.[0] ?? null);
  const [cardCount, setCardCount] = useState("8");
  const [cardIndex, setCardIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);

  // Answer checker state
  const [evalQuestion, setEvalQuestion] = useState("");
  const [evalAnswer, setEvalAnswer] = useState("");
  const [evalMaxMarks, setEvalMaxMarks] = useState("10");
  const [evaluations, setEvaluations] = useState<AnswerEvaluation[]>(() => cachedEvals ?? []);

  const loadAll = useCallback(async () => {
    setLoadError("");
    try {
      const [subjList, noteList, setList, evalList] = await Promise.all([
        api.getSubjects(
          user?.profile?.current_semester
            ? { semester: user.profile.current_semester }
            : undefined
        ),
        api.getNotes(),
        api.getFlashcardSets(),
        api.getEvaluations(),
      ]);
      setSubjects(subjList);
      if (subjList[0]) setSubjectId((prev) => prev || subjList[0].id);
      setNotes(noteList);
      if (noteList[0]) setActiveNote((prev) => prev || noteList[0]);
      setSets(setList);
      if (setList[0]) setActiveSet((prev) => prev || setList[0]);
      setEvaluations(evalList);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load your study studio.");
    } finally {
      setLoading(false);
    }
  }, [user?.profile?.current_semester]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleGenerateNotes = async () => {
    setWorking(true);
    try {
      const created = await api.generateNotes({
        subject_id: subjectId || null,
        topic: topic.trim() || undefined,
      });
      setNotes((prev) => [created, ...prev]);
      setActiveNote(created);
      setTopic("");
      showToast("Revision notes created", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not generate notes", "error");
    } finally {
      setWorking(false);
    }
  };

  const handleExportNotePdf = async () => {
    if (!activeNote) return;
    try {
      await api.createExport({
        export_type: "revision_notes",
        generated_note: activeNote.id,
        title: activeNote.title,
      });
      showToast("Revision guide sent to Printable Downloads", "success");
      navigation.navigate("Exports");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not export notes", "error");
    }
  };

  const handleDeleteNote = async (id: string) => {
    await api.deleteNote(id);
    const next = notes.filter((n) => n.id !== id);
    setNotes(next);
    if (activeNote?.id === id) setActiveNote(next[0] || null);
    showToast("Revision note deleted", "info");
  };

  const handleGenerateFlashcards = async () => {
    setWorking(true);
    try {
      const created = await api.generateFlashcards({
        subject_id: subjectId || null,
        topic: topic.trim() || undefined,
        count: Number(cardCount) || 8,
      });
      setSets((prev) => [created, ...prev]);
      setActiveSet(created);
      setCardIndex(0);
      setFlipped(false);
      setTopic("");
      showToast("Flashcard deck ready", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not build flashcards", "error");
    } finally {
      setWorking(false);
    }
  };

  const handleDeleteSet = async (id: string) => {
    await api.deleteFlashcardSet(id);
    const next = sets.filter((s) => s.id !== id);
    setSets(next);
    if (activeSet?.id === id) {
      setActiveSet(next[0] || null);
      setCardIndex(0);
      setFlipped(false);
    }
    showToast("Flashcard deck deleted", "info");
  };

  const handleToggleMastered = async () => {
    if (!activeSet) return;
    const card = activeSet.cards[cardIndex];
    if (!card) return;
    try {
      const updated = await api.toggleFlashcardMastered(card.id, !card.mastered);
      const nextCards = activeSet.cards.map((c) => (c.id === card.id ? updated : c));
      const nextSet = { ...activeSet, cards: nextCards };
      setActiveSet(nextSet);
      setSets((prev) => prev.map((s) => (s.id === activeSet.id ? nextSet : s)));
    } catch {
      showToast("Could not update card progress", "error");
    }
  };

  const handleCheckAnswer = async () => {
    if (!evalQuestion.trim() || !evalAnswer.trim()) {
      showToast("Enter both the question and your practice answer", "error");
      return;
    }
    setWorking(true);
    try {
      const res = await api.evaluateAnswer({
        subject_id: subjectId || null,
        question: evalQuestion.trim(),
        student_answer: evalAnswer.trim(),
        max_marks: Number(evalMaxMarks) || 10,
      });
      setEvaluations((prev) => [res, ...prev]);
      setEvalQuestion("");
      setEvalAnswer("");
      showToast("Practice answer reviewed", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not evaluate answer", "error");
    } finally {
      setWorking(false);
    }
  };

  const currentCard = activeSet?.cards[cardIndex];
  const masteredCount = activeSet ? activeSet.cards.filter((c) => c.mastered).length : 0;

  return (
    <AppShell activeRoute="StudyStudio" mobileTitle="Study Studio">
      <PageHeader
        title="Notes & Flashcards"
        subtitle="Create concise revision guides, practice active-recall cards, and check written answers."
        hideOnMobile
      />

      <SelectChips
        horizontal
        options={STUDIO_TABS}
        value={tab}
        onChange={(v) => setTab(v as StudioTab)}
      />

      {loading ? (
        <LoadingBlock label="Loading your study sets..." />
      ) : loadError && notes.length === 0 && sets.length === 0 ? (
        <ErrorState message={loadError} onRetry={() => void loadAll()} />
      ) : tab === "notes" ? (
        <View style={styles.sectionGap}>
          <Card>
            <ResponsiveGrid minItemWidth={240}>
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
              <InputField
                label="Chapter or Topic"
                placeholder="e.g., Dijkstra & Bellman-Ford Algorithms"
                value={topic}
                onChangeText={setTopic}
              />
            </ResponsiveGrid>
            <View style={styles.leftAligned}>
              <AppButton
                title={working ? "Creating notes..." : "Create Revision Notes"}
                loading={working}
                onPress={() => void handleGenerateNotes()}
              />
              <Text style={[styles.muted, { color: colors.textMuted }]}>
                Uses 3 study points
              </Text>
            </View>
          </Card>

          {notes.length > 0 ? (
            <SelectDropdown
              label="Saved Revision Sheets"
              options={notes.map((n) => ({
                value: n.id,
                label: n.title,
                description: n.subject_code || n.subject_name || undefined,
              }))}
              value={activeNote?.id || ""}
              onChange={(id) => setActiveNote(notes.find((n) => n.id === id) || null)}
              searchable
            />
          ) : null}

          {!activeNote ? (
            <EmptyState
              title="No revision notes yet"
              description="Choose a subject and enter a topic above to build a structured study sheet with definitions, formulas, and exam tips."
            />
          ) : (
            <Card>
              <View style={styles.noteHeader}>
                <View style={{ flex: 1, minWidth: 0 }}>
                  <Text style={[styles.noteTitle, { color: colors.text }]}>{activeNote.title}</Text>
                  <Text style={[styles.muted, { color: colors.textMuted }]}>
                    {activeNote.content_json?.unit_title || activeNote.subject_name || "Revision Sheet"}
                  </Text>
                </View>
                <View style={styles.rowBtns}>
                  <AppButton
                    title="Export PDF"
                    variant="outline"
                    small
                    icon={<Printer size={14} color={colors.text} strokeWidth={1.65} />}
                    onPress={() => void handleExportNotePdf()}
                  />
                  <Pressable onPress={() => void handleDeleteNote(activeNote.id)} hitSlop={8}>
                    <Trash2 size={16} color={colors.textMuted} strokeWidth={1.65} />
                  </Pressable>
                </View>
              </View>

              {activeNote.content_json?.important_definitions?.length > 0 ? (
                <View style={styles.subBlock}>
                  <Text style={[styles.subHeading, { color: colors.accent }]}>
                    Key Definitions
                  </Text>
                  {activeNote.content_json.important_definitions.map((def, i) => (
                    <Text key={i} style={[styles.bodyLine, { color: colors.text }]}>
                      <Text style={{ fontWeight: "700" }}>{def.term}: </Text>
                      {def.definition}
                    </Text>
                  ))}
                </View>
              ) : null}

              {activeNote.content_json?.core_concepts?.length > 0 ? (
                <View style={styles.subBlock}>
                  <Text style={[styles.subHeading, { color: colors.accent }]}>Core Concepts</Text>
                  {activeNote.content_json.core_concepts.map((c, i) => (
                    <Text key={i} style={[styles.bodyLine, { color: colors.text }]}>
                      • {c}
                    </Text>
                  ))}
                </View>
              ) : null}

              {activeNote.content_json?.key_formulas_or_algorithms?.length > 0 ? (
                <View style={styles.subBlock}>
                  <Text style={[styles.subHeading, { color: colors.accent }]}>
                    Formulas & Steps
                  </Text>
                  {activeNote.content_json.key_formulas_or_algorithms.map((f, i) => (
                    <Text key={i} style={[styles.bodyLine, { color: colors.text }]}>
                      • {f}
                    </Text>
                  ))}
                </View>
              ) : null}

              {activeNote.content_json?.exam_tips?.length > 0 ? (
                <View style={styles.subBlock}>
                  <Text style={[styles.subHeading, { color: colors.accent }]}>Exam Tips</Text>
                  {activeNote.content_json.exam_tips.map((tip, i) => (
                    <Text key={i} style={[styles.bodyLine, { color: colors.textMuted }]}>
                      • {tip}
                    </Text>
                  ))}
                </View>
              ) : null}
            </Card>
          )}
        </View>
      ) : tab === "flashcards" ? (
        <View style={styles.sectionGap}>
          <Card>
            <ResponsiveGrid minItemWidth={210}>
              {subjects.length > 0 ? (
                <SelectDropdown
                  label="Subject"
                  options={subjects.map((s) => ({
                    value: s.id,
                    label: `${s.code} · ${s.name}`,
                  }))}
                  value={subjectId}
                  onChange={setSubjectId}
                  searchable
                />
              ) : null}
              <InputField
                label="Topic for Flashcards"
                placeholder="e.g., Normalization & B+ Trees"
                value={topic}
                onChangeText={setTopic}
              />
              <SelectDropdown
                label="Deck Size"
                options={DECK_SIZES}
                value={cardCount}
                onChange={setCardCount}
                searchable={false}
              />
            </ResponsiveGrid>
            <View style={styles.leftAligned}>
              <AppButton
                title={working ? "Building cards..." : "Generate Flashcard Deck"}
                loading={working}
                icon={<Layers size={15} color="#ffffff" strokeWidth={1.65} />}
                onPress={() => void handleGenerateFlashcards()}
              />
              <Text style={[styles.muted, { color: colors.textMuted }]}>
                Uses 3 study points
              </Text>
            </View>
          </Card>

          {sets.length > 0 ? (
            <View style={styles.deckPickerRow}>
              <View style={{ flex: 1, minWidth: 0 }}>
                <SelectDropdown
                  label="Your Flashcard Decks"
                  options={sets.map((s) => ({
                    value: s.id,
                    label: s.title,
                    description: `${s.cards.length} cards`,
                  }))}
                  value={activeSet?.id || ""}
                  onChange={(id) => {
                    setActiveSet(sets.find((s) => s.id === id) || null);
                    setCardIndex(0);
                    setFlipped(false);
                  }}
                  searchable
                />
              </View>
              {activeSet ? (
                <Pressable
                  onPress={() => void handleDeleteSet(activeSet.id)}
                  style={styles.deleteDeckBtn}
                  hitSlop={8}
                >
                  <Trash2 size={16} color={colors.textMuted} strokeWidth={1.65} />
                </Pressable>
              ) : null}
            </View>
          ) : null}

          {!activeSet || !currentCard ? (
            <EmptyState
              title="No flashcard decks yet"
              description="Generate a deck from any chapter to practice definitions and key formulas."
            />
          ) : (
            <Card style={styles.flashCardShell}>
              <View style={styles.flashTop}>
                <Text style={[styles.muted, { color: colors.textMuted }]}>
                  Card {cardIndex + 1} of {activeSet.cards.length} · {masteredCount} mastered
                </Text>
                <Badge
                  label={currentCard.mastered ? "Mastered" : "Reviewing"}
                  tone={currentCard.mastered ? "success" : "accent"}
                />
              </View>

              <Pressable
                onPress={() => setFlipped((f) => !f)}
                style={[
                  styles.flashFace,
                  { backgroundColor: colors.bgElevated, borderColor: colors.border },
                ]}
              >
                <Text style={[styles.flashSideLabel, { color: colors.accent }]}>
                  {flipped ? "ANSWER" : "QUESTION"} (tap to flip)
                </Text>
                <Text style={[styles.flashText, { color: colors.text }]}>
                  {flipped ? currentCard.back : currentCard.front}
                </Text>
                {!flipped && currentCard.hint ? (
                  <Text style={[styles.hintLine, { color: colors.textMuted }]}>
                    Hint: {currentCard.hint}
                  </Text>
                ) : null}
              </Pressable>

              <View style={styles.flashControls}>
                <AppButton
                  title="Previous"
                  variant="outline"
                  small
                  disabled={cardIndex === 0}
                  onPress={() => {
                    setCardIndex((i) => Math.max(0, i - 1));
                    setFlipped(false);
                  }}
                />
                <AppButton
                  title="Flip"
                  variant="secondary"
                  small
                  icon={<RotateCw size={14} color={colors.accent} strokeWidth={1.65} />}
                  onPress={() => setFlipped((f) => !f)}
                />
                <AppButton
                  title={currentCard.mastered ? "Unmark Mastered" : "Mark Mastered"}
                  variant="outline"
                  small
                  icon={<CheckCircle2 size={14} color={colors.success} strokeWidth={1.65} />}
                  onPress={() => void handleToggleMastered()}
                />
                <AppButton
                  title="Next"
                  small
                  disabled={cardIndex >= activeSet.cards.length - 1}
                  onPress={() => {
                    setCardIndex((i) => Math.min(activeSet.cards.length - 1, i + 1));
                    setFlipped(false);
                  }}
                />
              </View>
            </Card>
          )}
        </View>
      ) : (
        <View style={styles.sectionGap}>
          <Card>
            <ResponsiveGrid minItemWidth={240}>
              {subjects.length > 0 ? (
                <SelectDropdown
                  label="Subject"
                  options={subjects.map((s) => ({
                    value: s.id,
                    label: `${s.code} · ${s.name}`,
                  }))}
                  value={subjectId}
                  onChange={setSubjectId}
                  searchable
                />
              ) : null}
              <SelectDropdown
                label="Maximum Marks"
                options={MARKS_OPTIONS}
                value={evalMaxMarks}
                onChange={setEvalMaxMarks}
                searchable={false}
              />
            </ResponsiveGrid>
            <InputField
              label="Exam Question"
              placeholder="e.g., Explain deadlock prevention strategies in an operating system."
              value={evalQuestion}
              onChangeText={setEvalQuestion}
            />
            <InputField
              label="Your Practice Answer"
              placeholder="Write your full answer as you would in the exam..."
              multiline
              value={evalAnswer}
              onChangeText={setEvalAnswer}
            />
            <View style={styles.leftAligned}>
              <AppButton
                title={working ? "Reviewing..." : "Check My Answer"}
                loading={working}
                onPress={() => void handleCheckAnswer()}
              />
              <Text style={[styles.muted, { color: colors.textMuted }]}>
                Uses 2 study points
              </Text>
            </View>
          </Card>

          {evaluations.map((ev) => (
            <Card key={ev.id}>
              <View style={styles.noteHeader}>
                <Text style={[styles.noteTitle, { color: colors.text, flex: 1, minWidth: 0 }]}>
                  {ev.question}
                </Text>
                <Badge
                  label={`Indicative Score: ${ev.indicative_score} / ${ev.max_marks}`}
                  tone="accent"
                />
              </View>
              <Text style={[styles.bodyLine, { color: colors.text }]}>
                {ev.evaluation_json?.conceptual_correctness}
              </Text>
              {ev.missing_points?.length > 0 ? (
                <View style={styles.subBlock}>
                  <Text style={[styles.subHeading, { color: colors.warning }]}>
                    Missing Points to Add
                  </Text>
                  {ev.missing_points.map((pt, i) => (
                    <Text key={i} style={[styles.bodyLine, { color: colors.textMuted }]}>
                      • {pt}
                    </Text>
                  ))}
                </View>
              ) : null}
              {ev.evaluation_json?.advisory_disclaimer ? (
                <Text style={[styles.muted, { color: colors.textMuted }]}>
                  {ev.evaluation_json.advisory_disclaimer}
                </Text>
              ) : null}
            </Card>
          ))}
        </View>
      )}
    </AppShell>
  );
}

const styles = StyleSheet.create({
  sectionGap: {
    gap: 14,
  },
  leftAligned: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    gap: 12,
  },
  deckPickerRow: {
    flexDirection: "row",
    alignItems: "flex-end",
    gap: 10,
  },
  deleteDeckBtn: {
    height: 42,
    width: 38,
    alignItems: "center",
    justifyContent: "center",
  },
  noteHeader: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 10,
  },
  noteTitle: {
    fontSize: 17,
    fontWeight: "600",
  },
  muted: {
    fontSize: 12.5,
  },
  rowBtns: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  subBlock: {
    gap: 5,
    marginTop: 4,
  },
  subHeading: {
    fontSize: 13,
    fontWeight: "700",
  },
  bodyLine: {
    fontSize: 14,
    lineHeight: 21,
  },
  flashCardShell: {
    gap: 14,
  },
  flashTop: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  flashFace: {
    borderRadius: RADIUS.lg,
    borderWidth: 1,
    padding: 24,
    minHeight: 170,
    justifyContent: "center",
    alignItems: "center",
    gap: 10,
  },
  flashSideLabel: {
    fontSize: 11.5,
    fontWeight: "700",
    letterSpacing: 0.6,
  },
  flashText: {
    fontSize: 16.5,
    fontWeight: "500",
    textAlign: "center",
    lineHeight: 24,
  },
  hintLine: {
    fontSize: 12.5,
    textAlign: "center",
  },
  flashControls: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "center",
    gap: 8,
  },
});
