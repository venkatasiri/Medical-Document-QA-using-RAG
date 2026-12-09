import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { StatusBadge } from "@/components/common/StatusBadge";

describe("StatusBadge", () => {
  it("renders READY status", () => {
    render(<StatusBadge status="READY" />);
    expect(screen.getByText("Ready")).toBeInTheDocument();
  });

  it("renders FAILED status", () => {
    render(<StatusBadge status="FAILED" />);
    expect(screen.getByText("Failed")).toBeInTheDocument();
  });

  it("renders PROCESSING status", () => {
    render(<StatusBadge status="PROCESSING" />);
    expect(screen.getByText("Processing")).toBeInTheDocument();
  });
});
