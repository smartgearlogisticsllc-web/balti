import React from "react";
import Link from "next/link";
import { BaltiLogo } from "./PlatformIcons";

export function Footer() {
  return (
    <footer className="border-t border-slate-200/80 bg-slate-50/60 transition-colors dark:border-slate-800/80 dark:bg-[#070a12]">
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-4">
          <div className="md:col-span-2">
            <Link href="/" className="inline-flex items-center gap-2.5">
              <BaltiLogo className="h-8 w-8" />
              <span className="text-lg font-extrabold tracking-tight text-slate-900 dark:text-white">
                Balti
              </span>
            </Link>
            <p className="mt-3 max-w-md text-sm leading-relaxed text-slate-600 dark:text-slate-400">
              Fast, transparent video and audio inspection for authorized public media across
              YouTube, Facebook, and Instagram. Balti respects DRM, creator rights, and
              platform access controls.
            </p>
          </div>

          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900 dark:text-slate-200">
              Navigation
            </h3>
            <ul className="mt-3 space-y-2.5 text-sm text-slate-600 dark:text-slate-400">
              <li>
                <Link href="/#downloader" className="hover:text-blue-600 dark:hover:text-blue-400">
                  Video Downloader
                </Link>
              </li>
              <li>
                <Link href="/#how-it-works" className="hover:text-blue-600 dark:hover:text-blue-400">
                  How It Works
                </Link>
              </li>
              <li>
                <Link href="/#platforms" className="hover:text-blue-600 dark:hover:text-blue-400">
                  Supported Platforms
                </Link>
              </li>
              <li>
                <Link href="/#faq" className="hover:text-blue-600 dark:hover:text-blue-400">
                  FAQ
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900 dark:text-slate-200">
              Legal &amp; Support
            </h3>
            <ul className="mt-3 space-y-2.5 text-sm text-slate-600 dark:text-slate-400">
              <li>
                <Link href="/privacy" className="hover:text-blue-600 dark:hover:text-blue-400">
                  Privacy Policy
                </Link>
              </li>
              <li>
                <Link href="/terms" className="hover:text-blue-600 dark:hover:text-blue-400">
                  Terms of Service
                </Link>
              </li>
              <li>
                <Link href="/copyright" className="hover:text-blue-600 dark:hover:text-blue-400">
                  Copyright Policy
                </Link>
              </li>
              <li>
                <Link href="/contact" className="hover:text-blue-600 dark:hover:text-blue-400">
                  Contact Us
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 flex flex-col items-center justify-between gap-3 border-t border-slate-200/80 pt-6 text-xs text-slate-500 sm:flex-row dark:border-slate-800/80 dark:text-slate-500">
          <p>© {new Date().getFullYear()} Balti. Built for personal, Creative Commons, and creator-authorized use.</p>
          <p>Not affiliated with YouTube, Google LLC, or Meta Platforms, Inc.</p>
        </div>
      </div>
    </footer>
  );
}
