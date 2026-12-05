"use client";

import { useActionState } from "react";
import type { TodoFormState } from "@/app/actions";

const fieldClass =
  "w-full rounded-2xl border border-line bg-white px-4 py-3 text-base text-ink outline-none transition placeholder:text-muted/70 focus:border-accent focus:ring-4 focus:ring-accent/15";

export function TodoForm({
  action,
  submitLabel,
  initial,
}: {
  action: (state: TodoFormState, formData: FormData) => Promise<TodoFormState>;
  submitLabel: string;
  initial?: { title: string; content: string; dueDate: string };
}) {
  const [state, formAction, pending] = useActionState(action, {});

  return (
    <form action={formAction} className="grid gap-6">
      <label className="grid gap-2">
        <span className="text-sm font-medium text-ink">
          タイトル <span className="text-accent">必須</span>
        </span>
        <input
          name="title"
          required
          maxLength={100}
          defaultValue={initial?.title}
          placeholder="例: レポートを提出する"
          autoComplete="off"
          className={fieldClass}
        />
      </label>

      <label className="grid gap-2">
        <span className="text-sm font-medium text-ink">
          内容 <span className="font-normal text-muted">任意</span>
        </span>
        <textarea
          name="content"
          rows={6}
          maxLength={2000}
          defaultValue={initial?.content}
          placeholder="メモや手順など、残しておきたいことを書く"
          className={`${fieldClass} min-h-36 resize-y leading-7`}
        />
      </label>

      <label className="grid max-w-xs gap-2">
        <span className="text-sm font-medium text-ink">
          期日 <span className="text-accent">必須</span>
        </span>
        <input
          type="date"
          name="dueDate"
          required
          defaultValue={initial?.dueDate}
          className={fieldClass}
        />
      </label>

      {state.error ? (
        <p role="alert" className="rounded-2xl bg-accent-soft px-4 py-3 text-sm text-overdue">
          {state.error}
        </p>
      ) : null}

      <div>
        <button
          type="submit"
          disabled={pending}
          className="rounded-full bg-accent px-6 py-3 text-sm font-medium text-white transition hover:bg-[#7f2e18] disabled:cursor-wait disabled:opacity-70"
        >
          {pending ? "保存しています…" : submitLabel}
        </button>
      </div>
    </form>
  );
}
