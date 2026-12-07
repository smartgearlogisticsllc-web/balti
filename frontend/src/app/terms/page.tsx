import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, FileText } from "lucide-react";

export const metadata: Metadata = {
  title: "Terms of Service — Balti",
  description: "Terms and acceptable use guidelines for the Balti video and audio downloader.",
};

export default function TermsOfServicePage() {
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
          <FileText className="h-5 w-5" />
        </div>
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Terms of Service
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Effective Date: December 2026
          </p>
        </div>
      </div>

      <div className="mt-8 space-y-6 rounded-3xl border border-slate-200/90 bg-white p-7 text-sm leading-relaxed text-slate-600 shadow-card sm:p-9 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-300">
        <section>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            1. Permitted &amp; Authorized Use Only
          </h2>
          <p className="mt-2">
            Balti is a technical media inspection and format conversion tool intended for
            content you own, public-domain works, Creative Commons-licensed media, or videos
            for which you have obtained explicit permission from the rights holder. You are
            solely responsible for complying with the Terms of Service of YouTube, Facebook,
            Instagram, and applicable copyright laws in your jurisdiction.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            2. No Circumvention of Access Controls or DRM
          </h2>
          <p className="mt-2">
            Balti strictly prohibits and technically blocks any attempt to bypass Digital Rights
            Management (DRM), paywalls, private account restrictions, age gates, or authentication
            mechanisms. Users may not submit automated bulk scraping traffic to the service.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            3. Service Availability &amp; Disclaimer
          </h2>
          <p className="mt-2">
            Balti is provided on an &ldquo;as-is&rdquo; and &ldquo;as-available&rdquo; basis. Third-party platforms
            may restrict or modify public media availability at any time; when a source does not
            provide an authorized stream, Balti will display an explicit limitation notice rather
            than simulated downloads.
          </p>
        </section>
      </div>
    </div>
  );
}
