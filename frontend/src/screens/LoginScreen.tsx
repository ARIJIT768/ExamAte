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
import { BrandMark } from "../components/BrandMark";
import { AppButton, Card, InputField } from "../components/ui";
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
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async () => {
    if (!email.trim() || !password) {
      showToast("Enter both your email and password", "error");
      return;
    }
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      showToast("Welcome back to ExamAte", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not sign in", "error");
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
          <Pressable onPress={() => navigation.navigate("Landing")} style={styles.brand}>
            <BrandMark size={28} color={colors.accent} />
            <Text style={[styles.brandText, { color: colors.text }]}>ExamAte</Text>
          </Pressable>

          <View style={styles.headingBox}>
            <Text style={[styles.title, { color: colors.text }]}>Sign in to continue</Text>
            <Text style={[styles.subtitle, { color: colors.textMuted }]}>
              Pick up your study notes, chats, and mock papers.
            </Text>
          </View>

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
          <InputField
            label="Password"
            placeholder="Enter your password"
            secureTextEntry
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
    gap: 10,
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
