import { useEffect, useState } from "react";
import { View, Text, ScrollView, TouchableOpacity, StyleSheet, ActivityIndicator, TextInput, Alert, KeyboardAvoidingView, Platform } from "react-native";
import { useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { colors, spacing, radius } from "../src/theme";
import { api } from "../src/api";

type Q = { q: string; category: string; tip: string };
type Grade = { score: number; strengths: string[]; improvements: string[]; model_answer: string };

export default function InterviewScreen() {
  const router = useRouter();
  const [role, setRole] = useState("Police Officer");
  const [difficulty, setDifficulty] = useState<"easy" | "medium" | "hard">("medium");
  const [session, setSession] = useState<{ id: string; questions: Q[]; intro: string } | null>(null);
  const [idx, setIdx] = useState(0);
  const [answer, setAnswer] = useState("");
  const [grade, setGrade] = useState<Grade | null>(null);
  const [loading, setLoading] = useState(false);

  const start = async () => {
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
    setLoading(true);
    try {
      const res = await api.post("/interview/start", { role, difficulty });
      setSession({ id: res.data.session_id, questions: res.data.questions, intro: res.data.intro });
      setIdx(0); setAnswer(""); setGrade(null);
    } catch (e: any) {
      Alert.alert("Couldn't start", e?.response?.data?.detail || "Try again");
    } finally { setLoading(false); }
  };

  const submit = async () => {
    if (!session || answer.trim().length < 20) {
      Alert.alert("Need more", "Give a fuller answer (20+ chars).");
      return;
    }
    setLoading(true);
    try {
      const res = await api.post("/interview/grade", { session_id: session.id, question: session.questions[idx].q, answer });
      setGrade(res.data);
    } catch (e: any) { Alert.alert("Couldn't grade", e?.response?.data?.detail || "Try again"); }
    finally { setLoading(false); }
  };

  const next = () => {
    if (!session) return;
    if (idx + 1 >= session.questions.length) {
      Alert.alert("Done!", "You finished the oral board. Run another one?", [
        { text: "Done", onPress: () => router.back() },
        { text: "Another", onPress: () => { setSession(null); setGrade(null); setAnswer(""); } },
      ]);
      return;
    }
    setIdx(i => i + 1); setAnswer(""); setGrade(null);
  };

  if (!session) {
    return (
      <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.background }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md }} keyboardShouldPersistTaps="handled">
          <Text style={styles.h}>MOCK ORAL BOARD</Text>
          <Text style={styles.sub}>5 AI-generated questions tailored to your role. Answer one at a time, get graded with strengths and rewrites.</Text>

          <Text style={styles.lbl}>ROLE</Text>
          <TextInput style={styles.input} value={role} onChangeText={setRole} placeholder="Police Sergeant, FBI Special Agent, Fire Captain..." placeholderTextColor={colors.textSecondary} />

          <Text style={styles.lbl}>DIFFICULTY</Text>
          <View style={styles.row}>
            {(["easy", "medium", "hard"] as const).map(d => (
              <TouchableOpacity key={d} style={[styles.chip, difficulty === d && styles.chipActive]} onPress={() => setDifficulty(d)}>
                <Text style={[styles.chipText, difficulty === d && { color: colors.textInverse }]}>{d.toUpperCase()}</Text>
              </TouchableOpacity>
            ))}
          </View>

          <TouchableOpacity testID="start-interview-btn" style={styles.cta} onPress={start} disabled={loading}>
            {loading ? <ActivityIndicator color={colors.textInverse} /> : (
              <><Ionicons name="mic" size={18} color={colors.textInverse} /><Text style={styles.ctaText}>START ORAL BOARD</Text></>
            )}
          </TouchableOpacity>
          <Text style={styles.note}>~10s to generate · Free for Founders/Premium · 1 free for everyone else</Text>
        </ScrollView>
      </KeyboardAvoidingView>
    );
  }

  const q = session.questions[idx];
  const scoreColor = grade ? (grade.score >= 80 ? "#10B981" : grade.score >= 60 ? "#F59E0B" : "#f87171") : colors.primary;

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.background }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: 120 }} keyboardShouldPersistTaps="handled">
        <View style={styles.progress}>
          <Text style={styles.progressText}>QUESTION {idx + 1} / {session.questions.length}</Text>
          <View style={styles.progressBar}><View style={[styles.progressFill, { width: `${((idx + 1) / session.questions.length) * 100}%` }]} /></View>
        </View>

        <View style={styles.qCard}>
          <Text style={styles.qCat}>{(q.category || "INTERVIEW").toUpperCase()}</Text>
          <Text style={styles.qText}>{q.q}</Text>
          {!!q.tip && <Text style={styles.qTip}>💡 {q.tip}</Text>}
        </View>

        <Text style={styles.lbl}>YOUR ANSWER</Text>
        <TextInput
          testID="interview-answer-input"
          style={styles.bigInput} value={answer} onChangeText={setAnswer}
          multiline placeholder="Speak your answer out loud first, then type the gist here. AI grades the substance, not grammar." placeholderTextColor={colors.textSecondary}
        />

        {!grade ? (
          <TouchableOpacity testID="submit-answer-btn" style={styles.cta} onPress={submit} disabled={loading}>
            {loading ? <ActivityIndicator color={colors.textInverse} /> : <Text style={styles.ctaText}>SUBMIT FOR GRADING</Text>}
          </TouchableOpacity>
        ) : (
          <View style={{ gap: spacing.md }}>
            <View style={[styles.scoreCard]}>
              <Text style={styles.lbl}>SCORE</Text>
              <Text style={[styles.scoreNum, { color: scoreColor }]}>{grade.score}</Text>
            </View>
            <Section title="✅ STRENGTHS">{grade.strengths.map((s, i) => <Text key={i} style={styles.bullet}>• {s}</Text>)}</Section>
            <Section title="🔧 IMPROVE">{grade.improvements.map((s, i) => <Text key={i} style={styles.bullet}>• {s}</Text>)}</Section>
            <Section title="⭐ MODEL ANSWER"><Text style={styles.bullet}>{grade.model_answer}</Text></Section>
            <TouchableOpacity testID="next-question-btn" style={styles.cta} onPress={next}>
              <Text style={styles.ctaText}>{idx + 1 >= session.questions.length ? "FINISH" : "NEXT QUESTION →"}</Text>
            </TouchableOpacity>
          </View>
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const Section = ({ title, children }: any) => (
  <View style={styles.section}><Text style={styles.sTitle}>{title}</Text><View style={{ gap: 4 }}>{children}</View></View>
);

const styles = StyleSheet.create({
  h: { color: colors.primary, fontSize: 14, fontWeight: "900", letterSpacing: 1.5 },
  sub: { color: colors.textSecondary, fontSize: 13, lineHeight: 18 },
  lbl: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700" },
  input: { backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.sm, color: colors.textPrimary, padding: 12, fontSize: 14 },
  bigInput: { backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md, color: colors.textPrimary, padding: 12, fontSize: 14, minHeight: 140, textAlignVertical: "top", lineHeight: 20 },
  row: { flexDirection: "row", gap: 6 },
  chip: { flex: 1, paddingVertical: 10, alignItems: "center", borderRadius: radius.sm, backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1 },
  chipActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { color: colors.textPrimary, fontSize: 11, fontWeight: "800", letterSpacing: 1 },
  cta: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8, backgroundColor: colors.primary, paddingVertical: 16, borderRadius: radius.md },
  ctaText: { color: colors.textInverse, fontWeight: "900", letterSpacing: 1.5 },
  note: { color: colors.textSecondary, fontSize: 11, textAlign: "center" },
  progress: { gap: 6 },
  progressText: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700" },
  progressBar: { height: 6, backgroundColor: colors.surfaceElevated, borderRadius: 100 },
  progressFill: { height: "100%", backgroundColor: colors.primary, borderRadius: 100 },
  qCard: { backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md, padding: spacing.md, gap: 6, borderLeftColor: colors.primary, borderLeftWidth: 4 },
  qCat: { color: colors.primary, fontSize: 10, fontWeight: "900", letterSpacing: 1.5 },
  qText: { color: colors.textPrimary, fontSize: 16, fontWeight: "700", lineHeight: 22 },
  qTip: { color: colors.textSecondary, fontSize: 12, fontStyle: "italic", marginTop: 4 },
  scoreCard: { alignItems: "center", padding: 20, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md },
  scoreNum: { fontSize: 56, fontWeight: "900", letterSpacing: -2 },
  section: { backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md, padding: spacing.md, gap: 8 },
  sTitle: { color: colors.primary, fontSize: 11, fontWeight: "900", letterSpacing: 1.5 },
  bullet: { color: colors.textPrimary, fontSize: 13, lineHeight: 19 },
});
