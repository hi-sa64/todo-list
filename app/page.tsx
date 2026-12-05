import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { PageHeader } from "@/components/page-header";
import { SheetLink } from "@/components/sheet-link";
import { ListSkeleton } from "@/components/skeletons";
import { dueStatus, formatDueDate, todayInTokyo } from "@/lib/dates";
import { listTodos, type Todo } from "@/lib/todos";

export default function Home() {
  return (
    <Suspense fallback={<ListFallback />}>
      <TodoIndex />
    </Suspense>
  );
}

function ListFallback() {
  return (
    <>
      <PageHeader title="一覧" description="登録したやることを、期日が近い順に表示します。" />
      <ListSkeleton />
    </>
  );
}

async function TodoIndex() {
  await connection();
  let result: Awaited<ReturnType<typeof listTodos>>;
  try {
    result = await listTodos();
  } catch (error) {
    console.error("todo-list", error instanceof Error ? error.message : "unknown");
    return (
      <>
        <PageHeader title="一覧" description="登録したやることを、期日が近い順に表示します。" />
        <p role="alert" className="rounded-2xl bg-accent-soft px-4 py-3 text-sm text-overdue">
          一覧を読み込めませんでした。しばらくしてからもう一度開いてください。
        </p>
      </>
    );
  }

  if (!result.configured) {
    return (
      <>
        <PageHeader title="一覧" description="登録したやることを、期日が近い順に表示します。" />
        <p className="rounded-2xl bg-white px-4 py-4 text-sm leading-7 text-muted">
          Google スプレッドシートへの接続がまだ設定されていません。
        </p>
      </>
    );
  }

  const today = todayInTokyo();
  const overdueCount = result.todos.filter((todo) => dueStatus(todo.dueDate, today) === "overdue").length;
  const todayCount = result.todos.filter((todo) => dueStatus(todo.dueDate, today) === "today").length;
  const tomorrowCount = result.todos.filter((todo) => dueStatus(todo.dueDate, today) === "tomorrow").length;

  return (
    <>
      <PageHeader title="一覧" description="登録したやることを、期日が近い順に表示します。" />
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">{result.todos.length}件</p>
        <SheetLink url={result.spreadsheetUrl} />
      </div>
      {overdueCount > 0 ? (
        <p className="mb-5 text-sm text-overdue">期限を過ぎたものが{overdueCount}件あります。</p>
      ) : null}
      {todayCount > 0 ? (
        <p className="mb-5 text-sm text-today">期日が今日のものが{todayCount}件あります。</p>
      ) : null}
      {tomorrowCount > 0 ? (
        <p className="mb-5 text-sm text-tomorrow">期日が明日のものが{tomorrowCount}件あります。</p>
      ) : null}
      {result.todos.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-line bg-white/70 px-6 py-12 text-center">
          <p className="font-display text-2xl text-ink">まだ何もありません</p>
          <p className="mx-auto mt-3 max-w-sm text-sm leading-7 text-muted">
            最初の一件を登録すると、ここに並びます。保存先は Google スプレッドシートです。
          </p>
          <Link
            href="/new"
            className="mt-6 inline-flex rounded-full bg-accent px-5 py-3 text-sm font-medium text-white hover:bg-[#7f2e18]"
          >
            最初の一件を登録
          </Link>
        </div>
      ) : (
        <ul className="grid gap-3">
          {result.todos.map((todo) => (
            <li key={todo.id}>
              <TodoCard todo={todo} today={today} />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function TodoCard({ todo, today }: { todo: Todo; today: string }) {
  const status = dueStatus(todo.dueDate, today);
  const label =
    status === "overdue" ? "期限超過" : status === "today" ? "今日" : status === "tomorrow" ? "明日" : "予定";
  const tone =
    status === "overdue"
      ? "bg-[#f8e8e6] text-overdue"
      : status === "today"
        ? "bg-[#e07a5f] text-white"
        : status === "tomorrow"
          ? "bg-[#f6d56a] text-tomorrow"
          : "bg-white text-muted";
  const row =
    status === "today"
      ? "border-[#e08a72] bg-[#fde4dc] hover:border-[#c46b54] hover:bg-[#f8d4c8]"
      : status === "tomorrow"
        ? "border-[#e0b04a] bg-[#fff1c7] hover:border-[#c4922a] hover:bg-[#ffe7a3]"
        : "border-line bg-white/80 hover:border-accent/40 hover:bg-white";

  return (
    <Link
      href={`/todos/${todo.id}/edit`}
      className={`grid gap-3 rounded-3xl border px-5 py-4 transition sm:grid-cols-[9.5rem_1fr] sm:items-start ${row}`}
    >
      <div>
        <p className={`inline-flex rounded-full px-2.5 py-1 text-xs font-medium ${tone}`}>{label}</p>
        <p className="mt-2 text-sm leading-6 text-ink">{formatDueDate(todo.dueDate)}</p>
      </div>
      <div className="min-w-0">
        <h2 className="text-lg font-medium text-ink">{todo.title}</h2>
        <p className="mt-1 line-clamp-2 text-sm leading-6 whitespace-pre-wrap text-muted">
          {todo.content || "内容はまだありません"}
        </p>
        <p className="mt-3 text-xs font-medium tracking-wide text-accent">編集する</p>
      </div>
    </Link>
  );
}
