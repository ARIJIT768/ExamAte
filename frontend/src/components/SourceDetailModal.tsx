import React from "react";
import { Modal, Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { BookOpen, FileText, X } from "lucide-react-native";
import { useTheme } from "../context/ThemeContext";
import { useReducedMotion } from "../lib/useReducedMotion";
import type { MessageSource } from "../types";
import { RADIUS } from "../theme/colors";
import { AppButton, Badge } from "./ui";

interface SourceDetailModalProps {
  source: MessageSource | null;
  onClose: () => void;
  onOpenDocuments?: () => void;
}

export function SourceDetailModal({
  source,
  onClose,
  onOpenDocuments,
}: SourceDetailModalProps) {
  const { colors } = useTheme();
  const { width } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const reducedMotion = useReducedMotion();
  const isSheetMobile = width < 720;

  return (
    <Modal
      visible={Boolean(source)}
      transparent
      animationType={reducedMotion ? "none" : isSheetMobile ? "slide" : "fade"}
      onRequestClose={onClose}
    >
      <Pressable
        style={[styles.backdrop, isSheetMobile && styles.backdropMobile, { backgroundColor: colors.overlay }]}
        onPress={onClose}
      >
        <Pressable
          onPress={(e) => e.stopPropagation()}
          style={[
            styles.sheet,
            isSheetMobile && [
              styles.sheetMobile,
              { paddingBottom: Math.max(18, insets.bottom + 10) },
            ],
            { backgroundColor: colors.bgCard, borderColor: colors.border },
          ]}
        >
          {isSheetMobile ? (
            <View style={styles.handleWrap}>
              <View style={[styles.handle, { backgroundColor: colors.borderStrong }]} />
            </View>
          ) : null}

          <View style={[styles.header, { borderBottomColor: colors.border }]}>
            <View style={styles.headerLeft}>
              <FileText size={18} color={colors.accent} strokeWidth={1.8} />
              <Text style={[styles.title, { color: colors.text }]} numberOfLines={1}>
                Source Reference
              </Text>
            </View>
            <Pressable
              onPress={onClose}
              accessibilityRole="button"
              accessibilityLabel="Close source reference"
              hitSlop={10}
              style={styles.closeBtn}
            >
              <X size={18} color={colors.textMuted} strokeWidth={1.8} />
            </Pressable>
          </View>

          {source ? (
            <ScrollView contentContainerStyle={styles.body}>
              <View style={styles.docMetaBlock}>
                <Text selectable style={[styles.docTitle, { color: colors.text }]}>
                  {source.document_name}
                </Text>
                <View style={styles.badgesRow}>
                  <Badge label={`Page ${source.page_number}`} tone="accent" />
                  <Badge label={`Section #${source.chunk_index + 1}`} />
                </View>
              </View>

              <View
                style={[
                  styles.excerptBox,
                  { backgroundColor: colors.bgElevated, borderColor: colors.border },
                ]}
              >
                <Text style={[styles.excerptLabel, { color: colors.textMuted }]}>
                  Referenced excerpt
                </Text>
                <Text selectable style={[styles.excerptText, { color: colors.text }]}>
                  {source.snippet || "No preview excerpt is available for this section."}
                </Text>
              </View>

              {onOpenDocuments ? (
                <AppButton
                  title="Open My Notes & PDFs"
                  variant="secondary"
                  icon={<BookOpen size={15} color={colors.accent} strokeWidth={1.75} />}
                  onPress={() => {
                    onClose();
                    onOpenDocuments();
                  }}
                />
              ) : null}
            </ScrollView>
          ) : null}
        </Pressable>
      </Pressable>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    padding: 16,
  },
  backdropMobile: {
    justifyContent: "flex-end",
    padding: 0,
  },
  sheet: {
    width: "100%",
    maxWidth: 480,
    maxHeight: "80%",
    borderRadius: RADIUS.lg,
    borderCurve: "continuous",
    borderWidth: 1,
    overflow: "hidden",
  },
  sheetMobile: {
    maxWidth: "100%",
    borderBottomLeftRadius: 0,
    borderBottomRightRadius: 0,
    borderTopLeftRadius: RADIUS.xl,
    borderTopRightRadius: RADIUS.xl,
  },
  handleWrap: {
    alignItems: "center",
    paddingTop: 10,
    paddingBottom: 2,
  },
  handle: {
    width: 36,
    height: 4,
    borderRadius: 999,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
    gap: 10,
  },
  headerLeft: {
    flex: 1,
    minWidth: 0,
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  title: {
    fontSize: 16,
    fontWeight: "600",
  },
  closeBtn: {
    width: 36,
    height: 36,
    alignItems: "center",
    justifyContent: "center",
  },
  body: {
    padding: 16,
    gap: 14,
  },
  docMetaBlock: {
    gap: 8,
  },
  docTitle: {
    fontSize: 16,
    fontWeight: "600",
    lineHeight: 22,
  },
  badgesRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  excerptBox: {
    borderRadius: RADIUS.md,
    borderWidth: 1,
    padding: 14,
    gap: 6,
  },
  excerptLabel: {
    fontSize: 12,
    fontWeight: "600",
  },
  excerptText: {
    fontSize: 14,
    lineHeight: 21,
  },
});
