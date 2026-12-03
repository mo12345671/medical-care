import { useState } from "react";
import { LayoutChangeEvent, Text, View } from "react-native";
import Svg, { Line, Polyline, Text as SvgText } from "react-native-svg";

import { colors } from "./theme";

export interface Point { t: number; v: number | null }

/** Minimal time-series chart. Gaps (null values or >2 min apart) break the line instead of being drawn through. */
export function LineChart({ data, color, height = 160, digits = 1, testID }: { data: Point[]; color: string; height?: number; digits?: number; testID?: string }) {
  const [w, setW] = useState(300);
  const pts = data.filter((p) => p.v !== null) as { t: number; v: number }[];
  const onLayout = (e: LayoutChangeEvent) => setW(e.nativeEvent.layout.width);
  if (pts.length < 2) return <View style={{ height }} onLayout={onLayout} testID={testID}><Text style={{ color: colors.muted }}>—</Text></View>;
  const pad = 28;
  const t0 = pts[0].t, t1 = pts[pts.length - 1].t;
  let lo = Math.min(...pts.map((p) => p.v)), hi = Math.max(...pts.map((p) => p.v));
  if (hi - lo < 1e-6) { lo -= 1; hi += 1; }
  const m = (hi - lo) * 0.1; lo -= m; hi += m;
  const x = (t: number) => pad + ((t - t0) / Math.max(1, t1 - t0)) * (w - pad - 4);
  const y = (v: number) => 6 + (1 - (v - lo) / (hi - lo)) * (height - 18);
  const segments: string[][] = [[]];
  let prev: number | null = null;
  for (const p of data) {
    if (p.v === null || (prev !== null && p.t - prev > 120_000)) { if (segments[segments.length - 1].length) segments.push([]); }
    if (p.v !== null) { segments[segments.length - 1].push(`${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`); prev = p.t; }
  }
  return (
    <View onLayout={onLayout} testID={testID} accessibilityLabel={`chart ${pts.length} points, latest ${pts[pts.length - 1].v.toFixed(digits)}`}>
      <Svg width={w} height={height}>
        {[lo, (lo + hi) / 2, hi].map((g, i) => (
          <SvgText key={i} x={2} y={y(g) + 4} fontSize={10} fill={colors.muted}>{g.toFixed(digits)}</SvgText>
        ))}
        <Line x1={pad} x2={w} y1={y((lo + hi) / 2)} y2={y((lo + hi) / 2)} stroke={colors.border} strokeDasharray="4 4" />
        {segments.filter((sg) => sg.length > 1).map((sg, i) => (
          <Polyline key={i} points={sg.join(" ")} fill="none" stroke={color} strokeWidth={2} />
        ))}
      </Svg>
    </View>
  );
}
