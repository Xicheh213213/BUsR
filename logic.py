import os
import shutil
from datetime import datetime


def load_directory(src):
    """Возвращает отсортированный список имён (папки первыми), или поднимает PermissionError."""
    entries = os.listdir(src)
    return sorted(entries, key=lambda x: (not os.path.isdir(os.path.join(src, x)), x.lower()))


def get_missing_items(backup_dir, target_dir):
    """Возвращает имена элементов из backup_dir, которых нет в target_dir."""
    entries = load_directory(backup_dir)
    return [name for name in entries if not os.path.exists(os.path.join(target_dir, name))]


def run_restore(backup_dir, target_dir, selected, on_item, on_progress, on_done):
    """
    Копирует selected элементы из backup_dir в target_dir.
    Элементы уже отфильтрованы: в target_dir их нет.

    Колбэки:
      on_item(text, tag)            — строка в лог
      on_progress(value, total)     — обновление прогресс-бара
      on_done(copied, errors, elapsed) — финальная статистика
    """
    copied = 0
    errors = 0
    start = datetime.now()

    on_item(f"Backup-папка:     {backup_dir}", "info")
    on_item(f"Папка назначения: {target_dir}", "info")
    on_item("─" * 50, "dim")
    on_progress(0, len(selected))

    for i, item in enumerate(selected):
        s_path = os.path.join(backup_dir, item)
        d_path = os.path.join(target_dir, item)
        try:
            if os.path.isdir(s_path):
                on_item(f"📁  {item}", "")
                shutil.copytree(s_path, d_path)
            else:
                on_item(f"📄  {item}", "")
                shutil.copy2(s_path, d_path)
            copied += 1
        except Exception as e:
            on_item(f"❌  {item}: {e}", "err")
            errors += 1
        on_progress(i + 1, len(selected))

    elapsed = (datetime.now() - start).total_seconds()
    on_item("─" * 50, "dim")
    on_item(f"✅ Восстановлено: {copied}  |  Ошибок: {errors}", "ok")
    on_done(copied, errors, elapsed)


def run_copy(src, dst, selected, on_item, on_progress, on_done):
    """
    Копирует selected элементы из src в timestamped-подпапку dst.

    Колбэки:
      on_item(text, tag)            — строка в лог
      on_progress(value, total)     — обновление прогресс-бара
      on_done(copied, errors, elapsed) — финальная статистика
    """
    copied = 0
    errors = 0
    start = datetime.now()

    dest_dir = os.path.join(dst, start.strftime("%Y-%m-%d_%H-%M"))

    on_item(f"Исходная папка:   {src}", "info")
    on_item(f"Папка назначения: {dest_dir}", "info")
    on_item("─" * 50, "dim")

    items = selected or os.listdir(src)
    on_progress(0, len(items))
    os.makedirs(dest_dir, exist_ok=True)

    for i, item in enumerate(items):
        s_path = os.path.join(src, item)
        d_path = os.path.join(dest_dir, item)
        try:
            if os.path.isdir(s_path):
                on_item(f"📁  {item}", "")
                shutil.copytree(s_path, d_path, dirs_exist_ok=True)
            else:
                on_item(f"📄  {item}", "")
                shutil.copy2(s_path, d_path)
            copied += 1
        except Exception as e:
            on_item(f"❌  {item}: {e}", "err")
            errors += 1
        on_progress(i + 1, len(items))

    elapsed = (datetime.now() - start).total_seconds()
    on_item("─" * 50, "dim")
    on_item(f"✅ Готово!  Скопировано: {copied}  |  Ошибок: {errors}", "ok")
    on_item(f"📍 Результат: {dest_dir}", "info")

    on_done(copied, errors, elapsed)
