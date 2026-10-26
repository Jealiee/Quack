export async function notify(title: string, body: string): Promise<void> {
  if ("__TAURI_INTERNALS__" in window) {
    try {
      const { sendNotification, isPermissionGranted, requestPermission } = await import("@tauri-apps/plugin-notification");
      let granted = await isPermissionGranted();
      if (!granted) granted = (await requestPermission()) === "granted";
      if (granted) {
        sendNotification({ title, body });
        return;
      }
    } catch {
      // Fall through to the browser notification adapter when native integration is unavailable.
    }
  }
  if ("Notification" in window && Notification.permission === "granted") {
    new Notification(title, { body });
  }
}

export async function requestNotificationPermission(): Promise<boolean> {
  if ("__TAURI_INTERNALS__" in window) {
    try {
      const { isPermissionGranted, requestPermission } = await import("@tauri-apps/plugin-notification");
      if (await isPermissionGranted()) return true;
      return (await requestPermission()) === "granted";
    } catch {
      return false;
    }
  }
  if (!("Notification" in window)) return false;
  return (await Notification.requestPermission()) === "granted";
}
