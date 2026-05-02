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

export default function Signup() {
  const { signup } = useAuth();
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const handle = async () => {
    if (!fullName || !email || !password) return Alert.alert("Required", "Fill all fields");
    if (password.length < 6) return Alert.alert("Weak password", "Use 6+ characters");
    setLoading(true);
    try {
      await signup(email.trim(), password, fullName.trim());
      router.replace("/(tabs)/jobs");
    } catch (e: any) {
      Alert.alert("Sign up failed", e?.response?.data?.detail || "Try a different email");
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
            <Image source={require("../../assets/images/logo.jpg")} style={styles.logo} resizeMode="contain" />
            <Text style={styles.title}>SHIELD<Text style={{ color: colors.primary }}> </Text>TO SUIT</Text>
            <Text style={styles.subtitle}>NEW RECRUIT — ENROLL FOR ACCESS</Text>
          </View>

          <View style={styles.card}>
            <Text style={styles.label}>FULL NAME</Text>
            <TextInput
              testID="signup-name-input"
              style={styles.input}
              placeholder="J. Doe"
              placeholderTextColor={colors.textSecondary}
              value={fullName}
              onChangeText={setFullName}
            />

            <Text style={styles.label}>EMAIL</Text>
            <TextInput
              testID="signup-email-input"
              style={styles.input}
              placeholder="officer@agency.gov"
              placeholderTextColor={colors.textSecondary}
              value={email}
              onChangeText={setEmail}
              autoCapitalize="none"
              keyboardType="email-address"
            />

            <Text style={styles.label}>PASSWORD</Text>
            <TextInput
              testID="signup-password-input"
              style={styles.input}
              placeholder="6+ characters"
              placeholderTextColor={colors.textSecondary}
              value={password}
              onChangeText={setPassword}
              secureTextEntry
            />

            <TouchableOpacity
              testID="signup-submit-button"
              style={styles.primaryBtn}
              onPress={handle}
              disabled={loading}
              activeOpacity={0.85}
            >
              {loading ? (
                <ActivityIndicator color={colors.textInverse} />
              ) : (
                <Text style={styles.primaryBtnText}>CREATE ACCOUNT</Text>
              )}
            </TouchableOpacity>

            <View style={styles.divider} />

            <Link href="/(auth)/login" asChild>
              <TouchableOpacity testID="goto-login-button" activeOpacity={0.85}>
                <Text style={styles.linkText}>
                  Already enrolled? <Text style={{ color: colors.primary }}>SIGN IN</Text>
                </Text>
              </TouchableOpacity>
            </Link>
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
  logo: { width: 120, height: 120, marginBottom: 8 },
  title: { color: colors.textPrimary, fontSize: 28, fontWeight: "900", letterSpacing: 2 },
  subtitle: { color: colors.textSecondary, fontSize: 11, letterSpacing: 4, fontWeight: "600" },
  card: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    padding: spacing.lg,
    gap: spacing.sm,
  },
  label: { color: colors.textSecondary, fontSize: 11, letterSpacing: 2, fontWeight: "700", marginTop: spacing.sm },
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
  primaryBtnText: { color: colors.textInverse, fontWeight: "900", fontSize: 14, letterSpacing: 2 },
  divider: { height: 1, backgroundColor: colors.border, marginVertical: spacing.md },
  linkText: { color: colors.textSecondary, textAlign: "center", fontSize: 14 },
});
