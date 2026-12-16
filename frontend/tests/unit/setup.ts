import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach } from "vitest";

// Node may expose its own incomplete localStorage: the tests use a plain in-memory one.
class MemoryStorage {
  private data = new Map<string, string>();
  getItem = (k: string) => this.data.get(k) ?? null;
  setItem = (k: string, v: string) => void this.data.set(k, String(v));
  removeItem = (k: string) => void this.data.delete(k);
  clear = () => this.data.clear();
}
beforeEach(() => Object.defineProperty(globalThis, "localStorage", { value: new MemoryStorage(), configurable: true }));
afterEach(cleanup);
