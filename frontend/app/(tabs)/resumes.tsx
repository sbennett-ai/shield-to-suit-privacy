import { useState, useCallback, useEffect } from "react";
import {
  View,
  Text,
  FlatList,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  Alert,
} from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { colors, spacing, radius } from "../../src/theme";
import { api } from "../../src/api";

type Doc = {
  id: string;
  type: "resume" | "cover_letter";
  title: string;
  ats_score: number;
  created_at: string;
};

export default function ResumesScreen() {
  const router = useRouter();
  const [docs, setDocs] = useState<Doc[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const res = await api.get("/ai/generated");
      setDocs(res.data);
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));
  useEffect(() => { load(); }, [load]);

  const remove = async (id: string) => {
    Alert.alert("Delete?", "This generated document will be removed.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Delete", style: "destructive", onPress: async () => {
          await api.delete(`/ai/generated/${id}`);
          await load();
        },
      },
    ]);
  };

  if (loading) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator color={colors.primary} size="large" />
      </View>
    );
  }

  return (
    <View style={styles.container} testID="resumes-screen">
      <FlatList
        data={docs}
        keyExtractor={(d) => d.id}
        contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: 100 }}
        renderItem={({ item }) => (
          <TouchableOpacity
            testID={`gen-${item.id}`}
            style={styles.card}
            onPress={() => router.push(`/generated/${item.id}`)}
            activeOpacity={0.85}
          >
            <View style={styles.cardLeft}>
              <View style={styles.iconWrap}>
                <Ionicons
                  name={item.type === "resume" ? "document-text" : "mail"}
                  size={20}
                  color={colors.primary}
                />
              </View>
              <View style={{ flex: 1, gap: 4 }}>
                <Text style={styles.title} numberOfLines={2}>{item.title}</Text>
                <View style={{ flexDirection: "row", gap: 12 }}>
                  <Text style={styles.meta}>
                    {item.type === "resume" ? "RESUME" : "COVER LETTER"}
                  </Text>
                  {item.type === "resume" && (
                    <Text style={[styles.meta, { color: colors.success }]}>
                      ATS {item.ats_score}%
                    </Text>
                  )}
                </View>
              </View>
            </View>
            <TouchableOpacity onPress={() => remove(item.id)} style={styles.iconBtn} testID={`del-gen-${item.id}`}>
              <Ionicons name="trash-outline" size={18} color={colors.danger} />
            </TouchableOpacity>
          </TouchableOpacity>
        )}
        ListEmptyComponent={
          <View style={styles.empty}>
            <Ionicons name="reader-outline" size={48} color={colors.textSecondary} />
            <Text style={styles.emptyText}>No documents yet</Text>
            <Text style={styles.emptySub}>Open a job and generate a tailored resume or cover letter</Text>
          </View>
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.background },
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.background },
  card: {
    flexDirection: "row",
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.md,
    alignItems: "center",
    gap: 10,
  },
  cardLeft: { flexDirection: "row", flex: 1, gap: 10, alignItems: "center" },
  iconWrap: {
    width: 40, height: 40, borderRadius: radius.sm,
    backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1,
    alignItems: "center", justifyContent: "center",
  },
  title: { color: colors.textPrimary, fontSize: 14, fontWeight: "700" },
  meta: { color: colors.textSecondary, fontSize: 10, fontWeight: "700", letterSpacing: 1 },
  iconBtn: {
    width: 38, height: 38, borderRadius: radius.sm,
    backgroundColor: colors.surfaceElevated, borderColor: colors.border, borderWidth: 1,
    alignItems: "center", justifyContent: "center",
  },
  empty: { alignItems: "center", padding: spacing.xl, gap: 8 },
  emptyText: { color: colors.textPrimary, fontSize: 16, fontWeight: "700" },
  emptySub: { color: colors.textSecondary, fontSize: 12, textAlign: "center", maxWidth: 280 },
});
