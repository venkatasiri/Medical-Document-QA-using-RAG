import { useState, useCallback } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useDropzone } from "react-dropzone";
import { Link } from "react-router-dom";
import { Upload, FileText, Trash2, Eye, Search, RefreshCw } from "lucide-react";
import { documentsApi } from "@/api/documents";
import { StatusBadge } from "@/components/common/StatusBadge";
import { LoadingSpinner } from "@/components/common/LoadingSpinner";
import { formatDate, formatFileSize } from "@/utils/formatters";
import { cn } from "@/utils/cn";

const ACCEPTED_TYPES = {
  "application/pdf": [".pdf"],
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
  "text/plain": [".txt"],
  "image/png": [".png"],
  "image/jpeg": [".jpg", ".jpeg"],
  "image/tiff": [".tiff", ".tif"],
  "image/bmp": [".bmp"],
  "image/webp": [".webp"],
};

export function DocumentLibrary() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [uploadError, setUploadError] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["documents"],
    queryFn: () => documentsApi.list(1, 100),
    // Only poll when there are documents being processed
    refetchInterval: (query) => {
      const items = query.state.data?.items ?? [];
      const hasActive = items.some(
        (d) => d.status === "PROCESSING" || d.status === "INDEXING" || d.status === "UPLOADED"
      );
      return hasActive ? 2000 : false;
    },
  });

  const uploadMutation = useMutation({
    mutationFn: documentsApi.upload,
    onSuccess: () => {
      setUploadError(null);
      queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: (err: { message: string }) => {
      setUploadError(err.message);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: documentsApi.delete,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["documents"] }),
  });

  const onDrop = useCallback(
    (accepted: File[]) => {
      setUploadError(null);
      accepted.forEach((file) => uploadMutation.mutate(file));
    },
    [uploadMutation]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPTED_TYPES,
    maxSize: 50 * 1024 * 1024,
    onDropRejected: (rejections) => {
      const msg = rejections[0]?.errors[0]?.message ?? "File rejected";
      setUploadError(msg);
    },
  });

  const docs = data?.items ?? [];
  const filtered = docs.filter((d) =>
    d.original_name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      {/* Upload zone */}
      <div
        {...getRootProps()}
        className={cn(
          "cursor-pointer rounded-xl border-2 border-dashed p-10 text-center transition-colors",
          isDragActive
            ? "border-brand-400 bg-brand-50"
            : "border-gray-300 bg-white hover:border-brand-300 hover:bg-gray-50"
        )}
        role="button"
        aria-label="Upload documents by clicking or dragging files here"
      >
        <input {...getInputProps()} />
        <Upload className="mx-auto mb-3 h-10 w-10 text-gray-400" aria-hidden="true" />
        <p className="text-sm font-medium text-gray-700">
          {isDragActive ? "Drop files here…" : "Drop files here, or click to browse"}
        </p>
        <p className="mt-1 text-xs text-gray-500">
          PDF, DOCX, TXT, PNG, JPG, TIFF, BMP, WEBP — max 50 MB
        </p>
        {uploadMutation.isPending && (
          <div className="mt-3 flex justify-center">
            <LoadingSpinner size="sm" />
          </div>
        )}
        {uploadError && (
          <p className="mt-3 text-sm text-red-600" role="alert">{uploadError}</p>
        )}
      </div>

      {/* Search */}
      <div className="relative">
        <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" aria-hidden="true" />
        <input
          type="search"
          placeholder="Search documents…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full rounded-lg border border-gray-300 bg-white py-2.5 pl-10 pr-4 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          aria-label="Search documents"
        />
      </div>

      {/* Document list */}
      <div className="rounded-xl border border-gray-200 bg-white shadow-sm overflow-hidden">
        {isLoading ? (
          <div className="flex justify-center py-12">
            <LoadingSpinner />
          </div>
        ) : filtered.length === 0 ? (
          <div className="py-12 text-center text-gray-500">
            <FileText className="mx-auto mb-3 h-10 w-10 text-gray-300" aria-hidden="true" />
            <p className="font-medium">
              {search ? "No documents match your search" : "No documents uploaded yet"}
            </p>
          </div>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-100 bg-gray-50 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                <th className="px-6 py-3">Name</th>
                <th className="px-6 py-3">Size</th>
                <th className="px-6 py-3">Chunks</th>
                <th className="px-6 py-3">Status</th>
                <th className="px-6 py-3">Uploaded</th>
                <th className="px-6 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {filtered.map((doc) => (
                <tr key={doc.id} className="hover:bg-gray-50 transition-colors">
                  <td className="px-6 py-4">
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-gray-400 shrink-0" aria-hidden="true" />
                      <span className="font-medium text-gray-900 truncate max-w-xs">
                        {doc.original_name}
                      </span>
                    </div>
                  </td>
                  <td className="px-6 py-4 text-sm text-gray-500">
                    {formatFileSize(doc.file_size)}
                  </td>
                  <td className="px-6 py-4 text-sm text-gray-500">
                    {doc.chunk_count ?? "—"}
                  </td>
                  <td className="px-6 py-4">
                    <StatusBadge status={doc.status} />
                  </td>
                  <td className="px-6 py-4 text-sm text-gray-500">
                    {formatDate(doc.created_at)}
                  </td>
                  <td className="px-6 py-4">
                    <div className="flex items-center justify-end gap-2">
                      <Link
                        to={`/documents/${doc.id}`}
                        className="rounded p-1.5 text-gray-500 hover:bg-gray-100 hover:text-brand-600"
                        aria-label={`View ${doc.original_name}`}
                      >
                        <Eye className="h-4 w-4" />
                      </Link>
                      <button
                        onClick={() => deleteMutation.mutate(doc.id)}
                        disabled={deleteMutation.isPending}
                        className="rounded p-1.5 text-gray-500 hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
                        aria-label={`Delete ${doc.original_name}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
