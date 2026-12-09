import type { LucideIcon } from "lucide-react";
import { cn } from "@/utils/cn";

interface StatsCardProps {
  title: string;
  value: number | string;
  icon: LucideIcon;
  color?: "blue" | "green" | "yellow" | "red" | "purple";
  description?: string;
}

const colorMap = {
  blue:   { bg: "bg-blue-50",   text: "text-blue-600",   icon: "text-blue-500" },
  green:  { bg: "bg-green-50",  text: "text-green-600",  icon: "text-green-500" },
  yellow: { bg: "bg-yellow-50", text: "text-yellow-600", icon: "text-yellow-500" },
  red:    { bg: "bg-red-50",    text: "text-red-600",    icon: "text-red-500" },
  purple: { bg: "bg-purple-50", text: "text-purple-600", icon: "text-purple-500" },
};

export function StatsCard({
  title,
  value,
  icon: Icon,
  color = "blue",
  description,
}: StatsCardProps) {
  const colors = colorMap[color];
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-gray-600">{title}</p>
        <div className={cn("rounded-lg p-2", colors.bg)}>
          <Icon className={cn("h-5 w-5", colors.icon)} aria-hidden="true" />
        </div>
      </div>
      <p className={cn("mt-3 text-3xl font-bold", colors.text)}>{value}</p>
      {description && (
        <p className="mt-1 text-xs text-gray-500">{description}</p>
      )}
    </div>
  );
}
