import type { Metadata } from "next";
import { IBM_Plex_Sans_JP, Zen_Old_Mincho } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const sans = IBM_Plex_Sans_JP({
  weight: ["400", "500", "600"],
  subsets: ["latin"],
  display: "swap",
  variable: "--font-ibm",
  adjustFontFallback: false,
  preload: false,
});

const display = Zen_Old_Mincho({
  weight: ["500", "600"],
  subsets: ["latin"],
  display: "swap",
  variable: "--font-mincho",
  adjustFontFallback: false,
  preload: false,
});

export const metadata: Metadata = {
  title: {
    default: "やること",
    template: "%s · やること",
  },
  description: "タイトル、内容、期日を登録して、一覧で確認できるやることリストです。",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ja" className={`${sans.variable} ${display.variable} h-full`}>
      <body className="min-h-full antialiased">
        <div className="mx-auto w-full max-w-3xl px-4 py-8 sm:py-14">
          <div className="relative overflow-hidden rounded-[28px] bg-paper shadow-[0_30px_70px_rgba(55,36,22,0.16)]">
            <div className="absolute inset-y-0 left-0 w-3 bg-accent sm:w-14" aria-hidden>
              <div className="mx-auto mt-10 hidden size-3.5 rounded-full bg-paper sm:block" />
              <div className="mx-auto mt-8 hidden size-3.5 rounded-full bg-paper sm:block" />
              <div className="mx-auto mt-8 hidden size-3.5 rounded-full bg-paper sm:block" />
            </div>
            <div className="px-5 py-8 pl-7 sm:py-12 sm:pr-12 sm:pl-24">
              <div className="mb-10 flex flex-wrap items-end justify-between gap-5 border-b border-line pb-6">
                <Link href="/" className="group">
                  <p className="text-[11px] tracking-[0.28em] text-muted">TASK NOTE</p>
                  <p className="font-display text-4xl leading-none text-ink transition group-hover:text-accent sm:text-5xl">
                    やること
                  </p>
                </Link>
                <nav className="flex items-center gap-2">
                  <Link
                    href="/"
                    className="rounded-full px-4 py-2 text-sm font-medium text-ink hover:bg-white"
                  >
                    一覧
                  </Link>
                  <Link
                    href="/new"
                    className="rounded-full bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-[#7f2e18]"
                  >
                    登録する
                  </Link>
                </nav>
              </div>
              {children}
            </div>
          </div>
        </div>
      </body>
    </html>
  );
}
