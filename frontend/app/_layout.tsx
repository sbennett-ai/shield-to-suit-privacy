import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { AuthProvider } from "../src/auth";
import { colors } from "../src/theme";

export default function RootLayout() {
  return (
    <GestureHandlerRootView style={{ flex: 1, backgroundColor: colors.background }}>
      <SafeAreaProvider>
        <AuthProvider>
          <StatusBar style="light" />
          <Stack
            screenOptions={{
              headerStyle: { backgroundColor: colors.background },
              headerTintColor: colors.textPrimary,
              headerTitleStyle: { fontWeight: "800" },
              contentStyle: { backgroundColor: colors.background },
              animation: "fade",
            }}
          >
            <Stack.Screen name="index" options={{ headerShown: false }} />
            <Stack.Screen name="(auth)/login" options={{ headerShown: false }} />
            <Stack.Screen name="(auth)/signup" options={{ headerShown: false }} />
            <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
            <Stack.Screen
              name="job/[id]"
              options={{ title: "Job Details", presentation: "card" }}
            />
            <Stack.Screen
              name="generated/[id]"
              options={{ title: "Document", presentation: "card" }}
            />
            <Stack.Screen
              name="agency"
              options={{ title: "Agency Dashboard", presentation: "card" }}
            />
            <Stack.Screen
              name="templates"
              options={{ title: "Free Templates", presentation: "card" }}
            />
            <Stack.Screen
              name="scan"
              options={{ title: "AI Scan & Improve", presentation: "card" }}
            />
            <Stack.Screen
              name="alerts"
              options={{ title: "Job Alerts", presentation: "card" }}
            />
            <Stack.Screen
              name="alert/[id]"
              options={{ title: "Alert Matches", presentation: "card" }}
            />
            <Stack.Screen
              name="compare"
              options={{ title: "Compare Jobs", presentation: "modal" }}
            />
            <Stack.Screen
              name="interview"
              options={{ title: "Mock Oral Board", presentation: "card" }}
            />
            <Stack.Screen
              name="referral"
              options={{ title: "Refer Friends", presentation: "card" }}
            />
          </Stack>
        </AuthProvider>
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}
