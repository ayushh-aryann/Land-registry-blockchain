import React from "react";
import { RadialBarChart, RadialBar, PolarAngleAxis, ResponsiveContainer } from "recharts";

export default function RiskGauge({ value = 0, label = "Risk score" }) {
  const v = Math.max(0, Math.min(1, Number(value)));
  const pct = +(v * 100).toFixed(1);
  const color = v < 0.2 ? "#10b981" : v < 0.5 ? "#f59e0b" : "#ef4444";
  const data = [{ name: label, value: pct, fill: color }];

  return (
    <div className="relative w-full h-48">
      <ResponsiveContainer>
        <RadialBarChart innerRadius="70%" outerRadius="100%" startAngle={180} endAngle={0} data={data}>
          <PolarAngleAxis type="number" domain={[0, 100]} tick={false} />
          <RadialBar background dataKey="value" cornerRadius={10} />
        </RadialBarChart>
      </ResponsiveContainer>
      <div className="absolute inset-0 flex flex-col items-center justify-center pt-4 pointer-events-none">
        <div className="text-3xl font-bold" style={{ color }}>{pct}%</div>
        <div className="text-xs text-slate-500">{label}</div>
      </div>
    </div>
  );
}
