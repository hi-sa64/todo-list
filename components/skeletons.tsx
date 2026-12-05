export function ListSkeleton() {
  return (
    <div className="grid gap-4" aria-hidden>
      {["a", "b", "c"].map((key) => (
        <div key={key} className="h-24 animate-pulse rounded-2xl bg-[#efe6d8]" />
      ))}
    </div>
  );
}

export function FormSkeleton() {
  return (
    <div className="grid gap-6" aria-hidden>
      <div className="h-14 animate-pulse rounded-2xl bg-[#efe6d8]" />
      <div className="h-36 animate-pulse rounded-2xl bg-[#efe6d8]" />
      <div className="h-14 max-w-xs animate-pulse rounded-2xl bg-[#efe6d8]" />
    </div>
  );
}
