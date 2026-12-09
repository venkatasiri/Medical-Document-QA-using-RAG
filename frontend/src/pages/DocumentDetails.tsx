import { useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Trash2, RefreshCw, MessageSquare, FileText, ChevronDown, ChevronUp } from "lucide-react";
import { documentsApi } from "@/api/documents";
import { StatusBadge } from "@/components/common/StatusBadge";
import { LoadingSpinner } from "@/components/common/LoadingSpinner";
import { formatDate, formatFileSize } from "@/utils/formatters";

export function DocumentDetails() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [showChunks, setShowChunks] = useState(false);

  const { data: doc, isLoading, error } = useQuery({
    queryKey: ["document", id],
    queryFn: () => documentsApi.get(id!),
    enabled: !!id,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "PROCESSING" || status === "INDEXING" ? 2000 : false;
    },
  });

  const { data: chunks, isLoading: chunksLoading } = useQuery({
    queryKey: ["document-chunks", id],
    queryFn: () => documentsApi.getChunks(id!),
    enabled: !!id && showChunks && (doc?.status === "READY" || doc?.status === "INDEXING") && (doc?.chunk_count ?? 0) > 0,
  });

  const deleteMutation = useMutation({
    mutationFn: () => documentsApi.delete(id!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      navigate("/documents");
    },
  });

  const reindexMutation = useMutation({
    mutationFn: () => documentsApi.reindex(id!),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["document", id] }),
  });

  if (isLoading) {
    return (
      <div className="flex justify-center py-20">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (error || !doc) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-8 text-center">
        <p className="font-medium text-red-700">Document not found</p>
        <Link to="/documents" className="mt-4 inline-block text-sm text-brand-600 hover:underline">
          ← Back to library
        </Link>
      </div>
    );
  }

  const showChunkSection =
    (doc.status === "READY" || doc.status === "INDEXING") &&
    doc.chunk_count != null &&
    doc.chunk_count > 0;

  return (
    <div className="space-y-6">
      {/* Back + actions */}
      <div className="flex items-center justify-between">
        <Link
          to="/documents"
          className="flex items-center gap-1.5 text-sm text-gray-600 hover:text-brand-600"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to library
        </Link>
        <div className="flex gap-2">
          <Link
            to={`/chat?document=${doc.id}`}
            className="flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
          >
            <MessageSquare className="h-4 w-4" aria-hidden="true" />
            Ask questions
          </Link>
          <button
            onClick={() => reindexMutation.mutate()}
            disabled={reindexMutation.isPending}
            className="flex items-center gap-2 rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${reindexMutation.isPending ? "animate-spin" : ""}`} aria-hidden="true" />
            Reindex
          </button>
          <button
            onClick={() => deleteMutation.mutate()}
            disabled={deleteMutation.isPending}
            className="flex items-center gap-2 rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
          >
            <Trash2 className="h-4 w-4" aria-hidden="true" />
            Delete
          </button>
        </div>
      </div>

      {/* Document info card */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-start gap-4">
          <div className="rounded-lg bg-brand-50 p-3">
            <FileText className="h-8 w-8 text-brand-600" aria-hidden="true" />
          </div>
          <div className="flex-1 min-w-0">
            <h2 className="text-xl font-semibold text-gray-900 truncate">{doc.original_name}</h2>
            <div className="mt-3 grid grid-cols-2 gap-4 sm:grid-cols-4 text-sm">
              <div>
                <p className="text-gray-500">Status</p>
                <div className="mt-1"><StatusBadge status={doc.status} /></div>
              </div>
              <div>
                <p className="text-gray-500">File type</p>
                <p className="mt-1 font-medium text-gray-900 uppercase">
                  {doc.file_type.replace(".", "")}
                </p>
              </div>
              <div>
                <p className="text-gray-500">File size</p>
                <p className="mt-1 font-medium text-gray-900">{formatFileSize(doc.file_size)}</p>
              </div>
              <div>
                <p className="text-gray-500">Pages</p>
                <p className="mt-1 font-medium text-gray-900">{doc.page_count ?? "—"}</p>
              </div>
              <div>
                <p className="text-gray-500">Chunks</p>
                <p className="mt-1 font-medium text-gray-900">{doc.chunk_count ?? "—"}</p>
              </div>
              <div>
                <p className="text-gray-500">Uploaded</p>
                <p className="mt-1 font-medium text-gray-900">{formatDate(doc.created_at)}</p>
              </div>
            </div>
            {doc.error_message && (
              <div className="mt-4 rounded-lg bg-red-50 border border-red-200 p-3">
                <p className="text-sm font-medium text-red-700">Processing error</p>
                <p className="text-sm text-red-600 mt-1">{doc.error_message}</p>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Chunk preview section */}
      {showChunkSection && (
        <div className="rounded-xl border border-gray-200 bg-white shadow-sm">
          <button
            onClick={() => setShowChunks((prev) => !prev)}
            className="flex w-full items-center justify-between px-6 py-4 text-left hover:bg-gray-50 rounded-xl"
            aria-expanded={showChunks}
          >
            <span className="text-sm font-medium text-gray-900">
              Chunk Preview ({doc.chunk_count} chunks)
            </span>
            {showChunks ? (
              <ChevronUp className="h-4 w-4 text-gray-500" aria-hidden="true" />
            ) : (
              <ChevronDown className="h-4 w-4 text-gray-500" aria-hidden="true" />
            )}
          </button>

          {showChunks && (
            <div className="border-t border-gray-100 px-6 pb-6">
              {chunksLoading ? (
                <div className="flex justify-center py-8">
                  <LoadingSpinner size="md" />
                </div>
              ) : chunks && chunks.length > 0 ? (
                <div className="mt-4 space-y-3">
                  {chunks.slice(0, 10).map((chunk) => (
                    <div
                      key={chunk.id}
                      className="rounded-lg border border-gray-100 bg-gray-50 p-4"
                    >
                      <div className="flex items-center gap-3 text-xs text-gray-500 mb-2">
                        <span className="font-medium text-gray-700">Chunk {chunk.chunk_index + 1}</span>
                        {chunk.page_number != null && (
                          <span>Page {chunk.page_number}</span>
                        )}
                        {chunk.section && (
                          <span className="rounded bg-brand-50 px-2 py-0.5 text-brand-700">
                            {chunk.section}
                          </span>
                        )}
                        {chunk.char_count != null && (
                          <span>{chunk.char_count} chars</span>
                        )}
                      </div>
                      <p className="text-sm text-gray-700 leading-relaxed">
                        {chunk.text_preview.slice(0, 200)}
                        {chunk.text_preview.length > 200 ? "..." : ""}
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="mt-4 text-sm text-gray-500">No chunks available.</p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
