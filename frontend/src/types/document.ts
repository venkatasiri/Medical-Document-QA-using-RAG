export type DocumentStatus = "UPLOADED" | "PROCESSING" | "INDEXING" | "READY" | "FAILED";

export type DocumentFileType = "pdf" | "docx" | "txt" | "png" | "jpg" | "jpeg" | "tiff" | "tif" | "bmp" | "webp";

export interface Document {
  id: string;
  filename: string;
  original_name: string;
  file_type: string;
  file_size: number;
  status: DocumentStatus;
  error_message?: string | null;
  page_count?: number | null;
  chunk_count?: number | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentListResponse {
  items: Document[];
  total: number;
  page: number;
  page_size: number;
}

export interface DocumentUploadResponse {
  document_id: string;
  original_name: string;
  filename: string;
  file_type: string;
  file_size: number;
  status: string;
  message: string;
}

export interface ChunkPreview {
  id: string;
  chunk_index: number;
  page_number: number | null;
  section: string | null;
  text_preview: string;
  token_count: number | null;
  char_count: number | null;
}
