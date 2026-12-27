#!/usr/bin/env python3
"""Ver y cambiar los atajos globales de Cutefish.

Habla con el servicio org.cutefish.Shortcuts1 que expone el compositor.
Los cambios se aplican al momento y el servicio los guarda.
"""

import json
import os
import re

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

BUS_NAME = "org.cutefish.Shortcuts1"
OBJECT_PATH = "/org/cutefish/Shortcuts1"
INTERFACE = "org.cutefish.Shortcuts1"

# Bits de modificador que usa el compositor (cutefish::accelerators::Modifier).
SHIFT = 1 << 0
CONTROL = 1 << 1
ALT = 1 << 2
META = 1 << 3  # Super
MODIFIER_LABELS = [(META, "Super"), (CONTROL, "Ctrl"), (ALT, "Alt"), (SHIFT, "Shift")]

# Teclas que solo modifican y no pueden ser un atajo por sí solas.
MODIFIER_KEYVALS = {
    Gdk.KEY_Shift_L, Gdk.KEY_Shift_R, Gdk.KEY_Control_L, Gdk.KEY_Control_R,
    Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_Super_L, Gdk.KEY_Super_R,
    Gdk.KEY_Meta_L, Gdk.KEY_Meta_R, Gdk.KEY_ISO_Level3_Shift, Gdk.KEY_Caps_Lock,
}

# Nombres legibles para las acciones conocidas; las demás se muestran con su identificador.
ACTION_NAMES = {
    "toggle-app-list": "Abrir lista de aplicaciones",
    "lock-screen": "Bloquear pantalla",
    "cycle-forward-mru": "Cambiar a la ventana siguiente",
    "cycle-backward-mru": "Cambiar a la ventana anterior",
    "toggle-maximized": "Maximizar o restaurar ventana",
    "window-minimize": "Minimizar ventana",
    "quit-application": "Salir de la aplicación",
    "hide-application": "Ocultar aplicación",
    "hide-other-applications": "Ocultar otras aplicaciones",
    "toggle-fullscreen": "Pantalla completa",
    "window-cycle-snap-left": "Ajustar ventana a la izquierda",
    "window-cycle-snap-right": "Ajustar ventana a la derecha",
    "close-window": "Cerrar ventana",
    "move-active-window-between-displays": "Mover ventana a otra pantalla",
    "toggle-overview": "Vista general",
    "toggle-show-desktop": "Mostrar escritorio",
    "desks-activate-desk-left": "Escritorio anterior",
    "desks-activate-desk-right": "Escritorio siguiente",
    "desks-move-active-item-left": "Mover ventana al escritorio anterior",
    "desks-move-active-item-right": "Mover ventana al escritorio siguiente",
    "desks-new-desk": "Nuevo escritorio",
    "desks-remove-current-desk": "Quitar escritorio actual",
    "desks-toggle-assign-to-all-desks": "Mostrar ventana en todos los escritorios",
    "take-screenshot": "Captura de pantalla",
    "take-screenshot-to-clipboard": "Captura de pantalla al portapapeles",
    "take-partial-screenshot": "Captura de una zona",
    "take-partial-screenshot-to-clipboard": "Captura de una zona al portapapeles",
    "start-capture-mode": "Grabar pantalla",
    "stop-screen-recording": "Parar grabación",
    "toggle-clipboard-history": "Historial del portapapeles",
    "media-play-pause": "Reproducir o pausar",
    "media-next": "Pista siguiente",
    "media-previous": "Pista anterior",
    "volume-up": "Subir volumen",
    "volume-down": "Bajar volumen",
    "volume-mute-toggle": "Silenciar",
    "brightness-up": "Subir brillo",
    "brightness-down": "Bajar brillo",
    "keyboard-brightness-up": "Subir brillo del teclado",
    "keyboard-brightness-down": "Bajar brillo del teclado",
}


APPLICATION_DIRS = [
    "/usr/share/applications",
    os.path.expanduser("~/.local/share/applications"),
]


def action_label(action):
    """Nombre legible de una acción; las apps propias usan el nombre que les diste."""
    custom = action.get("custom")
    if custom:
        return f"App: {custom.get('name') or action['name']}"
    return ACTION_NAMES.get(action["name"], action["name"])


def command_from_desktop_file(path):
    """Devuelve (nombre, comando) de un archivo .desktop, o (nombre del archivo, ruta) de otro archivo."""
    name, command = os.path.splitext(os.path.basename(path))[0], path
    if not path.endswith(".desktop"):
        return name, command
    values = {}
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            key, sep, value = line.partition("=")
            if sep and key in ("Name", "Exec") and key not in values:
                values[key] = value.strip()
    if "Name" in values:
        name = values["Name"]
    if "Exec" in values:
        # Field codes such as %U or %f are placeholders for files; a shortcut opens the app alone.
        command = re.sub(r"\s%[a-zA-Z]", "", values["Exec"]).strip()
    return name, command


def modifier_text(bits):
    return "+".join(label for bit, label in MODIFIER_LABELS if bits & bit)


def combo_text(accelerator):
    key = accelerator.get("keyText") or accelerator.get("keyName", "")
    key = key.upper() if len(key) == 1 else key
    mods = modifier_text(accelerator.get("modifiers", 0))
    return f"{mods}+{key}" if mods else key


RESULT_MESSAGES = {
    "success": "Cambio aplicado.",
    "not-found": "Ese atajo no existe en esta acción.",
    "conflict": "Ese atajo ya lo usa otra acción.",
    "conflict-can-override": "Ese atajo ya lo usa otra acción.",
    "key-not-allowed": "Esa tecla no se puede usar como atajo.",
    "reserved-key-not-allowed": "Esa tecla está reservada por el sistema.",
    "missing-modifier": "Una letra o número necesita Super, Ctrl o Alt.",
    "shift-only-not-allowed": "Shift solo no puede ser un atajo.",
    "maximum-accelerators-reached": "Esta acción ya tiene el máximo de atajos.",
}

# Cutefish pide confirmar los atajos que no combinan Super y Ctrl: la primera vez avisa
# y, al repetir la misma petición, se guardan.
NON_META_WARNING = "non-meta-accelerator-warning"


def describe_result(reply):
    """El servicio responde con JSON; se traduce el código a un mensaje."""
    try:
        code = json.loads(reply or "{}").get("result", "")
    except (ValueError, AttributeError):
        return str(reply)
    return RESULT_MESSAGES.get(code, f"Respuesta del servicio: {code or reply}")


class ShortcutsService:
    """Llamadas al servicio de atajos; cada método devuelve lo que responde el servicio."""

    def __init__(self):
        self._proxy = Gio.DBusProxy.new_for_bus_sync(
            Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, None,
            BUS_NAME, OBJECT_PATH, INTERFACE, None,
        )

    def _call(self, method, params, want):
        reply = self._proxy.call_sync(method, params, Gio.DBusCallFlags.NONE, -1, None)
        return reply.unpack()[0] if want else None

    def actions(self):
        raw = self._call("accelerators", None, True)
        return json.loads(raw)["actions"]

    def add(self, action, keycode, keysym, modifiers):
        return self._call("addAccelerator",
                          GLib.Variant("(suuu)", (action, keycode, keysym, modifiers)), True)

    def replace(self, action, old_keysym, old_modifiers, keycode, keysym, modifiers):
        return self._call("replaceAccelerator",
                          GLib.Variant("(suuuuu)", (action, old_keysym, old_modifiers, keycode, keysym, modifiers)),
                          True)

    def remove(self, action, keysym, modifiers):
        return self._call("removeAccelerator",
                          GLib.Variant("(suu)", (action, keysym, modifiers)), True)

    def restore_default(self, action):
        return self._call("restoreDefault", GLib.Variant("(s)", (action,)), True)

    def restore_all(self):
        return self._call("restoreAllDefaults", None, True)

    def set_custom_command(self, name, command, action=""):
        """Crea una app propia (action vacío) o cambia una existente (action = su nombre).
        Devuelve (ranura, respuesta)."""
        raw = self._call("setCustomCommand", GLib.Variant("(sss)", (action, name, command)), True)
        reply = json.loads(raw)
        return reply.get("action"), raw

    def remove_custom_command(self, action):
        return self._call("removeCustomCommand", GLib.Variant("(s)", (action,)), True)


class KeyCaptureDialog(Gtk.Dialog):
    """Espera una combinación de teclas y devuelve keycode, keysym y modificadores."""

    def __init__(self, parent, action_name):
        super().__init__(title="Nuevo atajo", transient_for=parent, modal=True)
        self.set_default_size(360, 120)
        self.captured = None
        box = self.get_content_area()
        box.set_spacing(8)
        box.set_margin_top(16)
        box.set_margin_bottom(16)
        box.set_margin_start(16)
        box.set_margin_end(16)
        label = Gtk.Label(label=f"Pulsa la nueva combinación para:\n{action_name}")
        label.set_justify(Gtk.Justification.CENTER)
        box.pack_start(label, True, True, 0)
        # In the Command convention the Super key reaches applications as Ctrl, so the app cannot
        # tell them apart; this box says which one the key means.
        self.super_as_ctrl = Gtk.CheckButton(label="Ctrl es la tecla Super (Command)")
        self.super_as_ctrl.set_active(True)
        box.pack_start(self.super_as_ctrl, False, False, 0)
        hint = Gtk.Label(label="Esc cancela")
        hint.get_style_context().add_class("dim-label")
        box.pack_start(hint, False, False, 0)
        self.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        self.connect("key-press-event", self._on_key)
        self.show_all()

    def _on_key(self, _widget, event):
        if event.keyval in MODIFIER_KEYVALS:
            return True
        if event.keyval == Gdk.KEY_Escape and not (event.state & Gtk.accelerator_get_default_mod_mask()):
            self.response(Gtk.ResponseType.CANCEL)
            return True
        modifiers = 0
        if event.state & Gdk.ModifierType.SHIFT_MASK:
            modifiers |= SHIFT
        if event.state & Gdk.ModifierType.CONTROL_MASK:
            modifiers |= META if self.super_as_ctrl.get_active() else CONTROL
        if event.state & Gdk.ModifierType.MOD1_MASK:
            modifiers |= ALT
        if event.state & Gdk.ModifierType.SUPER_MASK:
            modifiers |= META
        # GTK gives X keycodes, which are the Linux (evdev) keycodes plus 8; the service wants evdev.
        self.captured = (event.hardware_keycode - 8, Gdk.keyval_to_lower(event.keyval), modifiers)
        self.response(Gtk.ResponseType.OK)
        return True


class ShortcutsWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Atajos de teclado")
        self.set_default_size(720, 560)
        self.connect("destroy", Gtk.main_quit)
        self.service = ShortcutsService()

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        outer.set_margin_top(12)
        outer.set_margin_bottom(12)
        outer.set_margin_start(12)
        outer.set_margin_end(12)
        self.add(outer)

        # Action, shortcut, and hidden raw data (JSON of the action) for the edit operations.
        self.store = Gtk.ListStore(str, str, str)
        self.filter = self.store.filter_new()
        self.filter.set_visible_func(self._visible)
        self.search = Gtk.SearchEntry(placeholder_text="Buscar acción o atajo")
        self.search.connect("search-changed", lambda *_: self.filter.refilter())
        outer.pack_start(self.search, False, False, 0)

        self.view = Gtk.TreeView(model=self.filter)
        for index, title in enumerate(["Acción", "Atajo"]):
            renderer = Gtk.CellRendererText()
            column = Gtk.TreeViewColumn(title, renderer, text=index)
            column.set_resizable(True)
            column.set_expand(index == 0)
            self.view.append_column(column)
        self.view.connect("row-activated", lambda *_: self.change_selected())
        scroller = Gtk.ScrolledWindow()
        scroller.add(self.view)
        outer.pack_start(scroller, True, True, 0)

        buttons = Gtk.Box(spacing=6)
        for label, handler in [
            ("Cambiar…", self.change_selected),
            ("Añadir…", self.add_selected),
            ("Quitar", self.remove_selected),
            ("Restaurar valor por defecto", self.restore_selected),
            ("Restaurar todos", self.restore_all),
            ("Nueva app…", self.new_custom_app),
            ("Editar app…", self.edit_custom_app),
        ]:
            button = Gtk.Button(label=label)
            button.connect("clicked", lambda _b, h=handler: h())
            buttons.pack_start(button, False, False, 0)
        outer.pack_start(buttons, False, False, 0)

        self.status = Gtk.Label(xalign=0)
        outer.pack_start(self.status, False, False, 0)

        self.reload()
        self.show_all()

    def _visible(self, model, iter_, _data):
        text = self.search.get_text().lower()
        if not text:
            return True
        return any(text in (model.get_value(iter_, col) or "").lower() for col in (0, 1))

    def reload(self):
        self.store.clear()
        self.actions = {}
        for action in self.service.actions():
            name = action["name"]
            self.actions[name] = action
            label = action_label(action)
            combos = [combo_text(acc) for acc in action["accelerators"]]
            self.store.append([label, ", ".join(combos) or "(sin atajo)", name])
        self.filter.refilter()

    def select_action(self, name):
        """Selecciona la fila de una acción en la lista, si está visible con el filtro actual."""
        for row in self.view.get_model():
            if row[2] == name:
                self.view.get_selection().select_iter(row.iter)
                return
        for row in self.filter:
            if row[2] == name:
                self.view.get_selection().select_path(row.path)
                return

    def selected_action(self):
        model, iter_ = self.view.get_selection().get_selected()
        if iter_ is None:
            self.say("Selecciona una acción primero.")
            return None
        name = model.get_value(iter_, 2)
        return self.actions[name]

    def say(self, text):
        self.status.set_text(text)

    def _capture(self, action_name):
        dialog = KeyCaptureDialog(self, ACTION_NAMES.get(action_name, action_name))
        response = dialog.run()
        captured = dialog.captured if response == Gtk.ResponseType.OK else None
        dialog.destroy()
        return captured

    def _report(self, reply):
        self.say(describe_result(reply))
        self.reload()

    def _ask(self, title, detail):
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO, text=title,
        )
        dialog.format_secondary_text(detail)
        answer = dialog.run()
        dialog.destroy()
        return answer == Gtk.ResponseType.YES

    def _apply(self, call, *args):
        """Ejecuta un cambio. Si el servicio pide confirmar (atajo sin Super+Ctrl o atajo de otra
        acción), pregunta y repite la misma petición, que es como el servicio confirma."""
        reply = call(*args)
        for _ in range(2):
            result = json.loads(reply or "{}")
            code = result.get("result")
            if code == NON_META_WARNING:
                question = ("Este atajo no combina Super y Ctrl",
                            "Puede chocar con lo que escriben las aplicaciones. ¿Quieres guardarlo igualmente?")
            elif code == "conflict-can-override":
                other = self.label_for(result.get("conflictAction", ""))
                question = (f"Ese atajo ya lo usa «{other}»",
                            "¿Quitarlo de allí y asignarlo a esta acción?")
            else:
                break
            if not self._ask(*question):
                self.say("Cambio cancelado.")
                return
            reply = call(*args)
        self._report(reply)

    def label_for(self, name):
        action = self.actions.get(name)
        return action_label(action) if action else ACTION_NAMES.get(name, name)

    def change_selected(self):
        action = self.selected_action()
        if action is None:
            return
        captured = self._capture(action["name"])
        if captured is None:
            return
        keycode, keysym, modifiers = captured
        current = action["accelerators"]
        if current:
            old = current[0]
            self._apply(self.service.replace, action["name"], old["keysym"], old["modifiers"],
                        keycode, keysym, modifiers)
        else:
            self._apply(self.service.add, action["name"], keycode, keysym, modifiers)

    def add_selected(self):
        action = self.selected_action()
        if action is None:
            return
        captured = self._capture(action["name"])
        if captured is None:
            return
        keycode, keysym, modifiers = captured
        self._apply(self.service.add, action["name"], keycode, keysym, modifiers)

    def pick_app_file(self):
        """Abre el selector de programas o archivos .desktop. Devuelve (nombre, comando) o None."""
        chooser = Gtk.FileChooserDialog(
            title="Elige la app o su archivo .desktop", transient_for=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        chooser.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Elegir", Gtk.ResponseType.OK)
        # Without this the chooser opens in the folder the app was started from, which has no apps.
        for folder in APPLICATION_DIRS:
            if os.path.isdir(folder):
                chooser.add_shortcut_folder(folder)
        first = next((d for d in APPLICATION_DIRS if os.path.isdir(d)), os.path.expanduser("~"))
        chooser.set_current_folder(first)
        desktop_filter = Gtk.FileFilter()
        desktop_filter.set_name("Aplicaciones (.desktop)")
        desktop_filter.add_pattern("*.desktop")
        all_filter = Gtk.FileFilter()
        all_filter.set_name("Todos los archivos")
        all_filter.add_pattern("*")
        chooser.add_filter(desktop_filter)
        chooser.add_filter(all_filter)
        response = chooser.run()
        path = chooser.get_filename()
        chooser.destroy()
        if response != Gtk.ResponseType.OK or not path:
            return None
        name, command = command_from_desktop_file(path)
        if not command.strip():
            self.say("No se pudo leer el comando de esa app.")
            return None
        return name, command

    def new_custom_app(self):
        """Elige un programa o un archivo .desktop, le pone nombre y le asigna un atajo."""
        picked = self.pick_app_file()
        if picked is None:
            return
        name, command = picked
        slot, raw = self.service.set_custom_command(name, command)
        if slot is None:
            self._report(raw)
            return
        self.reload()
        self.select_action(slot)
        self.say(f"App «{name}» creada. Ahora asígnale un atajo con Cambiar….")

    def edit_custom_app(self):
        """Cambia el programa o el nombre de una app propia; conserva su atajo."""
        action = self.selected_action()
        if action is None:
            return
        if not action.get("custom"):
            self.say("Solo se pueden editar las apps propias.")
            return
        picked = self.pick_app_file()
        if picked is None:
            return
        name, command = picked
        slot, raw = self.service.set_custom_command(name, command, action["name"])
        if slot is None:
            self._report(raw)
            return
        self.reload()
        self.select_action(slot)
        self.say(f"App «{name}» actualizada.")

    def remove_selected(self):
        action = self.selected_action()
        if action is None:
            return
        if action.get("custom"):
            if not self._ask("¿Quitar esta app propia?",
                             f"Se borrará «{action_label(action)}» y su atajo."):
                return
            self._report(self.service.remove_custom_command(action["name"]))
            return
        if not action["accelerators"]:
            self.say("Esta acción no tiene atajo.")
            return
        first = action["accelerators"][0]
        self._report(self.service.remove(action["name"], first["keysym"], first["modifiers"]))

    def restore_selected(self):
        action = self.selected_action()
        if action is None:
            return
        self._report(self.service.restore_default(action["name"]))

    def restore_all(self):
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text="¿Restaurar todos los atajos a sus valores por defecto?",
        )
        response = dialog.run()
        dialog.destroy()
        if response == Gtk.ResponseType.OK:
            self._report(self.service.restore_all())


def main():
    ShortcutsWindow()
    Gtk.main()


if __name__ == "__main__":
    main()
