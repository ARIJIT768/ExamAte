import React, { useCallback, useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { BookOpen, CheckCircle2, MailCheck, Shield, Trash2, Wallet } from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import { ConfirmModal } from "../components/ConfirmModal";
import { AppButton, Badge, Card, InputField, PageHeader, PasswordField, SelectChips } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme, type ThemePreference } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";
import type { RootStackParamList } from "../navigation/types";
import type { PrivacySummary } from "../types";

export function ProfileScreen() {
  const { user, refreshProfile, logout } = useAuth();
  const { colors, preference, setThemePreference } = useTheme();
  const { showToast } = useToast();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [collegeName, setCollegeName] = useState(user?.profile?.college_name || "");
  const [enrollmentId, setEnrollmentId] = useState(user?.profile?.enrollment_id || "");
  const [verifyToken, setVerifyToken] = useState("");
  const [devCode, setDevCode] = useState<string | null>(null);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [privacy, setPrivacy] = useState<PrivacySummary | null>(null);
  const [saving, setSaving] = useState(false);
  const [deletePassword, setDeletePassword] = useState("");
  const [deleteConfirm, setDeleteConfirm] = useState(false);

  const loadPrivacy = useCallback(async () => {
    try {
      setPrivacy(await api.getPrivacySummary());
    } catch {
      // ignore if endpoint unavailable
    }
  }, []);

  useEffect(() => {
    void loadPrivacy();
  }, [loadPrivacy]);

  const handleSaveProfile = async () => {
    setSaving(true);
    try {
      await api.updateProfile({
        full_name: fullName.trim(),
        college_name: collegeName.trim(),
        enrollment_id: enrollmentId.trim(),
      });
      await refreshProfile();
      showToast("Profile updated", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not save profile", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleResendVerify = async () => {
    try {
      const res = await api.resendVerification();
      if (res.dev_verification_token) {
        setDevCode(res.dev_verification_token);
        setVerifyToken(res.dev_verification_token);
      }
      showToast(res.detail || "Verification code sent", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not send code", "error");
    }
  };

  const handleVerifyEmail = async () => {
    if (!verifyToken.trim()) return;
    try {
      const res = await api.verifyEmail(verifyToken.trim());
      await refreshProfile();
      showToast(res.detail || "Email verified", "success");
      setVerifyToken("");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Verification failed", "error");
    }
  };

  const handleChangePassword = async () => {
    if (!currentPassword || !newPassword) {
      showToast("Enter your current and new password", "error");
      return;
    }
    try {
      const res = await api.changePassword({
        old_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      showToast(res.detail || "Password changed", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not update password", "error");
    }
  };

  const handleDeleteAccount = async () => {
    if (!deletePassword) {
      showToast("Enter your password to confirm deletion", "error");
      return;
    }
    try {
      await api.deleteAccount(deletePassword);
      showToast("Your account has been permanently deleted", "info");
      await logout();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not delete account", "error");
    } finally {
      setDeleteConfirm(false);
    }
  };

  return (
    <AppShell activeRoute="Profile" mobileTitle="Profile & Settings">
      <PageHeader
        title="Profile & Settings"
        subtitle="Manage your student details, email verification, appearance, and personal data controls."
        hideOnMobile
      />

      <Card>
        <View style={styles.sectionHeader}>
          <Text style={[styles.sectionTitle, { color: colors.text }]}>Email Verification</Text>
          <Badge
            label={user?.is_email_verified ? "Verified" : "Verification needed"}
            tone={user?.is_email_verified ? "success" : "warning"}
          />
        </View>
        {user?.is_email_verified ? (
          <View style={styles.inlineRow}>
            <CheckCircle2 size={16} color={colors.success} strokeWidth={1.75} />
            <Text style={[styles.muted, { color: colors.textMuted }]}>
              {user.email} is verified and unlocked for all study tools.
            </Text>
          </View>
        ) : (
          <>
            <Text style={[styles.muted, { color: colors.textMuted }]}>
              Verify {user?.email} to keep your study sessions and printable downloads protected.
            </Text>
            {devCode ? (
              <Text style={[styles.muted, { color: colors.accent }]}>
                Your verification code: {devCode}
              </Text>
            ) : null}
            <InputField
              label="Verification Code"
              placeholder="Paste verification code"
              value={verifyToken}
              onChangeText={setVerifyToken}
            />
            <View style={styles.actionsRow}>
              <AppButton
                title="Verify Email"
                small
                icon={<MailCheck size={14} color="#ffffff" strokeWidth={1.65} />}
                onPress={() => void handleVerifyEmail()}
              />
              <AppButton
                title="Send Verification Code"
                variant="outline"
                small
                onPress={() => void handleResendVerify()}
              />
            </View>
          </>
        )}
      </Card>

      <Card>
        <Text style={[styles.sectionTitle, { color: colors.text }]}>Student Details</Text>
        <InputField label="Full Name" value={fullName} onChangeText={setFullName} />
        <InputField
          label="College Name"
          placeholder="Your college or institute"
          value={collegeName}
          onChangeText={setCollegeName}
        />
        <InputField
          label="Roll / Enrollment Number"
          placeholder="Optional"
          value={enrollmentId}
          onChangeText={setEnrollmentId}
        />
        <View style={styles.actionsRow}>
          <AppButton
            title={saving ? "Saving..." : "Save Profile"}
            loading={saving}
            onPress={() => void handleSaveProfile()}
          />
          <AppButton
            title="Edit Course & Semester"
            variant="outline"
            icon={<BookOpen size={15} color={colors.text} strokeWidth={1.65} />}
            onPress={() => navigation.navigate("Academics")}
          />
          <AppButton
            title="Usage & Plans"
            variant="outline"
            icon={<Wallet size={15} color={colors.text} strokeWidth={1.65} />}
            onPress={() => navigation.navigate("UsageAndPlans")}
          />
        </View>
      </Card>

      <Card>
        <Text style={[styles.sectionTitle, { color: colors.text }]}>Appearance</Text>
        <SelectChips
          label="Color Theme"
          options={[
            { value: "system", label: "System" },
            { value: "light", label: "Light" },
            { value: "dark", label: "Dark" },
          ]}
          value={preference}
          onChange={(val) => setThemePreference(val as ThemePreference)}
        />
      </Card>

      <Card>
        <Text style={[styles.sectionTitle, { color: colors.text }]}>Change Password</Text>
        <PasswordField
          label="Current Password"
          value={currentPassword}
          onChangeText={setCurrentPassword}
        />
        <PasswordField
          label="New Password"
          value={newPassword}
          onChangeText={setNewPassword}
        />
        <PasswordField
          label="Confirm New Password"
          value={confirmPassword}
          onChangeText={setConfirmPassword}
        />
        <View style={styles.actionsRow}>
          <AppButton
            title="Update Password"
            variant="secondary"
            onPress={() => void handleChangePassword()}
          />
        </View>
      </Card>

      <Card>
        <View style={styles.sectionHeader}>
          <View style={styles.inlineRow}>
            <Shield size={17} color={colors.accent} strokeWidth={1.65} />
            <Text style={[styles.sectionTitle, { color: colors.text }]}>
              Privacy & Data Controls
            </Text>
          </View>
        </View>
        <Text style={[styles.muted, { color: colors.textMuted }]}>
          Your uploaded PDFs and chats belong strictly to you and are never shared with other
          students unless you explicitly turn on sharing.
        </Text>
        {privacy ? (
          <Text style={[styles.muted, { color: colors.textMuted }]}>
            Saved in your account: {privacy.data_footprint.owned_documents} uploaded PDFs ·{" "}
            {privacy.data_footprint.conversations} study chats.
          </Text>
        ) : null}
        <PasswordField
          label="Confirm Password Before Deleting"
          placeholder="Enter your account password"
          value={deletePassword}
          onChangeText={setDeletePassword}
        />
        <View style={styles.actionsRow}>
          <AppButton
            title="Delete My Account & Data"
            variant="danger"
            small
            icon={<Trash2 size={14} color="#ffffff" strokeWidth={1.65} />}
            onPress={() => {
              if (!deletePassword) {
                showToast("Enter your password above to delete your account", "error");
                return;
              }
              setDeleteConfirm(true);
            }}
          />
        </View>
      </Card>

      <ConfirmModal
        visible={deleteConfirm}
        title="Delete your account permanently?"
        message="All uploaded PDFs, study chats, mock papers, and account details will be erased and cannot be undone."
        confirmLabel="Delete Account"
        onConfirm={() => void handleDeleteAccount()}
        onCancel={() => setDeleteConfirm(false)}
      />
    </AppShell>
  );
}

const styles = StyleSheet.create({
  sectionHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 8,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: "600",
  },
  inlineRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  muted: {
    fontSize: 13.5,
    lineHeight: 20,
  },
  actionsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 10,
  },
});
