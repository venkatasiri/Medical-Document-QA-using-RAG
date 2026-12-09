import { create } from "zustand";
import type { Citation } from "@/types/chat";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  abstained?: boolean;
  timestamp: string;
}

interface ChatState {
  messages: ChatMessage[];
  conversationId: string | null;
  selectedDocumentIds: string[];
  activeCitation: Citation | null;
  isLoading: boolean;

  addMessage: (msg: ChatMessage) => void;
  setConversationId: (id: string | null) => void;
  setSelectedDocumentIds: (ids: string[]) => void;
  setActiveCitation: (citation: Citation | null) => void;
  setLoading: (loading: boolean) => void;
  clearChat: () => void;
}

export const useChatStore = create<ChatState>((set) => ({
  messages: [],
  conversationId: null,
  selectedDocumentIds: [],
  activeCitation: null,
  isLoading: false,

  addMessage: (msg) => set((s) => ({ messages: [...s.messages, msg] })),
  setConversationId: (id) => set({ conversationId: id }),
  setSelectedDocumentIds: (ids) => set({ selectedDocumentIds: ids }),
  setActiveCitation: (citation) => set({ activeCitation: citation }),
  setLoading: (loading) => set({ isLoading: loading }),
  clearChat: () =>
    set({ messages: [], conversationId: null, activeCitation: null }),
}));
