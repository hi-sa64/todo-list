"use client";

import { useTransition } from "react";

export function DeleteButton({ action }: { action: () => Promise<void> }) {
  const [pending, startTransition] = useTransition();

  return (
    <button
      type="button"
      disabled={pending}
      onClick={() => {
        if (!window.confirm("このやることを削除しますか？")) return;
        startTransition(() => action());
      }}
      className="text-sm font-medium text-overdue underline decoration-overdue/30 underline-offset-4 hover:decoration-overdue disabled:opacity-60"
    >
      {pending ? "削除しています…" : "削除する"}
    </button>
  );
}
