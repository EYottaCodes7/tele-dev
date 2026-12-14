// Sessions live in an httpOnly cookie set by the server: scripts (including any injected ones) can
// never read it, and the browser attaches it automatically to same-origin /api requests.

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function detailToMessage(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    const d = detail[0] as { msg?: string; loc?: (string | number)[] };
    const field = d.loc?.filter((x) => x !== "body").join(".");
    return field ? `${field}: ${d.msg}` : String(d.msg);
  }
  return "Something went wrong";
}

type Opts = { method?: string; body?: unknown; form?: FormData };

export async function api<T = unknown>(path: string, opts: Opts = {}): Promise<T> {
  const headers: Record<string, string> = {};
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { method: opts.method ?? "GET", headers, body, credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check your connection and try again.");
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, detailToMessage((data as { detail?: unknown }).detail));
  return data as T;
}

// ---- shared response types (only the fields the UI uses) --------------------------------
export type Person = {
  username: string;
  display_name: string;
  headline: string | null;
  avatar_url: string | null;
  reputation: number;
  skills?: string[];
  open_to_help?: boolean | null;
};
export type FeedItem = {
  id: number;
  title: string;
  excerpt: string;
  text: string | null;
  category: string;
  category_label: string;
  has_media: boolean;
  published_at: string;
  edited_at: string | null;
  original_url: string | null;
  source: { id: number; title: string; handle: string; url: string | null };
  bookmarked: boolean;
};
export type Post = {
  id: number;
  type: string;
  title: string;
  body: string;
  tags: string[];
  status: string;
  created_at: string;
  updated_at: string | null;
  author: Person;
  upvotes: number;
  comments: number;
  contact_telegram?: string | null;
  viewer: { upvoted: boolean; bookmarked: boolean; is_author: boolean };
};
export type Comment = {
  id: number;
  parent_id: number | null;
  body: string;
  status: string;
  created_at: string;
  author: Person;
  upvotes: number;
  viewer: { upvoted: boolean; is_author: boolean };
};
export type Meta = {
  categories: { key: string; label: string; count: number }[];
  post_types: { key: string; label: string; on_board: boolean }[];
  report_reasons: string[];
};
