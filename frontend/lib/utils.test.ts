import { describe, expect, it } from "vitest";
import { cn, formatCurrency, formatDuration } from "./utils";

describe("utils", () => {
  it("cn merges classes", () => {
    expect(cn("a", "b")).toBe("a b");
    expect(cn("px-2", "px-4")).toBe("px-4");
  });

  it("formats currency", () => {
    expect(formatCurrency(12.5, "GBP")).toContain("12.50");
  });

  it("formats duration", () => {
    expect(formatDuration(45)).toBe("45s");
    expect(formatDuration(125)).toBe("2m 5s");
  });
});
