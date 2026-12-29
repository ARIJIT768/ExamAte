import React, { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { ChevronDown, ChevronUp } from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import {
  AppButton,
  Badge,
  Card,
  LoadingBlock,
  PageHeader,
  ResponsiveGrid,
  SelectDropdown,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";
import type { Course, ExamPattern, Semester, Subject } from "../types";
import { RADIUS } from "../theme/colors";

export function AcademicsScreen() {
  const { user, refreshProfile } = useAuth();
  const { colors } = useTheme();
  const { showToast } = useToast();

  const [courses, setCourses] = useState<Course[]>([]);
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [patterns, setPatterns] = useState<ExamPattern[]>([]);

  const [courseId, setCourseId] = useState(user?.profile?.course || "");
  const [semesterId, setSemesterId] = useState(user?.profile?.current_semester || "");
  const [expandedSubject, setExpandedSubject] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const loadAcademics = useCallback(async () => {
    try {
      const [courseList, patList] = await Promise.all([
        api.getCourses(user?.profile?.university || undefined),
        api.getExamPatterns(user?.profile?.university || undefined),
      ]);
      setCourses(courseList);
      setPatterns(patList);
      const initialCourse = courseId || courseList[0]?.id || "";
      if (initialCourse && !courseId) setCourseId(initialCourse);
    } finally {
      setLoading(false);
    }
  }, [courseId, user?.profile?.university]);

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

  return (
    <AppShell activeRoute="Academics">
      <PageHeader
        title="Subjects & Syllabus"
        subtitle="Browse your official units, exam weightage, and university question paper formats."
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
      ) : (
        <>
          <Card>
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

          <View style={styles.list}>
            {subjects.map((sub) => {
              const open = expandedSubject === sub.id;
              return (
                <Card key={sub.id}>
                  <Pressable
                    onPress={() => setExpandedSubject(open ? null : sub.id)}
                    style={styles.subHeader}
                  >
                    <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                      <Text style={[styles.subTitle, { color: colors.text }]}>
                        {sub.code} · {sub.name}
                      </Text>
                      <Text style={[styles.subMeta, { color: colors.textMuted }]}>
                        Credits: {sub.credits} {sub.is_elective ? "· Elective" : "· Core"}
                      </Text>
                    </View>
                    <Badge label={`${sub.units?.length || 0} Units`} tone="accent" />
                    {open ? (
                      <ChevronUp size={18} color={colors.textMuted} strokeWidth={1.65} />
                    ) : (
                      <ChevronDown size={18} color={colors.textMuted} strokeWidth={1.65} />
                    )}
                  </Pressable>

                  {open ? (
                    <View style={styles.unitsBox}>
                      {sub.description ? (
                        <Text style={[styles.subDesc, { color: colors.textMuted }]}>
                          {sub.description}
                        </Text>
                      ) : null}
                      {(sub.units || []).map((unit) => (
                        <View
                          key={unit.id}
                          style={[
                            styles.unitCard,
                            { backgroundColor: colors.bgElevated, borderColor: colors.border },
                          ]}
                        >
                          <View style={styles.unitTop}>
                            <Text style={[styles.unitTitle, { color: colors.text }]}>
                              Unit {unit.unit_number}: {unit.title}
                            </Text>
                            <Badge label={`${unit.weightage_percent}% weightage`} />
                          </View>
                          {unit.topics?.length > 0 ? (
                            <Text style={[styles.topicsText, { color: colors.textMuted }]}>
                              {unit.topics.join(" · ")}
                            </Text>
                          ) : null}
                        </View>
                      ))}
                    </View>
                  ) : null}
                </Card>
              );
            })}
          </View>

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
