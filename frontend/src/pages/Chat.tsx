import { useState, useRef, useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import { Send, Bot, User, BookOpen } from "lucide-react";
import { useMutation } from "@tanstack/react-query";
import { chatApi } from "@/api/chat";
import { useChatStore } from "@/store/chatStore";
import { LoadingSpinner } from "@/components/common/LoadingSpinner";
import type { Citation } from "@/types/chat";
import { cn } from "@/utils/cn";

function CitationBadge({
  index,
  onClick,
}: {
  index: number;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className="inline-flex h-5 w-5 items-center justify-center rounded bg-brand-100 text-xs font-bold text-brand-700 hover:bg-brand-200 align-super mx-0.5"
      aria-label={`View citation ${index}`}
    >
      {index}
    </button>
  );
}

function SourceViewer({
  citation,
  onClose,
}: {
  citation: Citation;
  onClose: () => void;
}) {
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
            <h3 className="font-semibold text-gray-900">Source [{citation.citation_id}]</h3>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600"
            aria-label="Close"
          >
            ✕
          </button>
        </div>
        <div className="px-6 py-4 space-y-3">
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <p className="text-gray-500">Document</p>
              <p className="font-medium text-gray-900">{citation.document_name}</p>
            </div>
            {citation.page_number && (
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
          </div>
          <div>
            <p className="mb-1 text-xs font-medium uppercase tracking-wider text-gray-500">
              Retrieved passage
            </p>
            <blockquote className="rounded-lg bg-brand-50 border-l-4 border-brand-400 px-4 py-3 text-sm text-gray-800 italic">
              "{citation.source_text}"
            </blockquote>
          </div>
        </div>
      </div>
    </div>
  );
}

function renderAnswerWithCitations(
  answer: string,
  citations: Citation[],
  onCitationClick: (c: Citation) => void
) {
  const parts = answer.split(/(\[\d+\])/g);
  return parts.map((part, i) => {
    const match = part.match(/^\[(\d+)\]$/);
    if (match) {
      const idx = parseInt(match[1], 10);
      const citation = citations.find((c) => c.citation_id === idx);
      if (citation) {
        return (
          <CitationBadge
            key={i}
            index={idx}
            onClick={() => onCitationClick(citation)}
          />
        );
      }
    }
    return <span key={i}>{part}</span>;
  });
}

export function Chat() {
  const [searchParams] = useSearchParams();
  const [input, setInput] = useState("");
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const { messages, conversationId, isLoading, addMessage, setConversationId, setLoading } =
    useChatStore();

  // Pre-select document from URL param if provided
  const docFromUrl = searchParams.get("document");
  const documentIds = docFromUrl ? [docFromUrl] : undefined;

  const mutation = useMutation({
    mutationFn: chatApi.query,
    onMutate: () => setLoading(true),
    onSuccess: (data) => {
      setConversationId(data.conversation_id);
      addMessage({
        id: data.message_id,
        role: "assistant",
        content: data.answer,
        citations: data.citations,
        abstained: data.abstained,
        timestamp: new Date().toISOString(),
      });
    },
    onError: (err: { message: string }) => {
      addMessage({
        id: crypto.randomUUID(),
        role: "assistant",
        content: `Error: ${err.message}`,
        citations: [],
        timestamp: new Date().toISOString(),
      });
    },
    onSettled: () => setLoading(false),
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = input.trim();
    if (!q || isLoading) return;

    addMessage({
      id: crypto.randomUUID(),
      role: "user",
      content: q,
      citations: [],
      timestamp: new Date().toISOString(),
    });
    setInput("");

    mutation.mutate({
      question: q,
      conversation_id: conversationId ?? undefined,
      document_ids: documentIds,
    });
  };

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  return (
    <>
      <div className="flex h-[calc(100vh-12rem)] flex-col rounded-xl border border-gray-200 bg-white shadow-sm overflow-hidden">
        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6" role="log" aria-live="polite" aria-label="Chat messages">
          {messages.length === 0 && (
            <div className="flex flex-col items-center justify-center h-full text-center text-gray-500">
              <Bot className="mb-4 h-16 w-16 text-gray-300" aria-hidden="true" />
              <p className="text-lg font-medium text-gray-700">Ask a question about your documents</p>
              <p className="mt-1 text-sm max-w-md">
                Upload a PDF, DOCX, or TXT medical document, then ask anything about its contents.
              </p>
              <div className="mt-4 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800 max-w-md">
                <span className="font-semibold">Powered by MedCPT + Groq.</span> Biomedical semantic search with fast AI answers — all grounded in your documents.
              </div>
            </div>
          )}

          {messages.map((msg) => (
            <div
              key={msg.id}
              className={cn("flex gap-3", msg.role === "user" ? "justify-end" : "justify-start")}
            >
              {msg.role === "assistant" && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-100">
                  <Bot className="h-4 w-4 text-brand-700" aria-hidden="true" />
                </div>
              )}

              <div className={cn("max-w-[80%] rounded-2xl px-4 py-3 text-sm",
                msg.role === "user"
                  ? "bg-brand-600 text-white"
                  : "bg-gray-100 text-gray-900"
              )}>
                <p className="leading-relaxed">
                  {msg.role === "assistant"
                    ? renderAnswerWithCitations(msg.content, msg.citations, setActiveCitation)
                    : msg.content}
                </p>

                {/* Sources panel */}
                {msg.citations.length > 0 && (
                  <div className="mt-3 pt-3 border-t border-gray-200 space-y-1.5">
                    <p className="text-xs font-semibold uppercase tracking-wider text-gray-500">
                      Sources
                    </p>
                    {msg.citations.map((c) => (
                      <button
                        key={c.citation_id}
                        onClick={() => setActiveCitation(c)}
                        className="block w-full text-left rounded-lg bg-white border border-gray-200 px-3 py-2 text-xs hover:border-brand-300 hover:bg-brand-50 transition-colors"
                      >
                        <span className="font-bold text-brand-700">[{c.citation_id}]</span>{" "}
                        <span className="font-medium">{c.document_name}</span>
                        {c.page_number && <span className="text-gray-500"> · Page {c.page_number}</span>}
                        {c.section && <span className="text-gray-500"> · {c.section}</span>}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {msg.role === "user" && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gray-200">
                  <User className="h-4 w-4 text-gray-600" aria-hidden="true" />
                </div>
              )}
            </div>
          ))}

          {isLoading && (
            <div className="flex gap-3">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-100">
                <Bot className="h-4 w-4 text-brand-700" aria-hidden="true" />
              </div>
              <div className="flex items-center gap-2 rounded-2xl bg-gray-100 px-4 py-3 text-sm text-gray-500">
                <LoadingSpinner size="sm" />
                Thinking…
              </div>
            </div>
          )}
          <div ref={bottomRef} aria-hidden="true" />
        </div>

        {/* Input */}
        <form
          onSubmit={handleSubmit}
          className="border-t border-gray-200 p-4 flex gap-3"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question about your documents…"
            disabled={isLoading}
            className="flex-1 rounded-xl border border-gray-300 bg-gray-50 px-4 py-2.5 text-sm focus:border-brand-500 focus:bg-white focus:outline-none focus:ring-1 focus:ring-brand-500 disabled:opacity-50"
            aria-label="Question input"
          />
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            className="flex items-center gap-2 rounded-xl bg-brand-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            <Send className="h-4 w-4" aria-hidden="true" />
            Send
          </button>
        </form>
      </div>

      {activeCitation && (
        <SourceViewer citation={activeCitation} onClose={() => setActiveCitation(null)} />
      )}
    </>
  );
}
