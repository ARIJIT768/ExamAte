import React, { useEffect, useState } from "react";
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { UserMinus, X } from "lucide-react-native";
import { api } from "../lib/api";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import type { DocumentItem, DocumentShare } from "../types";
import { RADIUS } from "../theme/colors";
import { AppButton, InputField } from "./ui";

interface ShareDocumentModalProps {
  document: DocumentItem | null;
  onClose: () => void;
  onUpdated: () => void;
}

export function ShareDocumentModal({
  document,
  onClose,
  onUpdated,
}: ShareDocumentModalProps) {
  const { colors } = useTheme();
  const { showToast } = useToast();
  const [emailsInput, setEmailsInput] = useState("");
  const [shares, setShares] = useState<DocumentShare[]>([]);
  const [loading, setLoading] = useState(false);

  const loadShares = async (docId: string) => {
    try {
      const list = await api.getDocumentShares(docId);
      setShares(list);
    } catch {
      setShares([]);
    }
  };

  useEffect(() => {
    if (document) {
      void loadShares(document.id);
    }
  }, [document]);

  if (!document) return null;

  const handleShare = async () => {
    const emails = emailsInput
      .split(/[\s,;]+/)
      .map((e) => e.trim())
      .filter(Boolean);
    if (emails.length === 0) {
      showToast("Enter at least one student email", "error");
      return;
    }
    setLoading(true);
    try {
      const res = await api.shareDocument(document.id, emails);
      if (res.shared_with.length > 0) {
        showToast(`Shared with ${res.shared_with.join(", ")}`, "success");
      }
      if (res.not_found.length > 0) {
        showToast(`Not found: ${res.not_found.join(", ")}`, "info");
      }
      setEmailsInput("");
      await loadShares(document.id);
      onUpdated();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not share document", "error");
    } finally {
      setLoading(false);
    }
  };

  const handleRevoke = async (email: string) => {
    try {
      await api.revokeDocumentShare(document.id, email);
      showToast(`Removed access for ${email}`, "info");
      await loadShares(document.id);
      onUpdated();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to remove access", "error");
    }
  };

  return (
    <Modal visible={Boolean(document)} transparent animationType="fade" onRequestClose={onClose}>
      <View style={styles.backdrop}>
        <View
          style={[
            styles.card,
            { backgroundColor: colors.bgCard, borderColor: colors.border },
          ]}
        >
          <View style={styles.header}>
            <View style={{ flex: 1 }}>
              <Text style={[styles.title, { color: colors.text }]}>Share Material</Text>
              <Text style={[styles.subtitle, { color: colors.textMuted }]} numberOfLines={1}>
                {document.original_filename}
              </Text>
            </View>
            <Pressable onPress={onClose} hitSlop={8}>
              <X size={18} color={colors.textMuted} strokeWidth={1.75} />
            </Pressable>
          </View>

          <InputField
            label="Classmate Emails"
            placeholder="friend@college.edu, studybuddy@college.edu"
            value={emailsInput}
            onChangeText={setEmailsInput}
            autoCapitalize="none"
          />

          <AppButton
            title={loading ? "Sharing..." : "Share Access"}
            loading={loading}
            onPress={handleShare}
          />

          <Text style={[styles.sectionTitle, { color: colors.textMuted }]}>
            Currently Shared With ({shares.length})
          </Text>

          <ScrollView style={styles.shareList}>
            {shares.length === 0 ? (
              <Text style={[styles.emptyText, { color: colors.textMuted }]}>
                Not shared with anyone yet.
              </Text>
            ) : (
              shares.map((s) => (
                <View
                  key={s.id}
                  style={[styles.shareRow, { borderColor: colors.border }]}
                >
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.shareName, { color: colors.text }]}>
                      {s.shared_with_name}
                    </Text>
                    <Text style={[styles.shareEmail, { color: colors.textMuted }]}>
                      {s.shared_with_email}
                    </Text>
                  </View>
                  <Pressable onPress={() => void handleRevoke(s.shared_with_email)} hitSlop={8}>
                    <UserMinus size={16} color={colors.danger} strokeWidth={1.75} />
                  </Pressable>
                </View>
              ))
            )}
          </ScrollView>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    backgroundColor: "rgba(15, 23, 42, 0.45)",
    justifyContent: "center",
    alignItems: "center",
    padding: 16,
  },
  card: {
    width: "100%",
    maxWidth: 460,
    maxHeight: "85%",
    borderRadius: RADIUS.lg,
    borderWidth: 1,
    padding: 18,
    gap: 12,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  title: {
    fontSize: 17,
    fontWeight: "600",
  },
  subtitle: {
    fontSize: 12.5,
  },
  sectionTitle: {
    fontSize: 12,
    fontWeight: "600",
    marginTop: 4,
  },
  shareList: {
    maxHeight: 200,
  },
  emptyText: {
    fontSize: 13,
    paddingVertical: 8,
  },
  shareRow: {
    flexDirection: "row",
    alignItems: "center",
    paddingVertical: 10,
    borderBottomWidth: 1,
    gap: 8,
  },
  shareName: {
    fontSize: 13.5,
    fontWeight: "600",
  },
  shareEmail: {
    fontSize: 12,
  },
});
