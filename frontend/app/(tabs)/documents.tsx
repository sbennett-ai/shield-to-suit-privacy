import { useEffect, useState, useCallback } from "react";
import {
  View,
  Text,
  FlatList,
  TouchableOpacity,
  StyleSheet,
  Alert,
  ActivityIndicator,
} from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import * as DocumentPicker from "expo-document-picker";
import * as FileSystem from "expo-file-system/legacy";
import * as Haptics from "expo-haptics";
import { colors, spacing, radius } from "../../src/theme";
import { api } from "../../src/api";

type Doc = {
  id: string;
  name: string;
  mime_type: string;
  category: string;
  size_bytes: number;
  ai_extracted: any | null;
  created_at: string;
};

export default function DocumentsScreen() {
  const router = useRouter();
  const [docs, setDocs] = useState<Doc[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [scanningId, setScanningId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await api.get("/documents");
      setDocs(res.data);
    } catch (e) {
      console.log(e);
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));
  useEffect(() => { load(); }, [load]);

  const upload = async (category: string) => {
    try {
      const result = await DocumentPicker.getDocumentAsync({
        type: ["application/pdf", "image/*", "text/plain"],
        copyToCacheDirectory: true,
      });
      if (result.canceled || !result.assets?.[0]) return;
      const asset = result.assets[0];
      setUploading(true);
      const base64 = await FileSystem.readAsStringAsync(asset.uri, {
        encoding: FileSystem.EncodingType.Base64,
      });
      await api.post("/documents/upload", {
        name: asset.name || "document",
        mime_type: asset.mimeType || "application/pdf",
        category,
        base64_content: base64,
      });
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
      await load();
    } catch (e: any) {
      Alert.alert("Upload failed", e?.message || "Try another file");
    } finally {
      setUploading(false);
    }
  };

  const scan = async (id: string) => {
    setScanningId(id);
    try {
      await api.post(`/documents/${id}/scan`);
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
      Alert.alert("Scan Complete", "Skills, education, and certifications added to your profile.");
      await load();
    } catch (e: any) {
      Alert.alert("Scan failed", e?.response?.data?.detail || "Try again");
    } finally {
      setScanningId(null);
    }
  };

  const remove = async (id: string) => {
    Alert.alert("Delete document?", "This cannot be undone.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Delete",
        style: "destructive",
        onPress: async () => {
          await api.delete(`/documents/${id}`);
          await load();
        },
      },
    ]);
  };

  const Category = ({ icon, label, value }: any) => (
    <TouchableOpacity
      testID={`upload-${value}`}
      style={styles.catBtn}
      onPress={() => upload(value)}
      activeOpacity={0.85}
      disabled={uploading}
    >
      <Ionicons name={icon} size={22} color={colors.primary} />
      <Text style={styles.catText}>{label}</Text>
    </TouchableOpacity>
  );

  if (loading) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator color={colors.primary} size="large" />
      </View>
    );
  }

  return (
    <View style={styles.container} testID="documents-screen">
      <View style={styles.uploadCard}>
        <Text style={styles.uploadTitle}>UPLOAD CREDENTIALS</Text>
        <Text style={styles.uploadSubtitle}>PDF / Image / Text — scanned by AI</Text>
        <View style={styles.catRow}>
          <Category icon="school-outline" label="Transcript" value="transcript" />
          <Category icon="ribbon-outline" label="Certification" value="certification" />
        </View>
        <View style={styles.catRow}>
          <Category icon="shield-checkmark-outline" label="Training" value="training" />
          <Category icon="document-attach-outline" label="Other" value="other" />
        </View>
        {uploading && (
          <View style={styles.uploadingRow}>
            <ActivityIndicator color={colors.primary} />
            <Text style={styles.uploadingText}>UPLOADING...</Text>
          </View>
        )}
      </View>

      <FlatList
        data={docs}
        keyExtractor={(d) => d.id}
        contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: 100 }}
        ListHeaderComponent={
          <View style={{ gap: 10, marginBottom: 12 }}>
            <TouchableOpacity
              testID="open-templates-btn"
              style={styles.toolBtn}
              activeOpacity={0.85}
              onPress={() => router.push("/templates")}
            >
              <View style={[styles.toolIcon, { backgroundColor: colors.primary + "22" }]}>
                <Ionicons name="document-text" size={22} color={colors.primary} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.toolTitle}>FREE TEMPLATES</Text>
                <Text style={styles.toolSub}>Build a resume or cover letter from a template — no AI needed</Text>
              </View>
              <Ionicons name="chevron-forward" size={18} color={colors.textSecondary} />
            </TouchableOpacity>
            <TouchableOpacity
              testID="open-scan-btn"
              style={styles.toolBtn}
              activeOpacity={0.85}
              onPress={() => router.push("/scan")}
            >
              <View style={[styles.toolIcon, { backgroundColor: "#10B98122" }]}>
                <Ionicons name="scan" size={22} color="#10B981" />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.toolTitle}>AI SCAN & IMPROVE</Text>
                <Text style={styles.toolSub}>Paste any resume — AI gives ATS score + line-by-line rewrites</Text>
              </View>
              <Ionicons name="chevron-forward" size={18} color={colors.textSecondary} />
            </TouchableOpacity>
          </View>
        }
        renderItem={({ item }) => (
          <View style={styles.docCard} testID={`doc-${item.id}`}>
            <View style={{ flex: 1, gap: 4 }}>
              <Text style={styles.docName} numberOfLines={1}>{item.name}</Text>
              <Text style={styles.docMeta}>
                {item.category.toUpperCase()} • {(item.size_bytes / 1024).toFixed(1)} KB
              </Text>
              {item.ai_extracted && (
                <View style={styles.scanBadge}>
                  <Ionicons name="checkmark-circle" size={12} color={colors.success} />
                  <Text style={styles.scanBadgeText}>SCANNED</Text>
                </View>
              )}
            </View>
            <View style={styles.docActions}>
              <TouchableOpacity
                testID={`scan-${item.id}`}
                style={[styles.iconBtn, item.ai_extracted && { opacity: 0.5 }]}
                onPress={() => scan(item.id)}
                disabled={scanningId === item.id}
              >
                {scanningId === item.id ? (
                  <ActivityIndicator size="small" color={colors.primary} />
                ) : (
                  <Ionicons name="scan" size={18} color={colors.primary} />
                )}
              </TouchableOpacity>
              <TouchableOpacity
                testID={`delete-${item.id}`}
                style={styles.iconBtn}
                onPress={() => remove(item.id)}
              >
                <Ionicons name="trash-outline" size={18} color={colors.danger} />
              </TouchableOpacity>
            </View>
          </View>
        )}
        ListEmptyComponent={
          <View style={styles.empty}>
            <Ionicons name="cloud-upload-outline" size={48} color={colors.textSecondary} />
            <Text style={styles.emptyText}>No documents yet</Text>
            <Text style={styles.emptySub}>Upload transcripts, certifications, or training papers</Text>
          </View>
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.background },
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.background },
  uploadCard: {
    margin: spacing.md,
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
  },
  uploadTitle: { color: colors.textPrimary, fontSize: 14, fontWeight: "900", letterSpacing: 1.5 },
  uploadSubtitle: { color: colors.textSecondary, fontSize: 12, marginTop: 4 },
  catRow: { flexDirection: "row", gap: spacing.sm, marginTop: spacing.md },
  catBtn: {
    flex: 1,
    backgroundColor: colors.surfaceElevated,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.sm,
    paddingVertical: 14,
    paddingHorizontal: 8,
    alignItems: "center",
    gap: 6,
  },
  catText: { color: colors.textPrimary, fontSize: 12, fontWeight: "700" },
  uploadingRow: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: spacing.md, justifyContent: "center" },
  uploadingText: { color: colors.primary, fontSize: 11, letterSpacing: 2, fontWeight: "700" },
  docCard: {
    flexDirection: "row",
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
    alignItems: "center",
    gap: 10,
  },
  docName: { color: colors.textPrimary, fontSize: 14, fontWeight: "700" },
  docMeta: { color: colors.textSecondary, fontSize: 11, fontFamily: "monospace" },
  scanBadge: { flexDirection: "row", alignItems: "center", gap: 4, marginTop: 4 },
  scanBadgeText: { color: colors.success, fontSize: 10, fontWeight: "700", letterSpacing: 1 },
  docActions: { flexDirection: "row", gap: 6 },
  iconBtn: {
    width: 38,
    height: 38,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceElevated,
    borderColor: colors.border,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  empty: { alignItems: "center", padding: spacing.xl, gap: 8 },
  emptyText: { color: colors.textPrimary, fontSize: 16, fontWeight: "700" },
  emptySub: { color: colors.textSecondary, fontSize: 12, textAlign: "center" },
  toolBtn: {
    flexDirection: "row", alignItems: "center", gap: 12,
    backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1,
    borderRadius: radius.md, padding: spacing.md,
  },
  toolIcon: {
    width: 44, height: 44, borderRadius: 12,
    alignItems: "center", justifyContent: "center",
  },
  toolTitle: { color: colors.textPrimary, fontSize: 13, fontWeight: "900", letterSpacing: 1.2 },
  toolSub: { color: colors.textSecondary, fontSize: 12, marginTop: 2, lineHeight: 16 },
});
