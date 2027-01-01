import React, { useEffect, useState } from "react";
import { Modal, Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import * as DocumentPicker from "expo-document-picker";
import { CheckSquare, FileUp, Square, X } from "lucide-react-native";
import { api, type UploadFilePayload } from "../lib/api";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { useAuth } from "../context/AuthContext";
import { useReducedMotion } from "../lib/useReducedMotion";
import type { Subject } from "../types";
import { RADIUS } from "../theme/colors";
import { AppButton, InputField, SelectDropdown } from "./ui";

interface UploadDocumentModalProps {
  visible: boolean;
  onClose: () => void;
  onUploaded: () => void;
}

const CATEGORIES = [
  { value: "notes", label: "Class Notes" },
  { value: "pyq", label: "Past Question Paper" },
  { value: "university_paper", label: "University Exam Paper" },
  { value: "syllabus", label: "Syllabus Document" },
  { value: "reference", label: "Reference Book" },
  { value: "assignment", label: "Assignment" },
];

export function UploadDocumentModal({
  visible,
  onClose,
  onUploaded,
}: UploadDocumentModalProps) {
  const { user } = useAuth();
  const { colors } = useTheme();
  const { showToast } = useToast();
  const { width } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const reducedMotion = useReducedMotion();
  const isSheetMobile = width < 720;

  const [pickedFile, setPickedFile] = useState<UploadFilePayload | null>(null);
  const [pickedLabel, setPickedLabel] = useState("");
  const [category, setCategory] = useState("notes");
  const [subjectId, setSubjectId] = useState("");
  const [description, setDescription] = useState("");
  const [groupShare, setGroupShare] = useState(false);
  const [rightsAttested, setRightsAttested] = useState(true);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    if (!visible) return;
    api
      .getSubjects(
        user?.profile?.current_semester
          ? { semester: user.profile.current_semester }
          : undefined
      )
      .then(setSubjects)
      .catch(() => {});
  }, [visible, user?.profile?.current_semester]);

  const handlePickFile = async () => {
    try {
      const result = await DocumentPicker.getDocumentAsync({
        type: [
          "application/pdf",
          "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
          "text/plain",
        ],
        copyToCacheDirectory: true,
      });
      if (result.canceled || !result.assets?.length) return;
      const asset = result.assets[0];
      setPickedFile({
        uri: asset.uri,
        name: asset.name,
        type: asset.mimeType || "application/pdf",
        file: asset.file,
      });
      setPickedLabel(asset.name);
    } catch {
      showToast("Could not open the file picker", "error");
    }
  };

  const handleSubmit = async () => {
    if (!pickedFile) {
      showToast("Choose a PDF, DOCX, or TXT file first", "error");
      return;
    }
    if (!rightsAttested) {
      showToast("Please confirm you have permission to study with this file", "error");
      return;
    }
    setUploading(true);
    try {
      await api.uploadDocument(pickedFile, {
        document_category: category,
        subject: subjectId || undefined,
        course: user?.profile?.course || undefined,
        semester: user?.profile?.current_semester || undefined,
        description: description.trim() || undefined,
        group_share_approved: groupShare,
        rights_attested: rightsAttested,
      });
      showToast("Material uploaded and queued for preparation", "success");
      setPickedFile(null);
      setPickedLabel("");
      setDescription("");
      onUploaded();
      onClose();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Upload failed", "error");
    } finally {
      setUploading(false);
    }
  };

  return (
    <Modal
      visible={visible}
      transparent
      animationType={reducedMotion ? "none" : isSheetMobile ? "slide" : "fade"}
      onRequestClose={onClose}
    >
      <Pressable
        style={[styles.backdrop, isSheetMobile && styles.backdropMobile]}
        onPress={onClose}
      >
        <Pressable
          onPress={(e) => e.stopPropagation()}
          style={[
            styles.card,
            isSheetMobile && [
              styles.cardMobile,
              { paddingBottom: Math.max(18, insets.bottom + 8) },
            ],
            { backgroundColor: colors.bgCard, borderColor: colors.border },
          ]}
        >
          <View style={styles.header}>
            <Text style={[styles.title, { color: colors.text }]}>Upload Study Material</Text>
            <Pressable onPress={onClose} hitSlop={8}>
              <X size={18} color={colors.textMuted} strokeWidth={1.75} />
            </Pressable>
          </View>

          <ScrollView contentContainerStyle={styles.body}>
            <Pressable
              onPress={handlePickFile}
              style={[
                styles.dropzone,
                { borderColor: colors.accentSoftStrong, backgroundColor: colors.accentSoft },
              ]}
            >
              <FileUp size={20} color={colors.accent} strokeWidth={1.7} />
              <Text style={[styles.dropTitle, { color: colors.accent }]}>
                {pickedLabel || "Choose a PDF, DOCX, or TXT file"}
              </Text>
              <Text style={[styles.dropSub, { color: colors.textMuted }]}>
                Your notes stay private unless you choose to share them.
              </Text>
            </Pressable>

            <SelectDropdown
              label="Material Type"
              options={CATEGORIES}
              value={category}
              onChange={setCategory}
              searchable={false}
            />

            {subjects.length > 0 ? (
              <SelectDropdown
                label="Subject (optional)"
                options={[
                  { value: "", label: "General / All Subjects" },
                  ...subjects.map((s) => ({
                    value: s.id,
                    label: `${s.code} · ${s.name}`,
                  })),
                ]}
                value={subjectId}
                onChange={setSubjectId}
                searchable
              />
            ) : null}

            <InputField
              label="Short Note (optional)"
              placeholder="e.g., Unit 3 lecture slides or 2023 question paper"
              value={description}
              onChangeText={setDescription}
            />

            <Pressable
              onPress={() => setRightsAttested((v) => !v)}
              style={styles.checkRow}
            >
              {rightsAttested ? (
                <CheckSquare size={18} color={colors.accent} strokeWidth={1.75} />
              ) : (
                <Square size={18} color={colors.textMuted} strokeWidth={1.75} />
              )}
              <Text style={[styles.checkText, { color: colors.text }]}>
                I own these notes or have permission to upload them for personal study.
              </Text>
            </Pressable>

            <Pressable onPress={() => setGroupShare((v) => !v)} style={styles.checkRow}>
              {groupShare ? (
                <CheckSquare size={18} color={colors.accent} strokeWidth={1.75} />
              ) : (
                <Square size={18} color={colors.textMuted} strokeWidth={1.75} />
              )}
              <Text style={[styles.checkText, { color: colors.textMuted }]}>
                Allow classmates in my university and subject to access this copy.
              </Text>
            </Pressable>
          </ScrollView>

          <View style={styles.footer}>
            <AppButton title="Cancel" variant="outline" onPress={onClose} />
            <AppButton
              title={uploading ? "Uploading..." : "Upload File"}
              loading={uploading}
              onPress={handleSubmit}
            />
          </View>
        </Pressable>
      </Pressable>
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
  backdropMobile: {
    justifyContent: "flex-end",
    padding: 0,
  },
  card: {
    width: "100%",
    maxWidth: 520,
    maxHeight: "90%",
    borderRadius: RADIUS.lg,
    borderCurve: "continuous",
    borderWidth: 1,
    padding: 18,
    gap: 14,
  },
  cardMobile: {
    maxWidth: "100%",
    borderBottomLeftRadius: 0,
    borderBottomRightRadius: 0,
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
  },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  title: {
    fontSize: 17,
    fontWeight: "600",
  },
  body: {
    gap: 14,
  },
  dropzone: {
    borderWidth: 1.5,
    borderStyle: "dashed",
    borderRadius: RADIUS.lg,
    padding: 18,
    alignItems: "center",
    gap: 6,
  },
  dropTitle: {
    fontSize: 14,
    fontWeight: "600",
    textAlign: "center",
  },
  dropSub: {
    fontSize: 12.5,
    textAlign: "center",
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
  footer: {
    flexDirection: "row",
    justifyContent: "flex-end",
    gap: 10,
  },
});
