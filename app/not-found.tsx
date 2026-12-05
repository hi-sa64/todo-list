import Link from "next/link";

export default function NotFound() {
  return (
    <div className="py-6">
      <h1 className="font-display text-3xl text-ink">ページが見つかりません</h1>
      <p className="mt-3 text-sm leading-7 text-muted">削除済みか、アドレスが違っているようです。</p>
      <Link
        href="/"
        className="mt-6 inline-flex rounded-full bg-accent px-5 py-3 text-sm font-medium text-white hover:bg-[#7f2e18]"
      >
        一覧へ戻る
      </Link>
    </div>
  );
}
