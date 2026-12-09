import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Badge, statusVariant } from "./badge";

describe("Badge", () => {
  it("renders text", () => {
    render(<Badge>running</Badge>);
    expect(screen.getByText("running")).toBeInTheDocument();
  });

  it("maps statuses to variants", () => {
    expect(statusVariant("completed")).toBe("success");
    expect(statusVariant("failed")).toBe("destructive");
    expect(statusVariant("running")).toBe("default");
    expect(statusVariant("queued")).toBe("muted");
    expect(statusVariant("unknown-x")).toBe("secondary");
  });
});
