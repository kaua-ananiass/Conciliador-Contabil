import { invoke } from "@tauri-apps/api/core";
export async function api<T = any>(
  action: string,
  payload: Record<string, unknown> = {},
): Promise<T> {
  const request = { action, payload };
  // Development-only adapter lets regression tests exercise real services on temporary databases.
  const test = (window as any).__ADEN_TEST_INVOKE;
  if (import.meta.env.DEV && test) return test(request);
  return invoke<T>("aden_request", { request });
}
