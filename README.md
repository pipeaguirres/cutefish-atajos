# Atajos de teclado de Cutefish

App para ver y cambiar los atajos globales de Cutefish. Habla con el servicio
`org.cutefish.Shortcuts1` del compositor, así que los cambios se aplican al momento.

Funciones:
- Ver todas las acciones con su atajo y buscarlas.
- Cambiar, añadir y quitar atajos. Si el atajo ya lo usa otra acción, avisa cuál.
- Crear apps propias (un programa o un archivo `.desktop`) y asignarles un atajo.
- Restaurar el valor por defecto, uno o todos.

## Requisitos

Python 3 con GTK 3 (en Debian/Ubuntu: `sudo apt install python3-gi gir1.2-gtk-3.0`)
y Cutefish con su compositor en ejecución.

## Instalación

```bash
git clone https://github.com/pipeaguirres/cutefish-atajos.git
cd cutefish-atajos
./install.sh
```

Se instala en tu usuario, sin `sudo`: el programa va a `~/.local/share/cutefish-atajos/`
y el acceso directo a `~/.local/share/applications/`. Después búscala como «Atajos de teclado».

## Uso sin instalar

```bash
python3 cutefish_atajos.py
```

## Notas

- Un atajo debe llevar Super o Ctrl (o Alt). Las letras y números solos se rechazan; las teclas F1 a F12 sí se admiten.
- En Cutefish la tecla Super llega a las aplicaciones como Ctrl. La captura tiene una casilla «Ctrl es la tecla Super (Command)», marcada por defecto.
- Los avisos `Gdk-CRITICAL` que salen en la terminal son de GTK y no afectan al uso.

## Desinstalar

```bash
rm -rf ~/.local/share/cutefish-atajos ~/.local/share/applications/cutefish-atajos.desktop
```

## Seguridad

- La app solo habla con el servicio de atajos de Cutefish (`org.cutefish.Shortcuts1`) en tu sesión.
- No usa internet, no lee contraseñas, tokens ni claves, y no pide `sudo`.
- `install.sh` solo escribe en `~/.local/share/`.
- Solo ejecuta el comando de una app propia cuando pulsas el atajo que le asignaste.
- Es un proyecto pequeño: puedes leer `cutefish_atajos.py` e `install.sh` antes de instalarlo.
