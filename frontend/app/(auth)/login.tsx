import { useState } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  Alert,
  ActivityIndicator,
  Image,
} from "react-native";
import { useRouter, Link } from "expo-router";
import { SafeAreaView } from "react-native-safe-area-context";
import { Ionicons } from "@expo/vector-icons";
import { colors, spacing, radius } from "../../src/theme";
import { useAuth } from "../../src/auth";

export default function Login() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const handleLogin = async () => {
    if (!email || !password) return Alert.alert("Required", "Enter email and password");
    setLoading(true);
    try {
      await login(email.trim(), password);
      router.replace("/(tabs)/jobs");
    } catch (e: any) {
      Alert.alert("Login failed", e?.response?.data?.detail || "Invalid credentials");
    } finally {
      setLoading(false);
    }
  };

  return (
    <SafeAreaView style={styles.safe} edges={["top", "bottom"]}>
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : "height"}
        style={{ flex: 1 }}
      >
        <ScrollView contentContainerStyle={styles.scroll} keyboardShouldPersistTaps="handled">
          <View style={styles.brand}>
            <Image source={require("../../assets/images/logo.jpg")} style={styles.logo} />
            <Text style={styles.title}>SHIELD<Text style={{ color: colors.primary }}> </Text>TO SUIT</Text>
            <Text style={styles.subtitle}>SECURE TERMINAL ACCESS</Text>
          </View>

          <View style={styles.card}>
            <Text style={styles.label}>EMAIL</Text>
            <TextInput
              testID="login-email-input"
              style={styles.input}
              placeholder="officer@agency.gov"
              placeholderTextColor={colors.textSecondary}
              value={email}
              onChangeText={setEmail}
              autoCapitalize="none"
              keyboardType="email-address"
              autoComplete="email"
            />

            <Text style={styles.label}>PASSWORD</Text>
            <TextInput
              testID="login-password-input"
              style={styles.input}
              placeholder="••••••••"
              placeholderTextColor={colors.textSecondary}
              value={password}
              onChangeText={setPassword}
              secureTextEntry
            />

            <TouchableOpacity
              testID="login-submit-button"
              style={styles.primaryBtn}
              onPress={handleLogin}
              disabled={loading}
              activeOpacity={0.85}
            >
              {loading ? (
                <ActivityIndicator color={colors.textInverse} />
              ) : (
                <Text style={styles.primaryBtnText}>SIGN IN</Text>
              )}
            </TouchableOpacity>

            <View style={styles.divider} />

            <Link href="/(auth)/signup" asChild>
              <TouchableOpacity testID="goto-signup-button" activeOpacity={0.85}>
                <Text style={styles.linkText}>
                  Don&apos;t have an account? <Text style={{ color: colors.primary }}>CREATE ACCOUNT</Text>
                </Text>
              </TouchableOpacity>
            </Link>
          </View>

          <View style={styles.adminHint}>
            <Text style={styles.hintTitle}>OWNER / ADMIN ACCESS</Text>
            <Text style={styles.hintText}>admin@publicsafety.app</Text>
            <Text style={styles.hintText}>Admin@2026</Text>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  scroll: { padding: spacing.lg, paddingTop: spacing.xl, gap: spacing.lg },
  brand: { alignItems: "center", marginVertical: spacing.xl, gap: spacing.sm },
  logo: { width: 130, height: 130, marginBottom: 8, resizeMode: "contain" },
  title: { color: colors.textPrimary, fontSize: 32, fontWeight: "900", letterSpacing: 2 },
  subtitle: { color: colors.textSecondary, fontSize: 11, letterSpacing: 4, fontWeight: "600" },
  card: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.lg,
    gap: spacing.sm,
  },
  label: {
    color: colors.textSecondary,
    fontSize: 11,
    letterSpacing: 2,
    fontWeight: "700",
    marginTop: spacing.sm,
  },
  input: {
    backgroundColor: colors.background,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.sm,
    color: colors.textPrimary,
    paddingHorizontal: spacing.md,
    paddingVertical: 14,
    fontSize: 16,
  },
  primaryBtn: {
    backgroundColor: colors.primary,
    paddingVertical: 16,
    borderRadius: radius.sm,
    alignItems: "center",
    marginTop: spacing.lg,
  },
  primaryBtnText: {
    color: colors.textInverse,
    fontWeight: "900",
    fontSize: 14,
    letterSpacing: 2,
  },
  divider: { height: 1, backgroundColor: colors.border, marginVertical: spacing.md },
  linkText: { color: colors.textSecondary, textAlign: "center", fontSize: 14 },
  adminHint: {
    backgroundColor: colors.surfaceElevated,
    borderColor: colors.border,
    borderWidth: 1,
    padding: spacing.md,
    borderRadius: radius.sm,
  },
  hintTitle: { color: colors.primary, fontSize: 11, letterSpacing: 2, fontWeight: "700", marginBottom: 6 },
  hintText: { color: colors.textSecondary, fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace", fontSize: 13 },
});
