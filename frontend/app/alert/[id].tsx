import { useEffect, useState, useCallback } from "react";
import { View, Text, FlatList, TouchableOpacity, StyleSheet, ActivityIndicator } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { colors, spacing, radius, categoryColor } from "../../src/theme";
import { api } from "../../src/api";

type Match = {
  job: { id: string; title: string; agency: string; location: string; salary_min: number; salary_max: number; category: string };
  match_score: number;
  reason: string;
  is_new: boolean;
};

export default function AlertDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const [data, setData] = useState<{ alert: any; matches: Match[] } | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const res = await api.get(`/alerts/${id}/matches`);
      setData(res.data);
      // Mark seen so "NEW" badges clear next time
      await api.post(`/alerts/${id}/mark-seen`).catch(() => null);
    } catch {
      // swallow
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  if (loading) return <View style={styles.loading}><ActivityIndicator size="large" color={colors.primary} /></View>;
  if (!data) return <View style={styles.loading}><Text style={{ color: colors.textPrimary }}>Alert not found</Text></View>;

  const a = data.alert;
  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <View style={styles.header}>
        <TouchableOpacity onPress={() => router.back()} style={styles.iconBtn}>
          <Ionicons name="chevron-back" size={22} color={colors.textPrimary} />
        </TouchableOpacity>
        <View style={{ flex: 1 }}>
          <Text style={styles.title}>{a.name}</Text>
          <Text style={styles.sub}>
            {data.matches.length} match{data.matches.length === 1 ? "" : "es"} · ${(a.min_salary/1000).toFixed(0)}K min{a.location ? ` · ${a.location}` : ""}{a.category ? ` · ${a.category}` : ""}
          </Text>
        </View>
      </View>

      <FlatList
        data={data.matches}
        keyExtractor={(m) => m.job.id}
        contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: 80 }}
        renderItem={({ item }) => {
          const accent = categoryColor(item.job.category);
          const score = item.match_score;
          return (
            <TouchableOpacity
              testID={`alert-job-${item.job.id}`}
              activeOpacity={0.85}
              onPress={() => { Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light); router.push(`/job/${item.job.id}`); }}
              style={[styles.card, { borderLeftColor: accent, borderLeftWidth: 4 }]}
            >
              <View style={{ flex: 1 }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
                  <Text style={styles.cardTitle} numberOfLines={2}>{item.job.title}</Text>
                  {item.is_new && <View style={styles.newBadge}><Text style={styles.newText}>NEW</Text></View>}
                </View>
                <Text style={styles.cardMeta}>{item.job.agency} · {item.job.location}</Text>
                <Text style={styles.cardSalary}>${(item.job.salary_min/1000).toFixed(0)}K – ${(item.job.salary_max/1000).toFixed(0)}K</Text>
              </View>
              <View style={[
                styles.score,
                { backgroundColor: score >= 80 ? "#10B981" : score >= 65 ? "#F59E0B" : "#6B7280" }
              ]}>
                <Text style={styles.scoreText}>{score}%</Text>
              </View>
            </TouchableOpacity>
          );
        }}
        ListEmptyComponent={
          <View style={styles.empty}>
            <Ionicons name="search" size={42} color={colors.textSecondary} />
            <Text style={styles.emptyText}>No matches yet</Text>
            <Text style={styles.emptySub}>Tap "Find Me Jobs" on the Jobs tab to pull fresh listings, or loosen this alert's filters.</Text>
          </View>
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.background },
  header: { flexDirection: "row", alignItems: "center", padding: spacing.md, gap: 10, borderBottomColor: colors.border, borderBottomWidth: 1, backgroundColor: colors.surface },
  iconBtn: { width: 36, height: 36, borderRadius: radius.sm, alignItems: "center", justifyContent: "center", backgroundColor: colors.surfaceElevated },
  title: { color: colors.textPrimary, fontSize: 16, fontWeight: "900", letterSpacing: 0.5 },
  sub: { color: colors.textSecondary, fontSize: 12, marginTop: 2 },
  card: { flexDirection: "row", alignItems: "center", gap: 10, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md, padding: spacing.md },
  cardTitle: { color: colors.textPrimary, fontSize: 15, fontWeight: "800", flex: 1 },
  cardMeta: { color: colors.textSecondary, fontSize: 12, marginTop: 2 },
  cardSalary: { color: colors.primary, fontSize: 13, fontWeight: "800", marginTop: 4 },
  score: { paddingHorizontal: 10, paddingVertical: 6, borderRadius: 100, minWidth: 50, alignItems: "center" },
  scoreText: { color: "#fff", fontSize: 12, fontWeight: "900" },
  newBadge: { backgroundColor: "#10B981", paddingHorizontal: 6, paddingVertical: 2, borderRadius: 100 },
  newText: { color: "#fff", fontSize: 9, fontWeight: "900", letterSpacing: 1 },
  empty: { alignItems: "center", padding: 40, gap: 8 },
  emptyText: { color: colors.textPrimary, fontSize: 16, fontWeight: "700" },
  emptySub: { color: colors.textSecondary, fontSize: 12, textAlign: "center" },
});
