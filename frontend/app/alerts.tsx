import { useEffect, useState, useCallback } from "react";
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
  Modal,
} from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { colors, spacing, radius } from "../src/theme";
import { api } from "../src/api";

type AlertRow = {
  id: string;
  name: string;
  keywords: string;
  location: string;
  min_salary: number;
  category: string;
  notify_enabled: boolean;
  match_count: number;
  new_count: number;
};

const CATEGORIES = ["", "Law Enforcement", "Federal Law Enforcement", "Fire / EMS", "Corrections"];

export default function AlertsScreen() {
  const router = useRouter();
  const [alerts, setAlerts] = useState<AlertRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ name: "", keywords: "", location: "", min_salary: "100000", category: "", notify_enabled: true });

  const load = useCallback(async () => {
    try {
      const res = await api.get("/alerts");
      setAlerts(res.data);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  useEffect(() => { load(); }, [load]);

  const create = async () => {
    if (!form.name.trim()) {
      Alert.alert("Name required", "Give your alert a short name like 'Federal LE in Texas'");
      return;
    }
    try {
      await api.post("/alerts", { ...form, min_salary: parseInt(form.min_salary) || 100000 });
      setShowForm(false);
      setForm({ name: "", keywords: "", location: "", min_salary: "100000", category: "", notify_enabled: true });
      load();
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
    } catch (e: any) {
      Alert.alert("Couldn't save", e?.response?.data?.detail || "Try again");
    }
  };

  const remove = (id: string) => {
    Alert.alert("Delete alert?", "", [
      { text: "Cancel", style: "cancel" },
      { text: "Delete", style: "destructive", onPress: async () => {
        await api.delete(`/alerts/${id}`);
        load();
      }},
    ]);
  };

  const open = (id: string) => {
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    router.push(`/alert/${id}` as any);
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: 100 }}>
        <View style={styles.header}>
          <View style={{ flex: 1 }}>
            <Text style={styles.title}>JOB ALERTS</Text>
            <Text style={styles.sub}>Save searches like "Federal LE + $130K + Texas" — get notified when new jobs match.</Text>
          </View>
          <TouchableOpacity style={styles.addBtn} onPress={() => setShowForm(true)} testID="add-alert-btn">
            <Ionicons name="add" size={22} color={colors.textInverse} />
          </TouchableOpacity>
        </View>

        {loading ? <ActivityIndicator color={colors.primary} /> : alerts.length === 0 ? (
          <View style={styles.empty}>
            <Ionicons name="notifications-off" size={42} color={colors.textSecondary} />
            <Text style={styles.emptyText}>No saved alerts yet</Text>
            <Text style={styles.emptySub}>Tap + above to create your first one</Text>
          </View>
        ) : alerts.map((a) => (
          <TouchableOpacity key={a.id} style={styles.card} activeOpacity={0.85} onPress={() => open(a.id)} testID={`alert-${a.id}`}>
            <View style={{ flex: 1 }}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
                <Text style={styles.cardTitle}>{a.name}</Text>
                {a.new_count > 0 && (
                  <View style={styles.newBadge}><Text style={styles.newBadgeText}>{a.new_count} NEW</Text></View>
                )}
              </View>
              <Text style={styles.cardSub}>{a.match_count} matches · ${(a.min_salary/1000).toFixed(0)}K min{a.location ? ` · ${a.location}` : ""}{a.category ? ` · ${a.category}` : ""}</Text>
              {!!a.keywords && <Text style={styles.kw}>🔍 {a.keywords}</Text>}
            </View>
            <TouchableOpacity onPress={() => remove(a.id)} style={styles.iconBtn}>
              <Ionicons name="trash-outline" size={18} color={colors.danger} />
            </TouchableOpacity>
          </TouchableOpacity>
        ))}
      </ScrollView>

      <Modal visible={showForm} animationType="slide" transparent>
        <KeyboardAvoidingView style={{ flex: 1, justifyContent: "flex-end" }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
          <View style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.6)" }} />
          <View style={styles.sheet}>
            <View style={styles.sheetHeader}>
              <Text style={styles.sheetTitle}>NEW ALERT</Text>
              <TouchableOpacity onPress={() => setShowForm(false)}><Ionicons name="close" size={22} color={colors.textPrimary} /></TouchableOpacity>
            </View>
            <ScrollView contentContainerStyle={{ gap: 10, padding: spacing.md }} keyboardShouldPersistTaps="handled">
              <Field label="ALERT NAME" value={form.name} onChange={v => setForm({ ...form, name: v })} placeholder="e.g., Federal LE in Texas" />
              <Field label="KEYWORDS (comma-separated)" value={form.keywords} onChange={v => setForm({ ...form, keywords: v })} placeholder="federal, agent, investigator" />
              <Field label="LOCATION CONTAINS" value={form.location} onChange={v => setForm({ ...form, location: v })} placeholder="texas, california, dc..." />
              <Field label="MIN SALARY" value={form.min_salary} onChange={v => setForm({ ...form, min_salary: v })} numeric />
              <Text style={styles.lbl}>CATEGORY</Text>
              <View style={styles.catRow}>
                {CATEGORIES.map(c => (
                  <TouchableOpacity key={c || "any"} style={[styles.catChip, form.category === c && styles.catChipActive]} onPress={() => setForm({ ...form, category: c })}>
                    <Text style={[styles.catChipText, form.category === c && { color: colors.textInverse }]}>{c || "ANY"}</Text>
                  </TouchableOpacity>
                ))}
              </View>
              <TouchableOpacity style={styles.cta} onPress={create} testID="save-alert-btn">
                <Text style={styles.ctaText}>SAVE ALERT</Text>
              </TouchableOpacity>
            </ScrollView>
          </View>
        </KeyboardAvoidingView>
      </Modal>
    </View>
  );
}

function Field({ label, value, onChange, placeholder, numeric }: any) {
  return (
    <View>
      <Text style={styles.lbl}>{label}</Text>
      <TextInput style={styles.input} value={value} onChangeText={onChange} placeholder={placeholder} placeholderTextColor={colors.textSecondary} keyboardType={numeric ? "number-pad" : "default"} />
    </View>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: "row", alignItems: "flex-start", gap: 12 },
  title: { color: colors.primary, fontSize: 14, fontWeight: "900", letterSpacing: 1.5 },
  sub: { color: colors.textSecondary, fontSize: 13, lineHeight: 18, marginTop: 2 },
  addBtn: { width: 44, height: 44, borderRadius: 100, backgroundColor: colors.primary, alignItems: "center", justifyContent: "center" },
  empty: { alignItems: "center", padding: 40, gap: 8 },
  emptyText: { color: colors.textPrimary, fontSize: 16, fontWeight: "700" },
  emptySub: { color: colors.textSecondary, fontSize: 12 },
  card: { flexDirection: "row", alignItems: "center", gap: 10, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md, padding: spacing.md },
  cardTitle: { color: colors.textPrimary, fontSize: 15, fontWeight: "800" },
  cardSub: { color: colors.textSecondary, fontSize: 12, marginTop: 4 },
  kw: { color: colors.primary, fontSize: 11, marginTop: 4 },
  newBadge: { backgroundColor: "#10B981", paddingHorizontal: 6, paddingVertical: 2, borderRadius: 100 },
  newBadgeText: { color: "#fff", fontSize: 9, fontWeight: "900", letterSpacing: 1 },
  iconBtn: { width: 36, height: 36, borderRadius: radius.sm, alignItems: "center", justifyContent: "center" },
  sheet: { backgroundColor: colors.surface, borderTopLeftRadius: 24, borderTopRightRadius: 24, maxHeight: "85%" },
  sheetHeader: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", padding: spacing.md, borderBottomColor: colors.border, borderBottomWidth: 1 },
  sheetTitle: { color: colors.primary, fontSize: 13, fontWeight: "900", letterSpacing: 1.5 },
  lbl: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700", marginBottom: 4 },
  input: { backgroundColor: colors.background, borderColor: colors.border, borderWidth: 1, borderRadius: radius.sm, color: colors.textPrimary, padding: 12, fontSize: 14 },
  catRow: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  catChip: { paddingVertical: 6, paddingHorizontal: 10, borderRadius: 100, backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1 },
  catChipActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  catChipText: { color: colors.textPrimary, fontSize: 11, fontWeight: "700", letterSpacing: 0.5 },
  cta: { backgroundColor: colors.primary, paddingVertical: 14, borderRadius: radius.sm, alignItems: "center", marginTop: 8 },
  ctaText: { color: colors.textInverse, fontWeight: "900", letterSpacing: 1.5 },
});
