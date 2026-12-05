import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { Suspense } from "react";
import { deleteTodoAction, updateTodoAction } from "@/app/actions";
import { DeleteButton } from "@/components/delete-button";
import { PageHeader } from "@/components/page-header";
import { FormSkeleton } from "@/components/skeletons";
import { TodoForm } from "@/components/todo-form";
import { getTodo } from "@/lib/todos";

export const metadata: Metadata = {
  title: "編集",
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default function EditTodoPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <>
      <PageHeader title="編集" description="タイトル、内容、期日を変更して保存できます。" />
      <Suspense fallback={<FormSkeleton />}>
        <Editor params={params} />
      </Suspense>
    </>
  );
}

async function Editor({ params }: { params: Promise<{ id: string }> }) {
  await connection();
  const { id } = await params;
  if (!UUID_PATTERN.test(id)) notFound();

  let result: Awaited<ReturnType<typeof getTodo>>;
  try {
    result = await getTodo(id);
  } catch {
    return (
      <p role="alert" className="rounded-2xl bg-accent-soft px-4 py-3 text-sm text-overdue">
        読み込めませんでした。しばらくしてからもう一度開いてください。
      </p>
    );
  }

  if (!result.configured) {
    return (
      <p className="rounded-2xl bg-white px-4 py-4 text-sm leading-7 text-muted">
        Google スプレッドシートへの接続がまだ設定されていません。
      </p>
    );
  }

  if (!result.todo) notFound();

  return (
    <>
      <TodoForm
        action={updateTodoAction.bind(null, result.todo.id)}
        submitLabel="変更を保存"
        initial={result.todo}
      />
      <div className="mt-8 flex items-center justify-between gap-4">
        <Link href="/" className="text-sm text-muted underline-offset-4 hover:text-ink hover:underline">
          一覧へ戻る
        </Link>
        <DeleteButton action={deleteTodoAction.bind(null, result.todo.id)} />
      </div>
    </>
  );
}
