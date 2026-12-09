import { cn } from "@/utils/cn";
import type { DocumentStatus } from "@/types/document";

const statusConfig: Record<DocumentStatus, { label: string; classes: string }> = {
  UPLOADED:   { label: "Uploaded",   classes: "bg-gray-100 text-gray-700" },
  PROCESSING: { label: "Processing", classes: "bg-blue-100 text-blue-700 animate-pulse" },
  INDEXING:   { label: "Indexing",   classes: "bg-purple-100 text-purple-700 animate-pulse" },
  READY:      { label: "Ready",      classes: "bg-green-100 text-green-700" },
  FAILED:     { label: "Failed",     classes: "bg-red-100 text-red-700" },
};

interface StatusBadgeProps {
  status: DocumentStatus;
  className?: string;
}

export function StatusBadge({ status, className }: StatusBadgeProps) {
  const config = statusConfig[status] ?? statusConfig.UPLOADED;
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        config.classes,
        className
      )}
    >
      {config.label}
    </span>
  );
}
