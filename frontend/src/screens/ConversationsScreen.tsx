import React, { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { Check, Edit3, MessageSquare, Plus, Trash2 } from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import { ConfirmModal } from "../components/ConfirmModal";
import { AppButton, Badge, Card, EmptyState, ErrorState, LoadingBlock, PageHeader } from "../components/ui";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api, peekApiList } from "../lib/api";
import type { Conversation } from "../types";
import type { RootStackParamList } from "../navigation/types";
import { RADIUS } from "../theme/colors";

export function ConversationsScreen() {
  const { colors } = useTheme();
  const { showToast } = useToast();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();

  const cachedItems = peekApiList<Conversation>("/chat/conversations/");
  const [items, setItems] = useState<Conversation[]>(() => cachedItems ?? []);
  const [loading, setLoading] = useState(() => !cachedItems);
  const [loadError, setLoadError] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [deleteId, setDeleteId] = useState<string | null>(null);

  const loadChats = useCallback(async () => {
    setLoadError("");
    try {
      setItems(await api.getConversations());
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load past chats.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadChats();
  }, [loadChats]);

  const handleRename = async (id: string) => {
    if (!editTitle.trim()) {
      setEditingId(null);
      return;
    }
    try {
      const updated = await api.updateConversation(id, { title: editTitle.trim() });
      setItems((prev) => prev.map((c) => (c.id === id ? updated : c)));
      showToast("Chat renamed", "success");
    } catch {
      showToast("Could not rename chat", "error");
    } finally {
      setEditingId(null);
    }
  };

  const handleDelete = async () => {
    if (!deleteId) return;
    try {
      await api.deleteConversation(deleteId);
      setItems((prev) => prev.filter((c) => c.id !== deleteId));
      showToast("Chat deleted", "info");
    } finally {
      setDeleteId(null);
    }
  };

  return (
    <AppShell activeRoute="Conversations" mobileTitle="Past Chats">
      <PageHeader
        title="Past Chats"
        subtitle="Reopen any previous Q&A session, rename topics, or clean up old threads."
        hideOnMobile
        right={
          <AppButton
            title="New Study Chat"
            icon={<Plus size={15} color="#ffffff" strokeWidth={1.75} />}
            onPress={() => navigation.navigate("Chat")}
          />
        }
      />

      {loading ? (
        <LoadingBlock label="Loading past chats..." />
      ) : loadError && items.length === 0 ? (
        <ErrorState message={loadError} onRetry={() => void loadChats()} />
      ) : items.length === 0 ? (
        <EmptyState
          title="No past chats yet"
          description="Your questions and answers with the Study Assistant will be saved here for quick revision."
          actions={
            <AppButton
              title="Open Study Assistant"
              onPress={() => navigation.navigate("Chat")}
            />
          }
        />
      ) : (
        <View style={styles.list}>
          {items.map((conv) => (
            <Card key={conv.id}>
              <View style={styles.rowTop}>
                {editingId === conv.id ? (
                  <View style={styles.editRow}>
                    <TextInput
                      value={editTitle}
                      onChangeText={setEditTitle}
                      style={[
                        styles.editInput,
                        {
                          backgroundColor: colors.bgElevated,
                          borderColor: colors.accent,
                          color: colors.text,
                        },
                      ]}
                    />
                    <Pressable onPress={() => void handleRename(conv.id)} hitSlop={8}>
                      <Check size={18} color={colors.success} strokeWidth={1.8} />
                    </Pressable>
                  </View>
                ) : (
                  <View style={{ flex: 1, gap: 3 }}>
                    <Text style={[styles.title, { color: colors.text }]}>{conv.title}</Text>
                    <Text style={[styles.preview, { color: colors.textMuted }]} numberOfLines={2}>
                      {conv.last_message_preview || `${conv.message_count} messages`}
                    </Text>
                  </View>
                )}
                {conv.subject_code ? <Badge label={conv.subject_code} tone="accent" /> : null}
              </View>

              <View style={styles.actions}>
                <AppButton
                  title="Open Chat"
                  variant="secondary"
                  small
                  icon={<MessageSquare size={14} color={colors.accent} strokeWidth={1.65} />}
                  onPress={() => navigation.navigate("Chat", { conversationId: conv.id })}
                />
                <Pressable
                  onPress={() => {
                    setEditingId(conv.id);
                    setEditTitle(conv.title);
                  }}
                  hitSlop={8}
                >
                  <Edit3 size={16} color={colors.textMuted} strokeWidth={1.65} />
                </Pressable>
                <Pressable onPress={() => setDeleteId(conv.id)} hitSlop={8}>
                  <Trash2 size={16} color={colors.textMuted} strokeWidth={1.65} />
                </Pressable>
              </View>
            </Card>
          ))}
        </View>
      )}

      <ConfirmModal
        visible={Boolean(deleteId)}
        title="Delete chat history?"
        message="This conversation and all its messages will be deleted permanently."
        confirmLabel="Delete"
        onConfirm={() => void handleDelete()}
        onCancel={() => setDeleteId(null)}
      />
    </AppShell>
  );
}

const styles = StyleSheet.create({
  list: {
    gap: 12,
  },
  rowTop: {
    flexDirection: "row",
    alignItems: "flex-start",
    justifyContent: "space-between",
    gap: 10,
  },
  editRow: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  editInput: {
    flex: 1,
    borderWidth: 1,
    borderRadius: RADIUS.md,
    paddingHorizontal: 10,
    paddingVertical: 7,
    fontSize: 14,
  },
  title: {
    fontSize: 15.5,
    fontWeight: "600",
  },
  preview: {
    fontSize: 13,
    lineHeight: 18,
  },
  actions: {
    flexDirection: "row",
    alignItems: "center",
    gap: 14,
  },
});
