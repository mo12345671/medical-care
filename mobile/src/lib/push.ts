import * as Device from "expo-device";
import * as Notifications from "expo-notifications";
import { Platform } from "react-native";

import { getApi } from "../api";

Notifications.setNotificationHandler({
  handleNotification: async () => ({ shouldPlaySound: true, shouldSetBadge: false, shouldShowBanner: true, shouldShowList: true }),
});

/** Creates channels, asks permission and sends the native FCM token to the backend. Needs a development build. */
export async function registerForPush(): Promise<string | null> {
  if (Platform.OS !== "android" || !Device.isDevice) return null;
  await Notifications.setNotificationChannelAsync("critical", {
    name: "Critical alerts", importance: Notifications.AndroidImportance.MAX, vibrationPattern: [0, 500, 250, 500],
    bypassDnd: true, lockscreenVisibility: Notifications.AndroidNotificationVisibility.PUBLIC,
  });
  await Notifications.setNotificationChannelAsync("alerts", { name: "Alerts", importance: Notifications.AndroidImportance.HIGH });
  let { status } = await Notifications.getPermissionsAsync();
  if (status !== "granted") status = (await Notifications.requestPermissionsAsync()).status;
  if (status !== "granted") return null;
  try {
    const token = await Notifications.getDevicePushTokenAsync();
    await getApi().registerPushToken(String(token.data));
    return String(token.data);
  } catch (e) {
    console.warn("push registration failed", e);
    return null;
  }
}
