import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

from anime_dlp.core import favorites, settings as app_settings, translations, watch_history
from anime_dlp_desktop.gtk import anime_actions
from anime_dlp_desktop.gtk.catalog_tab import CatalogTab
from anime_dlp_desktop.gtk.cover_card import CoverCard
from anime_dlp_desktop.gtk.details_page import DetailsPage
from anime_dlp_desktop.gtk.poster_viewer import PosterViewerPage, copy_texture_to_clipboard
from anime_dlp_desktop.gtk.search_tab import SearchTab


def _pump_main_loop(iterations: int = 30) -> None:
    ctx = GLib.MainContext.default()
    for _ in range(iterations):
        ctx.iteration(False)


def _make_test_texture() -> Gdk.Texture:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGBA", (32, 48), (120, 60, 200, 255)).save(buf, format="PNG")
    return Gdk.Texture.new_from_bytes(GLib.Bytes.new(buf.getvalue()))


class PosterViewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not Adw.is_initialized():
            Adw.init()

    @patch("anime_dlp_desktop.gtk.details_page.fetch_image_cached")
    @patch("anime_dlp_desktop.gtk.details_page.prefetch.get_or_fetch")
    def test_clicking_poster_opens_fullscreen_viewer_and_copies_image(
        self, mock_prefetch, mock_fetch_image
    ):
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGBA", (20, 30), (255, 0, 0, 255)).save(buf, format="PNG")
        png_bytes = buf.getvalue()

        window = MagicMock()
        window.is_fullscreen.return_value = False
        page = DetailsPage(window=window, item={"shikimori_id": "5114", "title": "FMA"})
        page._on_poster_loaded(png_bytes)

        self.assertTrue(page.poster_picture.get_visible())
        page._on_poster_clicked(None, 1, 10.0, 10.0)

        window.push_page.assert_called_once()
        viewer = window.push_page.call_args[0][0]
        self.assertIsInstance(viewer, PosterViewerPage)

        # Эмулируем показ страницы — должно включиться полноэкранное окно.
        viewer._on_showing()
        window.fullscreen.assert_called_once()
        window.is_fullscreen.return_value = True

        # Копирование изображения в буфер обмена
        with patch("anime_dlp_desktop.gtk.poster_viewer.copy_texture_to_clipboard", return_value=True) as mock_copy:
            viewer.copy_image()
            mock_copy.assert_called_once_with(viewer, viewer.texture)
            window.show_toast.assert_called_with("Изображение скопировано")

        # Выход по Esc снимает fullscreen и закрывает страницу
        handled = viewer._on_key_pressed(None, Gdk.KEY_Escape, 0, Gdk.ModifierType(0))
        self.assertTrue(handled)
        window.unfullscreen.assert_called_once()
        window.pop_page.assert_called_once()

    def test_copy_texture_to_clipboard_provides_png_and_texture(self):
        tex = _make_test_texture()
        widget = Gtk.Box()
        mock_clipboard = MagicMock()
        mock_display = MagicMock()
        mock_display.get_clipboard.return_value = mock_clipboard

        with patch.object(Gtk.Widget, "get_display", return_value=mock_display):
            ok = copy_texture_to_clipboard(widget, tex)

        self.assertTrue(ok)
        mock_clipboard.set_content.assert_called_once()
        provider = mock_clipboard.set_content.call_args[0][0]
        self.assertIsInstance(provider, Gdk.ContentProvider)
        formats = provider.ref_formats()
        self.assertTrue(formats.contain_mime_type("image/png"))


class AnimeContextMenuAndActionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not Adw.is_initialized():
            Adw.init()

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name)
        self.cache_dir = self.data_dir / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self.patches = [
            patch("anime_dlp.core.settings.DATA_DIR", self.data_dir),
            patch("anime_dlp.core.translations.DATA_DIR", self.data_dir),
            patch("anime_dlp.core.favorites.DATA_DIR", self.data_dir),
            patch("anime_dlp.core.watch_history.CACHE_DIR", self.cache_dir),
        ]
        for p in self.patches:
            p.start()
        self.addCleanup(self._stop_patches)
        self.addCleanup(self.temp_dir.cleanup)

        app_settings._settings_data = None
        translations._data = None
        favorites._items = None
        watch_history._data = None

        self.window = MagicMock()
        self.window.download_dir = self.data_dir / "downloads"

    def _stop_patches(self):
        for p in reversed(self.patches):
            p.stop()

    def test_pick_preferred_translation_uses_saved_then_last_then_default(self):
        tr_list = [
            {"id": "10", "type": "Озвучка", "name": "Default Studio", "series_range": [1, 12]},
            {"id": "20", "type": "Озвучка", "name": "AniLibria.TV", "series_range": [1, 12]},
        ]
        # Нет сохранённых -> стандартная (первая)
        self.assertEqual(anime_actions.pick_preferred_translation(tr_list, "sid_1")["id"], "10")

        # Последняя выбранная для другого аниме подходит по названию/id
        translations.save_selected_translation("other_sid", tr_list[1])
        self.assertEqual(anime_actions.pick_preferred_translation(tr_list, "sid_1")["id"], "20")

    def test_watch_item_resumes_from_next_unwatched_episode(self):
        item = {"shikimori_id": "sid_watch", "title": "Watch Test"}
        tr_list = [
            {"id": "10", "type": "Озвучка", "name": "Studio A", "series_range": [1, 12]},
            {"id": "20", "type": "Озвучка", "name": "Studio B", "series_range": [1, 12]},
        ]
        translations.save_selected_translation("sid_watch", tr_list[1])
        watch_history.mark_watched("sid_watch", episode=1, series_count=12)
        watch_history.mark_watched("sid_watch", episode=2, series_count=12)

        with (
            patch(
                "anime_dlp_desktop.gtk.anime_actions.prefetch.get_or_fetch",
                return_value={"series_count": 12, "translations": tr_list},
            ),
            patch("anime_dlp_desktop.gtk.player_page.player_unavailable_reason", return_value=None),
            patch("anime_dlp_desktop.gtk.player_page.PlayerPage") as mock_player_cls,
        ):
            anime_actions.watch_item(self.window, item)
            _pump_main_loop()

        mock_player_cls.assert_called_once()
        kwargs = mock_player_cls.call_args.kwargs
        self.assertEqual(kwargs["translation"]["id"], "20")
        self.assertEqual(kwargs["episode"], 3)
        self.window.push_page.assert_called_once()

    def test_download_all_item_queues_all_episodes_with_preferred_translation(self):
        app_settings.set_setting("ask_download_folder", False)
        item = {"shikimori_id": "sid_dl", "title": "Download Test"}
        tr_list = [
            {"id": "10", "type": "Озвучка", "name": "Default", "series_range": [1, 4]},
            {"id": "20", "type": "Субтитры", "name": "Subs", "series_range": [1, 3]},
        ]
        translations.save_selected_translation("other", tr_list[1])

        with (
            patch(
                "anime_dlp_desktop.gtk.anime_actions.prefetch.get_or_fetch",
                return_value={"series_count": 4, "translations": tr_list},
            ),
            patch("anime_dlp_desktop.gtk.download_page.DownloadPage") as mock_dl_cls,
        ):
            anime_actions.download_all_item(self.window, item)
            _pump_main_loop()

        mock_dl_cls.assert_called_once()
        kwargs = mock_dl_cls.call_args.kwargs
        self.assertEqual(kwargs["translation_id"], "20")
        self.assertEqual(kwargs["eps_to_download"], [1, 2, 3])
        self.window.push_page.assert_called_once()

    def test_copy_shikimori_link_and_toggle_favorite(self):
        item = {"shikimori_id": "5114", "title": "FMA"}
        widget = Gtk.Box()
        mock_clipboard = MagicMock()
        mock_display = MagicMock()
        mock_display.get_clipboard.return_value = mock_clipboard

        with patch.object(Gtk.Widget, "get_display", return_value=mock_display):
            anime_actions.copy_shikimori_link(widget, self.window, item)

        mock_clipboard.set.assert_called_once_with("https://shikimori.one/animes/z5114")
        self.window.show_toast.assert_called_with("Ссылка Shikimori скопирована")

        anime_actions.toggle_favorite_item(self.window, item)
        self.assertTrue(favorites.is_favorite("5114"))
        self.window.show_toast.assert_called_with("Добавлено в избранное")

        anime_actions.toggle_favorite_item(self.window, item)
        self.assertFalse(favorites.is_favorite("5114"))
        self.window.show_toast.assert_called_with("Удалено из избранного")

    def test_context_menu_populates_all_four_actions_on_card_and_search_row(self):
        item = {"shikimori_id": "5114", "title": "FMA"}
        real_win = Gtk.Window()
        with patch("anime_dlp_desktop.gtk.cover_card.CoverCard._start_poster_load"):
            card = CoverCard(item, on_click=lambda *_: None, window=self.window)
        real_win.set_child(card)
        real_win.present()
        _pump_main_loop()

        popover = anime_actions._show_context_menu(card, self.window, item, 10, 10)
        menu_model = popover.get_menu_model()
        labels = []
        for s in range(menu_model.get_n_items()):
            section = menu_model.get_item_link(s, "section")
            for i in range(section.get_n_items()):
                labels.append(section.get_item_attribute_value(i, "label").get_string())

        self.assertEqual(
            labels,
            ["Смотреть", "Скачать", "Скопировать ссылку Shikimori", "Добавить в избранное"],
        )
        popover.popdown()
        _pump_main_loop()
        real_win.destroy()
        _pump_main_loop()

        # Проверяем на SearchTab: после загрузки результатов каждая строка имеет GestureClick для ПКМ
        with patch("anime_dlp_desktop.gtk.search_tab.prefetch.prefetch"):
            search_tab = SearchTab(window=self.window)
            search_tab.search_entry.set_text("FMA")
            search_tab._on_search_results("FMA", [item], None)

        row = search_tab.results_listbox.get_row_at_index(0)
        self.assertIsNotNone(row)
        controllers = list(row.observe_controllers())
        self.assertTrue(any(isinstance(c, Gtk.GestureClick) for c in controllers))

        # На CatalogTab у карточек также выставлен window для контекстного меню
        with (
            patch("anime_dlp_desktop.gtk.catalog_tab.CatalogTab._load_page"),
            patch("anime_dlp_desktop.gtk.catalog_tab.prefetch.prefetch"),
            patch("anime_dlp_desktop.gtk.cover_card.CoverCard._start_poster_load"),
        ):
            cat = CatalogTab(window=self.window)
            cat._on_page_loaded([item], None, None, cat._generation)
            flow_child = cat.flow_box.get_first_child()
            self.assertIsNotNone(flow_child)
            self.assertIsInstance(flow_child.get_child(), CoverCard)


if __name__ == "__main__":
    unittest.main()
