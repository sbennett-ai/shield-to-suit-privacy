import { useEffect, useState } from "react";
import {
  View,
  Text,
  ScrollView,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  TextInput,
  Alert,
  KeyboardAvoidingView,
  Platform,
} from "react-native";
import { useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import * as Sharing from "expo-sharing";
import * as FileSystem from "expo-file-system";
import { colors, spacing, radius } from "../src/theme";
import { api } from "../src/api";
import { useAuth } from "../src/auth";

type Applicant = {
  user_id: string;
  email: string;
  full_name: string;
  headline: string;
  skills: string[];
  certifications: string[];
  tailored_resumes: { id: string; title: string; ats_score: number; created_at: string }[];
};

export default function AgencyDashboard() {
  const router = useRouter();
  const { user } = useAuth();
  const [tab, setTab] = useState<"post" | "applicants" | "waitlist">("post");
  const [loading, setLoading] = useState(false);

  // Post Job
  const [job, setJob] = useState({
    title: "",
    location: "",
    salary_min: "100000",
    salary_max: "150000",
    description: "",
    requirements: "",
    apply_url: "",
    category: "Law Enforcement",
  });

  const [applicants, setApplicants] = useState<Applicant[]>([]);
  const [jobsPosted, setJobsPosted] = useState(0);
  const [waitlist, setWaitlist] = useState<any[]>([]);
  const [waitCount, setWaitCount] = useState(0);

  useEffect(() => {
    if (tab === "applicants") loadApplicants();
    if (tab === "waitlist" && user?.is_admin) loadWaitlist();
  }, [tab]);

  const loadApplicants = async () => {
    setLoading(true);
    try {
      const res = await api.get("/agency/applicants");
      setApplicants(res.data.applicants || []);
      setJobsPosted(res.data.jobs_posted || 0);
    } catch (e: any) {
      Alert.alert("Couldn't load", e?.response?.data?.detail || "Try again");
    } finally {
      setLoading(false);
    }
  };

  const loadWaitlist = async () => {
    setLoading(true);
    try {
      const res = await api.get("/agency/early-access");
      setWaitlist(res.data.rows || []);
      setWaitCount(res.data.count || 0);
    } catch (e: any) {
      Alert.alert("Admin only", e?.response?.data?.detail || "Forbidden");
    } finally {
      setLoading(false);
    }
  };

  const postJob = async () => {
    if (!job.title || !job.description) {
      Alert.alert("Missing fields", "Title and description are required");
      return;
    }
    setLoading(true);
    try {
      await api.post("/agency/jobs", {
        ...job,
        salary_min: parseInt(job.salary_min) || 100000,
        salary_max: parseInt(job.salary_max) || 150000,
        requirements: job.requirements.split(",").map(s => s.trim()).filter(Boolean),
      });
      Alert.alert("Posted ✓", "Your job is now live in the public feed.");
      setJob({ ...job, title: "", description: "", requirements: "" });
    } catch (e: any) {
      Alert.alert("Couldn't post", e?.response?.data?.detail || "Try again");
    } finally {
      setLoading(false);
    }
  };

  const exportCsv = async () => {
    try {
      const baseUrl = process.env.EXPO_PUBLIC_BACKEND_URL;
      const url = `${baseUrl}/api/agency/early-access.csv`;
      const tokenHeader = (api.defaults.headers as any).common?.Authorization;
      const res = await fetch(url, { headers: tokenHeader ? { Authorization: tokenHeader } : {} });
      const csv = await res.text();
      const path = (FileSystem as any).documentDirectory + "early-access.csv";
      await FileSystem.writeAsStringAsync(path, csv);
      const can = await Sharing.isAvailableAsync();
      if (can) await Sharing.shareAsync(path, { dialogTitle: "Early-Access Waitlist" });
      else Alert.alert("Saved", path);
    } catch (e: any) {
      Alert.alert("Export failed", e?.message || "Try again");
    }
  };

  if (!user?.is_admin && !((user as any)?.is_recruiter)) {
    return (
      <View style={styles.gate}>
        <Ionicons name="lock-closed" size={48} color={colors.textSecondary} />
        <Text style={styles.gateText}>Agency dashboard is for recruiters and admins only.</Text>
        <TouchableOpacity style={styles.backBtn} onPress={() => router.back()}>
          <Text style={styles.backText}>BACK</Text>
        </TouchableOpacity>
      </View>
    );
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.background }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <View style={styles.tabs}>
        {(["post", "applicants", ...(user?.is_admin ? (["waitlist"] as const) : [])] as const).map((t) => (
          <TouchableOpacity
            key={t}
            testID={`tab-${t}`}
            style={[styles.tab, tab === t && styles.tabActive]}
            onPress={() => setTab(t)}
          >
            <Text style={[styles.tabText, tab === t && styles.tabTextActive]}>
              {t === "post" ? "POST JOB" : t === "applicants" ? "APPLICANTS" : "WAITLIST"}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: 80 }} keyboardShouldPersistTaps="handled">
        {tab === "post" && (
          <>
            <Text style={styles.h}>POST A NEW JOB</Text>
            <Field label="TITLE" value={job.title} onChange={v => setJob({ ...job, title: v })} placeholder="Police Sergeant — South Precinct" />
            <Field label="LOCATION" value={job.location} onChange={v => setJob({ ...job, location: v })} placeholder="Phoenix, AZ" />
            <View style={{ flexDirection: "row", gap: 8 }}>
              <View style={{ flex: 1 }}><Field label="SALARY MIN" value={job.salary_min} onChange={v => setJob({ ...job, salary_min: v })} numeric /></View>
              <View style={{ flex: 1 }}><Field label="SALARY MAX" value={job.salary_max} onChange={v => setJob({ ...job, salary_max: v })} numeric /></View>
            </View>
            <Field label="CATEGORY" value={job.category} onChange={v => setJob({ ...job, category: v })} placeholder="Law Enforcement / Fire / EMS / Federal Law Enforcement / Corrections" />
            <Field label="REQUIREMENTS (comma-separated)" value={job.requirements} onChange={v => setJob({ ...job, requirements: v })} placeholder="POST Cert, 5+ yrs patrol, Bachelor's preferred" multi />
            <Field label="DESCRIPTION" value={job.description} onChange={v => setJob({ ...job, description: v })} multi placeholder="Lead patrol team..." />
            <Field label="APPLY URL (or leave empty for email apply)" value={job.apply_url} onChange={v => setJob({ ...job, apply_url: v })} placeholder="https://..." />
            <TouchableOpacity testID="post-job-btn" style={styles.cta} onPress={postJob} disabled={loading}>
              {loading ? <ActivityIndicator color={colors.textInverse} /> : <Text style={styles.ctaText}>PUBLISH JOB</Text>}
            </TouchableOpacity>
          </>
        )}

        {tab === "applicants" && (
          <>
            <Text style={styles.h}>APPLICANTS · {applicants.length} candidates · {jobsPosted} jobs posted</Text>
            {loading && <ActivityIndicator color={colors.primary} />}
            {applicants.length === 0 && !loading && (
              <Text style={styles.empty}>No applicants yet. Once candidates tailor a resume to your job, they appear here.</Text>
            )}
            {applicants.map((a) => (
              <View key={a.user_id} style={styles.appCard}>
                <Text style={styles.appName}>{a.full_name || "Unknown"}</Text>
                <Text style={styles.appEmail}>{a.email}</Text>
                {!!a.headline && <Text style={styles.appHeadline}>{a.headline}</Text>}
                {a.skills.length > 0 && (
                  <View style={styles.chipRow}>
                    {a.skills.slice(0, 6).map((s, i) => (
                      <View key={i} style={styles.chip}><Text style={styles.chipText}>{s}</Text></View>
                    ))}
                  </View>
                )}
                <Text style={styles.metaRow}>{a.tailored_resumes.length} tailored resume(s)</Text>
              </View>
            ))}
          </>
        )}

        {tab === "waitlist" && (
          <>
            <View style={styles.row}>
              <Text style={styles.h}>EARLY-ACCESS · {waitCount} signups</Text>
              <TouchableOpacity testID="export-csv-btn" style={styles.exportBtn} onPress={exportCsv}>
                <Ionicons name="download" size={14} color={colors.textInverse} />
                <Text style={styles.exportText}>EXPORT CSV</Text>
              </TouchableOpacity>
            </View>
            {loading && <ActivityIndicator color={colors.primary} />}
            {waitlist.slice(0, 100).map((w, idx) => (
              <View key={idx} style={styles.waitRow}>
                <Text style={styles.waitPos}>#{w.position}</Text>
                <View style={{ flex: 1 }}>
                  <Text style={styles.waitEmail}>{w.email}</Text>
                  <Text style={styles.waitMeta}>{w.role || "—"} · {w.name || "—"}</Text>
                </View>
                {w.is_founder && <View style={styles.founderBadge}><Text style={styles.founderText}>FOUNDER</Text></View>}
              </View>
            ))}
          </>
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

function Field({ label, value, onChange, placeholder, multi, numeric }: any) {
  return (
    <View>
      <Text style={styles.lbl}>{label}</Text>
      <TextInput
        style={[styles.input, multi && { minHeight: 80, textAlignVertical: "top" }]}
        value={value}
        onChangeText={onChange}
        placeholder={placeholder}
        placeholderTextColor={colors.textSecondary}
        multiline={multi}
        keyboardType={numeric ? "number-pad" : "default"}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  gate: { flex: 1, alignItems: "center", justifyContent: "center", padding: 32, gap: 16, backgroundColor: colors.background },
  gateText: { color: colors.textSecondary, fontSize: 14, textAlign: "center" },
  backBtn: { backgroundColor: colors.surfaceElevated, paddingHorizontal: 24, paddingVertical: 12, borderRadius: radius.sm },
  backText: { color: colors.textPrimary, fontWeight: "800", letterSpacing: 1.5 },
  tabs: { flexDirection: "row", padding: spacing.md, gap: 8, backgroundColor: colors.surface, borderBottomColor: colors.border, borderBottomWidth: 1 },
  tab: { flex: 1, paddingVertical: 10, alignItems: "center", borderRadius: radius.sm, backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1 },
  tabActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  tabText: { color: colors.textSecondary, fontSize: 11, fontWeight: "900", letterSpacing: 1.5 },
  tabTextActive: { color: colors.textInverse },
  h: { color: colors.primary, fontSize: 12, fontWeight: "900", letterSpacing: 1.5, flex: 1 },
  row: { flexDirection: "row", alignItems: "center", gap: 8 },
  lbl: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700", marginBottom: 4 },
  input: { backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.sm, color: colors.textPrimary, padding: 12, fontSize: 14 },
  cta: { backgroundColor: colors.primary, paddingVertical: 16, borderRadius: radius.sm, alignItems: "center", marginTop: 8 },
  ctaText: { color: colors.textInverse, fontWeight: "900", letterSpacing: 2 },
  empty: { color: colors.textSecondary, fontSize: 13, textAlign: "center", padding: 24 },
  appCard: { backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md, padding: spacing.md, gap: 4 },
  appName: { color: colors.textPrimary, fontWeight: "800", fontSize: 16 },
  appEmail: { color: colors.textSecondary, fontSize: 12 },
  appHeadline: { color: colors.primary, fontSize: 13, marginTop: 2 },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 4, marginTop: 6 },
  chip: { backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1, paddingHorizontal: 8, paddingVertical: 3, borderRadius: 100 },
  chipText: { color: colors.textPrimary, fontSize: 10, fontWeight: "700" },
  metaRow: { color: colors.textSecondary, fontSize: 11, marginTop: 6 },
  waitRow: { flexDirection: "row", alignItems: "center", gap: 12, padding: 12, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.sm },
  waitPos: { color: colors.primary, fontWeight: "900", fontSize: 14, minWidth: 36 },
  waitEmail: { color: colors.textPrimary, fontWeight: "700", fontSize: 13 },
  waitMeta: { color: colors.textSecondary, fontSize: 11 },
  founderBadge: { backgroundColor: "#10B981", paddingHorizontal: 8, paddingVertical: 3, borderRadius: 4 },
  founderText: { color: "#fff", fontSize: 9, fontWeight: "900", letterSpacing: 1 },
  exportBtn: { flexDirection: "row", alignItems: "center", gap: 4, backgroundColor: colors.primary, paddingVertical: 8, paddingHorizontal: 12, borderRadius: radius.sm },
  exportText: { color: colors.textInverse, fontSize: 11, fontWeight: "900", letterSpacing: 1 },
});
