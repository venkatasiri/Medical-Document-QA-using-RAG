import axios, { type AxiosInstance, type AxiosResponse } from "axios";
import type { APIResponse } from "@/types/api";

const BASE_URL = import.meta.env.VITE_API_URL ?? "/api";

export const apiClient: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 60000,
});

// Response interceptor — unwrap the envelope or throw a structured error
apiClient.interceptors.response.use(
  (response: AxiosResponse<APIResponse<unknown>>) => response,
  (error) => {
    // Normalize network / server errors into a consistent shape
    const message =
      error.response?.data?.error?.message ??
      error.message ??
      "An unexpected error occurred";
    const code =
      error.response?.data?.error?.code ??
      `HTTP_${error.response?.status ?? "NETWORK_ERROR"}`;
    return Promise.reject({ code, message });
  }
);

/** Extract data from the standard API envelope. */
export async function unwrap<T>(
  promise: Promise<AxiosResponse<APIResponse<T>>>
): Promise<T> {
  const response = await promise;
  const body = response.data;
  if (!body.success || body.data === null) {
    throw {
      code: body.error?.code ?? "UNKNOWN_ERROR",
      message: body.error?.message ?? "Request failed",
    };
  }
  return body.data;
}
