import { describe, expect, it } from "vitest";
import { styleAffiche } from "./styleImages";

describe("styleAffiche", () => {
  it("keeps the chosen style when it exists", () => {
    expect(styleAffiche("photo", ["aquarelle", "photo"])).toBe("photo");
  });
  it("falls back to the other style while the chosen one is missing", () => {
    expect(styleAffiche("photo", ["aquarelle"])).toBe("aquarelle");
  });
  it("returns null when nothing is generated (the SVG stays)", () => {
    expect(styleAffiche("aquarelle", [])).toBeNull();
  });
});
