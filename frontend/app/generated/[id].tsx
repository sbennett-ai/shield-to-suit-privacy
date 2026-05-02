import { useEffect, useState } from "react";
import {
  View,
  Text,
  ScrollView,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  Alert,
  TextInput,
  KeyboardAvoidingView,
  Platform,
} from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import * as Print from "expo-print";
import * as Sharing from "expo-sharing";
import * as Haptics from "expo-haptics";
import { colors, spacing, radius } from "../../src/theme";
import { api } from "../../src/api";

type GenDoc = {
  id: string;
  type: "resume" | "cover_letter";
  title: string;
  content_markdown: string;
  content_html: string;
  ats_score: number;
};

export default function GeneratedDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const [doc, setDoc] = useState<GenDoc | null>(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);

  const load = async () => {
    try {
      const res = await api.get(`/ai/generated/${id}`);
      setDoc(res.data);
      setDraft(res.data.content_markdown);
    } catch {
      Alert.alert("Not found");
      router.back();
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [id]);

  const print = async () => {
    if (!doc) return;
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    try {
      await Print.printAsync({ html: doc.content_html });
    } catch (e: any) {
      Alert.alert("Print failed", e?.message || "Try sharing PDF instead");
    }
  };

  const sharePdf = async () => {
    if (!doc) return;
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    try {
      const { uri } = await Print.printToFileAsync({ html: doc.content_html });
      const can = await Sharing.isAvailableAsync();
      if (can) await Sharing.shareAsync(uri, { dialogTitle: doc.title });
      else Alert.alert("Saved", `PDF: ${uri}`);
    } catch (e: any) {
      Alert.alert("Share failed", e?.message || "Try again");
    }
  };

  const save = async () => {
    setSaving(true);
    try {
      const res = await api.put(`/ai/generated/${id}`, { content_markdown: draft });
      setDoc(res.data);
      setEditing(false);
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
    } catch (e: any) {
      Alert.alert("Save failed", e?.response?.data?.detail || "Try again");
    } finally {
      setSaving(false);
    }
  };

  const remove = async () => {
    Alert.alert("Delete?", "This will be permanently removed.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Delete", style: "destructive", onPress: async () => {
          await api.delete(`/ai/generated/${id}`);
          router.back();
        },
      },
    ]);
  };

  const translate = async (lang: string) => {
    if (!doc) return;
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    setSaving(true);
    try {
      const res = await api.post("/translate", { text: doc.content_markdown, target_language: lang });
      const updated = await api.put(`/ai/generated/${id}`, { content_markdown: res.data.translated });
      setDoc(updated.data);
      setDraft(updated.data.content_markdown);
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
    } catch (e: any) {
      Alert.alert("Translation failed", e?.response?.data?.detail || "Try again");
    } finally {
      setSaving(false);
    }
  };

  if (loading || !doc) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator color={colors.primary} size="large" />
      </View>
    );
  }

  return (
    <KeyboardAvoidingView
      behavior={Platform.OS === "ios" ? "padding" : "height"}
      style={{ flex: 1, backgroundColor: colors.background }}
    >
      <ScrollView contentContainerStyle={styles.scroll} testID="generated-detail">
        <View style={styles.header}>
          <View style={styles.typeBadge}>
            <Ionicons
              name={doc.type === "resume" ? "document-text" : "mail"}
              size={14}
              color={colors.primary}
            />
            <Text style={styles.typeText}>
              {doc.type === "resume" ? "RESUME" : "COVER LETTER"}
            </Text>
          </View>
          <Text style={styles.title}>{doc.title}</Text>
          {doc.type === "resume" && (
            <View style={styles.atsRow}>
              <Text style={styles.atsLabel}>ATS COMPATIBILITY</Text>
              <View style={styles.atsBar}>
                <View style={[styles.atsFill, { width: `${doc.ats_score}%` }]} />
              </View>
              <Text style={styles.atsScore}>{doc.ats_score}%</Text>
            </View>
          )}
        </View>

        <View style={styles.actions}>
          <TouchableOpacity testID="print-button" style={styles.actionBtn} onPress={print}>
            <Ionicons name="print" size={18} color={colors.textInverse} />
            <Text style={styles.actionText}>PRINT</Text>
          </TouchableOpacity>
          <TouchableOpacity testID="share-pdf-button" style={[styles.actionBtn, { backgroundColor: colors.surfaceElevated, borderColor: colors.primary, borderWidth: 1 }]} onPress={sharePdf}>
            <Ionicons name="share-outline" size={18} color={colors.primary} />
            <Text style={[styles.actionText, { color: colors.primary }]}>SHARE PDF</Text>
          </TouchableOpacity>
          <TouchableOpacity
            testID="edit-doc-button"
            style={[styles.actionBtn, { backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1 }]}
            onPress={() => setEditing(!editing)}
          >
            <Ionicons name={editing ? "close" : "create"} size={18} color={colors.textPrimary} />
            <Text style={[styles.actionText, { color: colors.textPrimary }]}>{editing ? "VIEW" : "EDIT"}</Text>
          </TouchableOpacity>
        </View>

        <View style={styles.docPaper}>
          {editing ? (
            <TextInput
              testID="edit-textarea"
              style={styles.editor}
              value={draft}
              onChangeText={setDraft}
              multiline
              placeholderTextColor="#999"
            />
          ) : (
            <Text style={styles.paperText}>{doc.content_markdown}</Text>
          )}
        </View>

        {editing && (
          <TouchableOpacity testID="save-edit-button" style={styles.saveBtn} onPress={save} disabled={saving}>
            {saving ? <ActivityIndicator color={colors.textInverse} /> : <Text style={styles.saveText}>SAVE CHANGES</Text>}
          </TouchableOpacity>
        )}

        <View style={styles.translateBox}>
          <Text style={styles.translateLabel}>TRANSLATE</Text>
          <View style={styles.translateRow}>
            {[
              { code: "es", flag: "🇪🇸", label: "ESPAÑOL" },
              { code: "fr", flag: "🇫🇷", label: "FRANÇAIS" },
              { code: "tl", flag: "🇵🇭", label: "TAGALOG" },
            ].map((l) => (
              <TouchableOpacity
                key={l.code}
                testID={`translate-${l.code}`}
                style={styles.translateBtn}
                onPress={() => translate(l.code)}
                disabled={saving}
                activeOpacity={0.8}
              >
                <Text style={styles.translateFlag}>{l.flag}</Text>
                <Text style={styles.translateBtnText}>{l.label}</Text>
              </TouchableOpacity>
            ))}
          </View>
        </View>

        <TouchableOpacity style={styles.deleteBtn} onPress={remove} testID="delete-doc-button">
          <Ionicons name="trash-outline" size={16} color={colors.danger} />
          <Text style={styles.deleteText}>DELETE DOCUMENT</Text>
        </TouchableOpacity>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.background },
  scroll: { padding: spacing.md, gap: spacing.md, paddingBottom: 60 },
  header: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
    gap: 8,
  },
  typeBadge: {
    flexDirection: "row",
    alignSelf: "flex-start",
    backgroundColor: colors.surfaceElevated,
    borderColor: colors.primary,
    borderWidth: 1,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 4,
    gap: 4,
    alignItems: "center",
  },
  typeText: { color: colors.primary, fontSize: 10, fontWeight: "900", letterSpacing: 1 },
  title: { color: colors.textPrimary, fontSize: 18, fontWeight: "800" },
  atsRow: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: 6 },
  atsLabel: { color: colors.textSecondary, fontSize: 10, fontWeight: "700", letterSpacing: 1 },
  atsBar: { flex: 1, height: 6, backgroundColor: colors.background, borderRadius: 3, overflow: "hidden" },
  atsFill: { height: "100%", backgroundColor: colors.success },
  atsScore: { color: colors.success, fontSize: 14, fontWeight: "900", fontFamily: "monospace" },
  actions: { flexDirection: "row", gap: 8 },
  actionBtn: {
    flex: 1,
    backgroundColor: colors.primary,
    paddingVertical: 12,
    borderRadius: radius.sm,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
  },
  actionText: { color: colors.textInverse, fontWeight: "900", fontSize: 11, letterSpacing: 1 },
  docPaper: {
    backgroundColor: "#FFFFFF",
    borderRadius: radius.sm,
    padding: spacing.lg,
    minHeight: 400,
  },
  paperText: { color: "#111", fontSize: 13, lineHeight: 20, fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace" },
  editor: { color: "#111", fontSize: 13, lineHeight: 20, minHeight: 400, textAlignVertical: "top", fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace" },
  saveBtn: { backgroundColor: colors.primary, paddingVertical: 16, borderRadius: radius.sm, alignItems: "center" },
  saveText: { color: colors.textInverse, fontWeight: "900", letterSpacing: 2 },
  deleteBtn: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6, padding: 16 },
  deleteText: { color: colors.danger, fontWeight: "700", fontSize: 12, letterSpacing: 1 },
  translateBox: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
    gap: 8,
  },
  translateLabel: { color: colors.primary, fontSize: 12, fontWeight: "900", letterSpacing: 1.5 },
  translateRow: { flexDirection: "row", gap: 6, flexWrap: "wrap" },
  translateBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingVertical: 8,
    paddingHorizontal: 12,
    borderRadius: 100,
    backgroundColor: colors.surfaceElevated,
    borderColor: colors.primary,
    borderWidth: 1,
  },
  translateBtnText: { color: colors.textPrimary, fontSize: 11, fontWeight: "800", letterSpacing: 0.5 },
  translateFlag: { fontSize: 14 },
});
