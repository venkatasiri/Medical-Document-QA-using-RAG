import { apiClient, unwrap } from "./client";

export interface ServiceStatus {
  status: string;
  detail?: string;
  provider?: string;
}

export interface HealthStatus {
  status: string;
  version: string;
  environment: string;
  services: Record<string, ServiceStatus>;
}

export const healthApi = {
  check: () => unwrap<HealthStatus>(apiClient.get("/health")),
};
