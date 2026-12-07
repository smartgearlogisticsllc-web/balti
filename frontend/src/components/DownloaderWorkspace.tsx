"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ClipboardPaste,
  Clock,
  Download,
  Film,
  Info,
  Loader2,
  Music,
  RefreshCw,
  Sparkles,
  User,
  Volume2,
  X,
  XCircle,
} from "lucide-react";
import {
  analyzeVideoUrl,
  BaltiClientError,
  buildApiUrl,
  cancelDownloadJob,
  createDownloadJob,
  getJobStatus,
  savePreparedFileToDevice,
} from "@/lib/api";
import {
  detectPlatformClientSide,
  formatBytes,
  formatDuration,
} from "@/lib/formatters";
import type {
  AnalyzeResponse,
  ApiErrorDetail,
  AudioBitrateType,
  AudioFormatOption,
  AudioFormatType,
  JobStatusResponse,
  VideoFormatOption,
} from "@/lib/types";
import {
  FacebookIcon,
  InstagramIcon,
  PlatformBadge,
  YouTubeIcon,
  YouTubeShortsIcon,
} from "./PlatformIcons";

type ActiveTab = "video" | "audio";
type AudioFilter = "all" | AudioFormatType;

interface ActiveTransferState {
  optionId: string;
  job: JobStatusResponse;
  browserTransferActive: boolean;
  browserReceivedBytes: number;
  browserTotalBytes: number | null;
  completedSave: boolean;
}

export function DownloaderWorkspace() {
  const [urlInput, setUrlInput] = useState("");
  const [clipboardHint, setClipboardHint] = useState<string | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisStepText, setAnalysisStepText] = useState(
    "Validating link & detecting platform..."
  );
  const [analysisError, setAnalysisError] = useState<ApiErrorDetail | null>(null);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [activeTab, setActiveTab] = useState<ActiveTab>("video");
  const [audioFilter, setAudioFilter] = useState<AudioFilter>("all");
  const [thumbFailed, setThumbFailed] = useState(false);

  const [transfer, setTransfer] = useState<ActiveTransferState | null>(null);

  const inputRef = useRef<HTMLInputElement | null>(null);
  const analyzeAbortRef = useRef<AbortController | null>(null);
  const transferAbortRef = useRef<AbortController | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);
  const pollTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const instantDetected = useMemo(
    () => detectPlatformClientSide(urlInput),
    [urlInput]
  );

  const cleanupJobWatchers = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      cleanupJobWatchers();
      analyzeAbortRef.current?.abort();
      transferAbortRef.current?.abort();
    };
  }, [cleanupJobWatchers]);

  const runAnalyze = useCallback(
    async (rawTargetUrl: string) => {
      const trimmed = rawTargetUrl.trim();
      setClipboardHint(null);
      setAnalysisError(null);

      if (!trimmed) {
        setAnalysisError({
          code: "INVALID_URL",
          title: "Missing Video Link",
          message: "Please paste a video link from YouTube, Facebook, or Instagram.",
        });
        inputRef.current?.focus();
        return;
      }

      cleanupJobWatchers();
      transferAbortRef.current?.abort();
      setTransfer(null);

      analyzeAbortRef.current?.abort();
      const controller = new AbortController();
      analyzeAbortRef.current = controller;

      setIsAnalyzing(true);
      setThumbFailed(false);
      setAnalysisStepText("Validating URL & detecting source platform...");

      const stepTimer = setTimeout(() => {
        setAnalysisStepText(
          "Inspecting authorized resolutions, frame rates & audio tracks..."
        );
      }, 900);

      try {
        const data = await analyzeVideoUrl(trimmed, controller.signal);
        setResult(data);
        setActiveTab(data.video_options.length > 0 ? "video" : "audio");
        setAudioFilter("all");
      } catch (err) {
        if ((err as Error)?.name === "AbortError") return;
        setResult(null);
        if (err instanceof BaltiClientError) {
          setAnalysisError(err.detail);
        } else {
          setAnalysisError({
            code: "NETWORK_ERROR",
            title: "Analysis Failed",
            message: "An unexpected error occurred while inspecting this link.",
          });
        }
      } finally {
        clearTimeout(stepTimer);
        setIsAnalyzing(false);
      }
    },
    [cleanupJobWatchers]
  );

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void runAnalyze(urlInput);
  };

  const handlePasteFromClipboard = async () => {
    setClipboardHint(null);
    setAnalysisError(null);
    if (!navigator.clipboard?.readText) {
      setClipboardHint(
        "Clipboard access isn't supported in this browser context. Press Ctrl+V (or long-press Paste) inside the URL box."
      );
      inputRef.current?.focus();
      return;
    }

    try {
      const text = await navigator.clipboard.readText();
      if (!text.trim()) {
        setClipboardHint("Your clipboard doesn't contain a text link right now.");
        inputRef.current?.focus();
        return;
      }
      setUrlInput(text.trim());
      inputRef.current?.focus();
    } catch {
      setClipboardHint(
        "Browser blocked clipboard access. Paste directly into the field using Ctrl+V / Cmd+V."
      );
      inputRef.current?.focus();
    }
  };

  const handleAnalyzeAnother = () => {
    cleanupJobWatchers();
    transferAbortRef.current?.abort();
    setTransfer(null);
    setResult(null);
    setAnalysisError(null);
    setClipboardHint(null);
    setUrlInput("");
    window.scrollTo({ top: 0, behavior: "smooth" });
    setTimeout(() => inputRef.current?.focus(), 100);
  };

  const beginBrowserFileSave = useCallback(async (readyJob: JobStatusResponse, optionId: string) => {
    if (!readyJob.download_url || !readyJob.filename) return;

    const dlAbort = new AbortController();
    transferAbortRef.current = dlAbort;

    setTransfer({
      optionId,
      job: readyJob,
      browserTransferActive: true,
      browserReceivedBytes: 0,
      browserTotalBytes: readyJob.filesize_bytes ?? null,
      completedSave: false,
    });

    try {
      await savePreparedFileToDevice({
        downloadPath: readyJob.download_url,
        filename: readyJob.filename,
        expectedBytes: readyJob.filesize_bytes,
        signal: dlAbort.signal,
        onTransferProgress: (received, total) => {
          setTransfer((prev) =>
            prev
              ? {
                  ...prev,
                  browserReceivedBytes: received,
                  browserTotalBytes: total,
                }
              : prev
          );
        },
      });

      setTransfer((prev) =>
        prev
          ? {
              ...prev,
              browserTransferActive: false,
              completedSave: true,
            }
          : prev
      );
    } catch (err) {
      if ((err as Error)?.name === "AbortError") {
        setTransfer((prev) =>
          prev
            ? {
                ...prev,
                browserTransferActive: false,
                job: {
                  ...prev.job,
                  stage: "cancelled",
                  status_text: "Browser download cancelled.",
                },
              }
            : prev
        );
        return;
      }

      const detail: ApiErrorDetail =
        err instanceof BaltiClientError
          ? err.detail
          : {
              code: "NETWORK_ERROR",
              title: "Download Interrupted",
              message: "The browser file transfer was interrupted before completion.",
            };

      setTransfer((prev) =>
        prev
          ? {
              ...prev,
              browserTransferActive: false,
              job: {
                ...prev.job,
                stage: "failed",
                status_text: detail.title,
                error: detail,
              },
            }
          : prev
      );
    }
  }, []);

  const monitorJobUntilReady = useCallback(
    (initialJob: JobStatusResponse, optionId: string) => {
      cleanupJobWatchers();
      let inFlight = false;
      let finished = false;

      const handleUpdate = (status: JobStatusResponse) => {
        if (finished) return;
        setTransfer((prev) => ({
          optionId,
          job: status,
          browserTransferActive: prev?.browserTransferActive ?? false,
          browserReceivedBytes: prev?.browserReceivedBytes ?? 0,
          browserTotalBytes: prev?.browserTotalBytes ?? null,
          completedSave: prev?.completedSave ?? false,
        }));

        if (status.stage === "ready") {
          finished = true;
          cleanupJobWatchers();
          void beginBrowserFileSave(status, optionId);
        } else if (status.stage === "failed" || status.stage === "cancelled") {
          finished = true;
          cleanupJobWatchers();
        }
      };

      const pollOnce = async () => {
        if (inFlight || finished) return;
        inFlight = true;
        try {
          const latest = await getJobStatus(initialJob.job_id);
          handleUpdate(latest);
        } catch {
          // Transient poll failure; retry on next tick
        } finally {
          inFlight = false;
        }
      };

      // Poll JSON status directly so Next.js dev/cloud proxies never buffer SSE progress chunks
      pollTimerRef.current = setInterval(() => {
        void pollOnce();
      }, 600);
      setTimeout(() => {
        void pollOnce();
      }, 250);
    },
    [beginBrowserFileSave, cleanupJobWatchers]
  );

  const startVideoDownload = async (opt: VideoFormatOption) => {
    if (!result) return;
    cleanupJobWatchers();
    transferAbortRef.current?.abort();

    try {
      const created = await createDownloadJob({
        url: result.canonical_url || result.url,
        media_kind: "video",
        format_id: opt.format_id,
        container: opt.container.toLowerCase(),
        needs_audio_merge: opt.needs_audio_merge,
        is_original_stream: !opt.needs_audio_merge,
        title: result.title,
        resolution_label: opt.resolution_label,
      });

      setTransfer({
        optionId: opt.option_id,
        job: created,
        browserTransferActive: false,
        browserReceivedBytes: 0,
        browserTotalBytes: null,
        completedSave: false,
      });

      if (created.stage === "ready") {
        void beginBrowserFileSave(created, opt.option_id);
      } else {
        monitorJobUntilReady(created, opt.option_id);
      }
    } catch (err) {
      const detail =
        err instanceof BaltiClientError
          ? err.detail
          : {
              code: "CONVERSION_FAILED",
              title: "Could Not Start Download",
              message: "Failed to initialize download preparation.",
            };
      setAnalysisError(detail);
    }
  };

  const startAudioDownload = async (opt: AudioFormatOption) => {
    if (!result) return;
    cleanupJobWatchers();
    transferAbortRef.current?.abort();

    try {
      const created = await createDownloadJob({
        url: result.canonical_url || result.url,
        media_kind: "audio",
        format_id: opt.source_format_id,
        container: opt.output_format,
        needs_audio_merge: false,
        audio_bitrate_kbps: (opt.bitrate_kbps as AudioBitrateType | null) ?? null,
        is_original_stream: opt.is_original_stream,
        title: result.title,
      });

      setTransfer({
        optionId: opt.option_id,
        job: created,
        browserTransferActive: false,
        browserReceivedBytes: 0,
        browserTotalBytes: null,
        completedSave: false,
      });

      if (created.stage === "ready") {
        void beginBrowserFileSave(created, opt.option_id);
      } else {
        monitorJobUntilReady(created, opt.option_id);
      }
    } catch (err) {
      const detail =
        err instanceof BaltiClientError
          ? err.detail
          : {
              code: "CONVERSION_FAILED",
              title: "Could Not Start Audio Conversion",
              message: "Failed to initialize audio extraction.",
            };
      setAnalysisError(detail);
    }
  };

  const handleCancelActiveJob = async () => {
    if (!transfer) return;
    cleanupJobWatchers();
    if (transfer.browserTransferActive) {
      transferAbortRef.current?.abort();
      return;
    }
    try {
      const cancelled = await cancelDownloadJob(transfer.job.job_id);
      setTransfer((prev) => (prev ? { ...prev, job: cancelled } : null));
    } catch {
      setTransfer((prev) =>
        prev
          ? {
              ...prev,
              job: {
                ...prev.job,
                stage: "cancelled",
                status_text: "Download cancelled.",
              },
            }
          : null
      );
    }
  };

  const filteredAudioOptions = useMemo(() => {
    if (!result) return [];
    if (audioFilter === "all") return result.audio_options;
    return result.audio_options.filter((item) => item.output_format === audioFilter);
  }, [result, audioFilter]);

  const isJobRunning = Boolean(
    transfer &&
      (["queued", "fetching", "merging", "converting"].includes(transfer.job.stage) ||
        transfer.browserTransferActive)
  );

  const previewThumbnailSrc = useMemo(() => {
    if (!result || thumbFailed) return null;
    if (result.proxied_thumbnail_url) {
      return buildApiUrl(result.proxied_thumbnail_url);
    }
    return result.thumbnail_url || null;
  }, [result, thumbFailed]);

  const computedProgressPercent = useMemo(() => {
    if (!transfer) return 0;
    if (transfer.browserTransferActive) {
      if (transfer.browserTotalBytes && transfer.browserTotalBytes > 0) {
        return Math.min(
          100,
          Math.round((transfer.browserReceivedBytes / transfer.browserTotalBytes) * 100)
        );
      }
      return 92;
    }
    return Math.round(transfer.job.progress_percent);
  }, [transfer]);

  return (
    <section
      id="downloader"
      className="relative overflow-hidden pb-16 pt-10 sm:pb-24 sm:pt-16"
    >
      {/* Subtle Blue-to-Purple Ambient Background Glow */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 -top-24 -z-10 flex justify-center overflow-hidden"
      >
        <div className="h-[340px] w-[780px] rounded-full bg-gradient-to-r from-blue-500/12 via-indigo-500/12 to-purple-500/12 blur-3xl dark:from-blue-600/20 dark:via-indigo-600/15 dark:to-purple-600/20" />
      </div>

      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        {/* Hero Headline & Subtitle */}
        <div className="text-center">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-blue-200/70 bg-blue-50/70 px-3.5 py-1 text-xs font-semibold text-blue-700 dark:border-blue-900/60 dark:bg-blue-950/50 dark:text-blue-300">
            <Sparkles className="h-3.5 w-3.5" />
            <span>HD, 4K &amp; 8K Video + Studio Audio Extractor</span>
          </div>

          <h1 className="text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl lg:text-6xl dark:text-white">
            Download Videos{" "}
            <span className="bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 bg-clip-text text-transparent">
              in Seconds
            </span>
          </h1>

          <p className="mx-auto mt-4 max-w-xl text-base text-slate-600 sm:text-lg dark:text-slate-300">
            Paste a video link, choose your quality, and download.
          </p>
        </div>

        {/* Main Downloader Card */}
        <div className="mt-8 rounded-3xl border border-slate-200/90 bg-white p-4 shadow-soft sm:p-6 dark:border-slate-800 dark:bg-slate-900/90">
          <form onSubmit={handleFormSubmit} noValidate>
            <label htmlFor="balti-url-input" className="sr-only">
              Paste a YouTube, Facebook, or Instagram video URL
            </label>

            <div className="relative flex flex-col gap-3">
              <div className="relative flex items-center">
                <input
                  ref={inputRef}
                  id="balti-url-input"
                  type="url"
                  inputMode="url"
                  autoComplete="off"
                  spellCheck={false}
                  value={urlInput}
                  onChange={(e) => {
                    setUrlInput(e.target.value);
                    if (analysisError) setAnalysisError(null);
                    if (clipboardHint) setClipboardHint(null);
                  }}
                  placeholder="https://www.youtube.com/watch?v=... or reel link"
                  className="h-14 w-full rounded-2xl border border-slate-200 bg-slate-50/70 pl-4 pr-36 text-base text-slate-900 placeholder:text-slate-400 transition-all focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-4 focus:ring-blue-500/15 sm:h-16 sm:pl-5 sm:pr-48 sm:text-lg dark:border-slate-700 dark:bg-slate-950/70 dark:text-white dark:placeholder:text-slate-500 dark:focus:border-blue-500 dark:focus:bg-slate-950"
                />

                <div className="absolute right-3 flex items-center gap-1.5">
                  {instantDetected && (
                    <div className="hidden sm:block">
                      <PlatformBadge
                        platform={instantDetected.platform}
                        subtype={instantDetected.subtype}
                        label={instantDetected.label}
                      />
                    </div>
                  )}

                  {urlInput && (
                    <button
                      type="button"
                      onClick={() => {
                        setUrlInput("");
                        setAnalysisError(null);
                        inputRef.current?.focus();
                      }}
                      aria-label="Clear URL input"
                      className="inline-flex h-9 w-9 items-center justify-center rounded-xl text-slate-400 transition-colors hover:bg-slate-200/70 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </div>

              {instantDetected && (
                <div className="flex sm:hidden">
                  <PlatformBadge
                    platform={instantDetected.platform}
                    subtype={instantDetected.subtype}
                    label={instantDetected.label}
                  />
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-12">
                <button
                  type="button"
                  onClick={handlePasteFromClipboard}
                  disabled={isAnalyzing}
                  className="inline-flex h-13 items-center justify-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3.5 text-sm font-semibold text-slate-700 transition-all hover:border-slate-300 hover:bg-slate-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 disabled:opacity-60 sm:col-span-5 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <ClipboardPaste className="h-4 w-4 text-blue-600 dark:text-blue-400" />
                  <span>Paste from Clipboard</span>
                </button>

                <button
                  type="submit"
                  disabled={isAnalyzing}
                  className="inline-flex h-13 items-center justify-center gap-2.5 rounded-2xl bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 px-6 py-3.5 text-base font-bold text-white shadow-md shadow-indigo-600/20 transition-all hover:brightness-110 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2 disabled:opacity-70 sm:col-span-7 dark:focus-visible:ring-offset-slate-900"
                >
                  {isAnalyzing ? (
                    <>
                      <Loader2 className="h-5 w-5 animate-spin" />
                      <span>Analyzing Video...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-5 w-5" />
                      <span>Analyze Video</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </form>

          {clipboardHint && (
            <p
              role="status"
              className="mt-3 flex items-center gap-2 rounded-xl bg-slate-100 px-3.5 py-2 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300"
            >
              <Info className="h-4 w-4 shrink-0 text-blue-600 dark:text-blue-400" />
              <span>{clipboardHint}</span>
            </p>
          )}

          {/* Supported Platform Icons Strip */}
          <div className="mt-5 flex flex-wrap items-center justify-center gap-x-6 gap-y-2.5 border-t border-slate-100 pt-4 text-xs font-medium text-slate-500 dark:border-slate-800/80 dark:text-slate-400">
            <span className="uppercase tracking-wider text-[11px] font-semibold text-slate-400 dark:text-slate-500">
              Supported:
            </span>
            <span className="inline-flex items-center gap-1.5 text-slate-700 dark:text-slate-300">
              <YouTubeIcon className="h-4 w-4 text-red-600" />
              YouTube Videos
            </span>
            <span className="inline-flex items-center gap-1.5 text-slate-700 dark:text-slate-300">
              <YouTubeShortsIcon className="h-4 w-4 text-red-500" />
              YouTube Shorts
            </span>
            <span className="inline-flex items-center gap-1.5 text-slate-700 dark:text-slate-300">
              <FacebookIcon className="h-4 w-4 text-blue-600" />
              Facebook Videos &amp; Reels
            </span>
            <span className="inline-flex items-center gap-1.5 text-slate-700 dark:text-slate-300">
              <InstagramIcon className="h-4 w-4 text-fuchsia-600 dark:text-fuchsia-400" />
              Instagram Videos &amp; Reels
            </span>
          </div>
        </div>

        {/* Elegant Loading Animation */}
        {isAnalyzing && (
          <div
            role="status"
            aria-live="polite"
            className="mt-6 animate-fade-up rounded-3xl border border-slate-200/90 bg-white p-6 shadow-card dark:border-slate-800 dark:bg-slate-900/90"
          >
            <div className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600/15 to-purple-600/15 text-blue-600 dark:text-blue-400">
                  <Loader2 className="h-5 w-5 animate-spin" />
                </div>
                <div>
                  <p className="text-sm font-bold text-slate-900 dark:text-white">
                    Analyzing Media Link
                  </p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {analysisStepText}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => {
                  analyzeAbortRef.current?.abort();
                  setIsAnalyzing(false);
                }}
                className="rounded-xl px-3 py-1.5 text-xs font-semibold text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800"
              >
                Cancel
              </button>
            </div>

            <div className="mt-4 h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
              <div className="h-full w-1/2 animate-shimmer rounded-full bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600" />
            </div>

            <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-12">
              <div className="h-36 animate-pulse rounded-2xl bg-slate-100 sm:col-span-4 dark:bg-slate-800" />
              <div className="flex flex-col justify-center gap-3 sm:col-span-8">
                <div className="h-4 w-28 animate-pulse rounded-lg bg-slate-100 dark:bg-slate-800" />
                <div className="h-6 w-4/5 animate-pulse rounded-lg bg-slate-100 dark:bg-slate-800" />
                <div className="h-4 w-1/2 animate-pulse rounded-lg bg-slate-100 dark:bg-slate-800" />
              </div>
            </div>
          </div>
        )}

        {/* Friendly Structured Error Card */}
        {analysisError && !isAnalyzing && (
          <div
            role="alert"
            className="mt-6 animate-fade-up rounded-3xl border border-red-200 bg-red-50/70 p-5 sm:p-6 dark:border-red-900/60 dark:bg-red-950/30"
          >
            <div className="flex items-start gap-3.5">
              <AlertCircle className="mt-0.5 h-6 w-6 shrink-0 text-red-600 dark:text-red-400" />
              <div className="flex-1">
                <h2 className="text-base font-bold text-red-900 dark:text-red-200">
                  {analysisError.title}
                </h2>
                <p className="mt-1 text-sm leading-relaxed text-red-800 dark:text-red-300">
                  {analysisError.message}
                </p>
                {analysisError.hint && (
                  <p className="mt-2 text-xs leading-relaxed text-red-700/90 dark:text-red-300/80">
                    {analysisError.hint}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => setAnalysisError(null)}
                aria-label="Dismiss error message"
                className="rounded-lg p-1 text-red-500 hover:bg-red-100 dark:hover:bg-red-900/40"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {/* Analysis Results & Download Tabs */}
        {result && !isAnalyzing && (
          <div className="mt-8 animate-fade-up space-y-6">
            {/* Video Metadata Card */}
            <div className="overflow-hidden rounded-3xl border border-slate-200/90 bg-white p-5 shadow-card sm:p-6 dark:border-slate-800 dark:bg-slate-900/90">
              <div className="grid grid-cols-1 gap-5 sm:grid-cols-12 sm:items-center">
                <div className="relative aspect-video overflow-hidden rounded-2xl bg-slate-900 sm:col-span-5">
                  {previewThumbnailSrc ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={previewThumbnailSrc}
                      alt={result.title}
                      onError={() => setThumbFailed(true)}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-blue-600/20 to-purple-600/20 text-slate-400">
                      <Film className="h-10 w-10" />
                    </div>
                  )}

                  {result.duration_seconds != null && (
                    <span className="absolute bottom-2.5 right-2.5 inline-flex items-center gap-1 rounded-lg bg-slate-950/85 px-2.5 py-1 text-xs font-semibold text-white backdrop-blur-sm">
                      <Clock className="h-3 w-3" />
                      {formatDuration(result.duration_seconds)}
                    </span>
                  )}
                </div>

                <div className="flex flex-col justify-between gap-3 sm:col-span-7">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <PlatformBadge
                        platform={result.platform}
                        subtype={result.content_type}
                        label={result.platform_label}
                      />
                      {result.license_info && (
                        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                          {result.license_info}
                        </span>
                      )}
                    </div>

                    <h2 className="mt-2.5 line-clamp-2 text-lg font-bold leading-snug text-slate-900 sm:text-xl dark:text-white">
                      {result.title}
                    </h2>

                    <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-slate-600 dark:text-slate-400">
                      <span className="inline-flex items-center gap-1.5 font-medium">
                        <User className="h-4 w-4 text-slate-400" />
                        {result.creator}
                      </span>
                      {result.duration_seconds != null && (
                        <span className="inline-flex items-center gap-1.5">
                          <Clock className="h-4 w-4 text-slate-400" />
                          {formatDuration(result.duration_seconds)}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                    <span className="text-xs text-slate-500 dark:text-slate-400">
                      {result.video_options.length} video{" "}
                      {result.video_options.length === 1 ? "quality" : "qualities"} ·{" "}
                      {result.audio_options.length > 0
                        ? `${result.audio_options.length} audio options`
                        : "No audio track"}
                    </span>

                    <button
                      type="button"
                      onClick={handleAnalyzeAnother}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 transition-colors hover:border-blue-300 hover:bg-white hover:text-blue-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:text-blue-400"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                      Analyze Another Link
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Active Preparation / Conversion / Download Progress Drawer */}
            {transfer && (
              <div
                role="region"
                aria-label="Download progress"
                aria-live="polite"
                className="rounded-3xl border border-blue-200/90 bg-gradient-to-r from-blue-50/80 via-indigo-50/60 to-purple-50/80 p-5 shadow-card dark:border-indigo-900/60 dark:from-blue-950/40 dark:via-indigo-950/30 dark:to-purple-950/40"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    {transfer.job.stage === "failed" ? (
                      <XCircle className="h-6 w-6 shrink-0 text-red-600 dark:text-red-400" />
                    ) : transfer.job.stage === "cancelled" ? (
                      <AlertCircle className="h-6 w-6 shrink-0 text-amber-600 dark:text-amber-400" />
                    ) : transfer.completedSave ? (
                      <CheckCircle2 className="h-6 w-6 shrink-0 text-emerald-600 dark:text-emerald-400" />
                    ) : (
                      <Loader2 className="h-6 w-6 shrink-0 animate-spin text-blue-600 dark:text-blue-400" />
                    )}

                    <div>
                      <p className="text-sm font-bold text-slate-900 dark:text-white">
                        {transfer.browserTransferActive
                          ? "Downloading File to Your Device..."
                          : transfer.completedSave
                          ? `Saved: ${transfer.job.filename || "Media File"}`
                          : transfer.job.status_text}
                      </p>

                      <p className="text-xs text-slate-600 dark:text-slate-300">
                        {transfer.browserTransferActive ? (
                          <>
                            {formatBytes(transfer.browserReceivedBytes)}
                            {transfer.browserTotalBytes
                              ? ` of ${formatBytes(transfer.browserTotalBytes)}`
                              : ""}
                          </>
                        ) : transfer.job.error ? (
                          transfer.job.error.message
                        ) : transfer.completedSave ? (
                          "Check your browser's Downloads folder if the file did not open automatically."
                        ) : (
                          [
                            `${computedProgressPercent}%`,
                            transfer.job.speed_text,
                            transfer.job.eta_text ? `ETA ${transfer.job.eta_text}` : null,
                          ]
                            .filter(Boolean)
                            .join(" · ")
                        )}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {isJobRunning && (
                      <button
                        type="button"
                        onClick={handleCancelActiveJob}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition-colors hover:border-red-300 hover:text-red-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:text-red-400"
                      >
                        <X className="h-3.5 w-3.5" />
                        Cancel
                      </button>
                    )}

                    {transfer.job.stage === "ready" && transfer.job.download_url && (
                      <a
                        href={buildApiUrl(transfer.job.download_url)}
                        download={transfer.job.filename || undefined}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-blue-600 to-purple-600 px-4 py-2 text-xs font-bold text-white shadow-sm hover:brightness-110"
                      >
                        <Download className="h-3.5 w-3.5" />
                        Save File
                      </a>
                    )}

                    {!isJobRunning && (
                      <button
                        type="button"
                        onClick={() => setTransfer(null)}
                        aria-label="Close download status"
                        className="rounded-xl p-1.5 text-slate-500 hover:bg-white/70 dark:text-slate-400 dark:hover:bg-slate-800"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </div>

                {(isJobRunning || transfer.completedSave) && (
                  <div className="mt-3.5 h-2.5 w-full overflow-hidden rounded-full bg-white/80 dark:bg-slate-800">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 transition-all duration-300"
                      style={{
                        width: `${transfer.completedSave ? 100 : Math.max(4, computedProgressPercent)}%`,
                      }}
                    />
                  </div>
                )}
              </div>
            )}

            {/* Download Options Tabs */}
            <div className="rounded-3xl border border-slate-200/90 bg-white p-5 shadow-card sm:p-6 dark:border-slate-800 dark:bg-slate-900/90">
              <div
                role="tablist"
                aria-label="Download format categories"
                className="grid grid-cols-2 gap-2 rounded-2xl bg-slate-100/90 p-1.5 dark:bg-slate-800/90"
              >
                <button
                  type="button"
                  role="tab"
                  id="tab-video"
                  aria-selected={activeTab === "video"}
                  aria-controls="panel-video"
                  onClick={() => setActiveTab("video")}
                  onKeyDown={(e) => {
                    if (e.key === "ArrowRight") setActiveTab("audio");
                  }}
                  className={`flex items-center justify-center gap-2 rounded-xl py-3 text-sm font-bold transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 ${
                    activeTab === "video"
                      ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-white"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
                  }`}
                >
                  <Film className="h-4 w-4 text-blue-600 dark:text-blue-400" />
                  <span>Video Download</span>
                  <span className="rounded-full bg-blue-100 px-2 py-0.5 text-xs font-semibold text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                    {result.video_options.length}
                  </span>
                </button>

                <button
                  type="button"
                  role="tab"
                  id="tab-audio"
                  aria-selected={activeTab === "audio"}
                  aria-controls="panel-audio"
                  onClick={() => setActiveTab("audio")}
                  onKeyDown={(e) => {
                    if (e.key === "ArrowLeft") setActiveTab("video");
                  }}
                  className={`flex items-center justify-center gap-2 rounded-xl py-3 text-sm font-bold transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 ${
                    activeTab === "audio"
                      ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-white"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
                  }`}
                >
                  <Music className="h-4 w-4 text-purple-600 dark:text-purple-400" />
                  <span>Audio Download</span>
                  <span className="rounded-full bg-purple-100 px-2 py-0.5 text-xs font-semibold text-purple-700 dark:bg-purple-950 dark:text-purple-300">
                    {result.audio_options.length}
                  </span>
                </button>
              </div>

              {/* VIDEO DOWNLOAD PANEL */}
              {activeTab === "video" && (
                <div
                  role="tabpanel"
                  id="panel-video"
                  aria-labelledby="tab-video"
                  className="mt-6 space-y-3"
                >
                  {result.video_options.length === 0 ? (
                    <div className="rounded-2xl border border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-400">
                      No downloadable video tracks were exposed for this link. Check the Audio tab if audio-only streams are available.
                    </div>
                  ) : (
                    result.video_options.map((opt) => {
                      const isCurrentJob =
                        isJobRunning && transfer?.optionId === opt.option_id;

                      return (
                        <div
                          key={opt.option_id}
                          className={`flex flex-col justify-between gap-4 rounded-2xl border p-4 transition-all sm:flex-row sm:items-center ${
                            opt.is_best_quality
                              ? "border-indigo-300 bg-gradient-to-r from-blue-50/50 via-white to-purple-50/50 shadow-sm dark:border-indigo-700/70 dark:from-blue-950/25 dark:via-slate-900 dark:to-purple-950/25"
                              : "border-slate-200/90 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900/60 dark:hover:border-slate-700"
                          }`}
                        >
                          <div className="space-y-1.5">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="text-base font-extrabold text-slate-900 dark:text-white">
                                {opt.resolution_label}
                              </span>

                              {opt.is_best_quality && (
                                <span className="inline-flex items-center gap-1 rounded-full bg-gradient-to-r from-blue-600 to-purple-600 px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-white shadow-sm">
                                  <Sparkles className="h-3 w-3" />
                                  Best Quality
                                </span>
                              )}

                              <span className="rounded-lg bg-slate-100 px-2 py-0.5 text-xs font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                                {opt.container}
                              </span>

                              {opt.fps != null && (
                                <span className="rounded-lg bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                                  {opt.fps} fps
                                </span>
                              )}
                            </div>

                            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500 dark:text-slate-400">
                              <span>
                                Size:{" "}
                                <strong className="font-semibold text-slate-700 dark:text-slate-200">
                                  {formatBytes(opt.filesize_bytes, opt.is_estimated_size)}
                                </strong>
                              </span>
                              {opt.dimensions && <span>· {opt.dimensions}</span>}
                              {opt.video_codec && <span>· {opt.video_codec}</span>}
                              <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-400">
                                · <Volume2 className="h-3.5 w-3.5" />
                                {opt.includes_audio ? "Audio Included" : "Video Only (Silent Source)"}
                              </span>
                            </div>
                          </div>

                          <button
                            type="button"
                            disabled={isJobRunning}
                            onClick={() => void startVideoDownload(opt)}
                            className={`inline-flex h-11 shrink-0 items-center justify-center gap-2 rounded-xl px-5 text-sm font-bold transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 disabled:opacity-60 ${
                              opt.is_best_quality
                                ? "bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 text-white shadow-sm hover:brightness-110"
                                : "border border-slate-200 bg-slate-900 text-white hover:bg-blue-600 dark:border-slate-700 dark:bg-slate-800 dark:hover:bg-blue-600"
                            }`}
                          >
                            {isCurrentJob ? (
                              <>
                                <Loader2 className="h-4 w-4 animate-spin" />
                                <span>Preparing...</span>
                              </>
                            ) : (
                              <>
                                <Download className="h-4 w-4" />
                                <span>Download</span>
                              </>
                            )}
                          </button>
                        </div>
                      );
                    })
                  )}
                </div>
              )}

              {/* AUDIO DOWNLOAD PANEL */}
              {activeTab === "audio" && (
                <div
                  role="tabpanel"
                  id="panel-audio"
                  aria-labelledby="tab-audio"
                  className="mt-6 space-y-5"
                >
                  {/* Original Source Audio Transparency Banner */}
                  <div className="rounded-2xl border border-indigo-200/80 bg-indigo-50/60 p-4 dark:border-indigo-900/60 dark:bg-indigo-950/30">
                    <div className="flex items-start gap-3">
                      <Info className="mt-0.5 h-5 w-5 shrink-0 text-indigo-600 dark:text-indigo-400" />
                      <div className="text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                        <p className="font-bold text-slate-900 dark:text-white">
                          {result.source_audio.description}
                        </p>
                        <p className="mt-1">
                          <strong>Quality Transparency:</strong> &ldquo;Original&rdquo; preserves the native audio stream without re-encoding. Converted formats (MP3, M4A, AAC, WAV) are transcoded via FFmpeg—selecting a higher bitrate than the source increases file size and compatibility, not original audio fidelity.
                        </p>
                      </div>
                    </div>
                  </div>

                  {!result.source_audio.has_audio || result.audio_options.length === 0 ? (
                    <div className="rounded-2xl border border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-400">
                      This video does not contain an audio track to extract.
                    </div>
                  ) : (
                    <>
                      {/* Format Filter Pills */}
                      <div className="flex flex-wrap items-center gap-2">
                        {(
                          [
                            { id: "all", label: "All Formats" },
                            { id: "mp3", label: "MP3" },
                            { id: "m4a", label: "M4A" },
                            { id: "aac", label: "AAC" },
                            { id: "wav", label: "WAV" },
                          ] as const
                        ).map((pill) => (
                          <button
                            key={pill.id}
                            type="button"
                            onClick={() => setAudioFilter(pill.id)}
                            className={`rounded-xl px-3.5 py-2 text-xs font-bold transition-all ${
                              audioFilter === pill.id
                                ? "bg-gradient-to-r from-blue-600 to-purple-600 text-white shadow-sm"
                                : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-800/70 dark:text-slate-300"
                            }`}
                          >
                            {pill.label}
                          </button>
                        ))}
                      </div>

                      <div className="space-y-3">
                        {filteredAudioOptions.map((opt) => {
                          const isCurrentJob =
                            isJobRunning && transfer?.optionId === opt.option_id;

                          return (
                            <div
                              key={opt.option_id}
                              className={`flex flex-col justify-between gap-4 rounded-2xl border p-4 transition-all sm:flex-row sm:items-center ${
                                opt.is_original_stream
                                  ? "border-emerald-300 bg-emerald-50/40 dark:border-emerald-800/70 dark:bg-emerald-950/20"
                                  : "border-slate-200/90 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900/60 dark:hover:border-slate-700"
                              }`}
                            >
                              <div className="space-y-1.5">
                                <div className="flex flex-wrap items-center gap-2">
                                  <span className="rounded-lg bg-slate-900 px-2.5 py-0.5 text-xs font-extrabold uppercase text-white dark:bg-slate-700">
                                    {opt.output_format}
                                  </span>

                                  <span className="text-base font-extrabold text-slate-900 dark:text-white">
                                    {opt.quality_label}
                                  </span>

                                  {opt.is_original_stream ? (
                                    <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800 dark:bg-emerald-900/60 dark:text-emerald-300">
                                      Original Source Stream
                                    </span>
                                  ) : (
                                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                                      Converted Output
                                    </span>
                                  )}

                                  {opt.exceeds_source_bitrate && !opt.is_original_stream && (
                                    <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 dark:bg-amber-950/70 dark:text-amber-300">
                                      Above Source Bitrate
                                    </span>
                                  )}
                                </div>

                                <p className="text-xs text-slate-500 dark:text-slate-400">
                                  {opt.quality_notice} ·{" "}
                                  <strong className="font-semibold text-slate-700 dark:text-slate-200">
                                    {formatBytes(opt.filesize_bytes, opt.is_estimated_size)}
                                  </strong>
                                </p>
                              </div>

                              <button
                                type="button"
                                disabled={isJobRunning}
                                onClick={() => void startAudioDownload(opt)}
                                className="inline-flex h-11 shrink-0 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-slate-900 px-5 text-sm font-bold text-white transition-all hover:bg-purple-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-purple-600 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:hover:bg-purple-600"
                              >
                                {isCurrentJob ? (
                                  <>
                                    <Loader2 className="h-4 w-4 animate-spin" />
                                    <span>Converting...</span>
                                  </>
                                ) : (
                                  <>
                                    <Download className="h-4 w-4" />
                                    <span>Download</span>
                                  </>
                                )}
                              </button>
                            </div>
                          );
                        })}
                      </div>
                    </>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
