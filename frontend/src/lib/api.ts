export type ApiError = { error?: string; errors?: Record<string, string[]> };

export class ApiClientError extends Error {
  constructor(message: string, public status: number, public details?: ApiError) {
    super(message);
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  if (options.body) headers.set("Content-Type", "application/json");

  const response = await fetch(`/api${path}`, {
    ...options,
    headers,
  });

  const text = await response.text();
  let data: T | ApiError | null = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    const details = data as ApiError | null;
    const message =
      details?.error ||
      (details?.errors ? Object.values(details.errors).flat().join(" ") : null) ||
      `Request failed (${response.status})`;
    throw new ApiClientError(message, response.status, details || undefined);
  }

  return (data ?? ({} as T)) as T;
}
