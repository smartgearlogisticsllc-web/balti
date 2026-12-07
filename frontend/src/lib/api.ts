import type {
  AnalyzeResponse,
  ApiErrorDetail,
  ContactPayload,
  ContactResponse,
  JobCreatePayload,
  JobStatusResponse,
} from "./types";

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || "").replace(/\/$/, "");

export function buildApiUrl(path: string): string {
  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }
  return `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
}

export class BaltiClientError extends Error {
  detail: ApiErrorDetail;

  constructor(detail: ApiErrorDetail) {
    super(detail.message);
    this.name = "BaltiClientError";
    this.detail = detail;
  }
}

async function parseResponse<T>(res: Response): Promise<T> {
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }

  if (!res.ok) {
    const maybeErr = (body as { error?: ApiErrorDetail } | null)?.error;
    if (maybeErr && maybeErr.message) {
      throw new BaltiClientError(maybeErr);
    }
    if (res.status === 404 && !API_BASE) {
      throw new BaltiClientError({
        code: "NETWORK_ERROR",
        title: "Backend API Not Connected",
        message: "The Balti frontend could not find the Python FastAPI + FFmpeg backend.",
        hint: "If running on Netlify, set NEXT_PUBLIC_API_BASE_URL in Netlify Site Settings -> Environment Variables to your deployed backend URL (e.g. Render or Railway) and redeploy.",
      });
    }
    throw new BaltiClientError({
      code: "NETWORK_ERROR",
      title: "Server Communication Error",
      message: `The server returned an unexpected response (${res.status}).`,
      hint: "Please check that the Balti backend service is running and try again.",
    });
  }

  return body as T;
}

export async function analyzeVideoUrl(
  url: string,
  signal?: AbortSignal
): Promise<AnalyzeResponse> {
  try {
    const res = await fetch(buildApiUrl("/api/v1/analyze"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
      signal,
    });
    return await parseResponse<AnalyzeResponse>(res);
  } catch (err) {
    if (err instanceof BaltiClientError) throw err;
    if ((err as Error)?.name === "AbortError") throw err;
    throw new BaltiClientError({
      code: "NETWORK_ERROR",
      title: "Network Connection Error",
      message: "Unable to connect to the Balti media analysis service.",
      hint: "Check your internet connection and verify the backend server is reachable.",
    });
  }
}

export async function createDownloadJob(
  payload: JobCreatePayload
): Promise<JobStatusResponse> {
  try {
    const res = await fetch(buildApiUrl("/api/v1/jobs"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    return await parseResponse<JobStatusResponse>(res);
  } catch (err) {
    if (err instanceof BaltiClientError) throw err;
    throw new BaltiClientError({
      code: "NETWORK_ERROR",
      title: "Network Connection Error",
      message: "Could not start the download job due to a network issue.",
    });
  }
}

export async function getJobStatus(jobId: string): Promise<JobStatusResponse> {
  const res = await fetch(buildApiUrl(`/api/v1/jobs/${jobId}`), {
    cache: "no-store",
  });
  return parseResponse<JobStatusResponse>(res);
}

export async function cancelDownloadJob(jobId: string): Promise<JobStatusResponse> {
  const res = await fetch(buildApiUrl(`/api/v1/jobs/${jobId}/cancel`), {
    method: "POST",
  });
  return parseResponse<JobStatusResponse>(res);
}

export async function submitContactForm(
  payload: ContactPayload
): Promise<ContactResponse> {
  const res = await fetch(buildApiUrl("/api/v1/contact"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse<ContactResponse>(res);
}

function isIOSorMobileSafari(): boolean {
  if (typeof navigator === "undefined") return false;
  const ua = navigator.userAgent || "";
  return /iP(hone|od|ad)/.test(ua) || (/Macintosh/.test(ua) && "ontouchend" in document);
}

export function triggerNativeAnchorDownload(href: string, filename: string): void {
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = filename;
  anchor.rel = "noopener";
  anchor.style.display = "none";
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
}

/**
 * Streams a prepared file with live browser transfer progress where supported,
 * or delegates directly to native browser download for iOS Safari / huge files.
 */
export async function savePreparedFileToDevice(options: {
  downloadPath: string;
  filename: string;
  expectedBytes?: number | null;
  signal?: AbortSignal;
  onTransferProgress?: (receivedBytes: number, totalBytes: number | null) => void;
}): Promise<void> {
  const fullUrl = buildApiUrl(options.downloadPath);
  const maxBlobBytes = 250 * 1024 * 1024; // 250 MB cap for in-memory Blob streaming

  if (
    isIOSorMobileSafari() ||
    typeof ReadableStream === "undefined" ||
    (options.expectedBytes && options.expectedBytes > maxBlobBytes)
  ) {
    triggerNativeAnchorDownload(fullUrl, options.filename);
    return;
  }

  const res = await fetch(fullUrl, { signal: options.signal });
  if (!res.ok) {
    await parseResponse(res);
    return;
  }

  if (!res.body) {
    const blob = await res.blob();
    const objectUrl = URL.createObjectURL(blob);
    triggerNativeAnchorDownload(objectUrl, options.filename);
    setTimeout(() => URL.revokeObjectURL(objectUrl), 30_000);
    return;
  }

  const headerLen = res.headers.get("Content-Length");
  const totalBytes = headerLen ? parseInt(headerLen, 10) : options.expectedBytes ?? null;
  const contentType = res.headers.get("Content-Type") || "application/octet-stream";

  const reader = res.body.getReader();
  const chunks: BlobPart[] = [];
  let received = 0;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    if (value) {
      chunks.push(value);
      received += value.byteLength;
      options.onTransferProgress?.(received, totalBytes);
    }
  }

  const blob = new Blob(chunks, { type: contentType });
  const objectUrl = URL.createObjectURL(blob);
  triggerNativeAnchorDownload(objectUrl, options.filename);
  setTimeout(() => URL.revokeObjectURL(objectUrl), 30_000);
}
