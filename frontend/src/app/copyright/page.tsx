import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Scale } from "lucide-react";

export const metadata: Metadata = {
  title: "Copyright Policy — Balti",
  description: "Intellectual property respect, DRM boundaries, and DMCA notice procedures.",
};

export default function CopyrightPolicyPage() {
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
          <Scale className="h-5 w-5" />
        </div>
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Copyright Policy
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Respecting Creators &amp; Intellectual Property
          </p>
        </div>
      </div>

      <div className="mt-8 space-y-6 rounded-3xl border border-slate-200/90 bg-white p-7 text-sm leading-relaxed text-slate-600 shadow-card sm:p-9 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-300">
        <section>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            1. No Permanent Media Hosting
          </h2>
          <p className="mt-2">
            Balti does not host, index, catalog, or publicly redistribute third-party videos or
            audio archives. Every conversion request is user-initiated for a specific URL and
            purged automatically within minutes.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            2. Respect for Creator Licenses &amp; Technical Protection Measures
          </h2>
          <p className="mt-2">
            Balti never decrypts Widevine, FairPlay, PlayReady, or other DRM-protected streams,
            and never uses unauthorized session cookies to access private creator content. Users
            may not redistribute downloaded media without explicit authorization or an applicable
            open license (such as Creative Commons).
          </p>
        </section>

        <section>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            3. Rights-Holder Exclusion &amp; DMCA Notices
          </h2>
          <p className="mt-2">
            Content owners who wish to block specific channel or media URLs from being processed
            through Balti may submit a formal notice via our{" "}
            <Link href="/contact" className="font-semibold text-blue-600 underline dark:text-blue-400">
              Contact Page
            </Link>{" "}
            selecting <strong>Copyright / DMCA</strong>, including identification of the work,
            the exact URL(s), and authorized contact details.
          </p>
        </section>
      </div>
    </div>
  );
}
