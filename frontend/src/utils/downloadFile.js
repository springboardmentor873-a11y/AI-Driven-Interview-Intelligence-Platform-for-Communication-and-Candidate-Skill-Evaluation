import client from "../api/client";
import { filenameFromDisposition } from "./download";

/** Download a file from the API (the access token is added by the API client) and hand it to the browser. */
export async function downloadFile(path, { params, fallbackName = "report" } = {}) {
  const response = await client.get(path, { params, responseType: "blob" });
  const name = filenameFromDisposition(response.headers?.["content-disposition"], fallbackName);
  const url = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return name;
}
