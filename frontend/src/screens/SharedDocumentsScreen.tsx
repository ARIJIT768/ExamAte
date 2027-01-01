import React, { useCallback, useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { Download, FileText, MessageSquare } from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import { AppButton, Badge, Card, EmptyState, ErrorState, LoadingBlock, PageHeader } from "../components/ui";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api, peekApiList } from "../lib/api";
import type { DocumentItem } from "../types";
import type { RootStackParamList } from "../navigation/types";

export function SharedDocumentsScreen() {
  const { colors } = useTheme();
  const { showToast } = useToast();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const cachedShared = peekApiList<DocumentItem>("/documents/shared/");
  const [docs, setDocs] = useState<DocumentItem[]>(() => cachedShared ?? []);
  const [loading, setLoading] = useState(() => !cachedShared);
  const [loadError, setLoadError] = useState("");

  const loadShared = useCallback(async () => {
    setLoadError("");
    try {
      const list = await api.getSharedDocuments();
      setDocs(list);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load shared materials.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadShared();
  }, [loadShared]);

  const handleStudyWithDoc = async (doc: DocumentItem) => {
    try {
      const conv = await api.createConversation({
        title: `Study: ${doc.original_filename}`,
        subject: doc.subject,
        selected_document_ids: [doc.id],
      });
      navigation.navigate("Chat", { conversationId: conv.id });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not open chat", "error");
    }
  };

  return (
    <AppShell activeRoute="SharedDocuments" mobileTitle="Shared Notes">
      <PageHeader
        title="Shared With Me"
        subtitle="Class notes and study papers shared directly with you or approved for your university group."
        hideOnMobile
      />

      {loading ? (
        <LoadingBlock label="Loading shared materials..." />
      ) : loadError && docs.length === 0 ? (
        <ErrorState message={loadError} onRetry={() => void loadShared()} />
      ) : docs.length === 0 ? (
        <EmptyState
          title="No shared materials yet"
          description="When classmates share their PDFs with your email, or contribute notes to your university group, they will appear here."
        />
      ) : (
        <View style={styles.list}>
          {docs.map((doc) => (
            <Card key={doc.id}>
              <View style={styles.rowTop}>
                <FileText size={18} color={colors.accent} strokeWidth={1.65} />
                <View style={{ flex: 1, gap: 2 }}>
                  <Text style={[styles.title, { color: colors.text }]}>
                    {doc.original_filename}
                  </Text>
                  <Text style={[styles.meta, { color: colors.textMuted }]}>
                    Shared by {doc.owner_name || doc.owner_email} · {doc.page_count} pages
                  </Text>
                </View>
                <Badge
                  label={doc.visibility === "group" ? "Group Note" : "Direct Share"}
                  tone="accent"
                />
              </View>
              <View style={styles.actions}>
                <AppButton
                  title="Study in Assistant"
                  small
                  icon={<MessageSquare size={14} color="#ffffff" strokeWidth={1.65} />}
                  onPress={() => void handleStudyWithDoc(doc)}
                />
                <AppButton
                  title="Download"
                  variant="outline"
                  small
                  icon={<Download size={14} color={colors.text} strokeWidth={1.65} />}
                  onPress={() => void api.downloadDocument(doc.id, doc.original_filename)}
                />
              </View>
            </Card>
          ))}
        </View>
      )}
    </AppShell>
  );
}

const styles = StyleSheet.create({
  list: {
    gap: 12,
  },
  rowTop: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  title: {
    fontSize: 15,
    fontWeight: "600",
  },
  meta: {
    fontSize: 12.5,
  },
  actions: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
});
