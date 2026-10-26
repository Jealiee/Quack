import { afterEach, describe, expect, it } from "vitest";
import { hasActiveConsent, setConsent } from "./consent";
import { localStore } from "./localStore";

afterEach(() => localStore.clear());

describe("consent gate", () => {
  it("does not grant sync access by default", () => {
    expect(hasActiveConsent("cloud_tasks")).toBe(false);
  });

  it("records grant and revocation as separate auditable events", () => {
    setConsent("cloud_tasks", true);
    expect(hasActiveConsent("cloud_tasks")).toBe(true);
    setConsent("cloud_tasks", false);
    expect(hasActiveConsent("cloud_tasks")).toBe(false);
    expect(localStore.snapshot().consents).toHaveLength(2);
  });
});
