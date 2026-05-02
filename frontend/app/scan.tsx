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
import * as Haptics from "expo-haptics";
import { colors, spacing, radius } from "../src/theme";
import { api } from "../src/api";
import { useAuth } from "../src/auth";

type ScanResult = {
  overall_score: number;
  strengths: string[];
  weaknesses: string[];
  rewrites: { before: string; after: string; why: string }[];
  ats_keywords_missing: string[];
  next_action: string;
};

export default function ScanScreen() {
  const router = useRouter();
  const { user, refreshUser } = useAuth();
  const [content, setContent] = useState("");
  const [type, setType] = useState<"resume" | "cover_letter">("resume");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ScanResult | null>(null);
  const [status, setStatus] = useState<{ is_premium: boolean; free_remaining: number; paid_credits: number; single_scan_price_usd: number } | null>(null);

  useEffect(() => {
    api.get("/ai/scan-status").then(r => setStatus(r.data)).catch(() => null);
  }, []);

  const scan = async () => {
    if (content.trim().length < 80) {
      Alert.alert("Need more content", "Paste at least 80 characters of your resume or cover letter.");
      return;
    }
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
    setLoading(true);
    setResult(null);
    try {
      const res = await api.post("/ai/scan-document", { content, document_type: type });
      setResult(res.data.result);
      const fresh = await api.get("/ai/scan-status");
      setStatus(fresh.data);
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
    } catch (e: any) {
      const code = e?.response?.status;
      if (code === 402) {
        Alert.alert(
          "Free scan used up",
          (e?.response?.data?.detail || "") + "\n\nWould you like to buy a $0.99 single scan?",
          [
            { text: "Cancel", style: "cancel" },
            { text: "Buy $0.99", onPress: buyCredit },
            { text: "Upgrade Premium", onPress: () => router.replace("/(tabs)/profile") },
          ]
        );
      } else {
        Alert.alert("Scan failed", e?.response?.data?.detail || "Try again");
      }
    } finally {
      setLoading(false);
    }
  };

  const buyCredit = async () => {
    setLoading(true);
    try {
      const res = await api.post("/checkout/scan-credit");
      if (res.data?.url) {
        Alert.alert("Open checkout?", "We'll open Stripe to charge $0.99.", [
          { text: "Cancel", style: "cancel" },
          { text: "Open", onPress: () => router.push(`/checkout?url=${encodeURIComponent(res.data.url)}`) },
        ]);
      } else if (res.data?.granted) {
        Alert.alert("✓ Credit added", "You now have +1 scan credit.");
        const fresh = await api.get("/ai/scan-status");
        setStatus(fresh.data);
        await refreshUser();
      }
    } catch (e: any) {
      Alert.alert("Couldn't start checkout", e?.response?.data?.detail || "Try again");
    } finally {
      setLoading(false);
    }
  };

  const scoreColor = (s: number) => (s >= 80 ? "#10B981" : s >= 60 ? "#F59E0B" : "#f87171");

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.background }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: 120 }} keyboardShouldPersistTaps="handled">
        <View style={styles.statusBar}>
          <Ionicons name="sparkles" size={20} color={colors.primary} />
          <View style={{ flex: 1 }}>
            <Text style={styles.statusText}>
              {status?.is_premium
                ? "PREMIUM · Unlimited AI scans"
                : `${status?.free_remaining ?? 1} free scan left · ${status?.paid_credits ?? 0} paid credits`}
            </Text>
            {!status?.is_premium && (
              <Text style={styles.statusSub}>Single scan: ${status?.single_scan_price_usd ?? 0.99} · Premium: $4.99/mo unlimited</Text>
            )}
          </View>
        </View>

        <View style={styles.tabs}>
          {(["resume", "cover_letter"] as const).map(t => (
            <TouchableOpacity
              key={t}
              style={[styles.tab, type === t && styles.tabActive]}
              onPress={() => setType(t)}
            >
              <Text style={[styles.tabText, type === t && styles.tabTextActive]}>
                {t === "resume" ? "RESUME" : "COVER LETTER"}
              </Text>
            </TouchableOpacity>
          ))}
        </View>

        <Text style={styles.lbl}>PASTE YOUR {type.toUpperCase().replace("_", " ")}</Text>
        <TextInput
          testID="scan-content-input"
          style={styles.bigInput}
          value={content}
          onChangeText={setContent}
          multiline
          placeholder={`Paste your ${type.replace("_", " ")} text here. AI will critique it line-by-line and suggest rewrites.`}
          placeholderTextColor={colors.textSecondary}
        />
        <Text style={styles.charCount}>{content.length} / 8000 characters</Text>

        <TouchableOpacity
          testID="scan-btn"
          style={styles.cta}
          onPress={scan}
          disabled={loading}
          activeOpacity={0.85}
        >
          {loading ? <ActivityIndicator color={colors.textInverse} /> : (
            <>
              <Ionicons name="scan" size={18} color={colors.textInverse} />
              <Text style={styles.ctaText}>SCAN & RECOMMEND IMPROVEMENTS</Text>
            </>
          )}
        </TouchableOpacity>

        {result && (
          <View style={{ gap: spacing.md, marginTop: 8 }}>
            <View style={styles.scoreCard}>
              <Text style={styles.scoreLabel}>OVERALL ATS SCORE</Text>
              <Text style={[styles.scoreNum, { color: scoreColor(result.overall_score) }]}>{result.overall_score}</Text>
              <Text style={styles.scoreOf}>out of 100</Text>
            </View>

            <Section title="✅ STRENGTHS">
              {result.strengths.map((s, i) => <Text key={i} style={styles.bullet}>• {s}</Text>)}
            </Section>

            <Section title="⚠️ WEAKNESSES">
              {result.weaknesses.map((s, i) => <Text key={i} style={styles.bullet}>• {s}</Text>)}
            </Section>

            <Section title="✏️ SUGGESTED REWRITES">
              {result.rewrites.map((r, i) => (
                <View key={i} style={styles.rewriteCard}>
                  <Text style={styles.rewriteLabel}>BEFORE</Text>
                  <Text style={styles.rewriteText}>{r.before}</Text>
                  <Text style={[styles.rewriteLabel, { color: colors.primary, marginTop: 6 }]}>AFTER</Text>
                  <Text style={[styles.rewriteText, { color: colors.textPrimary }]}>{r.after}</Text>
                  <Text style={styles.rewriteWhy}>↳ {r.why}</Text>
                </View>
              ))}
            </Section>

            {result.ats_keywords_missing.length > 0 && (
              <Section title="🔑 ATS KEYWORDS MISSING">
                <View style={styles.chipRow}>
                  {result.ats_keywords_missing.map((k, i) => (
                    <View key={i} style={styles.kwChip}><Text style={styles.kwText}>{k}</Text></View>
                  ))}
                </View>
              </Section>
            )}

            <Section title="🎯 NEXT ACTION">
              <Text style={[styles.bullet, { color: colors.textPrimary }]}>{result.next_action}</Text>
            </Section>
          </View>
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const Section = ({ title, children }: any) => (
  <View style={styles.section}>
    <Text style={styles.sectionTitle}>{title}</Text>
    <View style={{ gap: 6 }}>{children}</View>
  </View>
);

const styles = StyleSheet.create({
  statusBar: {
    flexDirection: "row", alignItems: "center", gap: 12,
    backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1,
    borderRadius: radius.md, padding: spacing.md,
  },
  statusText: { color: colors.textPrimary, fontWeight: "800", fontSize: 13, letterSpacing: 0.5 },
  statusSub: { color: colors.textSecondary, fontSize: 11, marginTop: 2 },
  tabs: { flexDirection: "row", gap: 8 },
  tab: { flex: 1, paddingVertical: 10, alignItems: "center", borderRadius: radius.sm, backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1 },
  tabActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  tabText: { color: colors.textSecondary, fontSize: 11, fontWeight: "900", letterSpacing: 1.5 },
  tabTextActive: { color: colors.textInverse },
  lbl: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700" },
  bigInput: {
    backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1,
    borderRadius: radius.md, color: colors.textPrimary, padding: 12, fontSize: 13,
    minHeight: 200, textAlignVertical: "top", lineHeight: 18,
  },
  charCount: { color: colors.textSecondary, fontSize: 10, textAlign: "right" },
  cta: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8, backgroundColor: colors.primary, paddingVertical: 16, borderRadius: radius.md, minHeight: 56 },
  ctaText: { color: colors.textInverse, fontWeight: "900", letterSpacing: 1.5, fontSize: 13 },
  scoreCard: {
    backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1,
    borderRadius: radius.md, padding: 24, alignItems: "center",
  },
  scoreLabel: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700" },
  scoreNum: { fontSize: 64, fontWeight: "900", letterSpacing: -2, marginVertical: 4 },
  scoreOf: { color: colors.textSecondary, fontSize: 12 },
  section: { backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md, padding: spacing.md, gap: 10 },
  sectionTitle: { color: colors.primary, fontSize: 11, fontWeight: "900", letterSpacing: 1.5 },
  bullet: { color: colors.textSecondary, fontSize: 13, lineHeight: 19 },
  rewriteCard: { backgroundColor: colors.background, borderColor: colors.border, borderWidth: 1, borderRadius: radius.sm, padding: 10, gap: 2 },
  rewriteLabel: { color: colors.textSecondary, fontSize: 9, fontWeight: "900", letterSpacing: 1.5 },
  rewriteText: { color: colors.textSecondary, fontSize: 13, lineHeight: 18 },
  rewriteWhy: { color: colors.primary, fontSize: 11, fontStyle: "italic", marginTop: 4 },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 4 },
  kwChip: { backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1, paddingHorizontal: 8, paddingVertical: 4, borderRadius: 100 },
  kwText: { color: colors.textPrimary, fontSize: 11, fontWeight: "700" },
});
