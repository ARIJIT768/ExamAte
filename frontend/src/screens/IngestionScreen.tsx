import React, { useCallback, useEffect, useState } from "react";
import { Image, Platform, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import {
  Download,
  FileCode2,
  FolderArchive,
  Link2,
  RefreshCw,
  Upload,
} from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import { MarkdownBlock } from "../components/MarkdownBlock";
import {
  AppButton,
  Badge,
  Card,
  EmptyState,
  InputField,
  LoadingBlock,
  PageHeader,
  SelectDropdown,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { API_BASE, api, getAccessToken, peekApiList, type UploadFilePayload } from "../lib/api";
import { RADIUS } from "../theme/colors";
import type { IngestionArtifactsResponse, IngestionDocument } from "../types";

const PROFILE_OPTIONS = [
  { value: "balanced", label: "Balanced (Default OCR + Layout)" },
  { value: "digital_pdf_fast", label: "Digital PDF Fast (No OCR)" },
  { value: "scanned_pdf", label: "Scanned PDF (Full OCR)" },
];

const RIGHTS_OPTIONS = [
  { value: "review_required", label: "Review Required" },
  { value: "approved", label: "Approved / Open-Licensed" },
];

function statusTone(status: string): "success" | "warning" | "danger" | "default" {
  if (status === "completed") return "success";
  if (status === "partial_success") return "warning";
  if (status === "failed" || status === "cancelled") return "danger";
  return "default";
}

function AssetPreviewImage({
  downloadUrl,
  width,
  height,
}: {
  downloadUrl: string;
  width: number;
  height: number;
}) {
  const { colors } = useTheme();
  const [resolvedUri, setResolvedUri] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    let objectUrl: string | null = null;
    api
      .fetchAuthenticatedImageUri(downloadUrl)
      .then((uri) => {
        if (!mounted || !uri) return;
        if (Platform.OS === "web" && uri.startsWith("blob:")) {
          objectUrl = uri;
        }
        setResolvedUri(uri);
      })
      .catch(() => {});
    return () => {
      mounted = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [downloadUrl]);

  if (!resolvedUri) {
    return (
      <View style={[styles.imgPlaceholder, { borderColor: colors.border }]}>
        <Text style={[styles.muted, { color: colors.textMuted }]}>Loading image...</Text>
      </View>
    );
  }

  const token = getAccessToken();
  const headers =
    Platform.OS !== "web" && token ? { Authorization: `Bearer ${token}` } : undefined;
  const aspect = width > 0 && height > 0 ? Math.min(2.2, Math.max(0.6, width / height)) : 1.4;

  return (
    <Image
      source={{ uri: resolvedUri, ...(headers ? { headers } : {}) }}
      resizeMode="contain"
      style={[styles.assetImage, { aspectRatio: aspect, backgroundColor: colors.bgElevated }]}
    />
  );
}

export function IngestionScreen() {
  const { user } = useAuth();
  const { colors } = useTheme();
  const { showToast } = useToast();
  const isAdmin = user?.role === "admin";

  const cachedIngestion = peekApiList<IngestionDocument>("/ingestion/documents/");
  const [docs, setDocs] = useState<IngestionDocument[]>(() => cachedIngestion ?? []);
  const [loading, setLoading] = useState(() => !cachedIngestion);
  const [pickedFile, setPickedFile] = useState<UploadFilePayload | null>(null);
  const [pickedLabel, setPickedLabel] = useState("");
  const [title, setTitle] = useState("");
  const [profile, setProfile] = useState<"balanced" | "digital_pdf_fast" | "scanned_pdf">("balanced");
  const [submitting, setSubmitting] = useState(false);

  const [importUrl, setImportUrl] = useState("");
  const [importTitle, setImportTitle] = useState("");
  const [importLicense, setImportLicense] = useState("");
  const [rightsStatus, setRightsStatus] = useState("review_required");
  const [importingUrl, setImportingUrl] = useState(false);

  const [selectedDoc, setSelectedDoc] = useState<IngestionDocument | null>(null);
  const [artifacts, setArtifacts] = useState<IngestionArtifactsResponse | null>(null);
  const [loadingArtifacts, setLoadingArtifacts] = useState(false);

  const loadDocs = useCallback(async () => {
    try {
      const list = await api.getIngestionDocuments();
      setDocs(list);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not load ingestion queue", "error");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadDocs();
  }, [loadDocs]);

  const pollJobUntilSettled = useCallback(
    async (jobId: string) => {
      for (let i = 0; i < 30; i += 1) {
        await new Promise((r) => setTimeout(r, 2000));
        try {
          const job = await api.getIngestionJob(jobId);
          if (["completed", "partial_success", "failed", "cancelled"].includes(job.status)) {
            await loadDocs();
            return;
          }
        } catch {
          return;
        }
      }
    },
    [loadDocs]
  );

  const handlePickPdf = async () => {
    try {
      const res = await DocumentPicker.getDocumentAsync({
        type: ["application/pdf"],
        copyToCacheDirectory: true,
      });
      if (res.canceled || !res.assets?.length) return;
      const asset = res.assets[0];
      setPickedFile({
        uri: asset.uri,
        name: asset.name,
        type: asset.mimeType || "application/pdf",
        file: asset.file,
      });
      setPickedLabel(asset.name);
      if (!title.trim()) setTitle(asset.name.replace(/\.pdf$/i, ""));
    } catch {
      showToast("Could not select PDF", "error");
    }
  };

  const handleUpload = async () => {
    if (!pickedFile) {
      showToast("Select a PDF file first.", "info");
      return;
    }
    setSubmitting(true);
    try {
      const res = await api.uploadIngestionDocument({
        file: pickedFile,
        title: title.trim() || undefined,
        profile,
        retain_source_pdf: true,
      });
      showToast("PDF queued for Docling conversion", "success");
      setPickedFile(null);
      setPickedLabel("");
      setTitle("");
      await loadDocs();
      void pollJobUntilSettled(res.job.id);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Upload failed", "error");
    } finally {
      setSubmitting(false);
    }
  };

  const handleUrlImport = async () => {
    if (!importUrl.trim()) {
      showToast("Enter a direct HTTPS PDF URL.", "info");
      return;
    }
    setImportingUrl(true);
    try {
      const res = await api.importIngestionUrl({
        url: importUrl.trim(),
        title: importTitle.trim() || undefined,
        profile,
        license_name: importLicense.trim() || undefined,
        rights_status: rightsStatus,
      });
      showToast("URL import queued", "success");
      setImportUrl("");
      setImportTitle("");
      setImportLicense("");
      await loadDocs();
      void pollJobUntilSettled(res.job.id);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "URL import failed", "error");
    } finally {
      setImportingUrl(false);
    }
  };

  const inspectArtifacts = async (doc: IngestionDocument) => {
    setSelectedDoc(doc);
    setArtifacts(null);
    setLoadingArtifacts(true);
    try {
      const data = await api.getIngestionArtifacts(doc.id);
      setArtifacts(data);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Artifacts not available yet", "info");
    } finally {
      setLoadingArtifacts(false);
    }
  };

  const handleReprocess = async (doc: IngestionDocument) => {
    try {
      const res = await api.reprocessIngestionDocument(doc.id, { profile });
      showToast("Reprocessing queued as new version", "success");
      await loadDocs();
      void pollJobUntilSettled(res.job.id);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Reprocess failed", "error");
    }
  };

  return (
    <AppShell activeRoute="Ingestion">
      <PageHeader
        title="PDF Ingestion & Conversion"
        subtitle="Convert study PDFs into structured Docling JSON, Markdown, diagrams, and RAG-ready chunks."
        right={
          <AppButton
            title="Refresh"
            variant="outline"
            small
            icon={<RefreshCw size={14} color={colors.text} strokeWidth={1.65} />}
            onPress={() => void loadDocs()}
          />
        }
      />

      <Card>
        <Text style={[styles.sectionTitle, { color: colors.text }]}>Upload PDF for Conversion</Text>
        <View style={styles.formGap}>
          <AppButton
            title={pickedLabel ? `Selected: ${pickedLabel}` : "Choose PDF File"}
            variant="outline"
            icon={<Upload size={15} color={colors.text} strokeWidth={1.65} />}
            onPress={() => void handlePickPdf()}
          />
          <InputField
            label="Document Title (optional)"
            value={title}
            onChangeText={setTitle}
            placeholder="e.g., Engineering Differential Equations Ch. 1"
          />
          <SelectDropdown
            label="Conversion Profile"
            value={profile}
            options={PROFILE_OPTIONS}
            onChange={(val) => setProfile(val as "balanced" | "digital_pdf_fast" | "scanned_pdf")}
          />
          <AppButton
            title={submitting ? "Queueing..." : "Start Structured Conversion"}
            onPress={() => void handleUpload()}
            loading={submitting}
          />
        </View>
      </Card>

      {isAdmin ? (
        <Card>
          <Text style={[styles.sectionTitle, { color: colors.text }]}>
            Admin: Direct PDF URL Import
          </Text>
          <View style={styles.formGap}>
            <InputField
              label="Direct HTTPS PDF URL"
              value={importUrl}
              onChangeText={setImportUrl}
              placeholder="https://example.org/open-textbook.pdf"
              autoCapitalize="none"
            />
            <InputField
              label="Title (optional)"
              value={importTitle}
              onChangeText={setImportTitle}
              placeholder="Open Engineering Reference"
            />
            <InputField
              label="License Notice (optional)"
              value={importLicense}
              onChangeText={setImportLicense}
              placeholder="CC-BY-4.0"
            />
            <SelectDropdown
              label="Rights Status"
              value={rightsStatus}
              options={RIGHTS_OPTIONS}
              onChange={setRightsStatus}
            />
            <AppButton
              title={importingUrl ? "Importing..." : "Queue URL Import"}
              variant="secondary"
              icon={<Link2 size={15} color={colors.text} strokeWidth={1.65} />}
              onPress={() => void handleUrlImport()}
              loading={importingUrl}
            />
          </View>
        </Card>
      ) : null}

      {loading ? (
        <LoadingBlock label="Loading ingested documents..." />
      ) : docs.length === 0 ? (
        <EmptyState
          title="No ingested PDFs yet"
          description="Upload a PDF above to generate Docling JSON, Markdown, referenced figures, and chunks."
        />
      ) : (
        <View style={styles.list}>
          {docs.map((doc) => {
            const ver = doc.latest_version;
            const warnings = ver?.warnings || doc.latest_job?.warnings || [];
            const failedPages = ver?.stats?.failed_pages || [];
            return (
              <Card key={doc.id}>
                <View style={styles.docHeader}>
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.docTitle, { color: colors.text }]}>
                      {doc.title || doc.original_filename}
                    </Text>
                    <Text style={[styles.muted, { color: colors.textMuted }]}>
                      v{doc.current_version} • {doc.source_type} •{" "}
                      {(doc.file_size / 1024).toFixed(1)} KB
                    </Text>
                  </View>
                  <Badge label={doc.processing_status} tone={statusTone(doc.processing_status)} />
                </View>

                <View style={styles.statsRow}>
                  <Badge label={`Pages: ${ver?.page_count ?? doc.page_count}`} />
                  <Badge label={`Chars: ${ver?.extracted_char_count ?? 0}`} />
                  <Badge label={`Tables: ${ver?.table_count ?? 0}`} />
                  <Badge label={`Images: ${ver?.picture_count ?? 0}`} />
                  <Badge label={`Chunks: ${ver?.chunk_count ?? doc.chunk_count}`} />
                </View>

                {warnings.length > 0 || failedPages.length > 0 ? (
                  <View style={[styles.warningBox, { borderColor: colors.border }]}>
                    {failedPages.length > 0 ? (
                      <Text style={[styles.muted, { color: colors.text }]}>
                        Failed pages: {failedPages.join(", ")}
                      </Text>
                    ) : null}
                    {warnings.slice(0, 3).map((w, idx) => (
                      <Text key={idx} style={[styles.muted, { color: colors.textMuted }]}>
                        • {w}
                      </Text>
                    ))}
                  </View>
                ) : null}

                {doc.processing_error ? (
                  <Text selectable style={[styles.muted, { color: "#EF4444" }]}>
                    {doc.processing_error}
                  </Text>
                ) : null}

                <View style={styles.actions}>
                  <AppButton
                    title="Inspect Outputs"
                    variant="secondary"
                    small
                    onPress={() => void inspectArtifacts(doc)}
                  />
                  <AppButton
                    title="Reprocess"
                    variant="outline"
                    small
                    onPress={() => void handleReprocess(doc)}
                  />
                </View>
              </Card>
            );
          })}
        </View>
      )}

      {selectedDoc ? (
        <Card>
          <Text style={[styles.sectionTitle, { color: colors.text }]}>
            Artifacts: {selectedDoc.title || selectedDoc.original_filename}
          </Text>
          {loadingArtifacts ? (
            <LoadingBlock label="Loading artifacts and Markdown preview..." />
          ) : artifacts ? (
            <View style={styles.formGap}>
              <View style={styles.actions}>
                <AppButton
                  title="Download JSON"
                  variant="outline"
                  small
                  icon={<FileCode2 size={14} color={colors.text} />}
                  onPress={() =>
                    void api.downloadIngestionArtifact(
                      selectedDoc.id,
                      artifacts.version.id,
                      "json",
                      `${selectedDoc.original_filename}.docling.json`
                    )
                  }
                />
                <AppButton
                  title="Download Markdown"
                  variant="outline"
                  small
                  icon={<Download size={14} color={colors.text} />}
                  onPress={() =>
                    void api.downloadIngestionArtifact(
                      selectedDoc.id,
                      artifacts.version.id,
                      "markdown",
                      `${selectedDoc.original_filename}.md`
                    )
                  }
                />
                <AppButton
                  title="Download ZIP (with images)"
                  variant="secondary"
                  small
                  icon={<FolderArchive size={14} color={colors.text} />}
                  onPress={() =>
                    void api.downloadIngestionArtifact(
                      selectedDoc.id,
                      artifacts.version.id,
                      "zip",
                      `${selectedDoc.original_filename}-artifacts.zip`
                    )
                  }
                />
              </View>

              <Text style={[styles.subTitle, { color: colors.text }]}>
                Extracted Markdown Preview (Sanitized)
              </Text>
              <View style={[styles.previewBox, { borderColor: colors.border }]}>
                <MarkdownBlock
                  content={artifacts.markdown_preview || "*No Markdown content generated.*"}
                />
              </View>

              <Text style={[styles.subTitle, { color: colors.text }]}>
                Extracted Figures ({artifacts.images.length})
              </Text>
              {artifacts.images.length === 0 ? (
                <Text style={[styles.muted, { color: colors.textMuted }]}>
                  No diagram or picture assets extracted from this document.
                </Text>
              ) : (
                <View style={styles.list}>
                  {artifacts.images.map((img) => (
                    <View
                      key={img.id}
                      style={[styles.assetCard, { borderColor: colors.border }]}
                    >
                      <AssetPreviewImage
                        downloadUrl={img.download_url}
                        width={img.width}
                        height={img.height}
                      />
                      <Text style={[styles.muted, { color: colors.text }]}>
                        Page {img.page_number} • {img.width}×{img.height} • {img.extraction_method}
                      </Text>
                      {img.caption ? (
                        <Text style={[styles.muted, { color: colors.textMuted }]}>
                          Caption: {img.caption}
                        </Text>
                      ) : null}
                      {img.nearby_heading ? (
                        <Text style={[styles.muted, { color: colors.textMuted }]}>
                          Section: {img.nearby_heading}
                        </Text>
                      ) : null}
                    </View>
                  ))}
                </View>
              )}
            </View>
          ) : (
            <Text style={[styles.muted, { color: colors.textMuted }]}>
              No artifacts ready yet (API base: {API_BASE}).
            </Text>
          )}
        </Card>
      ) : null}
    </AppShell>
  );
}

const styles = StyleSheet.create({
  sectionTitle: {
    fontSize: 16,
    fontWeight: "700",
    marginBottom: 8,
  },
  subTitle: {
    fontSize: 14,
    fontWeight: "600",
    marginTop: 6,
  },
  formGap: {
    gap: 10,
  },
  list: {
    gap: 12,
  },
  docHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: 10,
  },
  docTitle: {
    fontSize: 15.5,
    fontWeight: "600",
  },
  statsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 6,
    marginTop: 8,
  },
  warningBox: {
    borderWidth: 1,
    borderRadius: RADIUS.sm,
    padding: 8,
    marginTop: 8,
    gap: 4,
  },
  actions: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
    marginTop: 10,
  },
  previewBox: {
    borderWidth: 1,
    borderRadius: RADIUS.sm,
    padding: 12,
  },
  assetCard: {
    borderWidth: 1,
    borderRadius: RADIUS.sm,
    padding: 10,
    gap: 6,
  },
  assetImage: {
    width: "100%",
    maxHeight: 240,
    borderRadius: RADIUS.sm,
  },
  imgPlaceholder: {
    height: 100,
    borderWidth: 1,
    borderRadius: RADIUS.sm,
    alignItems: "center",
    justifyContent: "center",
  },
  muted: {
    fontSize: 12.5,
  },
});
