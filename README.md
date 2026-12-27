# Atajos de teclado de Cutefish

App independiente para ver y cambiar los atajos globales de Cutefish.
Habla con el servicio `org.cutefish.Shortcuts1` del compositor: los cambios se aplican al momento.

## Uso

```bash
python3 cutefish_atajos.py
```

Selecciona una acción y pulsa **Cambiar…** para pulsar la nueva combinación.
Los botones **Añadir…**, **Quitar**, **Restaurar valor por defecto** y **Restaurar todos** hacen lo que dicen.

Un atajo debe llevar Super, Ctrl o Alt; si no, el servicio lo rechaza.

## Acceso desde el menú

```bash
mkdir -p ~/.local/share/applications
cp cutefish-atajos.desktop ~/.local/share/applications/
```

Requiere Python 3 con GTK 3 (`python3-gi`, `gir1.2-gtk-3.0`).
