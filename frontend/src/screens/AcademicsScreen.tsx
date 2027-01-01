import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { ChevronRight } from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import {
  AppButton,
  Badge,
  Card,
  EmptyState,
  ErrorState,
  LoadingBlock,
  OfflineBanner,
  PageHeader,
  ResponsiveGrid,
  SearchInput,
  SelectDropdown,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api, peekApiList } from "../lib/api";
import type { RootStackParamList } from "../navigation/types";
import type { Course, ExamPattern, Semester, Subject } from "../types";
import { RADIUS } from "../theme/colors";

export function AcademicsScreen() {
  const { user, refreshProfile } = useAuth();
  const { colors } = useTheme();
  const { showToast } = useToast();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();

  const cachedCourses = peekApiList<Course>(
    user?.profile?.university
      ? `/academics/courses/?university=${user.profile.university}`
      : "/academics/courses/"
  );
  const [courses, setCourses] = useState<Course[]>(() => cachedCourses ?? []);
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [patterns, setPatterns] = useState<ExamPattern[]>(() =>
    peekApiList<ExamPattern>(
      user?.profile?.university
        ? `/academics/exam-patterns/?university=${user.profile.university}`
        : "/academics/exam-patterns/"
    ) ?? []
  );

  const [courseId, setCourseId] = useState(user?.profile?.course || "");
  const [semesterId, setSemesterId] = useState(user?.profile?.current_semester || "");
  const [subjectQuery, setSubjectQuery] = useState("");
  const [loading, setLoading] = useState(() => !cachedCourses);
  const [loadError, setLoadError] = useState("");
  const [saving, setSaving] = useState(false);

  const loadAcademics = useCallback(async () => {
    setLoadError("");
    try {
      const [courseList, patList] = await Promise.all([
        api.getCourses(user?.profile?.university || undefined),
        api.getExamPatterns(user?.profile?.university || undefined),
      ]);
      setCourses(courseList);
      setPatterns(patList);
      if (courseList[0]) setCourseId((prev) => prev || courseList[0].id);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load subjects.");
    } finally {
      setLoading(false);
    }
  }, [user?.profile?.university]);

  useEffect(() => {
    void loadAcademics();
  }, [loadAcademics]);

  useEffect(() => {
    if (!courseId) return;
    api
      .getSemesters(courseId)
      .then((list) => {
        setSemesters(list);
        if (!list.some((s) => s.id === semesterId)) {
          setSemesterId(list[0]?.id || "");
        }
      })
      .catch(() => {});
  }, [courseId, semesterId]);

  useEffect(() => {
    if (!semesterId) return;
    api
      .getSubjects({ semester: semesterId })
      .then(setSubjects)
      .catch(() => {});
  }, [semesterId]);

  const handleSaveToProfile = async () => {
    setSaving(true);
    try {
      await api.updateProfile({
        course: courseId || null,
        current_semester: semesterId || null,
      });
      await refreshProfile();
      showToast("Course & semester saved to your profile", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not save profile", "error");
    } finally {
      setSaving(false);
    }
  };

  const filteredSubjects = useMemo(() => {
    const q = subjectQuery.trim().toLowerCase();
    if (!q) return subjects;
    return subjects.filter(
      (s) =>
        s.name.toLowerCase().includes(q) ||
        s.code.toLowerCase().includes(q)
    );
  }, [subjectQuery, subjects]);

  return (
    <AppShell activeRoute="Academics" mobileTitle="Study">
      <PageHeader
        title="Subjects & Syllabus"
        subtitle="Browse your official units, exam weightage, and university question paper formats."
        hideOnMobile
        right={
          <AppButton
            title={saving ? "Saving..." : "Set as My Semester"}
            loading={saving}
            onPress={() => void handleSaveToProfile()}
          />
        }
      />

      {loading ? (
        <LoadingBlock label="Loading course syllabus..." />
      ) : loadError && subjects.length === 0 && courses.length === 0 ? (
        <ErrorState message={loadError} onRetry={() => void loadAcademics()} />
      ) : (
        <>
          <OfflineBanner visible={Boolean(loadError)} />
          <Card>
            <SearchInput
              placeholder="Filter subjects by name or code..."
              value={subjectQuery}
              onChangeText={setSubjectQuery}
            />
            <ResponsiveGrid minItemWidth={240}>
              {courses.length > 0 ? (
                <SelectDropdown
                  label="Course / Branch"
                  options={courses.map((c) => ({ value: c.id, label: c.name }))}
                  value={courseId}
                  onChange={setCourseId}
                  searchable
                />
              ) : null}
              {semesters.length > 0 ? (
                <SelectDropdown
                  label="Semester"
                  options={semesters.map((s) => ({ value: s.id, label: s.name }))}
                  value={semesterId}
                  onChange={setSemesterId}
                  searchable={false}
                />
              ) : null}
            </ResponsiveGrid>
          </Card>

          {filteredSubjects.length === 0 ? (
            <EmptyState
              title="No subjects match your filter"
              description="Try another semester or clear your search query."
            />
          ) : (
            <View style={styles.list}>
              {filteredSubjects.map((sub) => (
                <Card key={sub.id}>
                  <Pressable
                    onPress={() => navigation.navigate("SubjectDetail", { subjectId: sub.id })}
                    style={styles.subHeader}
                    accessibilityRole="button"
                    accessibilityLabel={`${sub.code} ${sub.name}`}
                  >
                    <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                      <Text style={[styles.subTitle, { color: colors.text }]}>
                        {sub.code} · {sub.name}
                      </Text>
                      <Text style={[styles.subMeta, { color: colors.textMuted }]}>
                        {sub.semester_name} · Credits: {sub.credits}{" "}
                        {sub.is_elective ? "· Elective" : "· Core"}
                      </Text>
                    </View>
                    <Badge label={`${sub.units?.length || 0} Units`} tone="accent" />
                    <ChevronRight size={18} color={colors.textMuted} strokeWidth={1.65} />
                  </Pressable>
                </Card>
              ))}
            </View>
          )}

          {patterns.length > 0 ? (
            <Card>
              <Text style={[styles.sectionTitle, { color: colors.text }]}>
                Official Exam Formats
              </Text>
              {patterns.map((pat) => (
                <View
                  key={pat.id}
                  style={[styles.patternRow, { borderBottomColor: colors.border }]}
                >
                  <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                    <Text style={[styles.subTitle, { color: colors.text }]}>{pat.name}</Text>
                    <Text style={[styles.subMeta, { color: colors.textMuted }]}>
                      {pat.total_marks} Total Marks ({pat.external_marks} Written +{" "}
                      {pat.internal_marks} Internal) · {pat.duration_minutes} mins
                    </Text>
                  </View>
                </View>
              ))}
            </Card>
          ) : null}
        </>
      )}
    </AppShell>
  );
}

const styles = StyleSheet.create({
  list: {
    gap: 12,
  },
  subHeader: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  subTitle: {
    fontSize: 15,
    fontWeight: "600",
  },
  subMeta: {
    fontSize: 12.5,
  },
  unitsBox: {
    gap: 8,
    marginTop: 4,
  },
  subDesc: {
    fontSize: 13,
    lineHeight: 19,
  },
  unitCard: {
    borderRadius: RADIUS.md,
    borderWidth: 1,
    padding: 12,
    gap: 6,
  },
  unitTop: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 8,
  },
  unitTitle: {
    fontSize: 13.5,
    fontWeight: "600",
  },
  topicsText: {
    fontSize: 12.5,
    lineHeight: 18,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: "600",
  },
  patternRow: {
    paddingVertical: 10,
    borderBottomWidth: 1,
  },
});
