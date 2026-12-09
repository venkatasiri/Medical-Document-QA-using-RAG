import { useQuery } from "@tanstack/react-query";
import { FileText, CheckCircle, Clock, AlertCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { StatsCard } from "@/components/dashboard/StatsCard";
import { StatusBadge } from "@/components/common/StatusBadge";
import { LoadingSpinner } from "@/components/common/LoadingSpinner";
import { documentsApi } from "@/api/documents";
import { formatDate, formatFileSize } from "@/utils/formatters";

export function Dashboard() {
  const { data, isLoading } = useQuery({
    queryKey: ["documents", "all"],
    queryFn: () => documentsApi.list(1, 100),
    refetchInterval: 5000,
  });

  const docs = data?.items ?? [];
  const total      = data?.total ?? 0;
  const ready      = docs.filter((d) => d.status === "READY").length;
  const processing = docs.filter(
    (d) => d.status === "PROCESSING" || d.status === "INDEXING" || d.status === "UPLOADED"
  ).length;
  const failed = docs.filter((d) => d.status === "FAILED").length;
  const recent = [...docs].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  ).slice(0, 5);

  return (
    <div className="space-y-8">
      {/* Stats */}
      <section aria-labelledby="stats-heading">
        <h2 id="stats-heading" className="sr-only">Statistics</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatsCard title="Total Documents"      value={total}      icon={FileText}    color="blue"   />
          <StatsCard title="Ready"                value={ready}      icon={CheckCircle} color="green"  />
          <StatsCard title="Processing"           value={processing} icon={Clock}       color="yellow" />
          <StatsCard title="Failed"               value={failed}     icon={AlertCircle} color="red"    />
        </div>
      </section>

      {/* Recent Documents */}
      <section aria-labelledby="recent-docs-heading">
        <div className="flex items-center justify-between mb-4">
          <h2 id="recent-docs-heading" className="text-lg font-semibold text-gray-900">
            Recent Documents
          </h2>
          <Link to="/documents" className="text-sm text-brand-600 hover:text-brand-700 font-medium">
            View all →
          </Link>
        </div>

        <div className="rounded-xl border border-gray-200 bg-white shadow-sm overflow-hidden">
          {isLoading ? (
            <div className="flex justify-center py-12">
              <LoadingSpinner />
            </div>
          ) : recent.length === 0 ? (
            <div className="py-12 text-center text-gray-500">
              <FileText className="mx-auto mb-3 h-10 w-10 text-gray-300" />
              <p className="font-medium">No documents yet</p>
              <p className="mt-1 text-sm">
                <Link to="/documents" className="text-brand-600 hover:underline">
                  Upload your first document
                </Link>
              </p>
            </div>
          ) : (
            <table className="w-full">
              <thead>
                <tr className="border-b border-gray-100 bg-gray-50 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  <th className="px-6 py-3">Name</th>
                  <th className="px-6 py-3">Type</th>
                  <th className="px-6 py-3">Size</th>
                  <th className="px-6 py-3">Status</th>
                  <th className="px-6 py-3">Uploaded</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {recent.map((doc) => (
                  <tr key={doc.id} className="hover:bg-gray-50 transition-colors">
                    <td className="px-6 py-4">
                      <Link
                        to={`/documents/${doc.id}`}
                        className="font-medium text-gray-900 hover:text-brand-600"
                      >
                        {doc.original_name}
                      </Link>
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-500 uppercase">
                      {doc.file_type.replace(".", "")}
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-500">
                      {formatFileSize(doc.file_size)}
                    </td>
                    <td className="px-6 py-4">
                      <StatusBadge status={doc.status} />
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-500">
                      {formatDate(doc.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </div>
  );
}
