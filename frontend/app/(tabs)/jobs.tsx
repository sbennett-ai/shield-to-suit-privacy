import { useEffect, useState, useCallback } from "react";
import {
  View,
  Text,
  FlatList,
  TouchableOpacity,
  StyleSheet,
  RefreshControl,
  ActivityIndicator,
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

export default function JobsScreen() {
  const router = useRouter();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await api.get("/jobs");
      setJobs(res.data);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load])
  );

  useEffect(() => {
    load();
  }, [load]);

  const onRefresh = () => {
    setRefreshing(true);
    load();
  };

  const openJob = (id: string) => {
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    router.push(`/job/${id}`);
  };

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
          <Text style={styles.statsValue}>{jobs.length}</Text>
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

      <FlatList
        data={jobs}
        keyExtractor={(item) => item.id}
        contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: 80 }}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={onRefresh}
            tintColor={colors.primary}
          />
        }
        renderItem={({ item }) => {
          const accent = categoryColor(item.category);
          const isFire = accent === colors.fire;
          return (
            <TouchableOpacity
              testID={`job-card-${item.id}`}
              onPress={() => openJob(item.id)}
              activeOpacity={0.85}
              style={[styles.card, { borderLeftColor: accent, borderLeftWidth: 4 }]}
            >
              <View style={styles.cardHeader}>
                <Text style={styles.cardTitle} numberOfLines={2}>{item.title}</Text>
                <Ionicons
                  name={isFire ? "flame" : "shield-checkmark"}
                  size={18}
                  color={accent}
                />
              </View>
              <Text style={styles.agency}>{item.agency}</Text>
              <View style={styles.row}>
                <Ionicons name="location-outline" size={14} color={colors.textSecondary} />
                <Text style={styles.meta}>{item.location}</Text>
              </View>
              <View style={styles.salaryRow}>
                <Text style={[styles.salary, { color: accent }]}>
                  ${(item.salary_min / 1000).toFixed(0)}K – ${(item.salary_max / 1000).toFixed(0)}K
                </Text>
                <View style={[styles.badge, { borderColor: accent, backgroundColor: accent + "22" }]}>
                  <Text style={[styles.badgeText, { color: accent }]}>{item.category.toUpperCase()}</Text>
                </View>
              </View>
            </TouchableOpacity>
          );
        }}
        ListEmptyComponent={
          <View style={styles.empty}>
            <Ionicons name="search" size={48} color={colors.textSecondary} />
            <Text style={styles.emptyText}>No jobs found</Text>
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
  agency: { color: colors.textSecondary, fontSize: 14 },
  row: { flexDirection: "row", alignItems: "center", gap: 4 },
  meta: { color: colors.textSecondary, fontSize: 13 },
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
  emptyText: { color: colors.textSecondary, fontSize: 14 },
});
