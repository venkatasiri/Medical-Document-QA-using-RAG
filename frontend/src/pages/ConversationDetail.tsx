import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Bot, User, BookOpen, MessageSquare } from "lucide-react";
import { conversationsApi } from "@/api/conversations";
import { LoadingSpinner } from "@/components/common/LoadingSpinner";
import { formatDate } from "@/utils/formatters";
import type { Citation } from "@/types/chat";
import { cn } from "@/utils/cn";
import { useState } from "react";

// ── Citation source viewer ────────────────────────────────────────────────────

function SourcePanel({ citation, onClose }: { citation: Citation; onClose: () => void }) {
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Citation source"
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-4 sm:items-center"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="w-full max-w-lg rounded-2xl bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-gray-100 px-6 py-4">
          <div className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-brand-600" aria-hidden="true" />
            <h3 className="font-semibold text-gray-900">
              Source [{citation.citation_id}]
            </h3>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600"
            aria-label="Close"
          >
            ✕
          </button>
        </div>
        <div className="space-y-3 px-6 py-4">
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <p className="text-gray-500">Document</p>
              <p className="font-medium text-gray-900">{citation.document_name}</p>
            </div>
            {citation.page_number != null && (
              <div>
                <p className="text-gray-500">Page</p>
                <p className="font-medium text-gray-900">{citation.page_number}</p>
              </div>
            )}
            {citation.section && (
              <div>
                <p className="text-gray-500">Section</p>
                <p className="font-medium text-gray-900">{citation.section}</p>
              </div>
            )}
            {citation.relevance_score != null && (
              <div>
                <p className="text-gray-500">Relevance</p>
                <p className="font-medium text-gray-900">
                  {(citation.relevance_score * 100).toFixed(0)}%
                </p>
              </div>
            )}
          </div>
          <div>
            <p className="mb-1 text-xs font-medium uppercase tracking-wider text-gray-500">
              Passage
            </p>
            <blockquote className="rounded-lg border-l-4 border-brand-400 bg-brand-50 px-4 py-3 text-sm italic text-gray-800">
              "{citation.source_text}"
            </blockquote>
          </div>
        </div>
      </div>
    </div>
  );
}

// ── Message bubble ────────────────────────────────────────────────────────────

function MessageBubble({
  role,
  content,
  citations,
  createdAt,
}: {
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  createdAt: string;
}) {
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);

  // Render answer text with inline [N] citation badges
  function renderWithCitations(text: string) {
    const parts = text.split(/(\[\d+\])/g);
    return parts.map((part, i) => {
      const match = part.match(/^\[(\d+)\]$/);
      if (match) {
        const idx = parseInt(match[1], 10);
        const cit = citations.find((c) => c.citation_id === idx);
        if (cit) {
          return (
            <button
              key={i}
              onClick={() => setActiveCitation(cit)}
              className="mx-0.5 inline-flex h-5 w-5 items-center justify-center rounded bg-brand-100 align-super text-xs font-bold text-brand-700 hover:bg-brand-200"
              aria-label={`View source ${idx}`}
            >
              {idx}
            </button>
          );
        }
      }
      return <span key={i}>{part}</span>;
    });
  }

  return (
    <>
      <div
        className={cn(
          "flex gap-3",
          role === "user" ? "justify-end" : "justify-start"
        )}
      >
        {role === "assistant" && (
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-100">
            <Bot className="h-4 w-4 text-brand-700" aria-hidden="true" />
          </div>
        )}

        <div
          className={cn(
            "max-w-[80%] rounded-2xl px-4 py-3 text-sm",
            role === "user"
              ? "bg-brand-600 text-white"
              : "bg-gray-100 text-gray-900"
          )}
        >
          <p className="leading-relaxed">
            {role === "assistant"
              ? renderWithCitations(content)
              : content}
          </p>

          {/* Source list under assistant message */}
          {role === "assistant" && citations.length > 0 && (
            <div className="mt-3 space-y-1.5 border-t border-gray-200 pt-3">
              <p className="text-xs font-semibold uppercase tracking-wider text-gray-500">
                Sources
              </p>
              {citations.map((c) => (
                <button
                  key={c.citation_id}
                  onClick={() => setActiveCitation(c)}
                  className="block w-full rounded-lg border border-gray-200 bg-white px-3 py-2 text-left text-xs hover:border-brand-300 hover:bg-brand-50 transition-colors"
                >
                  <span className="font-bold text-brand-700">[{c.citation_id}]</span>{" "}
                  <span className="font-medium">{c.document_name}</span>
                  {c.page_number != null && (
                    <span className="text-gray-500"> · Page {c.page_number}</span>
                  )}
                </button>
              ))}
            </div>
          )}

          <p
            className={cn(
              "mt-1 text-right text-[11px]",
              role === "user" ? "text-brand-200" : "text-gray-400"
            )}
          >
            {formatDate(createdAt)}
          </p>
        </div>

        {role === "user" && (
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gray-200">
            <User className="h-4 w-4 text-gray-600" aria-hidden="true" />
          </div>
        )}
      </div>

      {activeCitation && (
        <SourcePanel citation={activeCitation} onClose={() => setActiveCitation(null)} />
      )}
    </>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export function ConversationDetail() {
  const { id } = useParams<{ id: string }>();

  const { data: conversation, isLoading, isError } = useQuery({
    queryKey: ["conversation", id],
    queryFn: () => conversationsApi.get(id!),
    enabled: !!id,
  });

  if (isLoading) {
    return (
      <div className="flex justify-center py-16">
        <LoadingSpinner />
      </div>
    );
  }

  if (isError || !conversation) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 px-6 py-8 text-center">
        <p className="font-medium text-red-700">Could not load conversation.</p>
        <Link
          to="/conversations"
          className="mt-3 inline-flex items-center gap-1 text-sm text-brand-600 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" /> Back to conversations
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center gap-3">
        <Link
          to="/conversations"
          className="flex items-center gap-1 rounded-lg border border-gray-300 px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-50"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back
        </Link>
        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-100">
          <MessageSquare className="h-4 w-4 text-brand-600" aria-hidden="true" />
        </div>
        <div>
          <h1 className="text-base font-semibold text-gray-900 line-clamp-1">
            {conversation.title ?? "Untitled conversation"}
          </h1>
          <p className="text-xs text-gray-500">
            {conversation.messages.length} messages · {formatDate(conversation.created_at)}
          </p>
        </div>
      </div>

      {/* Messages */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        {conversation.messages.length === 0 ? (
          <p className="py-8 text-center text-sm text-gray-500">
            No messages in this conversation.
          </p>
        ) : (
          <div className="space-y-6" role="log" aria-label="Conversation messages">
            {conversation.messages.map((msg) => (
              <MessageBubble
                key={msg.id}
                role={msg.role}
                content={msg.content}
                citations={msg.citations ?? []}
                createdAt={msg.created_at}
              />
            ))}
          </div>
        )}
      </div>

      {/* Continue in chat */}
      <div className="flex justify-end">
        <Link
          to={`/chat?conversation=${id}`}
          className="rounded-xl bg-brand-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-brand-700 transition-colors"
        >
          Continue this conversation
        </Link>
      </div>
    </div>
  );
}
