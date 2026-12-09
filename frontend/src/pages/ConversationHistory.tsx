import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { MessageSquare, Trash2 } from "lucide-react";
import { conversationsApi } from "@/api/conversations";
import { LoadingSpinner } from "@/components/common/LoadingSpinner";
import { formatDate } from "@/utils/formatters";

export function ConversationHistory() {
  const queryClient = useQueryClient();

  const { data: conversations, isLoading } = useQuery({
    queryKey: ["conversations"],
    queryFn: conversationsApi.list,
  });

  const deleteMutation = useMutation({
    mutationFn: conversationsApi.delete,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["conversations"] }),
  });

  return (
    <div className="space-y-4">
      {isLoading ? (
        <div className="flex justify-center py-12">
          <LoadingSpinner />
        </div>
      ) : !conversations || conversations.length === 0 ? (
        <div className="rounded-xl border border-gray-200 bg-white py-12 text-center shadow-sm">
          <MessageSquare className="mx-auto mb-3 h-10 w-10 text-gray-300" aria-hidden="true" />
          <p className="font-medium text-gray-600">No conversations yet</p>
          <p className="mt-1 text-sm text-gray-500">
            Start a{" "}
            <Link to="/chat" className="text-brand-600 hover:underline">
              new chat
            </Link>{" "}
            to get started.
          </p>
        </div>
      ) : (
        conversations.map((conv) => (
          <div
            key={conv.id}
            className="flex items-center justify-between rounded-xl border border-gray-200 bg-white px-6 py-4 shadow-sm hover:border-brand-300 transition-colors"
          >
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-brand-100">
                <MessageSquare className="h-5 w-5 text-brand-600" aria-hidden="true" />
              </div>
              <div>
                <p className="font-medium text-gray-900">
                  {conv.title ?? "Untitled conversation"}
                </p>
                <p className="text-sm text-gray-500">
                  {conv.message_count} messages · {formatDate(conv.created_at)}
                </p>
              </div>
            </div>
            <div className="flex gap-2">
              <Link
                to={`/conversations/${conv.id}`}
                className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50"
              >
                Open
              </Link>
              <button
                onClick={() => deleteMutation.mutate(conv.id)}
                disabled={deleteMutation.isPending}
                className="rounded-lg p-1.5 text-gray-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
                aria-label="Delete conversation"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          </div>
        ))
      )}
    </div>
  );
}
