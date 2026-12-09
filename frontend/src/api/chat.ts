import { apiClient, unwrap } from "./client";
import type { ChatQueryRequest, ChatQueryResponse } from "@/types/chat";

export const chatApi = {
  query: (request: ChatQueryRequest) =>
    unwrap<ChatQueryResponse>(apiClient.post("/chat/query", request)),
};
