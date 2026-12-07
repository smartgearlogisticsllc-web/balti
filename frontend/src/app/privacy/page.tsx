import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, ShieldCheck } from "lucide-react";

export const metadata: Metadata = {
  title: "Privacy Policy — Balti",
  description: "How Balti handles video links, temporary media processing, and user privacy.",
};

export default function PrivacyPolicyPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-14 sm:px-6 lg:px-8">
      <Link
        href="/"
        className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-600 hover:text-purple-600 dark:text-blue-400"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Downloader
      </Link>

      <div className="mt-6 flex items-center gap-3">
        <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-purple-600 text-white">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Privacy Policy
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Effective Date: December 2026
          </p>
        </div>
      </div>

      <div className="mt-8 space-y-6 rounded-3xl border border-slate-200/90 bg-white p-7 text-sm leading-relaxed text-slate-600 shadow-card sm:p-9 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-300">
        <section>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            1. Minimal Data Collection Principle
          </h2>
          <p className="mt-2">
            Balti does not require user registration, accounts, or social media login credentials.
            When you paste a URL, it is transmitted solely to our backend analysis endpoint to
            inspect public stream formats and fulfill your requested download.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            2. Ephemeral Media Processing &amp; Automatic Deletion
          </h2>
          <p className="mt-2">
            Prepared video and audio files are stored inside isolated, cryptographically signed
            temporary directories (<code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs dark:bg-slate-800">temp_downloads/&#123;job_id&#125;</code>).
            Our automated cleanup scheduler permanently deletes temporary media artifacts within
            15 minutes of creation—or immediately if you cancel the job.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            3. Local Browser Storage
          </h2>
          <p className="mt-2">
            Balti stores only your visual theme preference (<code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs dark:bg-slate-800">balti-theme</code>: light or dark)
            in your browser&apos;s <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs dark:bg-slate-800">localStorage</code>. We do not use advertising trackers,
            third-party behavioral cookies, or cross-site fingerprinting scripts.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            4. Contact Inquiries
          </h2>
          <p className="mt-2">
            If you submit a message via our Contact page, your name, email address, and message
            are retained strictly to respond to your support or copyright inquiry.
          </p>
        </section>
      </div>
    </div>
  );
}
