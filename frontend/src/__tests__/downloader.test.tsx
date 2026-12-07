import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DownloaderWorkspace } from "@/components/DownloaderWorkspace";
import { HomeSections } from "@/components/HomeSections";
import { Navbar } from "@/components/Navbar";
import { ThemeProvider } from "@/components/ThemeProvider";
import type { AnalyzeResponse } from "@/lib/types";

const SAMPLE_ANALYZE_RESPONSE: AnalyzeResponse = {
  url: "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
  canonical_url: "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
  video_id: "aqz-KE-bpKQ",
  platform: "youtube",
  platform_label: "YouTube Video",
  content_type: "video",
  title: "Big Buck Bunny — Open Movie Project",
  creator: "Blender Foundation",
  duration_seconds: 596,
  thumbnail_url: "https://i.ytimg.com/vi/aqz-KE-bpKQ/maxresdefault.jpg",
  proxied_thumbnail_url: "/api/v1/proxy/thumbnail?url=https%3A%2F%2Fi.ytimg.com%2Fvi%2Faqz-KE-bpKQ%2Fmaxresdefault.jpg",
  license_info: "Creative Commons Attribution (CC BY)",
  video_options: [
    {
      option_id: "video-1080-299",
      format_id: "299",
      resolution_tier: 1080,
      resolution_label: "1080p Full HD",
      dimensions: "1920×1080",
      container: "MP4",
      video_codec: "H.264",
      fps: 60,
      filesize_bytes: 52_428_800,
      is_estimated_size: false,
      includes_audio: true,
      needs_audio_merge: true,
      is_best_quality: true,
    },
    {
      option_id: "video-720-22",
      format_id: "22",
      resolution_tier: 720,
      resolution_label: "720p HD",
      dimensions: "1280×720",
      container: "MP4",
      video_codec: "H.264",
      fps: 30,
      filesize_bytes: 20_971_520,
      is_estimated_size: true,
      includes_audio: true,
      needs_audio_merge: false,
      is_best_quality: false,
    },
  ],
  source_audio: {
    has_audio: true,
    codec: "AAC",
    container: "M4A",
    bitrate_kbps: 129,
    sample_rate_hz: 44100,
    description: "Original source audio: AAC · ~129 kbps · 44.1 kHz",
  },
  audio_options: [
    {
      option_id: "audio-orig-m4a-140",
      source_format_id: "140",
      output_format: "m4a",
      output_format_label: "M4A (Original)",
      bitrate_kbps: 129,
      quality_label: "Original (~129 kbps)",
      is_original_stream: true,
      exceeds_source_bitrate: false,
      quality_notice: "Direct source audio stream — extracted without lossy re-encoding.",
      filesize_bytes: 9_610_000,
      is_estimated_size: false,
    },
    {
      option_id: "audio-mp3-320",
      source_format_id: "140",
      output_format: "mp3",
      output_format_label: "MP3",
      bitrate_kbps: 320,
      quality_label: "320 kbps",
      is_original_stream: false,
      exceeds_source_bitrate: true,
      quality_notice:
        "Converted from ~129 kbps AAC — higher bitrate increases file size without improving original audio quality.",
      filesize_bytes: 23_840_000,
      is_estimated_size: true,
    },
  ],
  platform_notice: "Ensure you have permission before redistributing.",
};

describe("Balti Frontend Functional Suite", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders hero headline, subtitle, controls, theme toggle, and 3-step guide", () => {
    render(
      <ThemeProvider>
        <Navbar />
        <DownloaderWorkspace />
        <HomeSections />
      </ThemeProvider>
    );

    expect(
      screen.getByRole("heading", { name: /Download Videos in Seconds/i })
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Paste a video link, choose your quality, and download\./i)
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Paste from Clipboard/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Analyze Video/i })).toBeInTheDocument();
    expect(screen.getByText("Copy the video link.")).toBeInTheDocument();
    expect(
      screen.getByText("Paste the link and choose your preferred quality.")
    ).toBeInTheDocument();
    expect(
      screen.getByText("Download the video or audio to your device.")
    ).toBeInTheDocument();

    // Verify light/dark mode toggle mutates root documentElement class
    const toggleBtn = screen.getByRole("button", { name: /Switch to dark mode/i });
    fireEvent.click(toggleBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });

  it("auto-detects supported platform badge immediately on input and handles unsupported URL errors", async () => {
    vi.spyOn(global, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: {
            code: "UNSUPPORTED_PLATFORM",
            title: "Unsupported Platform",
            message: "Links from 'vimeo.com' are not supported by Balti.",
          },
        }),
        { status: 400, headers: { "Content-Type": "application/json" } }
      )
    );

    render(<DownloaderWorkspace />);
    const input = screen.getByPlaceholderText(/youtube\.com\/watch/i);

    fireEvent.change(input, {
      target: { value: "https://www.instagram.com/reel/C8abcDEF123/" },
    });
    expect(screen.getAllByText("Instagram Reel").length).toBeGreaterThan(0);

    fireEvent.change(input, { target: { value: "https://vimeo.com/123456" } });
    fireEvent.click(screen.getByRole("button", { name: /Analyze Video/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Unsupported Platform");
    });
  });

  it("displays genuine video qualities, Best Quality badge, and audio source transparency", async () => {
    vi.spyOn(global, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify(SAMPLE_ANALYZE_RESPONSE), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );

    render(<DownloaderWorkspace />);
    const input = screen.getByPlaceholderText(/youtube\.com\/watch/i);

    fireEvent.change(input, {
      target: { value: "https://www.youtube.com/watch?v=aqz-KE-bpKQ" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Analyze Video/i }));

    await waitFor(() => {
      expect(
        screen.getByText("Big Buck Bunny — Open Movie Project")
      ).toBeInTheDocument();
    });

    expect(screen.getByText("Blender Foundation")).toBeInTheDocument();
    expect(screen.getByText("1080p Full HD")).toBeInTheDocument();
    expect(screen.getByText("Best Quality")).toBeInTheDocument();
    expect(screen.getByText("60 fps")).toBeInTheDocument();
    expect(screen.getByText("720p HD")).toBeInTheDocument();

    // Switch to Audio Download tab and verify source vs converted distinction
    fireEvent.click(screen.getByRole("tab", { name: /Audio Download/i }));
    expect(
      screen.getByText(/Original source audio: AAC · ~129 kbps/i)
    ).toBeInTheDocument();
    expect(screen.getByText("Original Source Stream")).toBeInTheDocument();
    expect(screen.getByText("Above Source Bitrate")).toBeInTheDocument();

    // Reset via Analyze Another Link
    fireEvent.click(screen.getByRole("button", { name: /Analyze Another Link/i }));
    expect(
      screen.queryByText("Big Buck Bunny — Open Movie Project")
    ).not.toBeInTheDocument();
  });

  it("initiates download job, renders preparation progress bar, and supports cancellation", async () => {
    const fetchSpy = vi.spyOn(global, "fetch");
    // 1. Analyze response
    fetchSpy.mockResolvedValueOnce(
      new Response(JSON.stringify(SAMPLE_ANALYZE_RESPONSE), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );
    // 2. Job creation response (in progress)
    fetchSpy.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          job_id: "job_abc_123",
          stage: "merging",
          progress_percent: 78,
          status_text: "Merging high-definition video and audio tracks...",
          speed_text: "5.2 MB/s",
          eta_text: "00:03",
        }),
        { status: 202, headers: { "Content-Type": "application/json" } }
      )
    );
    // 3. Cancel job response
    fetchSpy.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          job_id: "job_abc_123",
          stage: "cancelled",
          progress_percent: 78,
          status_text: "Download cancelled by user.",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    render(<DownloaderWorkspace />);
    const input = screen.getByPlaceholderText(/youtube\.com\/watch/i);
    fireEvent.change(input, {
      target: { value: "https://www.youtube.com/watch?v=aqz-KE-bpKQ" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Analyze Video/i }));

    await waitFor(() => {
      expect(screen.getByText("1080p Full HD")).toBeInTheDocument();
    });

    const downloadButtons = screen.getAllByRole("button", { name: /^Download$/i });
    fireEvent.click(downloadButtons[0]);

    await waitFor(() => {
      expect(
        screen.getByText(/Merging high-definition video and audio tracks/i)
      ).toBeInTheDocument();
    });

    const cancelBtn = screen.getByRole("button", { name: /^Cancel$/i });
    fireEvent.click(cancelBtn);

    await waitFor(() => {
      expect(screen.getByText(/Download cancelled by user/i)).toBeInTheDocument();
    });
  });
});
