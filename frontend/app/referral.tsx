import { useEffect, useState } from "react";
import { View, Text, ScrollView, TouchableOpacity, StyleSheet, ActivityIndicator, Alert, Share, Platform } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import * as Clipboard from "expo-clipboard";
import * as Haptics from "expo-haptics";
import { colors, spacing, radius } from "../src/theme";
import { api } from "../src/api";

type RefData = { code: string; share_url: string; share_text: string; referrals: number; next_reward_at: number | null; rewards_unlocked: string[] };
type Leader = { first_name: string; ref_count: number };

export default function ReferralScreen() {
  const [data, setData] = useState<RefData | null>(null);
  const [board, setBoard] = useState<Leader[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      api.get("/referral/code").then(r => setData(r.data)),
      api.get("/referral/leaderboard").then(r => setBoard(r.data)).catch(() => null),
    ]).finally(() => setLoading(false));
  }, []);

  const copy = async () => {
    if (!data) return;
    await Clipboard.setStringAsync(data.share_url);
    Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
    Alert.alert("Copied!", "Link copied to clipboard.");
  };

  const share = async () => {
    if (!data) return;
    try {
      await Share.share({ message: data.share_text, url: data.share_url, title: "Shield To Suit" });
    } catch {}
  };

  if (loading || !data) return <View style={styles.loading}><ActivityIndicator size="large" color={colors.primary} /></View>;

  const tiers = [
    { count: 3, label: "FOUNDER BADGE", icon: "🛡️", unlocked: data.referrals >= 3 },
    { count: 5, label: "FREE PREMIUM YEAR", icon: "⭐", unlocked: data.referrals >= 5 },
    { count: 10, label: "CUSTOM RECRUITER BADGE", icon: "💎", unlocked: data.referrals >= 10 },
  ];

  return (
    <ScrollView style={{ flex: 1, backgroundColor: colors.background }} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: 80 }}>
      <View style={styles.hero}>
        <Text style={styles.heroTitle}>Bring your brothers and sisters</Text>
        <Text style={styles.heroSub}>Share with cops, firefighters, EMS — they sign up free, you both win.</Text>
      </View>

      <View style={styles.codeCard}>
        <Text style={styles.lbl}>YOUR REFERRAL LINK</Text>
        <Text style={styles.code} selectable>{data.share_url}</Text>
        <View style={styles.row}>
          <TouchableOpacity testID="copy-ref-btn" style={styles.btn} onPress={copy}>
            <Ionicons name="copy" size={16} color={colors.textInverse} />
            <Text style={styles.btnText}>COPY LINK</Text>
          </TouchableOpacity>
          <TouchableOpacity testID="share-ref-btn" style={[styles.btn, { backgroundColor: "#10B981" }]} onPress={share}>
            <Ionicons name="share-social" size={16} color={colors.textInverse} />
            <Text style={styles.btnText}>SHARE</Text>
          </TouchableOpacity>
        </View>
      </View>

      <View style={styles.statBox}>
        <Text style={styles.bigNum}>{data.referrals}</Text>
        <Text style={styles.bigLbl}>{data.referrals === 1 ? "REFERRAL" : "REFERRALS"}</Text>
      </View>

      <Text style={styles.h}>UNLOCK REWARDS</Text>
      {tiers.map(t => (
        <View key={t.count} style={[styles.tier, t.unlocked && styles.tierUnlocked]}>
          <Text style={{ fontSize: 28 }}>{t.icon}</Text>
          <View style={{ flex: 1 }}>
            <Text style={styles.tierLabel}>{t.label}</Text>
            <Text style={styles.tierSub}>
              {t.unlocked ? "🎉 UNLOCKED" : `${data.referrals} of ${t.count} referrals`}
            </Text>
            {!t.unlocked && (
              <View style={styles.bar}>
                <View style={[styles.barFill, { width: `${Math.min(100, (data.referrals / t.count) * 100)}%` }]} />
              </View>
            )}
          </View>
        </View>
      ))}

      {board.length > 0 && (
        <>
          <Text style={styles.h}>TOP REFERRERS</Text>
          <View style={{ gap: 6 }}>
            {board.map((b, i) => (
              <View key={i} style={styles.lbRow}>
                <Text style={styles.lbRank}>{i === 0 ? "🥇" : i === 1 ? "🥈" : i === 2 ? "🥉" : `#${i + 1}`}</Text>
                <Text style={styles.lbName}>{b.first_name}</Text>
                <Text style={styles.lbCount}>{b.ref_count}</Text>
              </View>
            ))}
          </View>
        </>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.background },
  hero: { padding: spacing.md, gap: 4 },
  heroTitle: { color: colors.textPrimary, fontSize: 22, fontWeight: "900", letterSpacing: -0.5 },
  heroSub: { color: colors.textSecondary, fontSize: 14, lineHeight: 20 },
  codeCard: { backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md, padding: spacing.md, gap: 8 },
  lbl: { color: colors.textSecondary, fontSize: 10, letterSpacing: 1.5, fontWeight: "700" },
  code: { color: colors.primary, fontSize: 14, fontWeight: "700", padding: 10, backgroundColor: colors.background, borderRadius: radius.sm, borderColor: colors.border, borderWidth: 1 },
  row: { flexDirection: "row", gap: 8 },
  btn: { flex: 1, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6, backgroundColor: colors.primary, paddingVertical: 12, borderRadius: radius.sm },
  btnText: { color: colors.textInverse, fontWeight: "900", fontSize: 11, letterSpacing: 1 },
  statBox: { alignItems: "center", padding: 24, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md },
  bigNum: { fontSize: 64, fontWeight: "900", color: colors.primary, letterSpacing: -2 },
  bigLbl: { color: colors.textSecondary, fontSize: 11, letterSpacing: 2, fontWeight: "700", marginTop: -8 },
  h: { color: colors.primary, fontSize: 12, fontWeight: "900", letterSpacing: 1.5, marginTop: 4 },
  tier: { flexDirection: "row", alignItems: "center", gap: 12, padding: spacing.md, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md },
  tierUnlocked: { borderColor: "#10B981", backgroundColor: "rgba(16,185,129,0.08)" },
  tierLabel: { color: colors.textPrimary, fontSize: 13, fontWeight: "800", letterSpacing: 0.5 },
  tierSub: { color: colors.textSecondary, fontSize: 11, marginTop: 2 },
  bar: { height: 4, backgroundColor: colors.surfaceElevated, borderRadius: 100, marginTop: 4, overflow: "hidden" },
  barFill: { height: "100%", backgroundColor: colors.primary },
  lbRow: { flexDirection: "row", alignItems: "center", gap: 12, padding: 12, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.sm },
  lbRank: { fontSize: 18, minWidth: 36 },
  lbName: { flex: 1, color: colors.textPrimary, fontWeight: "700" },
  lbCount: { color: colors.primary, fontWeight: "900", fontSize: 16 },
});
