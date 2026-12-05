import type { Metadata } from "next";
import Link from "next/link";
import { createTodoAction } from "@/app/actions";
import { PageHeader } from "@/components/page-header";
import { TodoForm } from "@/components/todo-form";

export const metadata: Metadata = {
  title: "登録",
};

export default function NewTodoPage() {
  return (
    <>
      <PageHeader
        title="新しく登録"
        description="タイトル、内容、期日を書いて保存すると、Google スプレッドシートに残ります。"
      />
      <TodoForm action={createTodoAction} submitLabel="登録する" />
      <p className="mt-8">
        <Link href="/" className="text-sm text-muted underline-offset-4 hover:text-ink hover:underline">
          一覧へ戻る
        </Link>
      </p>
    </>
  );
}
