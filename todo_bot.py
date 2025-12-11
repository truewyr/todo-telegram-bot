#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import telebot
from telebot import types
import os
import shutil
from datetime import datetime
import threading

TOKEN = "8516828259:AAFWOJdMm3mhR4h4KXVdlovIf5QVVwjabS4"
DATA_FILE = "/home/user1/tasks.txt"
BACKUP_DIR = "/home/user1/todo_backups"
LOCK = threading.Lock()

bot = telebot.TeleBot(TOKEN, parse_mode=None)


# --------------------------------------------------
# Utility
# --------------------------------------------------

def ensure_paths():
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    os.makedirs(BACKUP_DIR, exist_ok=True)
    if not os.path.exists(DATA_FILE):
        open(DATA_FILE, "w", encoding="utf-8").close()


def read_tasks():
    ensure_paths()
    tasks = []
    with LOCK:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split("|", 3)
                while len(parts) < 4:
                    parts.append("")
                tid, desc, prio, status = parts
                try:
                    tid = int(tid)
                except:
                    continue
                tasks.append({"id": tid, "desc": desc, "prio": prio, "status": status})
    return tasks


def backup():
    ensure_paths()
    try:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(DATA_FILE, f"{BACKUP_DIR}/tasks_{ts}.bak")
    except:
        pass


def write_tasks(tasks):
    ensure_paths()
    backup()
    with LOCK:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            i = 1
            for t in tasks:
                f.write(f"{i}|{t['desc']}|{t['prio']}|{t['status']}\n")
                i += 1


def append_task(desc, prio="средний", status="новая"):
    tasks = read_tasks()
    new_id = 1 if not tasks else tasks[-1]["id"] + 1
    backup()
    with LOCK:
        with open(DATA_FILE, "a", encoding="utf-8") as f:
            f.write(f"{new_id}|{desc}|{prio}|{status}\n")
    return new_id


def delete_task(tid):
    tasks = read_tasks()
    new = [t for t in tasks if t["id"] != tid]
    if len(new) == len(tasks):
        return False
    write_tasks(new)
    return True


def edit_task(tid, desc=None, prio=None, status=None):
    tasks = read_tasks()
    found = False
    for t in tasks:
        if t["id"] == tid:
            if desc is not None:
                t["desc"] = desc
            if prio is not None:
                t["prio"] = prio
            if status is not None:
                t["status"] = status
            found = True
            break
    if found:
        write_tasks(tasks)
    return found


# --------------------------------------------------
# Formatting (NO MARKDOWN!)
# --------------------------------------------------

def task_short(t):
    return f"{t['id']}. {t['desc']} ({t['prio']}, {t['status']})"


def task_long(t):
    return (f"ID: {t['id']}\n"
            f"Задача: {t['desc']}\n"
            f"Приоритет: {t['prio']}\n"
            f"Статус: {t['status']}")


def task_kb(tid):
    kb = types.InlineKeyboardMarkup()
    kb.row(
        types.InlineKeyboardButton("✔ Выполнено", callback_data=f"done:{tid}"),
        types.InlineKeyboardButton("✏ Редактировать", callback_data=f"edit:{tid}")
    )
    kb.row(types.InlineKeyboardButton("🗑 Удалить", callback_data=f"del:{tid}"))
    return kb


# --------------------------------------------------
# Commands
# --------------------------------------------------

@bot.message_handler(commands=["start", "help"])
def cmd_start(m):
    bot.reply_to(m,
    "Команды:\n"
    "/add текст | приоритет\n"
    "/list\n"
    "/delete id\n"
    "/edit id | новый текст\n"
    "/setstatus id | статус\n"
    "/search текст\n"
    "/filter status новая\n"
    "/stats\n"
    "Просто отправь текст — он станет задачей."
    )


@bot.message_handler(commands=["add"])
def cmd_add(m):
    payload = m.text.partition(" ")[2].strip()
    if not payload:
        bot.reply_to(m, "Использование: /add описание | приоритет")
        return
    if "|" in payload:
        desc, _, pr = payload.partition("|")
        desc = desc.strip()
        pr = pr.strip()
    else:
        desc = payload
        pr = "средний"
    new_id = append_task(desc, pr)
    bot.send_message(m.chat.id, f"Добавлена задача:\n{task_long({'id':new_id,'desc':desc,'prio':pr,'status':'новая'})}",
                     reply_markup=task_kb(new_id))


@bot.message_handler(commands=["list"])
def cmd_list(m):
    tasks = read_tasks()
    if not tasks:
        bot.reply_to(m, "Список пуст.")
        return
    text = "\n".join(task_short(t) for t in tasks)
    bot.reply_to(m, text)


@bot.message_handler(commands=["delete"])
def cmd_delete(m):
    parts = m.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        bot.reply_to(m, "Использование: /delete ID")
        return
    tid = int(parts[1])
    ok = delete_task(tid)
    bot.reply_to(m, "Удалено." if ok else "Задача не найдена.")


@bot.message_handler(commands=["edit"])
def cmd_edit(m):
    payload = m.text.partition(" ")[2].strip()
    if "|" not in payload:
        bot.reply_to(m, "Формат: /edit ID | новый текст")
        return
    id_part, _, new_text = payload.partition("|")
    id_part = id_part.strip()
    new_text = new_text.strip()
    if not id_part.isdigit():
        bot.reply_to(m, "ID должен быть числом.")
        return
    tid = int(id_part)
    ok = edit_task(tid, desc=new_text)
    bot.reply_to(m, "Обновлено." if ok else "Не найдено.")


@bot.message_handler(commands=["setstatus"])
def cmd_setstatus(m):
    payload = m.text.partition(" ")[2].strip()
    if "|" not in payload:
        bot.reply_to(m, "Формат: /setstatus ID | статус")
        return
    id_part, _, st = payload.partition("|")
    id_part = id_part.strip()
    st = st.strip()
    if not id_part.isdigit():
        bot.reply_to(m, "ID должен быть числом.")
        return
    tid = int(id_part)
    ok = edit_task(tid, status=st)
    bot.reply_to(m, "Статус обновлен." if ok else "Не найдено.")


@bot.message_handler(commands=["search"])
def cmd_search(m):
    q = m.text.partition(" ")[2].strip().lower()
    if not q:
        bot.reply_to(m, "Использование: /search текст")
        return
    tasks = read_tasks()
    found = [t for t in tasks if q in t["desc"].lower() or q == str(t["id"])]
    if not found:
        bot.reply_to(m, "Ничего не найдено.")
        return
    bot.reply_to(m, "\n".join(task_short(t) for t in found))


@bot.message_handler(commands=["filter"])
def cmd_filter(m):
    payload = m.text.partition(" ")[2].strip()
    if " " not in payload:
        bot.reply_to(m, "Пример: /filter status новая")
        return
    key, _, val = payload.partition(" ")
    key = key.lower().strip()
    val = val.lower().strip()

    tasks = read_tasks()

    if key == "status":
        res = [t for t in tasks if t["status"].lower() == val]
    elif key == "prio":
        res = [t for t in tasks if t["prio"].lower() == val]
    else:
        bot.reply_to(m, "Ключ: status или prio")
        return

    if not res:
        bot.reply_to(m, "Пусто.")
        return

    bot.reply_to(m, "\n".join(task_short(t) for t in res))


@bot.message_handler(commands=["stats"])
def cmd_stats(m):
    tasks = read_tasks()
    total = len(tasks)
    done = sum(1 for t in tasks if t["status"].startswith("вып"))
    new = sum(1 for t in tasks if t["status"].startswith("нов"))
    bot.reply_to(m, f"Всего: {total}\nНовые: {new}\nВыполнено: {done}")


# --------------------------------------------------
# Quick Add
# --------------------------------------------------

@bot.message_handler(func=lambda message: not message.text.startswith("/"))
def quick_add(message):
    text = message.text.strip()
    if not text:
        bot.reply_to(message, "Пусто.")
        return
    new_id = append_task(text)
    bot.send_message(message.chat.id,
                     f"Добавлено:\n{task_long({'id':new_id,'desc':text,'prio':'средний','status':'новая'})}",
                     reply_markup=task_kb(new_id))


# --------------------------------------------------
# Inline buttons
# --------------------------------------------------

@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    try:
        action, sid = call.data.split(":", 1)
        tid = int(sid)
    except:
        bot.answer_callback_query(call.id, "Ошибка ID")
        return

    if action == "done":
        ok = edit_task(tid, status="выполнена")
        bot.answer_callback_query(call.id, "Готово" if ok else "Нет задачи")
        if ok:
            t = next((x for x in read_tasks() if x["id"] == tid), None)
            if t:
                bot.edit_message_text(task_long(t),
                                      call.message.chat.id,
                                      call.message.message_id)

    elif action == "del":
        ok = delete_task(tid)
        bot.answer_callback_query(call.id, "Удалено" if ok else "Не найдено")
        if ok:
            bot.edit_message_text(f"Удалено ID {tid}",
                                  call.message.chat.id,
                                  call.message.message_id)

    elif action == "edit":
        bot.answer_callback_query(call.id, "Отправь новый текст")
        msg = bot.send_message(call.message.chat.id,
                               f"Новый текст для ID {tid}:")
        bot.register_next_step_handler(msg, lambda m: finish_edit_text(m, tid))


def finish_edit_text(m, tid):
    new_text = m.text.strip()
    ok = edit_task(tid, desc=new_text)
    bot.reply_to(m, "Обновлено." if ok else "Не найдено.")


# --------------------------------------------------

def main():
    ensure_paths()
    print("Bot started")
    bot.infinity_polling()


if __name__ == "__main__":
    main()
