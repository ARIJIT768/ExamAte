import React, { useState } from "react";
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
import { ArrowLeft } from "lucide-react-native";
import { BrandMark } from "../components/BrandMark";
import { AppButton, Card, InputField, PasswordField } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import type { RootStackParamList } from "../navigation/types";

export function LoginScreen() {
  const { login } = useAuth();
  const { colors } = useTheme();
  const { showToast } = useToast();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async () => {
    setFormError("");
    if (!email.trim() || !password) {
      const msg = "Enter both your email and password";
      setFormError(msg);
      showToast(msg, "error");
      return;
    }
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      showToast("Welcome back to ExamAte", "success");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not sign in";
      setFormError(msg);
      showToast(msg, "error");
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
            <Text style={[styles.title, { color: colors.text }]}>Sign in to continue</Text>
            <Text style={[styles.subtitle, { color: colors.textMuted }]}>
              Pick up your study notes, chats, and mock papers.
            </Text>
          </View>

          {formError ? (
            <View
              style={[
                styles.errorBanner,
                { backgroundColor: colors.dangerSoft, borderColor: colors.danger },
              ]}
            >
              <Text selectable style={[styles.errorBannerText, { color: colors.danger }]}>
                {formError}
              </Text>
            </View>
          ) : null}

          <InputField
            label="Email"
            placeholder="you@college.edu"
            keyboardType="email-address"
            autoCapitalize="none"
            autoComplete="email"
            textContentType="emailAddress"
            returnKeyType="next"
            value={email}
            onChangeText={setEmail}
          />
          <PasswordField
            label="Password"
            placeholder="Enter your password"
            autoComplete="current-password"
            textContentType="password"
            returnKeyType="done"
            onSubmitEditing={() => void handleSubmit()}
            value={password}
            onChangeText={setPassword}
          />

          <AppButton
            title={submitting ? "Signing in..." : "Sign in"}
            loading={submitting}
            onPress={handleSubmit}
          />

          <View style={styles.footerRow}>
            <Text style={[styles.footerText, { color: colors.textMuted }]}>
              New to ExamAte?
            </Text>
            <Pressable onPress={() => navigation.navigate("Register")}>
              <Text style={[styles.footerLink, { color: colors.accent }]}>
                Create free account
              </Text>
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
    justifyContent: "center",
    padding: 20,
  },
  card: {
    width: "100%",
    maxWidth: 420,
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
  errorBanner: {
    borderWidth: 1,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  errorBannerText: {
    fontSize: 13,
    fontWeight: "500",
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
  },
  footerRow: {
    flexDirection: "row",
    justifyContent: "center",
    gap: 6,
    marginTop: 4,
  },
  footerText: {
    fontSize: 13,
  },
  footerLink: {
    fontSize: 13,
    fontWeight: "600",
  },
});
