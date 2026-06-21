export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:5000/api").replace(/\/$/, "");


export type Avatar = {
  id: number;
  name: string;
  createdAt: string;
  currentVersion: number;
  preview: {
    hair: string;
    body: string;
    hasGlasses: boolean;
    accessory: string;
    style: string;
    palette: string[];
  };
  versions: Array<{ versionNumber: number; createdAt: string; config: unknown }>;
};

export function getToken() {
  if (typeof window === "undefined") return "";
  return localStorage.getItem("pixelmate_token") || "";
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${API_URL}${normalizedPath}`;

  let response: Response;
  try {
    response = await fetch(url, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
      },
    });
  } catch (err) {
    console.error("API Fetch Error:", err);
    throw new Error(`Network error: Could not connect to the server. Please ensure the backend is running and CORS is configured. Details: ${err instanceof Error ? err.message : String(err)}`);
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    // Flask-JWT-Extended's built-in error handlers (missing/expired/invalid
    // token, etc.) respond with {"msg": "..."} — a different key than the
    // {"message": "..."} shape our own route handlers use. Without this
    // fallback, any auth failure silently fell through to the generic
    // "PixelMate request failed." text instead of a clear explanation.
    //
    // IMPORTANT: only treat 401/422 as a *session expiry* when this request
    // actually carried a token. /auth/login and /auth/signup are public,
    // unauthenticated endpoints — a 401 there means "wrong email/password",
    // not "your session expired". Without this guard, a wrong password on
    // the login page itself would get rewritten into "session expired" and
    // bounce the user right back to /login, making login look broken.
    if ((response.status === 401 || response.status === 422) && token) {
      // Access tokens expire after a while (Flask-JWT-Extended's default is
      // 15 minutes) — if someone spends a few minutes filling out the
      // Create Companion form, their token can expire before they hit
      // Save. Handle this centrally here (rather than in every page that
      // calls api()) by clearing the stale session and sending them back
      // to log in, with a clear reason instead of a generic failure.
      if (typeof window !== "undefined") {
        localStorage.removeItem("pixelmate_token");
        localStorage.removeItem("pixelmate_user");
        window.dispatchEvent(new Event("pixelmate-auth-change"));
        if (!window.location.pathname.startsWith("/login")) {
          window.location.href = "/login?reason=session-expired";
        }
      }
      throw new Error("Your session has expired. Please log in again.");
    }
    throw new Error(data.message || data.msg || "PixelMate request failed.");
  }
  return data as T;
}

export function downloadUrl(avatarId: number, version: number) {
  return `${API_URL}/avatars/${avatarId}/versions/${version}/download`;
}
