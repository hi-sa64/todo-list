export function SheetLink({ url }: { url: string | null }) {
  if (!url) return null;
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="text-sm font-medium text-accent underline decoration-accent/30 underline-offset-4 hover:decoration-accent"
    >
      スプレッドシートを開く
    </a>
  );
}
