import { useState, useCallback, useEffect } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  ScrollView,
  KeyboardAvoidingView,
  Platform,
  Alert,
  ActivityIndicator,
} from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { colors, spacing, radius } from "../../src/theme";
import { api } from "../../src/api";
import { useAuth } from "../../src/auth";
import Paywall from "../../src/Paywall";

export default function ProfileScreen() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const [showPaywall, setShowPaywall] = useState(false);
  const [profile, setProfile] = useState<any>({
    full_name: "", phone: "", address: "", headline: "", summary: "",
    skills: [], education: [], experience: [], certifications: [], linkedin: "",
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const skillsInput = (profile.skills || []).join(", ");
  const certsInput = (profile.certifications || []).join(", ");

  const load = useCallback(async () => {
    try {
      const res = await api.get("/profile");
      setProfile({
        full_name: res.data.full_name || "",
        phone: res.data.phone || "",
        address: res.data.address || "",
        headline: res.data.headline || "",
        summary: res.data.summary || "",
        skills: res.data.skills || [],
        certifications: res.data.certifications || [],
        education: res.data.education || [],
        experience: res.data.experience || [],
        linkedin: res.data.linkedin || "",
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));
  useEffect(() => { load(); }, [load]);

  const save = async () => {
    setSaving(true);
    try {
      await api.put("/profile", profile);
      Alert.alert("Saved", "Profile updated.");
    } catch (e: any) {
      Alert.alert("Save failed", e?.response?.data?.detail || "Try again");
    } finally {
      setSaving(false);
    }
  };

  const addExperience = () => {
    setProfile({
      ...profile,
      experience: [...(profile.experience || []), { title: "", agency: "", years: "", bullets: "" }],
    });
  };

  const updateExp = (idx: number, key: string, val: string) => {
    const exp = [...profile.experience];
    exp[idx] = { ...exp[idx], [key]: val };
    setProfile({ ...profile, experience: exp });
  };

  const removeExp = (idx: number) => {
    const exp = [...profile.experience];
    exp.splice(idx, 1);
    setProfile({ ...profile, experience: exp });
  };

  const addEducation = () => {
    setProfile({
      ...profile,
      education: [...(profile.education || []), { school: "", degree: "", field: "", year: "" }],
    });
  };

  const updateEdu = (idx: number, key: string, val: string) => {
    const edu = [...profile.education];
    edu[idx] = { ...edu[idx], [key]: val };
    setProfile({ ...profile, education: edu });
  };

  const removeEdu = (idx: number) => {
    const edu = [...profile.education];
    edu.splice(idx, 1);
    setProfile({ ...profile, education: edu });
  };

  if (loading) {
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
      <ScrollView
        testID="profile-screen"
        contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: 120 }}
        keyboardShouldPersistTaps="handled"
      >
        <View style={styles.userBar}>
          <View style={{ flex: 1 }}>
            <Text style={styles.userName}>{user?.full_name}</Text>
            <Text style={styles.userEmail}>{user?.email}</Text>
            {user?.is_admin && (
              <View style={styles.adminBadge}>
                <Ionicons name="shield-checkmark" size={10} color={colors.textInverse} />
                <Text style={styles.adminBadgeText}>OWNER / ADMIN</Text>
              </View>
            )}
          </View>
          <TouchableOpacity
            testID="logout-button"
            style={styles.logoutBtn}
            onPress={async () => {
              await logout();
              router.replace("/(auth)/login");
            }}
          >
            <Ionicons name="log-out-outline" size={20} color={colors.danger} />
          </TouchableOpacity>
        </View>

        <View style={styles.subBox}>
          <View style={{ flex: 1 }}>
            <Text style={styles.subLabel}>SUBSCRIPTION</Text>
            <Text style={styles.subValue}>
              {user?.is_founder
                ? `🛡️ FOUNDER #${user.founder_position ?? "—"} · LIFETIME PREMIUM`
                : user?.is_premium
                  ? "PREMIUM • UNLIMITED JOBS"
                  : `FREE • ${user?.free_jobs_left ?? 3} jobs left`}
            </Text>
          </View>
          {!user?.is_premium && !user?.is_founder && (
            <TouchableOpacity
              testID="upgrade-from-profile"
              style={styles.upgradeBtn}
              onPress={() => setShowPaywall(true)}
            >
              <Ionicons name="flash" size={14} color={colors.textInverse} />
              <Text style={styles.upgradeText}>UPGRADE</Text>
            </TouchableOpacity>
          )}
        </View>

        <TouchableOpacity
          testID="find-me-jobs-from-profile"
          style={styles.findMeJobsBtn}
          activeOpacity={0.85}
          onPress={() => router.push("/(tabs)/jobs")}
        >
          <Ionicons name="sparkles" size={18} color={colors.textInverse} />
          <Text style={styles.findMeJobsText}>FIND ME JOBS — AI MATCH</Text>
          <Ionicons name="chevron-forward" size={18} color={colors.textInverse} />
        </TouchableOpacity>

        <AdjacentCareers />

        <View style={styles.toolGrid}>
          <TouchableOpacity testID="interview-btn" style={styles.toolCard} activeOpacity={0.85} onPress={() => router.push("/interview" as any)}>
            <Ionicons name="mic" size={22} color="#FBBF24" />
            <Text style={styles.toolCardTitle}>MOCK ORAL BOARD</Text>
            <Text style={styles.toolCardSub}>5 AI questions · graded</Text>
          </TouchableOpacity>
          <TouchableOpacity testID="refer-btn" style={styles.toolCard} activeOpacity={0.85} onPress={() => router.push("/referral" as any)}>
            <Ionicons name="people" size={22} color="#10B981" />
            <Text style={styles.toolCardTitle}>REFER FRIENDS</Text>
            <Text style={styles.toolCardSub}>Unlock founder badge</Text>
          </TouchableOpacity>
        </View>

        {(user?.is_admin || (user as any)?.is_recruiter) && (
          <TouchableOpacity
            testID="agency-dashboard-btn"
            style={styles.agencyBtn}
            activeOpacity={0.85}
            onPress={() => router.push("/agency")}
          >
            <Ionicons name="briefcase" size={18} color={colors.textInverse} />
            <Text style={styles.findMeJobsText}>AGENCY DASHBOARD</Text>
            <Ionicons name="chevron-forward" size={18} color={colors.textInverse} />
          </TouchableOpacity>
        )}

        <LanguageSelector />
        <EmailDigestToggle />

        <Section title="PERSONAL INFO">
          <Field label="FULL NAME" testID="profile-name" value={profile.full_name} onChange={(v) => setProfile({ ...profile, full_name: v })} />
          <Field label="HEADLINE (e.g., 8-yr Patrol Sergeant)" testID="profile-headline" value={profile.headline} onChange={(v) => setProfile({ ...profile, headline: v })} />
          <Field label="PHONE" testID="profile-phone" value={profile.phone} onChange={(v) => setProfile({ ...profile, phone: v })} />
          <Field label="ADDRESS" testID="profile-address" value={profile.address} onChange={(v) => setProfile({ ...profile, address: v })} />
          <Field label="LINKEDIN" testID="profile-linkedin" value={profile.linkedin} onChange={(v) => setProfile({ ...profile, linkedin: v })} />
          <Field label="SUMMARY" testID="profile-summary" value={profile.summary} onChange={(v) => setProfile({ ...profile, summary: v })} multiline />
        </Section>

        <Section title="SKILLS (comma separated)">
          <TextInput
            testID="profile-skills"
            style={[styles.input, { minHeight: 80, textAlignVertical: "top" }]}
            placeholder="Patrol Operations, Firearms, ICS-300, Spanish, Defensive Tactics"
            placeholderTextColor={colors.textSecondary}
            multiline
            value={skillsInput}
            onChangeText={(v) => setProfile({ ...profile, skills: v.split(",").map((s) => s.trim()).filter(Boolean) })}
          />
        </Section>

        <Section title="CERTIFICATIONS (comma separated)">
          <TextInput
            testID="profile-certs"
            style={[styles.input, { minHeight: 60, textAlignVertical: "top" }]}
            placeholder="POST Cert, EMT-B, FBI National Academy"
            placeholderTextColor={colors.textSecondary}
            multiline
            value={certsInput}
            onChangeText={(v) => setProfile({ ...profile, certifications: v.split(",").map((s) => s.trim()).filter(Boolean) })}
          />
        </Section>

        <Section title="EDUCATION" right={
          <TouchableOpacity onPress={addEducation} testID="add-education">
            <Ionicons name="add-circle" size={24} color={colors.primary} />
          </TouchableOpacity>
        }>
          {(profile.education || []).map((e: any, idx: number) => (
            <View key={idx} style={styles.subCard}>
              <Field label="SCHOOL" value={e.school || ""} onChange={(v) => updateEdu(idx, "school", v)} />
              <Field label="DEGREE" value={e.degree || ""} onChange={(v) => updateEdu(idx, "degree", v)} />
              <Field label="FIELD" value={e.field || ""} onChange={(v) => updateEdu(idx, "field", v)} />
              <Field label="YEAR" value={String(e.year || "")} onChange={(v) => updateEdu(idx, "year", v)} />
              <TouchableOpacity onPress={() => removeEdu(idx)} style={styles.removeBtn}>
                <Text style={styles.removeText}>REMOVE</Text>
              </TouchableOpacity>
            </View>
          ))}
        </Section>

        <Section title="EXPERIENCE" right={
          <TouchableOpacity onPress={addExperience} testID="add-experience">
            <Ionicons name="add-circle" size={24} color={colors.primary} />
          </TouchableOpacity>
        }>
          {(profile.experience || []).map((e: any, idx: number) => (
            <View key={idx} style={styles.subCard}>
              <Field label="TITLE" value={e.title || ""} onChange={(v) => updateExp(idx, "title", v)} />
              <Field label="AGENCY / EMPLOYER" value={e.agency || ""} onChange={(v) => updateExp(idx, "agency", v)} />
              <Field label="YEARS (e.g., 2018-2024)" value={e.years || ""} onChange={(v) => updateExp(idx, "years", v)} />
              <Field label="ACHIEVEMENTS" value={e.bullets || ""} onChange={(v) => updateExp(idx, "bullets", v)} multiline />
              <TouchableOpacity onPress={() => removeExp(idx)} style={styles.removeBtn}>
                <Text style={styles.removeText}>REMOVE</Text>
              </TouchableOpacity>
            </View>
          ))}
        </Section>

        <TouchableOpacity
          testID="save-profile-button"
          style={styles.saveBtn}
          onPress={save}
          disabled={saving}
          activeOpacity={0.85}
        >
          {saving ? <ActivityIndicator color={colors.textInverse} /> : <Text style={styles.saveText}>SAVE PROFILE</Text>}
        </TouchableOpacity>
      </ScrollView>
      <Paywall visible={showPaywall} onClose={() => setShowPaywall(false)} />
    </KeyboardAvoidingView>
  );
}

const Section = ({ title, right, children }: any) => (
  <View style={styles.section}>
    <View style={styles.sectionHeader}>
      <Text style={styles.sectionTitle}>{title}</Text>
      {right}
    </View>
    <View style={{ gap: spacing.sm }}>{children}</View>
  </View>
);

const LANGUAGES = [
  { code: "en", label: "EN", flag: "🇺🇸" },
  { code: "es", label: "ES", flag: "🇪🇸" },
  { code: "fr", label: "FR", flag: "🇫🇷" },
  { code: "tl", label: "TL", flag: "🇵🇭" },
];

function AdjacentCareers() {
  const [data, setData] = useState<{ track: string; suggestions: { title: string; why: string }[]; ai_suggestions: any[] } | null>(null);
  const [loading, setLoading] = useState(false);
  const [expanded, setExpanded] = useState(false);

  const load = async (useLlm = false) => {
    setLoading(true);
    try {
      const res = await api.post("/insights/adjacent", { use_llm: useLlm });
      setData(res.data);
      setExpanded(true);
    } catch (e: any) {
      Alert.alert("Couldn't load", e?.response?.data?.detail || "Try again");
    } finally {
      setLoading(false);
    }
  };

  return (
    <View style={styles.adjBox}>
      <TouchableOpacity style={styles.adjHeader} onPress={() => (expanded ? setExpanded(false) : load(false))} activeOpacity={0.85}>
        <Ionicons name="compass" size={18} color={colors.primary} />
        <Text style={styles.adjTitle}>EXPLORE ADJACENT CAREERS</Text>
        {loading ? <ActivityIndicator size="small" color={colors.primary} /> : <Ionicons name={expanded ? "chevron-up" : "chevron-down"} size={20} color={colors.primary} />}
      </TouchableOpacity>
      {expanded && data && (
        <View style={{ gap: 8, marginTop: 4 }}>
          <Text style={styles.adjTrack}>Detected track: {data.track}</Text>
          {data.suggestions.map((s, i) => (
            <View key={i} style={styles.adjItem}>
              <Text style={styles.adjItemTitle}>{s.title}</Text>
              <Text style={styles.adjItemWhy}>{s.why}</Text>
            </View>
          ))}
          {data.ai_suggestions && data.ai_suggestions.length > 0 && (
            <View style={{ marginTop: 6, gap: 8 }}>
              <Text style={styles.adjTrack}>AI personalized suggestions</Text>
              {data.ai_suggestions.map((s: any, i: number) => (
                <View key={`ai-${i}`} style={[styles.adjItem, { borderLeftColor: "#10B981", borderLeftWidth: 3 }]}>
                  <Text style={styles.adjItemTitle}>{s.title} {s.salary_range ? `· ${s.salary_range}` : ""}</Text>
                  <Text style={styles.adjItemWhy}>{s.why}</Text>
                </View>
              ))}
            </View>
          )}
          <TouchableOpacity style={styles.aiBtn} onPress={() => load(true)} disabled={loading}>
            {loading ? <ActivityIndicator color={colors.textInverse} /> : (
              <>
                <Ionicons name="sparkles" size={14} color={colors.textInverse} />
                <Text style={styles.aiBtnText}>GENERATE AI INSIGHTS FROM MY PROFILE</Text>
              </>
            )}
          </TouchableOpacity>
        </View>
      )}
    </View>
  );
}

function EmailDigestToggle() {
  const { user, refreshUser } = useAuth();
  const enabled = user?.email_digest_opt_in !== false;
  const toggle = async () => {
    try {
      await api.put("/auth/email-prefs", { email_digest_opt_in: !enabled });
      await refreshUser();
    } catch (e: any) {
      Alert.alert("Couldn't update", e?.response?.data?.detail || "Try again");
    }
  };
  return (
    <View style={styles.langBox}>
      <Text style={styles.langLabel}>WEEKLY EMAIL DIGEST</Text>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
        <View style={{ flex: 1 }}>
          <Text style={{ color: colors.textPrimary, fontSize: 13, fontWeight: "700" }}>
            {enabled ? "ON · You get 3 top matches every week" : "OFF · No emails from us"}
          </Text>
          <Text style={{ color: colors.textSecondary, fontSize: 11, marginTop: 2 }}>
            Unsubscribe anytime. Zero spam, zero data selling.
          </Text>
        </View>
        <TouchableOpacity
          testID="email-digest-toggle"
          onPress={toggle}
          activeOpacity={0.85}
          style={[styles.toggle, enabled && styles.toggleOn]}
        >
          <View style={[styles.toggleKnob, enabled && styles.toggleKnobOn]} />
        </TouchableOpacity>
      </View>
    </View>
  );
}

function LanguageSelector() {
  const { user, refreshUser } = useAuth();
  const current = user?.language || "en";
  const setLang = async (code: string) => {
    try {
      await api.put("/auth/language", { language: code });
      await refreshUser();
    } catch (e: any) {
      Alert.alert("Couldn't change language", e?.response?.data?.detail || "Try again");
    }
  };
  return (
    <View style={styles.langBox}>
      <Text style={styles.langLabel}>LANGUAGE</Text>
      <View style={styles.langRow}>
        {LANGUAGES.map((l) => (
          <TouchableOpacity
            key={l.code}
            testID={`lang-${l.code}`}
            onPress={() => setLang(l.code)}
            style={[styles.langChip, current === l.code && styles.langChipActive]}
            activeOpacity={0.8}
          >
            <Text style={styles.langFlag}>{l.flag}</Text>
            <Text style={[styles.langChipText, current === l.code && styles.langChipTextActive]}>{l.label}</Text>
          </TouchableOpacity>
        ))}
      </View>
    </View>
  );
}

const Field = ({ label, value, onChange, multiline, testID }: any) => (
  <View>
    <Text style={styles.label}>{label}</Text>
    <TextInput
      testID={testID}
      style={[styles.input, multiline && { minHeight: 80, textAlignVertical: "top" }]}
      value={value}
      onChangeText={onChange}
      placeholderTextColor={colors.textSecondary}
      multiline={multiline}
    />
  </View>
);

const styles = StyleSheet.create({
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.background },
  userBar: {
    flexDirection: "row",
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
    alignItems: "center",
  },
  userName: { color: colors.textPrimary, fontSize: 18, fontWeight: "900" },
  userEmail: { color: colors.textSecondary, fontSize: 13, marginTop: 2 },
  adminBadge: {
    flexDirection: "row",
    backgroundColor: colors.primary,
    alignSelf: "flex-start",
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 4,
    gap: 4,
    marginTop: 6,
    alignItems: "center",
  },
  adminBadgeText: { color: colors.textInverse, fontSize: 9, fontWeight: "900", letterSpacing: 1 },
  logoutBtn: {
    width: 44, height: 44, alignItems: "center", justifyContent: "center",
    backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1, borderRadius: radius.sm,
  },
  section: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
  },
  sectionHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: spacing.sm },
  sectionTitle: { color: colors.primary, fontSize: 12, fontWeight: "900", letterSpacing: 1.5 },
  label: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700", marginBottom: 4 },
  input: {
    backgroundColor: colors.background,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.sm,
    color: colors.textPrimary,
    padding: 12,
    fontSize: 14,
  },
  subCard: {
    backgroundColor: colors.background,
    borderColor: colors.border,
    borderWidth: 1,
    padding: spacing.sm,
    borderRadius: radius.sm,
    gap: 6,
  },
  removeBtn: { alignSelf: "flex-end", padding: 6 },
  removeText: { color: colors.danger, fontSize: 11, fontWeight: "700", letterSpacing: 1 },
  saveBtn: {
    backgroundColor: colors.primary,
    paddingVertical: 16,
    borderRadius: radius.sm,
    alignItems: "center",
    marginTop: spacing.md,
  },
  saveText: { color: colors.textInverse, fontWeight: "900", letterSpacing: 2 },
  subBox: {
    flexDirection: "row",
    backgroundColor: colors.surface,
    borderColor: colors.primary,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
    alignItems: "center",
    gap: 12,
  },
  subLabel: { color: colors.textSecondary, fontSize: 10, letterSpacing: 2, fontWeight: "700" },
  subValue: { color: colors.textPrimary, fontSize: 14, fontWeight: "800", marginTop: 4 },
  upgradeBtn: {
    backgroundColor: colors.primary,
    paddingVertical: 10,
    paddingHorizontal: 14,
    borderRadius: radius.sm,
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
  },
  upgradeText: { color: colors.textInverse, fontSize: 11, fontWeight: "900", letterSpacing: 1.5 },
  findMeJobsBtn: {
    flexDirection: "row",
    backgroundColor: colors.primary,
    paddingVertical: 16,
    paddingHorizontal: spacing.md,
    borderRadius: radius.md,
    alignItems: "center",
    gap: 10,
    minHeight: 56,
  },
  findMeJobsText: { color: colors.textInverse, fontWeight: "900", letterSpacing: 1.5, fontSize: 13, flex: 1 },
  langBox: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
  },
  langLabel: { color: colors.primary, fontSize: 12, fontWeight: "900", letterSpacing: 1.5, marginBottom: 8 },
  langRow: { flexDirection: "row", gap: 6, flexWrap: "wrap" },
  langChip: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingVertical: 8,
    paddingHorizontal: 12,
    borderRadius: 100,
    backgroundColor: colors.surfaceElevated,
    borderColor: colors.border,
    borderWidth: 1,
  },
  langChipActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  langChipText: { color: colors.textSecondary, fontSize: 12, fontWeight: "800", letterSpacing: 0.5 },
  langChipTextActive: { color: colors.textInverse },
  langFlag: { fontSize: 14 },
  agencyBtn: {
    flexDirection: "row",
    backgroundColor: "#10B981",
    paddingVertical: 16,
    paddingHorizontal: spacing.md,
    borderRadius: radius.md,
    alignItems: "center",
    gap: 10,
    minHeight: 56,
  },
  adjBox: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
  },
  adjHeader: { flexDirection: "row", alignItems: "center", gap: 8 },
  adjTitle: { color: colors.primary, fontSize: 12, fontWeight: "900", letterSpacing: 1.5, flex: 1 },
  adjTrack: { color: colors.textSecondary, fontSize: 11, fontWeight: "700", letterSpacing: 1 },
  adjItem: {
    backgroundColor: colors.background,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.sm,
    padding: 10,
    gap: 4,
    borderLeftColor: colors.primary,
    borderLeftWidth: 3,
  },
  adjItemTitle: { color: colors.textPrimary, fontSize: 13, fontWeight: "800" },
  adjItemWhy: { color: colors.textSecondary, fontSize: 12, lineHeight: 17 },
  aiBtn: {
    flexDirection: "row",
    backgroundColor: "#10B981",
    paddingVertical: 10,
    borderRadius: radius.sm,
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    marginTop: 4,
  },
  aiBtnText: { color: colors.textInverse, fontSize: 11, fontWeight: "900", letterSpacing: 1 },
  toggle: {
    width: 48, height: 28, borderRadius: 100,
    backgroundColor: colors.surfaceElevated,
    borderColor: colors.border, borderWidth: 1,
    padding: 2, justifyContent: "center",
  },
  toggleOn: { backgroundColor: colors.primary, borderColor: colors.primary },
  toggleKnob: {
    width: 22, height: 22, borderRadius: 22,
    backgroundColor: colors.textSecondary, alignSelf: "flex-start",
  },
  toggleKnobOn: { backgroundColor: "#fff", alignSelf: "flex-end" },
  toolGrid: { flexDirection: "row", gap: 10 },
  toolCard: {
    flex: 1, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1,
    borderRadius: radius.md, padding: spacing.md, gap: 4, alignItems: "flex-start",
  },
  toolCardTitle: { color: colors.textPrimary, fontSize: 12, fontWeight: "900", letterSpacing: 1, marginTop: 4 },
  toolCardSub: { color: colors.textSecondary, fontSize: 10 },
});
