export interface Citation {
  citation_id: number;
  document_id: string;
  document_name: string;
  chunk_id: string;
  page_number?: number | null;
  section?: string | null;
  source_text: string;
  relevance_score?: number | null;
}

export interface ChatQueryRequest {
  question: string;
  conversation_id?: string | null;
  document_ids?: string[] | null;
}

export interface ChatQueryResponse {
  conversation_id: string;
  message_id: string;
  answer: string;
  citations: Citation[];
  abstained: boolean;
  retrieval_metadata?: Record<string, unknown> | null;
}
