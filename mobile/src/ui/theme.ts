import type { ComponentProps } from "react";
import type { MaterialCommunityIcons } from "@expo/vector-icons";

import type { Severity } from "../api/types";

type IconName = ComponentProps<typeof MaterialCommunityIcons>["name"];

// Okabe-Ito palette (safe for common colour-blindness). Severity is ALSO shown by icon shape and a word.
export const colors = {
  bg: "#F6F7F9", card: "#FFFFFF", text: "#1A1D21", muted: "#5B6470", border: "#E2E5EA", primary: "#0072B2",
  normal: "#007A5E", warning: "#B86E00", critical: "#C0392B", info: "#0072B2", offline: "#5B6470",
  normalBg: "#E3F4EE", warningBg: "#FFF1D6", criticalBg: "#FBE3DE", infoBg: "#E1EEF8", offlineBg: "#ECEEF1",
};

export const severityStyle: Record<Severity, { color: string; bg: string; icon: IconName }> = {
  normal: { color: colors.normal, bg: colors.normalBg, icon: "check-circle" },        // circle + tick
  warning: { color: colors.warning, bg: colors.warningBg, icon: "alert" },            // triangle
  critical: { color: colors.critical, bg: colors.criticalBg, icon: "alert-octagon" }, // octagon
};
export const spacing = (n: number) => n * 4;
