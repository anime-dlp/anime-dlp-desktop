"""Общие действия над тайтлом: воспроизведение, скачивание, ссылка Shikimori,
избранное и контекстное меню ПКМ для карточек и строк поиска."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from gi.repository import Gdk, Gio, GLib, Gtk

from anime_dlp.core import favorites, prefetch, translations as translations_storage, watch_history
from anime_dlp.core.playback import episode_range


def get_shikimori_url(item: dict) -> str | None:
    """Возвращает ссылку на страницу аниме на Shikimori (или None, если данных нет)."""
    shiki_url = (item.get("material_data") or {}).get("shikimori_url")
    if shiki_url:
        return shiki_url
    sid = item.get("shikimori_id")
    if not sid:
        return None
    shiki_sid = str(sid).strip()
    shiki_sid = shiki_sid if shiki_sid.startswith("z") else f"z{shiki_sid}"
    return f"https://shikimori.one/animes/{shiki_sid}"


def pick_preferred_translation(translations: list[dict], shikimori_id: str | None) -> dict | None:
    """Возвращает сохранённую/последнюю выбранную озвучку или первую стандартную."""
    if not translations:
        return None
    idx = translations_storage.find_matching_translation_index(translations, shikimori_id)
    if idx is not None and idx < len(translations):
        return translations[idx]
    return translations[0]


def next_play_episode(
    shikimori_id: str | None, series_count: int | None, translation: dict | None
) -> int:
    """Следующая непросмотренная серия (или 0 для фильма, или первая при полном просмотре)."""
    if not series_count:
        return 0
    first = 1
    last = series_count
    if translation:
        first, last = translation.get("series_range") or (first, last)
    first = max(1, int(first))
    last = min(int(last), series_count)
    watched = watch_history.watched_episodes(shikimori_id)
    for ep in range(first, last + 1):
        if ep not in watched:
            return ep
    return first


def copy_text_to_clipboard(widget: Gtk.Widget, text: str) -> bool:
    """Копирует строку в системный буфер обмена."""
    display = widget.get_display() or Gdk.Display.get_default()
    if display is None:
        return False
    display.get_clipboard().set(text)
    return True


def start_download(window, item: dict, translation: dict, eps_to_download: list[int]) -> None:
    """Запускает скачивание указанных серий (с учётом настройки ask_download_folder)."""
    from anime_dlp.core import settings as app_settings

    ask = app_settings.get_setting("ask_download_folder", True)
    if not ask:
        _push_download_page(window, item, translation, eps_to_download, window.download_dir)
        return

    dialog = Gtk.FileDialog(title="Выберите папку для скачивания")
    dialog.set_initial_folder(Gio.File.new_for_path(str(window.download_dir)))
    dialog.select_folder(window, None, _on_folder_chosen, (window, item, translation, eps_to_download))


def _on_folder_chosen(dialog, result, user_data):
    window, item, translation, eps_to_download = user_data
    try:
        gfile = dialog.select_folder_finish(result)
    except GLib.Error:
        return
    if gfile is None:
        return
    _push_download_page(window, item, translation, eps_to_download, Path(gfile.get_path()))


def _push_download_page(
    window, item: dict, translation: dict, eps_to_download: list[int], download_dir: Path
) -> None:
    from anime_dlp_desktop.gtk.download_page import DownloadPage

    window.push_page(
        DownloadPage(
            window=window,
            item=item,
            translation_id=translation["id"],
            eps_to_download=eps_to_download,
            download_dir=download_dir,
        )
    )


def _fetch_info_async(window, shikimori_id: str, on_ready: Callable[[dict], None]) -> None:
    def worker():
        try:
            info = prefetch.get_or_fetch(shikimori_id)
            error = None
        except Exception as exc:
            info = None
            error = str(exc) or type(exc).__name__

        def deliver():
            if error or not info:
                window.show_toast(f"Ошибка получения информации: {error or 'нет данных'}")
                return GLib.SOURCE_REMOVE
            if not info.get("translations"):
                window.show_toast("Нет доступных озвучек")
                return GLib.SOURCE_REMOVE
            on_ready(info)
            return GLib.SOURCE_REMOVE

        GLib.idle_add(deliver)

    threading.Thread(target=worker, daemon=True).start()


def watch_item(window, item: dict) -> None:
    """Открывает плеер для тайтла с сохранённой позиции (или с начала) и подходящей озвучкой."""
    sid = item.get("shikimori_id")
    if not sid:
        window.show_toast("У этого аниме нет shikimori_id, воспроизведение невозможно")
        return

    try:
        from anime_dlp_desktop.gtk.player_page import PlayerPage, player_unavailable_reason
    except (ImportError, ValueError) as exc:
        window.show_toast(f"Плеер недоступен: {exc}")
        return

    reason = player_unavailable_reason()
    if reason:
        window.show_toast(reason)
        return

    def on_info(info: dict):
        series_count = info.get("series_count")
        watch_history.set_series_count(sid, series_count)
        translation = pick_preferred_translation(info["translations"], sid)
        if translation is None:
            window.show_toast("Нет доступных озвучек")
            return
        episode = next_play_episode(sid, series_count, translation)
        window.push_page(
            PlayerPage(
                window=window,
                item=item,
                translation=translation,
                series_count=series_count,
                episode=episode,
            )
        )

    _fetch_info_async(window, sid, on_info)


def download_all_item(window, item: dict) -> None:
    """Скачивает сразу все серии тайтла с последней/стандартной озвучкой."""
    sid = item.get("shikimori_id")
    if not sid:
        window.show_toast("У этого аниме нет shikimori_id, скачивание невозможно")
        return

    def on_info(info: dict):
        series_count = info.get("series_count")
        watch_history.set_series_count(sid, series_count)
        translation = pick_preferred_translation(info["translations"], sid)
        if translation is None:
            window.show_toast("Нет доступных озвучек")
            return
        eps_to_download = episode_range(series_count, translation)
        start_download(window, item, translation, eps_to_download)

    _fetch_info_async(window, sid, on_info)


def copy_shikimori_link(widget: Gtk.Widget, window, item: dict) -> None:
    url = get_shikimori_url(item)
    if not url:
        window.show_toast("Ссылка Shikimori недоступна")
        return
    if copy_text_to_clipboard(widget, url):
        window.show_toast("Ссылка Shikimori скопирована")
    else:
        window.show_toast("Не удалось получить доступ к буферу обмена")


def toggle_favorite_item(
    window, item: dict, on_toggled: Callable[[bool], None] | None = None
) -> None:
    if not item.get("shikimori_id"):
        window.show_toast("У этого аниме нет shikimori_id")
        return
    is_fav = favorites.toggle(item)
    window.show_toast("Добавлено в избранное" if is_fav else "Удалено из избранного")
    if on_toggled is not None:
        on_toggled(is_fav)


def _resolve_window(widget: Gtk.Widget, window):
    if window is not None:
        return window
    return widget.get_root()


def _show_context_menu(
    widget: Gtk.Widget,
    window,
    item: dict,
    x: float,
    y: float,
    on_favorite_toggled: Callable[[bool], None] | None = None,
) -> Gtk.PopoverMenu:
    resolved_window = _resolve_window(widget, window)
    sid = item.get("shikimori_id")
    has_sid = bool(sid)
    has_shiki_url = bool(get_shikimori_url(item))
    is_fav = favorites.is_favorite(sid) if has_sid else False

    action_group = Gio.SimpleActionGroup()

    def add_action(name: str, enabled: bool, callback):
        action = Gio.SimpleAction.new(name, None)
        action.set_enabled(enabled)
        action.connect("activate", lambda *_args: callback())
        action_group.add_action(action)

    add_action("watch", has_sid, lambda: watch_item(resolved_window, item))
    add_action("download", has_sid, lambda: download_all_item(resolved_window, item))
    add_action(
        "copy-shikimori",
        has_shiki_url,
        lambda: copy_shikimori_link(widget, resolved_window, item),
    )
    add_action(
        "favorite",
        has_sid,
        lambda: toggle_favorite_item(resolved_window, item, on_toggled=on_favorite_toggled),
    )

    widget.insert_action_group("ctx", action_group)

    menu = Gio.Menu()
    playback_section = Gio.Menu()
    playback_section.append("Смотреть", "ctx.watch")
    playback_section.append("Скачать", "ctx.download")
    menu.append_section(None, playback_section)

    extra_section = Gio.Menu()
    extra_section.append("Скопировать ссылку Shikimori", "ctx.copy-shikimori")
    extra_section.append(
        "Убрать из избранного" if is_fav else "Добавить в избранное",
        "ctx.favorite",
    )
    menu.append_section(None, extra_section)

    popover = Gtk.PopoverMenu.new_from_model(menu)
    popover.set_parent(widget)
    popover.set_has_arrow(False)
    rect = Gdk.Rectangle()
    rect.x = int(x)
    rect.y = int(y)
    rect.width = 1
    rect.height = 1
    popover.set_pointing_to(rect)

    def cleanup():
        if popover.get_parent() is widget:
            popover.unparent()
        widget.insert_action_group("ctx", None)
        return GLib.SOURCE_REMOVE

    popover.connect("closed", lambda *_: GLib.idle_add(cleanup))
    popover.popup()
    return popover


def attach_anime_context_menu(
    widget: Gtk.Widget,
    window,
    get_item: Callable[[], dict | None],
    on_favorite_toggled: Callable[[bool], None] | None = None,
) -> Gtk.GestureClick:
    """Подключает контекстное меню ПКМ (и Ctrl+Click на macOS) к виджету тайтла."""
    gesture = Gtk.GestureClick(button=0)

    def on_pressed(gest: Gtk.GestureClick, _n_press: int, x: float, y: float):
        item = get_item()
        if item is None:
            return
        button = gest.get_current_button()
        event = gest.get_current_event()
        is_context = button == Gdk.BUTTON_SECONDARY or (
            event is not None and event.triggers_context_menu()
        )
        if not is_context:
            return
        gest.set_state(Gtk.EventSequenceState.CLAIMED)
        _show_context_menu(
            widget=widget,
            window=window,
            item=item,
            x=x,
            y=y,
            on_favorite_toggled=on_favorite_toggled,
        )

    gesture.connect("pressed", on_pressed)
    widget.add_controller(gesture)
    return gesture
