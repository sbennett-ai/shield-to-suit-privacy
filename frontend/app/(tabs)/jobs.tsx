import { useEffect, useState, useCallback } from "react";
import {
  View,
  Text,
  FlatList,
  TouchableOpacity,
  StyleSheet,
  RefreshControl,
  ActivityIndicator,
  Alert,
} from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { colors, spacing, radius, categoryColor } from "../../src/theme";
import { api } from "../../src/api";

type Job = {
  id: string;
  title: string;
  agency: string;
  location: string;
  salary_min: number;
  salary_max: number;
  description: string;
  requirements: string[];
  category: string;
  apply_url: string;
};

type Match = { job: Job; match_score: number; reason: string };

const CATEGORIES = ["All", "Law Enforcement", "Federal Law Enforcement", "Fire / EMS", "Corrections"];

export default function JobsScreen() {
  const router = useRouter();
  const [matches, setMatches] = useState<Match[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [crawling, setCrawling] = useState(false);
  const [filter, setFilter] = useState<string>("All");
  const [compareMode, setCompareMode] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);

  const load = useCallback(async () => {
    try {
      const res = await api.get("/matches");
      setMatches(res.data || []);
    } catch (e) {
      // fallback for unauthenticated
      try {
        const res = await api.get("/jobs");
        setMatches((res.data || []).map((j: Job) => ({ job: j, match_score: 0, reason: "" })));
      } catch {}
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));
  useEffect(() => { load(); }, [load]);

  const onRefresh = () => {
    setRefreshing(true);
    load();
  };

  const findMeJobs = async () => {
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
    setCrawling(true);
    try {
      const res = await api.post("/jobs/find-me-jobs");
      setMatches(res.data.matches || []);
      Alert.alert(
        "Live Search Complete",
        `Pulled ${res.data.refreshed} new jobs and ranked them against your profile.`,
      );
    } catch (e: any) {
      Alert.alert("Search failed", e?.response?.data?.detail || "Try again");
    } finally {
      setCrawling(false);
    }
  };

  const openJob = (id: string) => {
    if (compareMode) {
      setSelected(prev => prev.includes(id) ? prev.filter(x => x !== id) : (prev.length >= 4 ? prev : [...prev, id]));
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
      return;
    }
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    router.push(`/job/${id}`);
  };

  const startCompare = () => {
    if (selected.length < 2) {
      Alert.alert("Pick at least 2 jobs", "Tap job cards to select 2-4 to compare.");
      return;
    }
    router.push(`/compare?ids=${selected.join(",")}` as any);
    setSelected([]);
    setCompareMode(false);
  };

  const filtered = matches.filter(m => filter === "All" || m.job.category === filter);

  if (loading) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator color={colors.primary} size="large" />
      </View>
    );
  }

  return (
    <View style={styles.container} testID="jobs-screen">
      <View style={styles.statsBar}>
        <View>
          <Text style={styles.statsLabel}>OPEN POSITIONS</Text>
          <Text style={styles.statsValue}>{filtered.length}</Text>
        </View>
        <View>
          <Text style={styles.statsLabel}>FILTER</Text>
          <Text style={[styles.statsValue, { color: colors.primary }]}>$100K+</Text>
        </View>
        <View>
          <Text style={styles.statsLabel}>SECTOR</Text>
          <Text style={styles.statsValue}>PUBLIC SAFETY</Text>
        </View>
      </View>

      <View style={styles.toolRow}>
        <TouchableOpacity
          testID="find-me-jobs-btn"
          onPress={findMeJobs}
          activeOpacity={0.85}
          disabled={crawling}
          style={[styles.findBtn, { flex: 2 }]}
        >
          {crawling ? (
            <ActivityIndicator color={colors.textInverse} />
          ) : (
            <>
              <Ionicons name="sparkles" size={16} color={colors.textInverse} />
              <Text style={styles.findText}>FIND ME JOBS</Text>
            </>
          )}
        </TouchableOpacity>
        <TouchableOpacity
          testID="alerts-btn"
          onPress={() => router.push("/alerts" as any)}
          style={styles.toolBtn}
        >
          <Ionicons name="notifications" size={18} color={colors.primary} />
        </TouchableOpacity>
        <TouchableOpacity
          testID="compare-toggle-btn"
          onPress={() => { setCompareMode(!compareMode); setSelected([]); }}
          style={[styles.toolBtn, compareMode && { backgroundColor: colors.primary, borderColor: colors.primary }]}
        >
          <Ionicons name="git-compare" size={18} color={compareMode ? colors.textInverse : colors.primary} />
        </TouchableOpacity>
      </View>

      {compareMode && (
        <View style={styles.compareBar}>
          <Text style={styles.compareText}>
            {selected.length === 0 ? "Tap 2-4 jobs to compare" : `${selected.length} selected`}
          </Text>
          <TouchableOpacity onPress={startCompare} style={styles.compareGo} disabled={selected.length < 2}>
            <Text style={[styles.compareGoText, selected.length < 2 && { opacity: 0.5 }]}>COMPARE →</Text>
          </TouchableOpacity>
        </View>
      )}

      <View style={styles.filterRow}>
        {CATEGORIES.map((c) => (
          <TouchableOpacity
            key={c}
            testID={`filter-${c}`}
            onPress={() => setFilter(c)}
            style={[styles.chip, filter === c && styles.chipActive]}
            activeOpacity={0.8}
          >
            <Text style={[styles.chipText, filter === c && styles.chipTextActive]} numberOfLines={1}>
              {c.toUpperCase()}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      <FlatList
        data={filtered}
        keyExtractor={(item) => item.job.id}
        contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: 80 }}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={onRefresh}
            tintColor={colors.primary}
          />
        }
        renderItem={({ item }) => {
          const accent = categoryColor(item.job.category);
          const isFire = accent === colors.fire;
          const score = item.match_score;
          const isSelected = selected.includes(item.job.id);
          return (
            <TouchableOpacity
              testID={`job-card-${item.job.id}`}
              onPress={() => openJob(item.job.id)}
              activeOpacity={0.85}
              style={[
                styles.card,
                { borderLeftColor: accent, borderLeftWidth: 4 },
                isSelected && { borderColor: colors.primary, borderWidth: 2, backgroundColor: "rgba(37,99,235,0.08)" },
              ]}
            >
              {compareMode && (
                <View style={[styles.checkBox, isSelected && styles.checkBoxOn]}>
                  {isSelected && <Ionicons name="checkmark" size={14} color="#fff" />}
                </View>
              )}
              <View style={styles.cardHeader}>
                <Text style={styles.cardTitle} numberOfLines={2}>{item.job.title}</Text>
                {score > 0 && (
                  <View style={[
                    styles.scoreBadge,
                    { backgroundColor: score >= 80 ? "#10B981" : score >= 65 ? "#F59E0B" : "#6B7280" }
                  ]}>
                    <Text style={styles.scoreText}>{score}%</Text>
                  </View>
                )}
              </View>
              <Text style={styles.agency}>{item.job.agency}</Text>
              <View style={styles.row}>
                <Ionicons name="location-outline" size={14} color={colors.textSecondary} />
                <Text style={styles.meta}>{item.job.location}</Text>
              </View>
              {!!item.reason && (
                <Text style={styles.reason} numberOfLines={1}>{item.reason}</Text>
              )}
              <View style={styles.salaryRow}>
                <Text style={[styles.salary, { color: accent }]}>
                  ${(item.job.salary_min / 1000).toFixed(0)}K – ${(item.job.salary_max / 1000).toFixed(0)}K
                </Text>
                <View style={styles.row}>
                  <Ionicons
                    name={isFire ? "flame" : "shield-checkmark"}
                    size={14}
                    color={accent}
                  />
                  <View style={[styles.badge, { borderColor: accent, backgroundColor: accent + "22" }]}>
                    <Text style={[styles.badgeText, { color: accent }]}>{item.job.category.toUpperCase()}</Text>
                  </View>
                </View>
              </View>
            </TouchableOpacity>
          );
        }}
        ListEmptyComponent={
          <View style={styles.empty}>
            <Ionicons name="search" size={48} color={colors.textSecondary} />
            <Text style={styles.emptyText}>No jobs in this filter — try "All" or hit Find Me Jobs</Text>
          </View>
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.background },
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.background },
  statsBar: {
    flexDirection: "row",
    justifyContent: "space-between",
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
    borderBottomColor: colors.border,
    borderBottomWidth: 1,
    backgroundColor: colors.surface,
  },
  statsLabel: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700" },
  statsValue: { color: colors.textPrimary, fontSize: 16, fontWeight: "900", marginTop: 4 },
  findBtn: {
    flexDirection: "row",
    backgroundColor: colors.primary,
    marginHorizontal: spacing.md,
    marginTop: spacing.md,
    paddingVertical: 14,
    borderRadius: radius.sm,
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    minHeight: 48,
  },
  findText: { color: colors.textInverse, fontWeight: "900", letterSpacing: 1.5, fontSize: 12 },
  toolRow: { flexDirection: "row", paddingHorizontal: spacing.md, paddingTop: spacing.md, gap: 6 },
  toolBtn: {
    width: 48, height: 48, borderRadius: radius.sm,
    alignItems: "center", justifyContent: "center",
    backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1,
  },
  compareBar: {
    flexDirection: "row", alignItems: "center", justifyContent: "space-between",
    paddingHorizontal: spacing.md, paddingVertical: 10,
    backgroundColor: "rgba(37,99,235,0.12)",
  },
  compareText: { color: colors.primary, fontSize: 12, fontWeight: "800", letterSpacing: 0.5 },
  compareGo: { backgroundColor: colors.primary, paddingHorizontal: 14, paddingVertical: 8, borderRadius: 100 },
  compareGoText: { color: colors.textInverse, fontSize: 11, fontWeight: "900", letterSpacing: 1 },
  checkBox: {
    position: "absolute", top: 10, right: 10,
    width: 24, height: 24, borderRadius: 6,
    borderWidth: 2, borderColor: colors.border,
    alignItems: "center", justifyContent: "center",
    backgroundColor: colors.surface,
    zIndex: 10,
  },
  checkBoxOn: { backgroundColor: colors.primary, borderColor: colors.primary },
  filterRow: {
    flexDirection: "row",
    paddingHorizontal: spacing.md,
    paddingTop: spacing.md,
    gap: 6,
    flexWrap: "wrap",
  },
  chip: {
    paddingVertical: 6,
    paddingHorizontal: 10,
    borderRadius: 100,
    backgroundColor: colors.surfaceElevated,
    borderColor: colors.border,
    borderWidth: 1,
  },
  chipActive: {
    backgroundColor: colors.primary,
    borderColor: colors.primary,
  },
  chipText: { color: colors.textSecondary, fontSize: 10, fontWeight: "800", letterSpacing: 0.5 },
  chipTextActive: { color: colors.textInverse },
  card: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
    gap: 6,
  },
  cardHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", gap: 8 },
  cardTitle: { color: colors.textPrimary, fontSize: 17, fontWeight: "800", flex: 1 },
  scoreBadge: {
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 100,
    minWidth: 44,
    alignItems: "center",
  },
  scoreText: { color: "#fff", fontWeight: "900", fontSize: 11 },
  agency: { color: colors.textSecondary, fontSize: 14 },
  row: { flexDirection: "row", alignItems: "center", gap: 4 },
  meta: { color: colors.textSecondary, fontSize: 13 },
  reason: { color: colors.primary, fontSize: 11, fontStyle: "italic", marginTop: 2 },
  salaryRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginTop: 8,
    paddingTop: 10,
    borderTopColor: colors.border,
    borderTopWidth: 1,
  },
  salary: { color: colors.primary, fontSize: 16, fontWeight: "900", letterSpacing: 0.5 },
  badge: {
    backgroundColor: colors.surfaceElevated,
    borderColor: colors.border,
    borderWidth: 1,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 4,
  },
  badgeText: { color: colors.textSecondary, fontSize: 9, fontWeight: "700", letterSpacing: 1 },
  empty: { alignItems: "center", justifyContent: "center", padding: spacing.xl, gap: 12 },
  emptyText: { color: colors.textSecondary, fontSize: 14, textAlign: "center" },
});
