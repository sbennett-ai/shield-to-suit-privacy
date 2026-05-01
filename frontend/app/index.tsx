import { useEffect } from "react";
import { View, Text, ActivityIndicator, StyleSheet, Image } from "react-native";
import { useRouter } from "expo-router";
import { useAuth } from "../src/auth";
import { colors } from "../src/theme";

export default function Index() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading) {
      if (user) router.replace("/(tabs)/jobs");
      else router.replace("/(auth)/login");
    }
  }, [user, loading]);

  return (
    <View style={styles.container} testID="splash-screen">
      <Image source={require("../assets/images/logo.jpg")} style={styles.logo} resizeMode="contain" />
      <Text style={styles.title}>SHIELD<Text style={{ color: colors.primary }}> </Text>TO SUIT</Text>
      <Text style={styles.subtitle}>PUBLIC SAFETY CAREERS</Text>
      <ActivityIndicator color={colors.primary} style={{ marginTop: 32 }} />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: colors.background,
    alignItems: "center",
    justifyContent: "center",
  },
  logo: { width: 160, height: 160, marginBottom: 24, resizeMode: "contain" },
  title: { color: colors.textPrimary, fontSize: 36, fontWeight: "900", letterSpacing: 2 },
  subtitle: { color: colors.textSecondary, fontSize: 12, fontWeight: "600", letterSpacing: 4, marginTop: 8 },
});
