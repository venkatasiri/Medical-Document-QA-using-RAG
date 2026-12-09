import { apiClient, unwrap } from "./client";
import type { ConversationDetail, ConversationSummary } from "@/types/conversation";

export const conversationsApi = {
  list: () =>
    unwrap<ConversationSummary[]>(apiClient.get("/conversations")),

  get: (id: string) =>
    unwrap<ConversationDetail>(apiClient.get(`/conversations/${id}`)),

  delete: (id: string) =>
    unwrap<{ message: string }>(apiClient.delete(`/conversations/${id}`)),
};
