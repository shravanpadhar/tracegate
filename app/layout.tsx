import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import type { ReactNode } from "react";
import Nav from "@/components/Nav";
import { REPO_URL } from "@/lib/format";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono" });

export const metadata: Metadata = {
  title: { default: "TraceGate: agent eval harness", template: "%s | TraceGate" },
  description: "Grades every tool call an LLM agent makes and blocks pull requests that make it worse.",
};

const THEME_SCRIPT = `try{var t=localStorage.getItem("theme");if(t==="light")document.documentElement.dataset.theme=t}catch(e){}`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${mono.variable}`} suppressHydrationWarning>
      <body>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-20 focus:m-2 focus:rounded-lg focus:bg-surface focus:p-3">
          Skip to content
        </a>
        <Nav />
        <main id="main" className="mx-auto max-w-content space-y-6 px-4 py-6">{children}</main>
        <footer className="mx-auto max-w-content px-4 py-8 text-sm text-muted">
          TraceGate: grade every step, gate every merge. The shop data is entirely fictional.{" "}
          <a className="link" href={REPO_URL}>Source on GitHub</a>
        </footer>
      </body>
    </html>
  );
}
