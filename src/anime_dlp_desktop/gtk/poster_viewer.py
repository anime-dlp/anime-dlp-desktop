"""Полноэкранный просмотрщик постера с копированием изображения в буфер обмена."""

from __future__ import annotations

from gi.repository import Adw, Gdk, Gtk


def copy_texture_to_clipboard(widget: Gtk.Widget, texture: Gdk.Texture) -> bool:
    """Копирует Gdk.Texture в системный буфер обмена (macOS, Windows, Linux).

    На macOS GdkMacosClipboard не сериализует GdkMemoryTexture в нативные типы
    NSPasteboard при вызове clipboard.set(texture), поэтому отдаём union из
    image/png байтов и самого Gdk.Texture — работает на всех трёх платформах.
    """
    display = widget.get_display() or Gdk.Display.get_default()
    if display is None:
        return False
    clipboard = display.get_clipboard()
    png_bytes = texture.save_to_png_bytes()
    provider = Gdk.ContentProvider.new_union(
        [
            Gdk.ContentProvider.new_for_bytes("image/png", png_bytes),
            Gdk.ContentProvider.new_for_value(texture),
        ]
    )
    clipboard.set_content(provider)
    return True


class PosterViewerPage(Adw.NavigationPage):
    """Полноэкранный просмотр постера с кнопкой копирования и выходом по Esc / клику."""

    def __init__(self, window, texture: Gdk.Texture, title: str = "Постер"):
        super().__init__(title=title)
        self.window = window
        self.texture = texture
        self._was_fullscreen = False
        self._entered_fullscreen = False
        self._closed = False

        overlay = Gtk.Overlay(hexpand=True, vexpand=True)
        overlay.add_css_class("poster-viewer-bg")

        picture_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            hexpand=True,
            vexpand=True,
        )
        self.picture = Gtk.Picture(
            paintable=texture,
            content_fit=Gtk.ContentFit.CONTAIN,
            can_shrink=True,
            hexpand=True,
            vexpand=True,
            margin_top=24,
            margin_bottom=24,
            margin_start=24,
            margin_end=24,
        )
        picture_box.append(self.picture)

        # Клик по области просмотра закрывает просмотрщик.
        bg_click = Gtk.GestureClick(button=Gdk.BUTTON_PRIMARY)
        bg_click.connect("released", self._on_background_clicked)
        picture_box.add_controller(bg_click)

        overlay.set_child(picture_box)

        controls = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8,
            halign=Gtk.Align.END,
            valign=Gtk.Align.START,
            margin_top=16,
            margin_end=16,
            css_classes=["osd", "poster-viewer-bar"],
        )

        self.copy_button = Gtk.Button(
            tooltip_text="Скопировать изображение (Ctrl+C)",
            css_classes=["flat"],
        )
        copy_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        copy_box.append(Gtk.Image.new_from_icon_name("edit-copy-symbolic"))
        copy_box.append(Gtk.Label(label="Копировать"))
        self.copy_button.set_child(copy_box)
        self.copy_button.connect("clicked", lambda *_: self.copy_image())

        self.close_button = Gtk.Button(
            icon_name="window-close-symbolic",
            tooltip_text="Закрыть (Esc)",
            css_classes=["flat", "circular"],
        )
        self.close_button.connect("clicked", lambda *_: self.close())

        controls.append(self.copy_button)
        controls.append(self.close_button)
        overlay.add_overlay(controls)

        key_controller = Gtk.EventControllerKey()
        key_controller.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_controller)

        self.set_child(overlay)
        self.connect("showing", self._on_showing)
        self.connect("hiding", self._on_hiding)

    def _on_showing(self, *_args):
        self._closed = False
        self._was_fullscreen = bool(self.window.is_fullscreen())
        if not self._was_fullscreen:
            self.window.fullscreen()
            self._entered_fullscreen = True

    def _on_hiding(self, *_args):
        self._restore_fullscreen()

    def _restore_fullscreen(self):
        if self._entered_fullscreen:
            self._entered_fullscreen = False
            if not self._was_fullscreen and self.window.is_fullscreen():
                self.window.unfullscreen()

    def _on_background_clicked(self, _gesture, n_press: int, _x: float, _y: float):
        if n_press == 1:
            self.close()

    def _on_key_pressed(self, _controller, keyval: int, _keycode: int, state: Gdk.ModifierType) -> bool:
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        modifiers = Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.META_MASK | Gdk.ModifierType.SUPER_MASK
        if (state & modifiers) and keyval in (Gdk.KEY_c, Gdk.KEY_C, Gdk.KEY_Cyrillic_es, Gdk.KEY_Cyrillic_ES):
            self.copy_image()
            return True
        return False

    def copy_image(self) -> None:
        if copy_texture_to_clipboard(self, self.texture):
            self.window.show_toast("Изображение скопировано")
        else:
            self.window.show_toast("Не удалось получить доступ к буферу обмена")

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._restore_fullscreen()
        self.window.pop_page()
