import { useEffect, useState } from "react";
import {
  View,
  Text,
  ScrollView,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  Alert,
  Linking,
  TextInput,
  KeyboardAvoidingView,
  Platform,
  Modal,
} from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { colors, spacing, radius, categoryColor } from "../../src/theme";
import { api } from "../../src/api";
import { useAuth } from "../../src/auth";
import Paywall from "../../src/Paywall";

type Job = any;

export default function JobDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState<"resume" | "cover_letter" | null>(null);
  const [editMode, setEditMode] = useState(false);
  const [edited, setEdited] = useState<any>({});
  const [reqsInput, setReqsInput] = useState("");
  const [showPaywall, setShowPaywall] = useState(false);
  const [paywallReason, setPaywallReason] = useState("");

  const load = async () => {
    try {
      const res = await api.get(`/jobs/${id}`);
      setJob(res.data);
      setEdited(res.data);
      setReqsInput((res.data.requirements || []).join("\n"));
    } catch {
      Alert.alert("Error", "Job not found");
      router.back();
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [id]);

  const generate = async (type: "resume" | "cover_letter") => {
    if (!user?.is_premium && (user?.free_generations_left ?? 0) <= 0) {
      setPaywallReason("You've used all 3 free AI generations. Upgrade to Premium for unlimited resumes & cover letters.");
      setShowPaywall(true);
      return;
    }
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
    setGenerating(type);
    try {
      const path = type === "resume" ? "/ai/generate-resume" : "/ai/generate-cover-letter";
      const res = await api.post(path, { job_id: id });
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
      router.push(`/generated/${res.data.id}`);
    } catch (e: any) {
      if (e?.response?.status === 402) {
        setPaywallReason(e?.response?.data?.detail || "Free limit reached.");
        setShowPaywall(true);
      } else {
        Alert.alert("Generation failed", e?.response?.data?.detail || "AI is busy. Try again.");
      }
    } finally {
      setGenerating(null);
    }
  };

  const apply = async () => {
    if (job?.apply_url) {
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
      const can = await Linking.canOpenURL(job.apply_url);
      if (can) Linking.openURL(job.apply_url);
      else Alert.alert("Link unavailable", job.apply_url);
    }
  };

  const saveEdit = async () => {
    try {
      const payload = {
        ...edited,
        requirements: reqsInput.split("\n").map((s) => s.trim()).filter(Boolean),
        salary_min: parseInt(String(edited.salary_min)) || 0,
        salary_max: parseInt(String(edited.salary_max)) || 0,
      };
      const res = await api.put(`/jobs/${id}`, payload);
      setJob(res.data);
      setEditMode(false);
      Alert.alert("Saved", "Job updated");
    } catch (e: any) {
      Alert.alert("Update failed", e?.response?.data?.detail || "Try again");
    }
  };

  if (loading || !job) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator color={colors.primary} size="large" />
      </View>
    );
  }

  const accent = categoryColor(job.category);
  const isFire = accent === colors.fire;

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <ScrollView contentContainerStyle={styles.scroll} testID="job-detail-screen">
        <View style={[styles.header, { borderColor: accent, borderTopWidth: 4 }]}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <Ionicons name={isFire ? "flame" : "shield-checkmark"} size={22} color={accent} />
            <Text style={styles.title}>{job.title}</Text>
          </View>
          <Text style={styles.agency}>{job.agency}</Text>
          <View style={styles.metaRow}>
            <Ionicons name="location-outline" size={14} color={colors.textSecondary} />
            <Text style={styles.meta}>{job.location}</Text>
          </View>
          <View style={[styles.salaryBox, { borderColor: accent }]}>
            <Text style={styles.salaryLabel}>SALARY RANGE</Text>
            <Text style={[styles.salaryValue, { color: accent }]}>
              ${(job.salary_min / 1000).toFixed(0)}K – ${(job.salary_max / 1000).toFixed(0)}K
            </Text>
          </View>
          <View style={styles.tagRow}>
            <View style={[styles.tag, { backgroundColor: accent + "22", borderColor: accent }]}>
              <Text style={[styles.tagText, { color: accent }]}>{job.category.toUpperCase()}</Text>
            </View>
            <View style={[styles.tag, { backgroundColor: colors.success, borderColor: colors.success }]}>
              <Text style={[styles.tagText, { color: colors.textInverse }]}>$100K+</Text>
            </View>
          </View>
        </View>

        <Section title="DESCRIPTION">
          <Text style={styles.body}>{job.description}</Text>
        </Section>

        <Section title="REQUIREMENTS">
          {(job.requirements || []).map((r: string, idx: number) => (
            <View key={idx} style={styles.reqRow}>
              <Ionicons name="checkmark-circle" size={16} color={colors.primary} />
              <Text style={styles.reqText}>{r}</Text>
            </View>
          ))}
        </Section>

        <View style={styles.aiCard}>
          <Text style={styles.aiTitle}>AI-POWERED TAILORING</Text>
          <Text style={styles.aiSubtitle}>Generate ATS-optimized documents from your profile</Text>
          <View style={styles.aiRow}>
            <TouchableOpacity
              testID="generate-resume-button"
              style={[styles.aiBtn, { backgroundColor: colors.primary }]}
              onPress={() => generate("resume")}
              disabled={!!generating}
              activeOpacity={0.85}
            >
              {generating === "resume" ? (
                <ActivityIndicator color={colors.textInverse} />
              ) : (
                <>
                  <Ionicons name="document-text" size={16} color={colors.textInverse} />
                  <Text style={styles.aiBtnText}>TAILOR RESUME</Text>
                </>
              )}
            </TouchableOpacity>
            <TouchableOpacity
              testID="generate-cover-button"
              style={[styles.aiBtn, { backgroundColor: colors.surfaceElevated, borderColor: colors.primary, borderWidth: 1 }]}
              onPress={() => generate("cover_letter")}
              disabled={!!generating}
              activeOpacity={0.85}
            >
              {generating === "cover_letter" ? (
                <ActivityIndicator color={colors.primary} />
              ) : (
                <>
                  <Ionicons name="mail" size={16} color={colors.primary} />
                  <Text style={[styles.aiBtnText, { color: colors.primary }]}>COVER LETTER</Text>
                </>
              )}
            </TouchableOpacity>
          </View>
        </View>

        <TouchableOpacity
          testID="apply-job-button"
          style={styles.applyBtn}
          onPress={apply}
          activeOpacity={0.85}
        >
          <Ionicons name="paper-plane" size={18} color={colors.textInverse} />
          <Text style={styles.applyText}>APPLY NOW</Text>
        </TouchableOpacity>

        {user?.is_admin && (
          <TouchableOpacity
            testID="edit-job-button"
            style={styles.editBtn}
            onPress={() => setEditMode(true)}
            activeOpacity={0.85}
          >
            <Ionicons name="create" size={16} color={colors.primary} />
            <Text style={styles.editText}>EDIT JOB (ADMIN)</Text>
          </TouchableOpacity>
        )}
      </ScrollView>

      <Modal visible={editMode} animationType="slide" onRequestClose={() => setEditMode(false)}>
        <KeyboardAvoidingView
          behavior={Platform.OS === "ios" ? "padding" : "height"}
          style={{ flex: 1, backgroundColor: colors.background }}
        >
          <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingTop: 60 }}>
            <Text style={styles.modalTitle}>EDIT JOB</Text>
            <Field label="TITLE" value={edited.title} onChange={(v: string) => setEdited({ ...edited, title: v })} />
            <Field label="AGENCY" value={edited.agency} onChange={(v: string) => setEdited({ ...edited, agency: v })} />
            <Field label="LOCATION" value={edited.location} onChange={(v: string) => setEdited({ ...edited, location: v })} />
            <Field label="CATEGORY" value={edited.category} onChange={(v: string) => setEdited({ ...edited, category: v })} />
            <Field label="SALARY MIN" value={String(edited.salary_min)} onChange={(v: string) => setEdited({ ...edited, salary_min: v })} keyboard="numeric" />
            <Field label="SALARY MAX" value={String(edited.salary_max)} onChange={(v: string) => setEdited({ ...edited, salary_max: v })} keyboard="numeric" />
            <Field label="APPLY URL" value={edited.apply_url} onChange={(v: string) => setEdited({ ...edited, apply_url: v })} />
            <Field label="DESCRIPTION" value={edited.description} onChange={(v: string) => setEdited({ ...edited, description: v })} multiline />
            <Field label="REQUIREMENTS (one per line)" value={reqsInput} onChange={setReqsInput} multiline />

            <View style={{ flexDirection: "row", gap: spacing.sm }}>
              <TouchableOpacity onPress={() => setEditMode(false)} style={[styles.modalBtn, { backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1 }]}>
                <Text style={{ color: colors.textPrimary, fontWeight: "700" }}>CANCEL</Text>
              </TouchableOpacity>
              <TouchableOpacity onPress={saveEdit} style={[styles.modalBtn, { backgroundColor: colors.primary }]} testID="save-job-edit">
                <Text style={{ color: colors.textInverse, fontWeight: "900", letterSpacing: 1 }}>SAVE</Text>
              </TouchableOpacity>
            </View>
          </ScrollView>
        </KeyboardAvoidingView>
      </Modal>
      <Paywall visible={showPaywall} onClose={() => setShowPaywall(false)} reason={paywallReason} />
    </View>
  );
}

const Section = ({ title, children }: any) => (
  <View style={styles.section}>
    <Text style={styles.sectionTitle}>{title}</Text>
    <View style={{ gap: 8 }}>{children}</View>
  </View>
);

const Field = ({ label, value, onChange, multiline, keyboard }: any) => (
  <View>
    <Text style={styles.fieldLabel}>{label}</Text>
    <TextInput
      style={[styles.input, multiline && { minHeight: 80, textAlignVertical: "top" }]}
      value={value}
      onChangeText={onChange}
      multiline={multiline}
      keyboardType={keyboard}
      placeholderTextColor={colors.textSecondary}
    />
  </View>
);

const styles = StyleSheet.create({
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.background },
  scroll: { padding: spacing.md, gap: spacing.md, paddingBottom: 40 },
  header: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.lg,
    gap: 6,
  },
  title: { color: colors.textPrimary, fontSize: 22, fontWeight: "900" },
  agency: { color: colors.textSecondary, fontSize: 16 },
  metaRow: { flexDirection: "row", alignItems: "center", gap: 4, marginTop: 4 },
  meta: { color: colors.textSecondary, fontSize: 14 },
  salaryBox: {
    backgroundColor: colors.background,
    borderColor: colors.primary,
    borderWidth: 1,
    borderRadius: radius.sm,
    padding: spacing.md,
    marginTop: spacing.md,
  },
  salaryLabel: { color: colors.textSecondary, fontSize: 10, letterSpacing: 2, fontWeight: "700" },
  salaryValue: { color: colors.primary, fontSize: 22, fontWeight: "900", marginTop: 4 },
  tagRow: { flexDirection: "row", gap: 8, marginTop: spacing.sm },
  tag: {
    backgroundColor: colors.surfaceElevated,
    borderColor: colors.border,
    borderWidth: 1,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 4,
  },
  tagText: { color: colors.textSecondary, fontSize: 10, fontWeight: "800", letterSpacing: 1 },
  section: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
  },
  sectionTitle: { color: colors.primary, fontSize: 12, letterSpacing: 1.5, fontWeight: "900", marginBottom: spacing.sm },
  body: { color: colors.textPrimary, fontSize: 15, lineHeight: 22 },
  reqRow: { flexDirection: "row", gap: 8, alignItems: "flex-start" },
  reqText: { color: colors.textPrimary, fontSize: 14, flex: 1 },
  aiCard: {
    backgroundColor: colors.surface,
    borderColor: colors.primary,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
  },
  aiTitle: { color: colors.primary, fontSize: 13, letterSpacing: 1.5, fontWeight: "900" },
  aiSubtitle: { color: colors.textSecondary, fontSize: 12, marginTop: 4 },
  aiRow: { flexDirection: "row", gap: 8, marginTop: spacing.md },
  aiBtn: {
    flex: 1, paddingVertical: 14, borderRadius: radius.sm,
    alignItems: "center", justifyContent: "center", flexDirection: "row", gap: 6,
  },
  aiBtnText: { color: colors.textInverse, fontWeight: "900", fontSize: 12, letterSpacing: 1 },
  applyBtn: {
    backgroundColor: colors.success,
    paddingVertical: 18,
    borderRadius: radius.sm,
    alignItems: "center",
    flexDirection: "row",
    justifyContent: "center",
    gap: 8,
  },
  applyText: { color: colors.textInverse, fontWeight: "900", fontSize: 15, letterSpacing: 2 },
  editBtn: {
    backgroundColor: colors.surfaceElevated,
    borderColor: colors.primary,
    borderWidth: 1,
    paddingVertical: 14,
    borderRadius: radius.sm,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
  },
  editText: { color: colors.primary, fontWeight: "900", letterSpacing: 1.5, fontSize: 12 },
  fieldLabel: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700", marginBottom: 4 },
  input: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.sm,
    color: colors.textPrimary,
    padding: 12,
    fontSize: 14,
  },
  modalTitle: { color: colors.textPrimary, fontSize: 22, fontWeight: "900", letterSpacing: 1 },
  modalBtn: { flex: 1, paddingVertical: 14, borderRadius: radius.sm, alignItems: "center" },
});
