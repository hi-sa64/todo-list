"use server";

import { redirect } from "next/navigation";
import { createTodo, deleteTodo, updateTodo } from "@/lib/todos";

export type TodoFormState = {
  error?: string;
};

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

function readFields(formData: FormData) {
  return {
    title: String(formData.get("title") || "").trim(),
    content: String(formData.get("content") || "").trim(),
    dueDate: String(formData.get("dueDate") || "").trim(),
  };
}

function validate(fields: { title: string; content: string; dueDate: string }) {
  if (!fields.title) return "タイトルを入力してください。";
  if (fields.title.length > 100) return "タイトルは100文字以内にしてください。";
  if (fields.content.length > 2000) return "内容は2000文字以内にしてください。";
  if (!DATE_PATTERN.test(fields.dueDate)) return "期日を選んでください。";
  return null;
}

function saveError(error: unknown) {
  console.error("todo-save", error instanceof Error ? error.message : "unknown");
  if (error instanceof Error) {
    if (error.message === "not_configured") {
      return "Google スプレッドシートへの接続がまだ設定されていません。";
    }
    if (error.message === "invalid_todo") {
      return "タイトルと期日を確認してください。";
    }
    if (error.message === "unauthorized") {
      return "スプレッドシートへの接続が拒否されました。";
    }
    if (error.message === "not_found") {
      return "このやることは見つかりませんでした。一覧を更新してください。";
    }
  }
  return "保存できませんでした。しばらくしてからもう一度お試しください。";
}

export async function createTodoAction(
  _prev: TodoFormState,
  formData: FormData,
): Promise<TodoFormState> {
  const fields = readFields(formData);
  const error = validate(fields);
  if (error) return { error };

  try {
    await createTodo(fields);
  } catch (caught) {
    return { error: saveError(caught) };
  }

  redirect("/");
}

export async function updateTodoAction(
  id: string,
  _prev: TodoFormState,
  formData: FormData,
): Promise<TodoFormState> {
  const fields = readFields(formData);
  const error = validate(fields);
  if (error) return { error };

  try {
    await updateTodo(id, fields);
  } catch (caught) {
    return { error: saveError(caught) };
  }

  redirect("/");
}

export async function deleteTodoAction(id: string) {
  try {
    await deleteTodo(id);
  } catch (caught) {
    if (caught instanceof Error && caught.message === "not_found") {
      redirect("/");
    }
    throw caught;
  }
  redirect("/");
}
