import * as Notifications from "expo-notifications";
import * as Device from "expo-device";
import { Platform } from "react-native";
import { api } from "./api";

// Foreground behavior — show alert + play sound when app is open
Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: false,
  } as any),
});

let registeredOnce = false;

export async function registerForPushAsync(): Promise<string | null> {
  if (registeredOnce) return null;
  if (Platform.OS === "web") return null;
  if (!Device.isDevice) return null; // simulators don't support
  try {
    const { status: existing } = await Notifications.getPermissionsAsync();
    let final = existing;
    if (existing !== "granted") {
      const { status } = await Notifications.requestPermissionsAsync();
      final = status;
    }
    if (final !== "granted") return null;

    const projectId =
      (Notifications as any)?.expoConfig?.extra?.eas?.projectId ||
      process.env.EXPO_PUBLIC_PROJECT_ID;
    const tokenObj = projectId
      ? await Notifications.getExpoPushTokenAsync({ projectId })
      : await Notifications.getExpoPushTokenAsync();
    const token = tokenObj.data;

    if (Platform.OS === "android") {
      await Notifications.setNotificationChannelAsync("default", {
        name: "default",
        importance: Notifications.AndroidImportance.HIGH,
        vibrationPattern: [0, 250, 250, 250],
        lightColor: "#2563EB",
      });
    }

    // Send to backend
    try {
      await api.post("/notifications/register", {
        expo_push_token: token,
        platform: Platform.OS,
      });
      registeredOnce = true;
    } catch {
      // ignore — will retry on next launch
    }
    return token;
  } catch {
    return null;
  }
}

export async function sendTestPush(): Promise<boolean> {
  try {
    const res = await api.post("/notifications/test");
    return !!res.data?.sent;
  } catch {
    return false;
  }
}
