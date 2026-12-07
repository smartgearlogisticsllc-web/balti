import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Mail } from "lucide-react";
import { ContactForm } from "@/components/ContactForm";

export const metadata: Metadata = {
  title: "Contact Us — Balti",
  description: "Reach the Balti support, engineering, and copyright compliance team.",
};

export default function ContactPage() {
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
          <Mail className="h-5 w-5" />
        </div>
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Contact Us
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Support, bug reports &amp; rights-holder inquiries
          </p>
        </div>
      </div>

      <p className="mt-4 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
        Have a question about supported formats, experiencing an issue with a public video link,
        or submitting a rights-holder request? Fill out the form below and receive an instant
        tracking reference.
      </p>

      <div className="mt-8">
        <ContactForm />
      </div>
    </div>
  );
}
