import { useQuery } from "@tanstack/react-query";
import { auth, useSession } from "./session";
import i18n from "../locales";
const rawBase = (import.meta.env.VITE_API_BASE_URL || "").trim();
const normalizedBase =
  rawBase && !/^https?:\/\//i.test(rawBase) && !rawBase.startsWith("/")
    ? `https://${rawBase}`
    : rawBase;
const root =
  normalizedBase.replace(/\/+$/, "").replace(/\/api\/v1$/, "") + "/api/v1";
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    detail: string,
  ) {
    super(detail);
  }
}
type Options = {
  method?: "GET" | "POST" | "PATCH";
  data?: unknown;
  signal?: AbortSignal;
  binary?: boolean;
};
export async function request<T>(
  path: string,
  options: Options = {},
): Promise<T> {
  const user = auth?.currentUser;
  if (!user) throw new ApiError(401, "unauthorized", "Sign in again");
  const token = await user.getIdToken();
  if (auth?.currentUser?.uid !== user.uid)
    throw new ApiError(401, "unauthorized", "Sign in again");
  const { data } = options,
    form = data instanceof FormData,
    controller = new AbortController(),
    abort = () => controller.abort();
  const timer = setTimeout(
    abort,
    options.binary || form || path.startsWith("/chat/") ? 90000 : 30000,
  );
  options.signal?.addEventListener("abort", abort, { once: true });
  if (options.signal?.aborted) abort();
  try {
    const r = await fetch(root + path, {
      method: options.method || "GET",
      headers: {
        Authorization: "Bearer " + token,
        "Accept-Language": i18n.language,
        ...(data && !form ? { "Content-Type": "application/json" } : {}),
      },
      body:
        data === undefined
          ? undefined
          : form
            ? (data as FormData)
            : JSON.stringify(data),
      signal: controller.signal,
      cache: "no-store",
      redirect: "error",
    });
    if (!r.ok) {
      const e = await r.json().catch(() => ({}));
      throw new ApiError(
        r.status,
        e.error?.code || "unavailable",
        e.error?.message || "Service unavailable",
      );
    }
    if (options.binary) {
      const blob = await r.blob();
      if (path === "/voice/synthesize" && !blob.type.startsWith("audio/"))
        throw new Error("Invalid audio response");
      return blob as T;
    }
    const result = await r.json();
    if (!Object.hasOwn(result, "data"))
      throw new Error("Invalid service response");
    return result.data as T;
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", abort);
  }
}
export function useResource<T>(path: string | null) {
  const { user } = useSession();
  return useQuery({
    queryKey: ["api", user?.uid, path === "/me" || path === "/farms" ? "profile" : i18n.language, path],
    queryFn: ({ signal }) => request<T>(path!, { signal }),
    enabled: !!user && !!path,
    retry: false,
  });
}
export function errorText(e: unknown) {
  if (e instanceof ApiError) {
    if (e.status === 401) return "Your session has expired. Log in again.";
    if (e.status === 403) return "Access is restricted.";
    if (e.status === 429) return "Usage limit reached. Try again later.";
    if (e.status === 422 || e.status === 400)
      return "Check the submitted values.";
  }
  return "Service unavailable. Check your connection and retry.";
}
export const query = (obj: Record<string, string | undefined | null>) =>
  new URLSearchParams(
    Object.entries(obj).filter((x): x is [string, string] => !!x[1]),
  ).toString();
