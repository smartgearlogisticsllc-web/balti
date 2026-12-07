import type { ContentSubtype, PlatformType } from "./types";

export interface ClientDetectedPlatform {
  platform: PlatformType;
  subtype: ContentSubtype;
  label: string;
}

const BARE_PREFIXES = [
  "youtube.com/",
  "www.youtube.com/",
  "m.youtube.com/",
  "youtu.be/",
  "facebook.com/",
  "www.facebook.com/",
  "m.facebook.com/",
  "fb.watch/",
  "instagram.com/",
  "www.instagram.com/",
  "m.instagram.com/",
];

export function detectPlatformClientSide(raw: string): ClientDetectedPlatform | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;

  const normalized = BARE_PREFIXES.some((p) => trimmed.toLowerCase().startsWith(p))
    ? `https://${trimmed}`
    : trimmed;

  let parsed: URL;
  try {
    parsed = new URL(normalized);
  } catch {
    return null;
  }

  const host = parsed.hostname.toLowerCase().replace(/\.$/, "");
  const path = parsed.pathname.toLowerCase();

  if (
    host === "youtu.be" ||
    host === "youtube.com" ||
    host.endsWith(".youtube.com") ||
    host.endsWith("youtube-nocookie.com")
  ) {
    if (path.startsWith("/shorts/")) {
      return { platform: "youtube", subtype: "short", label: "YouTube Short" };
    }
    return { platform: "youtube", subtype: "video", label: "YouTube Video" };
  }

  if (
    host === "fb.watch" ||
    host === "facebook.com" ||
    host.endsWith(".facebook.com") ||
    host === "fb.com" ||
    host === "www.fb.com"
  ) {
    if (
      path.startsWith("/reel/") ||
      path.startsWith("/reels/") ||
      path.startsWith("/share/r/")
    ) {
      return { platform: "facebook", subtype: "reel", label: "Facebook Reel" };
    }
    return { platform: "facebook", subtype: "video", label: "Facebook Video" };
  }

  if (host === "instagram.com" || host.endsWith(".instagram.com")) {
    if (path.includes("/reel/") || path.includes("/reels/")) {
      return { platform: "instagram", subtype: "reel", label: "Instagram Reel" };
    }
    return { platform: "instagram", subtype: "video", label: "Instagram Video" };
  }

  return null;
}

export function formatBytes(
  bytes: number | null | undefined,
  isEstimated = false
): string {
  if (bytes == null || bytes <= 0 || Number.isNaN(bytes)) {
    return "Size on prepare";
  }

  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unitIdx = 0;

  while (value >= 1024 && unitIdx < units.length - 1) {
    value /= 1024;
    unitIdx += 1;
  }

  const formatted =
    unitIdx === 0
      ? `${Math.round(value)} ${units[unitIdx]}`
      : `${value >= 100 ? value.toFixed(0) : value.toFixed(1)} ${units[unitIdx]}`;

  return isEstimated ? `~${formatted} est.` : formatted;
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds == null || seconds <= 0 || Number.isNaN(seconds)) {
    return "--:--";
  }
  const total = Math.round(seconds);
  const hrs = Math.floor(total / 3600);
  const mins = Math.floor((total % 3600) / 60);
  const secs = total % 60;

  if (hrs > 0) {
    return `${hrs}:${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}
