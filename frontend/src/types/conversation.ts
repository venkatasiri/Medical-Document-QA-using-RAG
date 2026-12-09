import type { Citation } from "./chat";

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title?: string | null;
  document_ids?: string[] | null;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail {
  id: string;
  title?: string | null;
  document_ids?: string[] | null;
  messages: Message[];
  created_at: string;
  updated_at: string;
}
