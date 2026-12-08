const SHEET_NAME = "やること";
const HEADERS = ["id", "タイトル", "内容", "期日", "作成日時", "更新日時", "開始時刻", "終了時刻"];

function doPost(e) {
  try {
    const body = JSON.parse(e.postData.contents);
    if (!isAuthorized(body.secret)) {
      return respond({ ok: false, error: "unauthorized" });
    }

    const spreadsheet = SpreadsheetApp.getActiveSpreadsheet();
    const sheet = ensureSheet(spreadsheet);
    ensureSharing(spreadsheet);

    if (body.action === "list") {
      return respond({
        ok: true,
        todos: readTodos(sheet),
        spreadsheetUrl: spreadsheet.getUrl(),
      });
    }

    if (body.action === "get") {
      const todo = findTodo(sheet, body.id);
      return respond({
        ok: true,
        todo: todo,
        spreadsheetUrl: spreadsheet.getUrl(),
      });
    }

    if (body.action === "create") {
      return respond({ ok: true, todo: createTodo(sheet, body.todo || {}) });
    }

    if (body.action === "update") {
      const todo = updateTodo(sheet, body.todo || {});
      if (!todo) return respond({ ok: false, error: "not_found" });
      return respond({ ok: true, todo: todo });
    }

    if (body.action === "delete") {
      if (!deleteTodo(sheet, body.id)) {
        return respond({ ok: false, error: "not_found" });
      }
      return respond({ ok: true });
    }

    return respond({ ok: false, error: "unknown_action" });
  } catch (error) {
    return respond({
      ok: false,
      error: error && error.message ? error.message : "request_failed",
    });
  }
}

function isAuthorized(secret) {
  const expected = PropertiesService.getScriptProperties().getProperty("SECRET");
  return Boolean(expected) && secret === expected;
}

function respond(payload) {
  return ContentService.createTextOutput(JSON.stringify(payload)).setMimeType(
    ContentService.MimeType.JSON,
  );
}

function ensureSheet(spreadsheet) {
  let sheet = spreadsheet.getSheetByName(SHEET_NAME);
  if (!sheet) {
    const first = spreadsheet.getSheets()[0];
    if (first && first.getLastRow() === 0) {
      first.setName(SHEET_NAME);
      sheet = first;
    } else {
      sheet = spreadsheet.insertSheet(SHEET_NAME);
    }
  }

  const header = sheet.getRange(1, 1, 1, HEADERS.length).getValues()[0];
  const blank = header.join("") === "";
  if (blank) {
    sheet.getRange(1, 1, 1, HEADERS.length).setValues([HEADERS]);
  } else {
    // あとから増えた列（開始時刻・終了時刻）の見出しを足す
    header.forEach((value, index) => {
      if (String(value).trim() === "") sheet.getRange(1, index + 1).setValue(HEADERS[index]);
    });
  }
  layoutSheet(sheet);
  return sheet;
}

function layoutSheet(sheet) {
  if (!sheet) {
    sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(SHEET_NAME);
  }
  const widths = [340, 280, 520, 160, 260, 260, 120, 120];
  widths.forEach((width, index) => sheet.setColumnWidth(index + 1, width));

  const last = Math.max(sheet.getLastRow(), 1);
  const body = sheet.getRange(1, 1, last, HEADERS.length);
  body.setVerticalAlignment("middle");
  body.setWrap(false);
  sheet.getRange(1, 3, last, 1).setWrap(true);
  sheet.setRowHeights(1, last, 40);
  if (last > 1) {
    sheet.autoResizeRows(2, last - 1);
    for (let row = 2; row <= last; row += 1) {
      if (sheet.getRowHeight(row) < 40) sheet.setRowHeight(row, 40);
    }
  }
  sheet.setFrozenRows(1);
  sheet.getRange(1, 1, 1, HEADERS.length).setFontWeight("bold");
  sheet.getRange("D:D").setNumberFormat("@");
  sheet.getRange("G:H").setNumberFormat("@");
  highlightDueDates(sheet);
}

function highlightDueDates(sheet) {
  sheet.getParent().setSpreadsheetTimeZone("Asia/Tokyo");
  const rules = sheet.getConditionalFormatRules().filter((rule) => {
    const condition = rule.getBooleanCondition();
    if (!condition) return true;
    return !condition.getCriteriaValues().some((value) => String(value).indexOf("TODAY()") !== -1);
  });
  const range = sheet.getRange("A2:H");
  const todayRule = SpreadsheetApp.newConditionalFormatRule()
    .whenFormulaSatisfied('=OR($D2=TODAY(),$D2=TEXT(TODAY(),"yyyy-mm-dd"),TEXT($D2,"yyyy-mm-dd")=TEXT(TODAY(),"yyyy-mm-dd"))')
    .setBackground("#f4a28c")
    .setRanges([range])
    .build();
  const tomorrowRule = SpreadsheetApp.newConditionalFormatRule()
    .whenFormulaSatisfied('=OR($D2=TODAY()+1,$D2=TEXT(TODAY()+1,"yyyy-mm-dd"),TEXT($D2,"yyyy-mm-dd")=TEXT(TODAY()+1,"yyyy-mm-dd"))')
    .setBackground("#f6d56a")
    .setRanges([range])
    .build();
  sheet.setConditionalFormatRules(rules.concat(todayRule, tomorrowRule));
}

function ensureSharing(spreadsheet) {
  const props = PropertiesService.getScriptProperties();
  if (props.getProperty("SHARED") === "1") return;
  try {
    DriveApp.getFileById(spreadsheet.getId()).setSharing(
      DriveApp.Access.ANYONE_WITH_LINK,
      DriveApp.Permission.VIEW,
    );
    props.setProperty("SHARED", "1");
  } catch (error) {
    // 共有設定に失敗しても、登録と編集自体は続行する。
  }
}

function readTodos(sheet) {
  const last = sheet.getLastRow();
  if (last < 2) return [];
  return sheet
    .getRange(2, 1, last - 1, HEADERS.length)
    .getValues()
    .filter((row) => String(row[0] || "").trim() !== "")
    .map(rowToTodo);
}

function rowToTodo(row) {
  return {
    id: String(row[0]),
    title: String(row[1] || ""),
    content: String(row[2] || ""),
    dueDate: formatDate(row[3]),
    createdAt: String(row[4] || ""),
    updatedAt: String(row[5] || ""),
    startTime: formatTime(row[6]),
    endTime: formatTime(row[7]),
  };
}

function formatTime(value) {
  if (Object.prototype.toString.call(value) === "[object Date]" && !isNaN(value)) {
    // シートに直接「19:00」と入力され、時刻として保存された場合
    return `${String(value.getHours()).padStart(2, "0")}:${String(value.getMinutes()).padStart(2, "0")}`;
  }
  const match = String(value || "").trim().match(/^(\d{1,2}):(\d{2})/);
  if (!match || Number(match[1]) > 23 || Number(match[2]) > 59) return "";
  return `${match[1].padStart(2, "0")}:${match[2]}`;
}

function formatDate(value) {
  if (Object.prototype.toString.call(value) === "[object Date]" && !isNaN(value)) {
    return Utilities.formatDate(value, "Asia/Tokyo", "yyyy-MM-dd");
  }
  const text = String(value || "").trim();
  const match = text.match(/^(\d{4})[/-](\d{1,2})[/-](\d{1,2})/);
  if (!match) return text.slice(0, 10);
  return `${match[1]}-${match[2].padStart(2, "0")}-${match[3].padStart(2, "0")}`;
}

function findRow(sheet, id) {
  const last = sheet.getLastRow();
  if (last < 2) return -1;
  const ids = sheet.getRange(2, 1, last - 1, 1).getValues();
  for (let index = 0; index < ids.length; index += 1) {
    if (String(ids[index][0]) === String(id)) return index + 2;
  }
  return -1;
}

function findTodo(sheet, id) {
  const row = findRow(sheet, id);
  if (row < 0) return null;
  return rowToTodo(sheet.getRange(row, 1, 1, HEADERS.length).getValues()[0]);
}

function createTodo(sheet, input) {
  const now = new Date().toISOString();
  const todo = {
    id: Utilities.getUuid(),
    title: cleanText(input.title),
    content: cleanText(input.content),
    dueDate: formatDate(input.dueDate),
    createdAt: now,
    updatedAt: now,
    startTime: formatTime(input.startTime),
    endTime: formatTime(input.endTime),
  };
  if (!todo.title || !todo.dueDate) throw new Error("invalid_todo");
  sheet.appendRow([
    todo.id,
    asCellText(todo.title),
    asCellText(todo.content),
    todo.dueDate,
    todo.createdAt,
    todo.updatedAt,
    todo.startTime,
    todo.endTime,
  ]);
  return todo;
}

function updateTodo(sheet, input) {
  const row = findRow(sheet, input.id);
  if (row < 0) return null;
  const current = rowToTodo(sheet.getRange(row, 1, 1, HEADERS.length).getValues()[0]);
  const todo = {
    id: current.id,
    title: cleanText(input.title),
    content: cleanText(input.content),
    dueDate: formatDate(input.dueDate),
    createdAt: current.createdAt,
    updatedAt: new Date().toISOString(),
    startTime: formatTime(input.startTime),
    endTime: formatTime(input.endTime),
  };
  if (!todo.title || !todo.dueDate) throw new Error("invalid_todo");
  sheet.getRange(row, 1, 1, HEADERS.length).setValues([
    [
      todo.id,
      asCellText(todo.title),
      asCellText(todo.content),
      todo.dueDate,
      todo.createdAt,
      todo.updatedAt,
      todo.startTime,
      todo.endTime,
    ],
  ]);
  return todo;
}

function deleteTodo(sheet, id) {
  const row = findRow(sheet, id);
  if (row < 0) return false;
  sheet.deleteRow(row);
  return true;
}

function cleanText(value) {
  return String(value || "").trim();
}

function asCellText(value) {
  if (/^[=+@]/.test(value)) return `'${value}`;
  return value;
}
