import { useEffect, useState } from "react";
import { View, Text, ScrollView, TouchableOpacity, StyleSheet, ActivityIndicator, Alert, Linking } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { colors, spacing, radius } from "../src/theme";
import { api } from "../src/api";

type CompareJob = {
  id: string; title: string; agency: string; location: string; category: string;
  salary_min: number; salary_max: number; salary_mid: number;
  requirements: string[]; apply_url: string; description_preview: string;
  match_score: number; match_reason: string;
};
type CompareRow = { label: string; key: keyof CompareJob; winner_idx: number };

export default function CompareScreen() {
  const params = useLocalSearchParams<{ ids?: string }>();
  const router = useRouter();
  const ids = (params.ids || "").split(",").filter(Boolean);
  const [data, setData] = useState<{ jobs: CompareJob[]; rows: CompareRow[] } | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (ids.length < 2) { Alert.alert("Need 2+ jobs", "Pick at least 2 jobs to compare"); router.back(); return; }
    api.post("/jobs/compare", { job_ids: ids })
      .then(r => setData(r.data))
      .catch(e => Alert.alert("Couldn't compare", e?.response?.data?.detail || "Try again"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <View style={styles.loading}><ActivityIndicator size="large" color={colors.primary} /></View>;
  if (!data) return null;

  const Cell = ({ jobIdx, value, isWinner }: any) => (
    <View style={[styles.cell, isWinner && styles.cellWinner]}>
      {isWinner && <Ionicons name="trophy" size={10} color="#FBBF24" style={{ position: "absolute", top: 4, right: 4 }} />}
      <Text style={[styles.cellText, isWinner && { color: colors.textPrimary, fontWeight: "900" }]} numberOfLines={2}>{value}</Text>
    </View>
  );

  return (
    <ScrollView style={{ flex: 1, backgroundColor: colors.background }} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: 60 }}>
      <Text style={styles.h}>SIDE-BY-SIDE · {data.jobs.length} jobs</Text>

      {/* Header row: titles */}
      <View style={styles.headerRow}>
        {data.jobs.map((j, i) => (
          <View key={j.id} style={styles.headerCell}>
            <Text style={styles.headerTitle} numberOfLines={2}>{j.title}</Text>
            <Text style={styles.headerAgency} numberOfLines={1}>{j.agency}</Text>
            <Text style={styles.headerLoc} numberOfLines={1}>📍 {j.location}</Text>
          </View>
        ))}
      </View>

      {/* Stat rows */}
      {data.rows.map((row, ri) => (
        <View key={ri} style={styles.statRow}>
          <Text style={styles.rowLabel}>{row.label.toUpperCase()}</Text>
          <View style={styles.statCells}>
            {data.jobs.map((j, ji) => {
              const v = j[row.key];
              const display = row.key === "salary_min" || row.key === "salary_max" || row.key === "salary_mid"
                ? `$${(Number(v) / 1000).toFixed(0)}K`
                : row.key === "match_score" ? `${v}%`
                : String(v);
              return <Cell key={j.id} jobIdx={ji} value={display} isWinner={ji === row.winner_idx} />;
            })}
          </View>
        </View>
      ))}

      {/* Requirements row */}
      <View style={styles.statRow}>
        <Text style={styles.rowLabel}>TOP REQUIREMENTS</Text>
        <View style={styles.statCells}>
          {data.jobs.map(j => (
            <View key={j.id} style={styles.cellTall}>
              {j.requirements.length === 0 ? <Text style={styles.cellText}>—</Text> :
                j.requirements.slice(0, 4).map((r, i) => (
                  <Text key={i} style={styles.bullet}>• {r}</Text>
                ))}
            </View>
          ))}
        </View>
      </View>

      {/* Apply buttons */}
      <View style={styles.statRow}>
        <Text style={styles.rowLabel}>APPLY</Text>
        <View style={styles.statCells}>
          {data.jobs.map(j => (
            <TouchableOpacity
              key={j.id}
              style={styles.applyBtn}
              onPress={() => j.apply_url && Linking.openURL(j.apply_url)}
            >
              <Text style={styles.applyText}>OPEN →</Text>
            </TouchableOpacity>
          ))}
        </View>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.background },
  h: { color: colors.primary, fontSize: 12, fontWeight: "900", letterSpacing: 1.5 },
  headerRow: { flexDirection: "row", gap: 6 },
  headerCell: {
    flex: 1, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md,
    padding: 10, gap: 2, minHeight: 80,
  },
  headerTitle: { color: colors.textPrimary, fontWeight: "800", fontSize: 12 },
  headerAgency: { color: colors.textSecondary, fontSize: 10, marginTop: 2 },
  headerLoc: { color: colors.primary, fontSize: 10, marginTop: 2 },
  statRow: { gap: 6 },
  rowLabel: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700" },
  statCells: { flexDirection: "row", gap: 6 },
  cell: {
    flex: 1, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.sm,
    padding: 10, alignItems: "center", justifyContent: "center", minHeight: 50, position: "relative",
  },
  cellTall: {
    flex: 1, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.sm,
    padding: 8, gap: 3, minHeight: 80,
  },
  cellWinner: { borderColor: "#FBBF24", backgroundColor: "rgba(251,191,36,0.08)" },
  cellText: { color: colors.textPrimary, fontSize: 14, fontWeight: "700", textAlign: "center" },
  bullet: { color: colors.textSecondary, fontSize: 10, lineHeight: 14 },
  applyBtn: { flex: 1, backgroundColor: colors.primary, padding: 10, borderRadius: radius.sm, alignItems: "center" },
  applyText: { color: colors.textInverse, fontWeight: "900", fontSize: 11, letterSpacing: 1 },
});
