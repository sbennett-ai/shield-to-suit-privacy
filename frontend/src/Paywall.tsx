import React, { useState } from "react";
import {
  Modal,
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  Alert,
  ScrollView,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import * as WebBrowser from "expo-web-browser";
import { api } from "./api";
import { useAuth } from "./auth";
import { colors, spacing, radius } from "./theme";

type Props = {
  visible: boolean;
  onClose: () => void;
  reason?: string;
};

export default function Paywall({ visible, onClose, reason }: Props) {
  const { refreshUser } = useAuth();
  const [loading, setLoading] = useState(false);
  const [polling, setPolling] = useState(false);

  const upgrade = async () => {
    setLoading(true);
    try {
      const origin = process.env.EXPO_PUBLIC_BACKEND_URL;
      if (!origin) {
        Alert.alert("Configuration error", "Backend URL is not set. Contact support.");
        setLoading(false);
        return;
      }
      const res = await api.post("/payments/checkout", {
        package_id: "premium_monthly",
        origin_url: origin,
      });
      const result = await WebBrowser.openBrowserAsync(res.data.url);
      // After browser closes, poll for status
      setPolling(true);
      let attempts = 0;
      const maxAttempts = 8;
      const sessionId = res.data.session_id;
      const interval = setInterval(async () => {
        attempts++;
        try {
          const status = await api.get(`/payments/status/${sessionId}`);
          if (status.data.payment_status === "paid") {
            clearInterval(interval);
            setPolling(false);
            await refreshUser();
            Alert.alert("Welcome to Premium! 🎉", "You now have unlimited AI generations.");
            onClose();
            return;
          }
          if (attempts >= maxAttempts) {
            clearInterval(interval);
            setPolling(false);
            Alert.alert(
              "Payment status pending",
              "Tap Profile → My Subscription to check again."
            );
          }
        } catch (e) {
          // keep polling
        }
      }, 2500);
    } catch (e: any) {
      Alert.alert("Could not start checkout", e?.response?.data?.detail || "Try again");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onClose}>
      <View style={styles.overlay}>
        <View style={styles.card} testID="paywall-modal">
          <ScrollView contentContainerStyle={{ padding: spacing.lg }}>
            <TouchableOpacity onPress={onClose} style={styles.close} testID="paywall-close">
              <Ionicons name="close" size={24} color={colors.textPrimary} />
            </TouchableOpacity>

            <View style={styles.header}>
              <Ionicons name="shield-checkmark" size={56} color={colors.primary} />
              <Text style={styles.title}>UPGRADE TO PREMIUM</Text>
              {reason && <Text style={styles.reason}>{reason}</Text>}
            </View>

            <View style={styles.priceBox}>
              <Text style={styles.price}>$4.99<Text style={styles.priceSub}>/month</Text></Text>
              <Text style={styles.priceLabel}>Cancel anytime</Text>
            </View>

            <View style={styles.benefits}>
              {[
                "Unlimited AI-tailored resumes",
                "Unlimited cover letters",
                "Priority generation speed",
                "All future Premium features",
                "Cancel anytime — no contract",
              ].map((b, i) => (
                <View key={i} style={styles.benefitRow}>
                  <Ionicons name="checkmark-circle" size={20} color={colors.primary} />
                  <Text style={styles.benefitText}>{b}</Text>
                </View>
              ))}
            </View>

            <TouchableOpacity
              testID="upgrade-button"
              style={styles.upgradeBtn}
              onPress={upgrade}
              disabled={loading || polling}
              activeOpacity={0.85}
            >
              {loading || polling ? (
                <ActivityIndicator color={colors.textInverse} />
              ) : (
                <Text style={styles.upgradeBtnText}>
                  {polling ? "VERIFYING PAYMENT..." : "UPGRADE NOW"}
                </Text>
              )}
            </TouchableOpacity>

            <Text style={styles.note}>
              Secure payment via Stripe. Test mode: use card 4242 4242 4242 4242, any future date, any CVC.
            </Text>
          </ScrollView>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: { flex: 1, backgroundColor: "rgba(0,0,0,0.85)", justifyContent: "flex-end" },
  card: {
    backgroundColor: colors.surface,
    borderTopLeftRadius: radius.lg,
    borderTopRightRadius: radius.lg,
    maxHeight: "92%",
    borderTopWidth: 2,
    borderColor: colors.primary,
  },
  close: { position: "absolute", top: 12, right: 12, padding: 6, zIndex: 5 },
  header: { alignItems: "center", marginTop: spacing.lg, gap: 8 },
  title: { color: colors.textPrimary, fontSize: 22, fontWeight: "900", letterSpacing: 2 },
  reason: { color: colors.textSecondary, fontSize: 14, textAlign: "center", marginTop: 4, paddingHorizontal: 24 },
  priceBox: {
    alignItems: "center",
    marginTop: spacing.lg,
    paddingVertical: spacing.md,
    backgroundColor: colors.background,
    borderColor: colors.primary,
    borderWidth: 1,
    borderRadius: radius.md,
  },
  price: { color: colors.primary, fontSize: 44, fontWeight: "900" },
  priceSub: { color: colors.textSecondary, fontSize: 16, fontWeight: "600" },
  priceLabel: { color: colors.textSecondary, fontSize: 11, letterSpacing: 2, fontWeight: "700" },
  benefits: { marginTop: spacing.lg, gap: spacing.sm },
  benefitRow: { flexDirection: "row", alignItems: "center", gap: 10 },
  benefitText: { color: colors.textPrimary, fontSize: 15 },
  upgradeBtn: {
    backgroundColor: colors.primary,
    paddingVertical: 18,
    borderRadius: radius.sm,
    alignItems: "center",
    marginTop: spacing.lg,
  },
  upgradeBtnText: { color: colors.textInverse, fontWeight: "900", fontSize: 15, letterSpacing: 2 },
  note: { color: colors.textSecondary, fontSize: 11, textAlign: "center", marginTop: spacing.md, paddingHorizontal: 8 },
});
