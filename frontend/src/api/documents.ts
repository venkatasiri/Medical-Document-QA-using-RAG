import { apiClient, unwrap } from "./client";
import type { ChunkPreview, Document, DocumentListResponse, DocumentUploadResponse } from "@/types/document";

export const documentsApi = {
  list: (page = 1, pageSize = 20, status?: string) =>
    unwrap<DocumentListResponse>(
      apiClient.get("/documents", { params: { page, page_size: pageSize, status } })
    ),

  get: (id: string) =>
    unwrap<Document>(apiClient.get(`/documents/${id}`)),

  upload: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return unwrap<DocumentUploadResponse>(
      apiClient.post("/documents/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
    );
  },

  delete: (id: string) =>
    unwrap<{ message: string }>(apiClient.delete(`/documents/${id}`)),

  reindex: (id: string) =>
    unwrap<{ message: string }>(apiClient.post(`/documents/${id}/reindex`)),

  getChunks: async (id: string): Promise<ChunkPreview[]> => {
    const response = await apiClient.get<{ success: boolean; data: ChunkPreview[]; error: null }>(
      `/documents/${id}/chunks`
    );
    return response.data.data;
  },
};
