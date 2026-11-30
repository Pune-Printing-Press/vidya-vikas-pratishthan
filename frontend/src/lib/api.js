const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "/api";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export function withQuery(path, params) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, value);
    }
  });
  const query = search.toString();
  return query ? `${path}?${query}` : path;
}

export async function api(path, { method = "GET", body, form, signal } = {}) {
  const options = { method, signal };
  if (form) {
    options.body = form;
  } else if (body !== undefined) {
    options.body = JSON.stringify(body);
    options.headers = { "Content-Type": "application/json" };
  }

  let response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, options);
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new ApiError("The server could not be reached. Check your internet connection.", 0);
  }

  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }

  if (!response.ok) {
    let message = data?.detail;
    if (Array.isArray(message)) {
      message = message.map((item) => item.msg).join("; ");
    }
    if (!message) {
      message =
        response.status === 413
          ? "This part of the PDF is too large to send."
          : response.status === 504
            ? "The server took too long to respond. Try again."
            : `The request failed (error ${response.status}).`;
    }
    throw new ApiError(message, response.status);
  }
  return data;
}
