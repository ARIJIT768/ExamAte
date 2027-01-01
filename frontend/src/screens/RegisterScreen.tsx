import React, { useEffect, useState } from "react";
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { ArrowLeft, CheckSquare, Square } from "lucide-react-native";
import { BrandMark } from "../components/BrandMark";
import { AppButton, Card, InputField, PasswordField, SelectDropdown } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";
import type { College, Course, Regulation, Semester, University } from "../types";
import type { RootStackParamList } from "../navigation/types";

export function RegisterScreen() {
  const { register } = useAuth();
  const { colors } = useTheme();
  const { showToast } = useToast();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");

  const [universities, setUniversities] = useState<University[]>([]);
  const [regulations, setRegulations] = useState<Regulation[]>([]);
  const [colleges, setColleges] = useState<College[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [semesters, setSemesters] = useState<Semester[]>([]);

  const [universityId, setUniversityId] = useState("");
  const [regulationId, setRegulationId] = useState("");
  const [collegeId, setCollegeId] = useState("");
  const [collegeNameInput, setCollegeNameInput] = useState("");
  const [courseId, setCourseId] = useState("");
  const [semesterId, setSemesterId] = useState("");
  const [dpdpConsent, setDpdpConsent] = useState(true);
  const [isAdult, setIsAdult] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api
      .getUniversities()
      .then((list) => {
        setUniversities(list);
        if (list[0]) setUniversityId(list[0].id);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!universityId) return;
    api
      .getRegulations(universityId)
      .then((list) => {
        setRegulations(list);
        setRegulationId(list[0]?.id || "");
      })
      .catch(() => {});
    api
      .getColleges(universityId)
      .then((list) => {
        setColleges(list);
        const first = list[0];
        setCollegeId(first?.id || "");
        if (first && !collegeNameInput) {
          setCollegeNameInput(first.name);
        }
      })
      .catch(() => {});
    api
      .getCourses(universityId)
      .then((list) => {
        setCourses(list);
        setCourseId(list[0]?.id || "");
      })
      .catch(() => {});
  }, [universityId]);

  useEffect(() => {
    if (!courseId) return;
    api
      .getSemesters(courseId)
      .then((list) => {
        setSemesters(list);
        setSemesterId(list[0]?.id || "");
      })
      .catch(() => {});
  }, [courseId]);

  const handleSelectCollege = (id: string) => {
    setCollegeId(id);
    if (id === "__other__") {
      setCollegeNameInput("");
    } else {
      const match = colleges.find((c) => c.id === id);
      if (match) setCollegeNameInput(match.name);
    }
  };

  const handleSubmit = async () => {
    if (!fullName.trim() || !email.trim() || !password) {
      showToast("Please fill in your name, email, and password", "error");
      return;
    }
    if (password !== passwordConfirm) {
      showToast("Passwords do not match", "error");
      return;
    }
    const cleanCollegeName = collegeNameInput.trim();
    if (!cleanCollegeName) {
      showToast("Please select or enter your college name", "error");
      return;
    }
    if (!dpdpConsent || !isAdult) {
      showToast("Please confirm the privacy terms and age requirement", "error");
      return;
    }

    setSubmitting(true);
    try {
      await register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        confirm_password: passwordConfirm,
        university: universityId || null,
        regulation: regulationId || null,
        college: collegeId && collegeId !== "__other__" ? collegeId : null,
        college_name: cleanCollegeName,
        course: courseId || null,
        current_semester: semesterId || null,
        dpdp_consent_accepted: dpdpConsent,
        is_adult_attested: isAdult,
        privacy_notice_version: "2026-01",
      });
      showToast("Account created! Welcome to ExamAte", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not create account", "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <SafeAreaView style={[styles.root, { backgroundColor: colors.bg }]}>
      <KeyboardAvoidingView
        style={styles.root}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        <ScrollView contentContainerStyle={styles.scroll} keyboardShouldPersistTaps="handled">
        <Card style={styles.card}>
          <View style={styles.topNav}>
            <Pressable
              onPress={() => navigation.navigate("Landing")}
              style={styles.backLink}
              hitSlop={8}
              accessibilityRole="button"
              accessibilityLabel="Back to Welcome"
            >
              <ArrowLeft size={16} color={colors.textMuted} strokeWidth={1.8} />
              <Text style={[styles.backText, { color: colors.textMuted }]}>Back</Text>
            </Pressable>
            <View style={styles.brand}>
              <BrandMark size={24} color={colors.accent} />
              <Text style={[styles.brandText, { color: colors.text }]}>ExamAte</Text>
            </View>
          </View>

          <View style={styles.headingBox}>
            <Text style={[styles.title, { color: colors.text }]}>Create your study account</Text>
            <Text style={[styles.subtitle, { color: colors.textMuted }]}>
              Select your university and semester so mock papers and syllabus units match your exam.
            </Text>
          </View>

          <InputField
            label="Full Name"
            placeholder="Aarav Sen"
            value={fullName}
            onChangeText={setFullName}
          />
          <InputField
            label="Email"
            placeholder="aarav@college.edu"
            keyboardType="email-address"
            autoCapitalize="none"
            value={email}
            onChangeText={setEmail}
          />
          <PasswordField
            label="Password"
            placeholder="At least 8 characters"
            hint="Use at least 8 characters with letters and numbers."
            value={password}
            onChangeText={setPassword}
          />
          <PasswordField
            label="Confirm Password"
            placeholder="Re-enter password"
            value={passwordConfirm}
            onChangeText={setPasswordConfirm}
          />

          {universities.length > 0 ? (
            <SelectDropdown
              label="University"
              options={universities.map((u) => ({
                value: u.id,
                label: u.short_name ? `${u.short_name} — ${u.name}` : u.name,
              }))}
              value={universityId}
              onChange={setUniversityId}
            />
          ) : null}

          {regulations.length > 0 ? (
            <SelectDropdown
              label="Syllabus Edition"
              options={regulations.map((r) => ({
                value: r.id,
                label: `${r.code} — ${r.name}`,
              }))}
              value={regulationId}
              onChange={setRegulationId}
              searchable={false}
            />
          ) : null}

          {colleges.length > 0 ? (
            <SelectDropdown
              label="College"
              options={[
                ...colleges.map((c) => ({
                  value: c.id,
                  label: c.name,
                  description: c.city,
                })),
                { value: "__other__", label: "Other college (enter manually)" },
              ]}
              value={collegeId}
              onChange={handleSelectCollege}
              searchable
            />
          ) : null}

          {collegeId === "__other__" || colleges.length === 0 ? (
            <InputField
              label="College Name"
              placeholder="Enter your college name"
              value={collegeNameInput}
              onChangeText={setCollegeNameInput}
            />
          ) : null}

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
              label="Current Semester"
              options={semesters.map((s) => ({ value: s.id, label: s.name }))}
              value={semesterId}
              onChange={setSemesterId}
              searchable={false}
            />
          ) : null}

          <Pressable onPress={() => setDpdpConsent((v) => !v)} style={styles.checkRow}>
            {dpdpConsent ? (
              <CheckSquare size={18} color={colors.accent} strokeWidth={1.75} />
            ) : (
              <Square size={18} color={colors.textMuted} strokeWidth={1.75} />
            )}
            <Text style={[styles.checkText, { color: colors.text }]}>
              I accept the student privacy notice and allow my uploaded notes to be processed for my study sessions.
            </Text>
          </Pressable>

          <Pressable onPress={() => setIsAdult((v) => !v)} style={styles.checkRow}>
            {isAdult ? (
              <CheckSquare size={18} color={colors.accent} strokeWidth={1.75} />
            ) : (
              <Square size={18} color={colors.textMuted} strokeWidth={1.75} />
            )}
            <Text style={[styles.checkText, { color: colors.textMuted }]}>
              I confirm I am 18 years or older.
            </Text>
          </Pressable>

          <AppButton
            title={submitting ? "Creating account..." : "Create account"}
            loading={submitting}
            onPress={handleSubmit}
          />

          <View style={styles.footerRow}>
            <Text style={[styles.footerText, { color: colors.textMuted }]}>
              Already have an account?
            </Text>
            <Pressable onPress={() => navigation.navigate("Login")}>
              <Text style={[styles.footerLink, { color: colors.accent }]}>Sign in</Text>
            </Pressable>
          </View>
        </Card>
      </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  scroll: {
    flexGrow: 1,
    padding: 20,
    justifyContent: "center",
  },
  card: {
    width: "100%",
    maxWidth: 520,
    alignSelf: "center",
    padding: 22,
    gap: 14,
  },
  brand: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  topNav: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  backLink: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingVertical: 6,
    paddingRight: 8,
  },
  backText: {
    fontSize: 13.5,
    fontWeight: "600",
  },
  brandText: {
    fontSize: 17,
    fontWeight: "700",
  },
  headingBox: {
    gap: 4,
  },
  title: {
    fontSize: 21,
    fontWeight: "600",
  },
  subtitle: {
    fontSize: 13.5,
    lineHeight: 20,
  },
  checkRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 10,
  },
  checkText: {
    flex: 1,
    fontSize: 13,
    lineHeight: 19,
  },
  footerRow: {
    flexDirection: "row",
    justifyContent: "center",
    gap: 6,
  },
  footerText: {
    fontSize: 13,
  },
  footerLink: {
    fontSize: 13,
    fontWeight: "600",
  },
});
