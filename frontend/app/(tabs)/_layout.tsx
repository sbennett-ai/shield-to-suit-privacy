import { Tabs, useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { useEffect } from "react";
import { Image, Text, View, StyleSheet } from "react-native";
import { colors } from "../../src/theme";
import { useAuth } from "../../src/auth";

const LOGO = require("../../assets/images/logo.jpg");

function BrandHeader({ subtitle }: { subtitle: string }) {
  return (
    <View style={styles.brandRow}>
      <Image source={LOGO} style={styles.brandLogo} resizeMode="contain" />
      <View>
        <Text style={styles.brandTitle}>SHIELD TO SUIT</Text>
        <Text style={styles.brandSubtitle}>{subtitle}</Text>
      </View>
    </View>
  );
}

export default function TabsLayout() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) router.replace("/(auth)/login");
  }, [user, loading]);

  return (
    <Tabs
      screenOptions={{
        headerStyle: { backgroundColor: colors.background, height: 90 },
        headerTitleStyle: { color: colors.textPrimary, fontWeight: "900", letterSpacing: 1 },
        headerTitleAlign: "left",
        headerTintColor: colors.textPrimary,
        tabBarStyle: {
          backgroundColor: colors.background,
          borderTopColor: colors.border,
          borderTopWidth: 1,
          height: 70,
          paddingTop: 6,
          paddingBottom: 12,
        },
        tabBarActiveTintColor: colors.primary,
        tabBarInactiveTintColor: colors.textSecondary,
        tabBarLabelStyle: { fontSize: 10, fontWeight: "700", letterSpacing: 1 },
      }}
    >
      <Tabs.Screen
        name="jobs"
        options={{
          title: "JOBS",
          headerTitle: () => <BrandHeader subtitle="$100K+ PUBLIC SAFETY JOBS" />,
          tabBarIcon: ({ color, size }) => <Ionicons name="briefcase" size={size} color={color} />,
        }}
      />
      <Tabs.Screen
        name="documents"
        options={{
          title: "DOCS",
          headerTitle: () => <BrandHeader subtitle="MY DOCUMENTS" />,
          tabBarIcon: ({ color, size }) => <Ionicons name="document-text" size={size} color={color} />,
        }}
      />
      <Tabs.Screen
        name="resumes"
        options={{
          title: "RESUMES",
          headerTitle: () => <BrandHeader subtitle="GENERATED DOCUMENTS" />,
          tabBarIcon: ({ color, size }) => <Ionicons name="reader" size={size} color={color} />,
        }}
      />
      <Tabs.Screen
        name="profile"
        options={{
          title: "PROFILE",
          headerTitle: () => <BrandHeader subtitle="MY PROFILE" />,
          tabBarIcon: ({ color, size }) => <Ionicons name="person-circle" size={size} color={color} />,
        }}
      />
    </Tabs>
  );
}

const styles = StyleSheet.create({
  brandRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  brandLogo: {
    width: 36,
    height: 36,
    borderRadius: 8,
  },
  brandTitle: {
    color: colors.textPrimary,
    fontSize: 16,
    fontWeight: "900",
    letterSpacing: 1.2,
  },
  brandSubtitle: {
    color: colors.textSecondary,
    fontSize: 10,
    fontWeight: "700",
    letterSpacing: 0.8,
    marginTop: 1,
  },
});
