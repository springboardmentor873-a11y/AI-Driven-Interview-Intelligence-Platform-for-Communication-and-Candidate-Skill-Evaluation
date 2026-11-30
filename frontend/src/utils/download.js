/** The file name from a Content-Disposition header, or `fallback`. Characters that cannot be in a file name become "_". */
export function filenameFromDisposition(header, fallback) {
  const text = header || "";
  const match = /filename\*=UTF-8''([^;]+)/i.exec(text) || /filename="?([^";]+)"?/i.exec(text);
  if (!match) return fallback;
  try {
    const decoded = decodeURIComponent(match[1]);
    const name = [...decoded].filter((ch) => ch.charCodeAt(0) >= 32).join("").replace(/[\\/:*?"<>|]/g, "_").trim();
    return name || fallback;
  } catch {
    return fallback;
  }
}

/** A sentence for a failed download. With a blob response the error body is a Blob, so it is read as JSON first. */
export async function downloadErrorMessage(error) {
  const response = error?.response;
  if (!response) return "Could not reach the server. Check your connection and try again.";
  if (response.status === 429) return "You have downloaded a lot of reports. Try again in a little while.";
  let body = response.data;
  if (typeof body?.text === "function") {
    try {
      body = JSON.parse(await body.text());
    } catch {
      body = null;
    }
  }
  return typeof body?.detail === "string" ? body.detail : "Could not create the report. Try again.";
}
