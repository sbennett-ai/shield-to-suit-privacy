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

type Template = { id: string; title: string; subtitle: string; icon: any; type: string };
type TemplateDetail = Template & { body: string; placeholders: string[] };

export default function TemplatesScreen() {
  const router = useRouter();
  const [type, setType] = useState<"resume" | "cover_letter">("resume");
  const [list, setList] = useState<Template[]>([]);
  const [loading, setLoading] = useState(false);
  const [picked, setPicked] = useState<TemplateDetail | null>(null);
  const [fields, setFields] = useState<Record<string, string>>({});

  useEffect(() => {
    setLoading(true);
    api.get(`/templates?type=${type}`)
      .then(r => setList(r.data))
      .catch(() => Alert.alert("Couldn't load"))
      .finally(() => setLoading(false));
  }, [type]);

  const pick = async (t: Template) => {
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    setLoading(true);
    try {
      const res = await api.get(`/templates/${t.id}`);
      setPicked(res.data);
      setFields({});
    } catch {
      Alert.alert("Couldn't load template");
    } finally {
      setLoading(false);
    }
  };

  const render = async () => {
    if (!picked) return;
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
    setLoading(true);
    try {
      const res = await api.post("/templates/render", { template_id: picked.id, fields, save: true });
      setLoading(false);
      router.push(`/generated/${res.data.id}`);
    } catch (e: any) {
      Alert.alert("Couldn't generate", e?.response?.data?.detail || "Try again");
      setLoading(false);
    }
  };

  if (picked) {
    return (
      <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.background }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <View style={styles.headerBar}>
          <TouchableOpacity onPress={() => setPicked(null)} style={styles.backBtn}>
            <Ionicons name="chevron-back" size={20} color={colors.textPrimary} />
            <Text style={styles.backText}>BACK</Text>
          </TouchableOpacity>
          <Text style={styles.headerTitle} numberOfLines={1}>{picked.title}</Text>
          <View style={{ width: 60 }} />
        </View>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: 100 }} keyboardShouldPersistTaps="handled">
          <Text style={styles.intro}>Fill in the blanks. Anything you skip will be replaced with "(fill in)" so you can edit it later.</Text>
          {picked.placeholders.map((ph) => (
            <View key={ph}>
              <Text style={styles.lbl}>{ph.replace(/_/g, " ").toUpperCase()}</Text>
              <TextInput
                style={[styles.input, ph.startsWith("summary") || ph.includes("bullet") || ph.includes("accomplishment") || ph.includes("why") ? { minHeight: 80, textAlignVertical: "top" } : null]}
                value={fields[ph] || ""}
                onChangeText={(v) => setFields({ ...fields, [ph]: v })}
                placeholder={`Enter ${ph.replace(/_/g, " ")}`}
                placeholderTextColor={colors.textSecondary}
                multiline={ph.includes("bullet") || ph.includes("summary") || ph.includes("accomplishment") || ph.includes("why")}
              />
            </View>
          ))}
          <TouchableOpacity testID="render-template-btn" style={styles.cta} onPress={render} disabled={loading}>
            {loading ? <ActivityIndicator color={colors.textInverse} /> : (
              <>
                <Ionicons name="document-text" size={18} color={colors.textInverse} />
                <Text style={styles.ctaText}>BUILD MY {picked.type === "resume" ? "RESUME" : "COVER LETTER"}</Text>
              </>
            )}
          </TouchableOpacity>
          <Text style={styles.note}>100% FREE · No AI cost · Saved to your Documents tab</Text>
        </ScrollView>
      </KeyboardAvoidingView>
    );
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <View style={styles.tabs}>
        {(["resume", "cover_letter"] as const).map((t) => (
          <TouchableOpacity
            key={t}
            testID={`tab-${t}`}
            style={[styles.tab, type === t && styles.tabActive]}
            onPress={() => setType(t)}
          >
            <Text style={[styles.tabText, type === t && styles.tabTextActive]}>
              {t === "resume" ? "RESUME" : "COVER LETTER"}
            </Text>
          </TouchableOpacity>
        ))}
      </View>
      {loading ? (
        <ActivityIndicator color={colors.primary} style={{ marginTop: 60 }} size="large" />
      ) : (
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: 12, paddingBottom: 80 }}>
          <Text style={styles.heading}>FREE Templates · No AI needed</Text>
          <Text style={styles.sub}>Pick a layout, fill the blanks, print. Want AI to write it for you instead? Use the resume button on any job.</Text>
          {list.map((t) => (
            <TouchableOpacity
              key={t.id}
              testID={`template-${t.id}`}
              activeOpacity={0.85}
              style={styles.card}
              onPress={() => pick(t)}
            >
              <View style={styles.iconBox}>
                <Ionicons name={t.icon as any} size={26} color={colors.primary} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.cardTitle}>{t.title}</Text>
                <Text style={styles.cardSub}>{t.subtitle}</Text>
              </View>
              <Ionicons name="chevron-forward" size={20} color={colors.textSecondary} />
            </TouchableOpacity>
          ))}
        </ScrollView>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  tabs: { flexDirection: "row", padding: spacing.md, gap: 8, backgroundColor: colors.surface, borderBottomColor: colors.border, borderBottomWidth: 1 },
  tab: { flex: 1, paddingVertical: 10, alignItems: "center", borderRadius: radius.sm, backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1 },
  tabActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  tabText: { color: colors.textSecondary, fontSize: 11, fontWeight: "900", letterSpacing: 1.5 },
  tabTextActive: { color: colors.textInverse },
  heading: { color: colors.primary, fontSize: 12, fontWeight: "900", letterSpacing: 1.5 },
  sub: { color: colors.textSecondary, fontSize: 13, lineHeight: 18, marginBottom: 4 },
  card: {
    flexDirection: "row", gap: 12, alignItems: "center",
    backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1,
    borderRadius: radius.md, padding: spacing.md,
  },
  iconBox: {
    width: 48, height: 48, borderRadius: 12,
    backgroundColor: colors.primary + "22", alignItems: "center", justifyContent: "center",
  },
  cardTitle: { color: colors.textPrimary, fontSize: 15, fontWeight: "800" },
  cardSub: { color: colors.textSecondary, fontSize: 12, marginTop: 2, lineHeight: 16 },

  // Detail/edit view
  headerBar: { flexDirection: "row", alignItems: "center", padding: 12, borderBottomColor: colors.border, borderBottomWidth: 1, backgroundColor: colors.surface, gap: 8 },
  backBtn: { flexDirection: "row", alignItems: "center", gap: 4, padding: 4 },
  backText: { color: colors.textPrimary, fontWeight: "800", fontSize: 12, letterSpacing: 1 },
  headerTitle: { color: colors.textPrimary, fontSize: 14, fontWeight: "800", flex: 1, textAlign: "center" },
  intro: { color: colors.textSecondary, fontSize: 13, lineHeight: 18 },
  lbl: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700", marginBottom: 4 },
  input: { backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.sm, color: colors.textPrimary, padding: 12, fontSize: 14 },
  cta: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8, backgroundColor: colors.primary, paddingVertical: 16, borderRadius: radius.sm },
  ctaText: { color: colors.textInverse, fontWeight: "900", letterSpacing: 1.5, fontSize: 13 },
  note: { color: colors.textSecondary, fontSize: 11, textAlign: "center", marginTop: 4 },
});
