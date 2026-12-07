"use client";

import React, { useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  Copy,
  Download,
  SlidersHorizontal,
} from "lucide-react";
import {
  FacebookIcon,
  InstagramIcon,
  YouTubeIcon,
  YouTubeShortsIcon,
} from "./PlatformIcons";

const STEPS = [
  {
    number: "Step 1",
    title: "Copy the video link.",
    description:
      "Open YouTube, Facebook, or Instagram on your desktop or phone and copy the shareable public link to the video, Short, or Reel.",
    icon: Copy,
  },
  {
    number: "Step 2",
    title: "Paste the link and choose your preferred quality.",
    description:
      "Paste the URL into Balti and click Analyze Video to inspect genuinely available HD/4K/8K resolutions and original or converted audio formats.",
    icon: SlidersHorizontal,
  },
  {
    number: "Step 3",
    title: "Download the video or audio to your device.",
    description:
      "Select your preferred resolution or audio bitrate. Balti merges or converts the media cleanly and saves it with the original video title.",
    icon: Download,
  },
];

const PLATFORMS = [
  {
    name: "YouTube Videos & Shorts",
    badge: "Up to 4320p 8K + 60fps",
    description:
      "Inspect adaptive DASH video streams from 144p through 4K and 8K Ultra HD, automatically muxed with high-bitrate audio for universal playback.",
    icons: (
      <div className="flex items-center gap-2 text-red-600">
        <YouTubeIcon className="h-6 w-6" />
        <YouTubeShortsIcon className="h-5 w-5" />
      </div>
    ),
    features: [
      "Standard widescreen videos & vertical 9:16 Shorts",
      "Automatic FFmpeg video + audio stream merging",
      "Original M4A audio & MP3 / AAC / WAV extraction",
    ],
  },
  {
    name: "Facebook Videos & Reels",
    badge: "SD & HD MP4 + Audio",
    description:
      "Analyze public Facebook Watch videos, page posts, and vertical Reels with accurate resolution detection and clean MP4 container output.",
    icons: (
      <div className="flex items-center gap-2 text-blue-600">
        <FacebookIcon className="h-6 w-6" />
      </div>
    ),
    features: [
      "Supports facebook.com/watch, /videos, /reel & fb.watch",
      "Preserves native H.264/AAC compatibility for mobile",
      "Clear notices when posts require private group login",
    ],
  },
  {
    name: "Instagram Videos & Reels",
    badge: "Full HD Vertical Reels",
    description:
      "Inspect public Instagram Reels and video posts with SSRF-protected preview thumbnails and crisp audio or MP4 video downloads.",
    icons: (
      <div className="flex items-center gap-2 text-fuchsia-600 dark:text-fuchsia-400">
        <InstagramIcon className="h-6 w-6" />
      </div>
    ),
    features: [
      "Supports instagram.com/reel/ and instagram.com/p/ links",
      "Accurate 9:16 vertical resolution mapping (720p / 1080p)",
      "Respects private accounts and login-gated content boundaries",
    ],
  },
];

const FAQS = [
  {
    question: "Why do different videos show different resolution options?",
    answer:
      "Balti never displays fake or upscaled download buttons. Every resolution card corresponds directly to a real stream uploaded by the creator (from 144p up to 4320p 8K). If a creator uploaded a 1080p video, 4K and 8K options will not be shown.",
  },
  {
    question: "Do 1080p, 2K, 4K, and 8K video downloads include sound?",
    answer:
      "Yes. Platforms like YouTube store high-definition video (1080p and above) and audio as separate adaptive tracks. Balti automatically downloads both streams and merges them with FFmpeg so your saved MP4 file includes full audio.",
  },
  {
    question: "Does choosing 320 kbps MP3 or WAV improve original audio quality?",
    answer:
      "No. Most streaming platforms deliver source audio around 128–160 kbps AAC or Opus. Selecting 'Original' preserves that native stream without re-encoding, while converting to 320 kbps MP3 or uncompressed WAV provides format compatibility for media players or editing apps without adding lost detail.",
  },
  {
    question: "Can I download private, age-restricted, or DRM-protected videos?",
    answer:
      "No. Balti strictly respects platform access controls, creator privacy settings, authentication walls, and Digital Rights Management (DRM). Only publicly accessible, unencrypted streams can be analyzed and downloaded.",
  },
  {
    question: "Does Balti work on iPhone (Safari), Android, Windows, and Mac?",
    answer:
      "Yes. Balti uses responsive mobile-first controls, muxes H.264/AAC MP4 files compatible with iOS QuickTime and Android, and uses native browser download headers so files save directly to your Downloads or Files app.",
  },
  {
    question: "How long are prepared media files stored on Balti servers?",
    answer:
      "Prepared temporary files are stored in isolated per-job folders solely to complete your transfer and are automatically purged by our background cleanup service within 15 minutes (or immediately if cancelled).",
  },
];

export function HomeSections() {
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  return (
    <div className="space-y-24 pb-24">
      {/* HOW IT WORKS */}
      <section id="how-it-works" className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <div className="text-center">
          <span className="text-xs font-bold uppercase tracking-widest text-blue-600 dark:text-blue-400">
            Simple Workflow
          </span>
          <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl dark:text-white">
            How It Works
          </h2>
          <p className="mx-auto mt-3 max-w-2xl text-base text-slate-600 dark:text-slate-400">
            No browser extensions, accounts, or pop-ups—save authorized media in three straightforward steps.
          </p>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-3">
          {STEPS.map((step) => {
            const Icon = step.icon;
            return (
              <div
                key={step.number}
                className="relative rounded-3xl border border-slate-200/90 bg-white p-7 shadow-card transition-transform duration-200 hover:-translate-y-0.5 dark:border-slate-800 dark:bg-slate-900/80"
              >
                <div className="flex items-center justify-between">
                  <span className="inline-flex rounded-full bg-gradient-to-r from-blue-600/10 to-purple-600/10 px-3 py-1 text-xs font-extrabold text-indigo-700 dark:from-blue-500/20 dark:to-purple-500/20 dark:text-indigo-300">
                    {step.number}
                  </span>
                  <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-purple-600 text-white shadow-sm">
                    <Icon className="h-5 w-5" />
                  </div>
                </div>

                <h3 className="mt-5 text-lg font-bold text-slate-900 dark:text-white">
                  {step.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">
                  {step.description}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* SUPPORTED PLATFORMS */}
      <section id="platforms" className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <div className="text-center">
          <span className="text-xs font-bold uppercase tracking-widest text-indigo-600 dark:text-indigo-400">
            Platform Integrations
          </span>
          <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl dark:text-white">
            Supported Platforms
          </h2>
          <p className="mx-auto mt-3 max-w-2xl text-base text-slate-600 dark:text-slate-400">
            Purpose-built stream inspection for the three largest video ecosystems across desktop and mobile.
          </p>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-6 lg:grid-cols-3">
          {PLATFORMS.map((plat) => (
            <div
              key={plat.name}
              className="flex flex-col justify-between rounded-3xl border border-slate-200/90 bg-white p-7 shadow-card dark:border-slate-800 dark:bg-slate-900/80"
            >
              <div>
                <div className="flex items-center justify-between gap-3">
                  <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-slate-100 bg-slate-50 dark:border-slate-800 dark:bg-slate-950">
                    {plat.icons}
                  </div>
                  <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                    {plat.badge}
                  </span>
                </div>

                <h3 className="mt-5 text-xl font-bold text-slate-900 dark:text-white">
                  {plat.name}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">
                  {plat.description}
                </p>
              </div>

              <ul className="mt-6 space-y-2.5 border-t border-slate-100 pt-5 text-xs font-medium text-slate-700 dark:border-slate-800 dark:text-slate-300">
                {plat.features.map((feat) => (
                  <li key={feat} className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-blue-600 dark:text-blue-400" />
                    <span>{feat}</span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      {/* FREQUENTLY ASKED QUESTIONS */}
      <section id="faq" className="mx-auto max-w-3xl px-4 sm:px-6 lg:px-8">
        <div className="text-center">
          <span className="text-xs font-bold uppercase tracking-widest text-purple-600 dark:text-purple-400">
            Answers &amp; Transparency
          </span>
          <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl dark:text-white">
            Frequently Asked Questions
          </h2>
        </div>

        <div className="mt-10 space-y-3">
          {FAQS.map((item, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div
                key={item.question}
                className="overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-card dark:border-slate-800 dark:bg-slate-900/80"
              >
                <h3>
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    onClick={() => setOpenFaq(isOpen ? null : idx)}
                    className="flex w-full items-center justify-between gap-4 px-6 py-5 text-left text-base font-bold text-slate-900 transition-colors hover:text-blue-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blue-600 dark:text-white dark:hover:text-blue-400"
                  >
                    <span>{item.question}</span>
                    <ChevronDown
                      className={`h-5 w-5 shrink-0 text-slate-400 transition-transform duration-200 ${
                        isOpen ? "rotate-180 text-blue-600 dark:text-blue-400" : ""
                      }`}
                    />
                  </button>
                </h3>
                {isOpen && (
                  <div className="border-t border-slate-100 px-6 pb-5 pt-4 text-sm leading-relaxed text-slate-600 dark:border-slate-800 dark:text-slate-300">
                    {item.answer}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
