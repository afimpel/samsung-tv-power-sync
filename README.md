# samsung-tv-power-sync

**[Español](#español) · [English](#english)**

Prende y apaga una TV Samsung (Tizen) junto con una PC Linux conectada por HDMI, y salta la home para ir directo a la PC.

Turns a Samsung (Tizen) TV on and off together with a Linux PC connected over HDMI, and skips the home screen to go straight to the PC.

Python 3 + systemd. Sin dependencias, sin nube, sin cuenta de Samsung. / No dependencies, no cloud, no Samsung account.

---

# Español

![La PC prende la TV por la red con Wake-on-LAN y le manda la imagen por HDMI](docs/portada-es.png)

> **Nota:** los nombres de los menús y ajustes de la TV pueden ser distintos de los que figuran acá, según el modelo, el firmware y el idioma.

- [Qué hace](#qué-hace)
- [Requisitos](#requisitos)
- [Preparar la TV](#preparar-la-tv)
- [Instalación](#instalación)
- [Configuración](#configuración)
- [Comandos](#comandos)
- [Cómo funciona](#cómo-funciona)
- [Problemas frecuentes](#problemas-frecuentes)
- [Límites conocidos](#límites-conocidos)
- [Seguridad](#seguridad)
- [Desinstalar](#desinstalar)

## Qué hace

| Situación | Resultado |
|---|---|
| Prendés la PC, TV apagada | Se prende y entra a la PC sin esperar en la home |
| Prendés la PC, TV ya prendida | No cambia nada: puede haber alguien mirándola |
| Apagás la PC | Se apaga la TV, antes de que se caiga la red |
| Apagás la PC con Netflix, YouTube u otra app conocida en pantalla | La TV queda prendida |
| Reiniciás la PC | La TV queda prendida |
| Suspendés o hibernás la PC | No hace nada |
| No hay un equipo Samsung conectado por HDMI a la PC | No hace nada |

El programa no cambia ningún ajuste de la TV: si la prendés con el control remoto, se comporta como siempre.

## Requisitos

**PC**
- Linux con systemd 240 o posterior.
- Python 3.9 o posterior en `/usr/bin/python3`. Solo usa la biblioteca estándar.
- Salida HDMI visible en `/sys/class/drm/card*-HDMI-A-*`. Con el driver propietario de NVIDIA puede hacer falta `nvidia-drm.modeset=1`.

**TV**
- Samsung con Tizen y control remoto por red con token (puerto 8002).
- En la misma red (mismo segmento) que la PC, porque Wake-on-LAN no cruza routers.

**Probado con:** Samsung UN43DU7000 (2024) por cable de red, Parrot OS 7 (base Debian 13), NetworkManager, systemd 257, Python 3.13, placa AMD (`amdgpu`). Otros modelos Tizen deberían andar, pero no están probados.

## Preparar la TV

> **Recomendación del autor:** priorizá la conexión por cable (Ethernet) sobre Wi-Fi. Es más estable, y tanto el Wake-on-LAN como las órdenes de apagado dependen de que la TV esté siempre accesible en la red. Es la configuración que uso a diario y con la que se probó el proyecto.

Los nombres y las rutas de los menús cambian según el modelo, el firmware y el idioma.

| Ajuste | Dónde está | Valor sugerido |
|---|---|---|
| Encender con dispositivo móvil | Configuración → Todas las configuraciones → Conexión → Red → Configuración experta | **Activado**: permite prenderla por red |
| Notificación de acceso | Configuración → Todas las configuraciones → Conexión → Administrador de dispositivos externos → Administrador de conexión de dispositivos | **Solo la primera vez**. Con "Siempre", el cartel puede volver a salir; no la pongas en "Desactivado" |
| Lista de dispositivos | En el mismo menú | **"PC" permitido**. Aparece después de instalar |

Además:

- **IP fija:** reservá la IP de la TV en el DHCP del router.
- **Corriente:** no le cortes la alimentación (por ejemplo, con una zapatilla), porque sin ella no hay Wake-on-LAN.
- **Entrada HDMI:** anotá qué teclas del control llevan desde la home, recién prendida la TV, hasta la PC. Van en `keys`.

### Opcional: desactivar la home en la TV

En vez de que el programa salte la home con teclas, la TV puede arrancar directo en la última entrada usada. No está probado en este proyecto.

En *Configuración → Todas las configuraciones → General y privacidad → Opciones de pantalla de inicio*, desactivá:

- **Iniciar con la pantalla de inicio de Smart Hub** (o "Ejecutar Smart Hub automáticamente").
- **Ejecutar automáticamente la última aplicación**, si aparece.

Si lo hacés, **poné `keys = disable`**: si no, las teclas se mandan igual, fuera de la home.

| | Teclas (`keys`) | Desactivar la home |
|---|---|---|
| Al prenderla con el control remoto | Se ve la home, como siempre | No aparece la home: hay que tocar el botón Home |
| Entrada al prender la PC | La que elijan las teclas | La última que se usó, que puede no ser la PC |
| Si Samsung reordena la home | Hay que ajustar `keys` | No afecta |

Si la TV la usa más gente, convienen las teclas.

## Instalación

Con la **TV prendida**:

```sh
git clone https://github.com/afimpel/samsung-tv-power-sync.git
cd samsung-tv-power-sync
```

Buscá los datos de la TV (cambiá la IP por la tuya):

```sh
ping -c1 192.168.1.50
ip neigh show 192.168.1.50    # MAC: lo que sigue a "lladdr"
ip -4 addr                    # broadcast: lo que sigue a "brd"
```

Ponelos en `tv-samsung.conf` **antes** de instalar:

```sh
nano tv-samsung.conf
sudo ./install.sh
```

La primera vez aparece un cartel en la TV: elegí **Permitir** con el control remoto. Tenés 60 segundos.

El instalador arranca el servicio, así que el próximo apagado de la PC ya apaga la TV. Comprobalo con:

```sh
tv-samsung status
systemctl status tv-samsung
```

| Archivo instalado | Qué es |
|---|---|
| `/usr/local/bin/tv-samsung` | El programa |
| `/etc/tv-samsung.conf` | La configuración que vale |
| `/etc/tv-samsung.token` | El permiso de la TV (solo lo lee root) |
| `/etc/systemd/system/tv-samsung.service` | El servicio |

**Actualizar:** `git pull && sudo ./install.sh`. No pisa la configuración ni el token de `/etc`. Si habías editado el `tv-samsung.conf` del repo, descartá antes ese cambio con `git checkout tv-samsung.conf`.

## Configuración

Está en `/etc/tv-samsung.conf`. Se lee en cada uso: no hay que reiniciar nada.

| Opción | Qué es | Ejemplo |
|---|---|---|
| `ip` | IP de la TV | `192.168.1.50` |
| `mac` | MAC de la interfaz que usa la TV (cable o Wi-Fi) | `aa:bb:cc:dd:ee:ff` |
| `broadcast` | Dirección de broadcast de tu red | `192.168.1.255` |
| `tv-on` | Prenderla al prender la PC: `yes` o `no` | `yes` |
| `tv-off` | Apagarla al apagar la PC: `yes` o `no` | `yes` |
| `keys` | Teclas que se mandan en la home | `down, down, ok` |

`keys` acepta, separadas por comas o espacios:

| Palabra | Tecla |
|---|---|
| `up` `down` `left` `right` | `KEY_UP` `KEY_DOWN` `KEY_LEFT` `KEY_RIGHT` |
| `ok` | `KEY_ENTER` |
| `back` | `KEY_RETURN` |
| `home` | `KEY_HOME` |
| cualquier `KEY_*` | tal cual |

`keys = disable`, sin otras teclas, no manda nada: es para cuando desactivaste la home de Smart Hub en la TV, o si preferís que quede en la home. Vacío (`keys =`) hace lo mismo. Los comentarios van en su propia línea, con `#`.

Después de editar, corré `tv-samsung status`: si hay un error, te dice cuál. Con un error en el archivo, la TV no se prende ni se apaga sola.

## Comandos

| Comando | Qué hace |
|---|---|
| `tv-samsung status` | Muestra la configuración y lo que detecta |
| `tv-samsung on` | Prende la TV, sin mirar `tv-on` ni el HDMI |
| `sudo tv-samsung off` | Apaga la TV, sin mirar `tv-off`, el HDMI ni las apps |
| `sudo tv-samsung pair /etc/tv-samsung.token` | Vuelve a pedir permiso en la TV |
| `tv-samsung boot` | Lo usa el servicio al arrancar |
| `tv-samsung shutdown` | Lo usa el servicio al apagar |

## Cómo funciona

**Al prender la PC**
1. Espera hasta 30 s a que aparezca un equipo Samsung en una salida HDMI. Lo reconoce por el fabricante `SAM` en el EDID.
2. Espera hasta 15 s a tener IP y pregunta a la TV si ya está prendida (`http://IP:8001/api/v2/`, campo `PowerState`).
3. Manda Wake-on-LAN, por trama Ethernet directa (`0x0842`) y por UDP, hasta que la TV confirme que prendió. Se rinde a los 90 s.
4. Si estaba apagada, se conecta al control remoto por red (`wss://IP:8002`) y manda `keys`, con 0,6 s entre teclas.

**Al apagar la PC**
1. systemd detiene los servicios en orden inverso. Como este arranca después de la red, se detiene antes de que se caiga.
2. Revisa los trabajos de systemd para distinguir un apagado de un reinicio.
3. Comprueba el HDMI y que no haya una app conocida en pantalla: Netflix, YouTube, Prime Video, Disney+, Max, Apple TV, Paramount+, Spotify, Plex o Twitch. La lista es `APPS`, en `tv-samsung.py`.
4. Manda `KEY_POWER`, solo si la TV está prendida, porque esa tecla alterna.

**Por qué no usa `KEY_HDMI2`:** en la DU7000 no hace nada, y `KEY_HDMI` rota entre entradas. Moverse por la home fue lo que funcionó.

## Problemas frecuentes

Primero, el registro:

```sh
sudo journalctl -b -u tv-samsung       # este arranque
sudo journalctl -b -1 -u tv-samsung    # el anterior, incluye su apagado
```

| Síntoma | Qué revisar |
|---|---|
| No se prende | `mac` y `broadcast`; la opción de encendido por red de la TV; que estén en el mismo segmento. Probá con `sudo tv-samsung on` |
| "la TV no está conectada por HDMI" | `cat /sys/class/drm/card*-HDMI-A-*/status`. Algunas TV dejan de anunciarse cuando están apagadas |
| Entra a otra cosa | Cambió la home: ajustá `keys` |
| Se queda en la home | Que `keys` no esté en `disable` ni vacío, y el registro |
| "la TV no dio permiso" | Se eligió Denegar o nadie respondió. Permití el equipo "PC" en la lista de dispositivos de la TV y corré `sudo tv-samsung pair /etc/tv-samsung.token` |
| "Permission denied" con `off` | Va con `sudo`: el token solo lo lee root |
| No se apaga | Que no haya sido un reinicio, que no hubiera una app en pantalla, y el registro del arranque anterior |

## Límites conocidos

- La TV no informa qué entrada está activa. Si al apagar la PC alguien mira TV por aire, TV Plus u otro HDMI, se apaga igual.
- `keys` va por posición: si Samsung reordena la home, hay que ajustarla.
- Cualquier equipo Samsung por HDMI cuenta como la TV, también un monitor.
- Solo mira salidas HDMI: no DisplayPort ni USB-C.
- Maneja una sola TV.
- Los mensajes del programa están en español.

## Seguridad

- El token permite manejar la TV desde tu red. Se guarda con permisos `600`, y `.gitignore` excluye el archivo `token`. No lo publiques.
- La conexión va cifrada, pero sin verificar el certificado, porque el de la TV es autofirmado. Usalo en una red de confianza.
- No se conecta a nada fuera de tu red.

## Desinstalar

```sh
sudo systemctl disable --now tv-samsung
sudo rm /etc/systemd/system/tv-samsung.service /usr/local/bin/tv-samsung
sudo rm /etc/tv-samsung.conf /etc/tv-samsung.token
sudo systemctl daemon-reload
```

Para quitar también el permiso, borrá "PC" de la lista de dispositivos de la TV.

---

# English

![The PC turns the TV on over the network with Wake-on-LAN and sends video over HDMI](docs/portada-en.png)

> **Note:** TV menu and setting names may differ from the ones shown here, depending on your model, firmware and language.

- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Preparing the TV](#preparing-the-tv)
- [Installation](#installation)
- [Configuration](#configuration)
- [Commands](#commands)
- [How it works](#how-it-works)
- [Troubleshooting](#troubleshooting)
- [Known limitations](#known-limitations)
- [Security](#security)
- [Uninstall](#uninstall)

## What it does

| Situation | Result |
|---|---|
| PC turns on, TV is off | The TV turns on and goes to the PC without waiting on the home screen |
| PC turns on, TV is already on | Nothing changes: someone may be watching |
| PC shuts down | The TV turns off, before the network goes down |
| PC shuts down with Netflix, YouTube or another known app on screen | The TV stays on |
| PC reboots | The TV stays on |
| PC suspends or hibernates | Nothing happens |
| No Samsung device connected to the PC over HDMI | Nothing happens |

The program changes no TV settings: when you turn the TV on with its remote, it behaves as usual.

## Requirements

**PC**
- Linux with systemd 240 or later.
- Python 3.9 or later at `/usr/bin/python3`. Standard library only.
- An HDMI output visible at `/sys/class/drm/card*-HDMI-A-*`. NVIDIA's proprietary driver may need `nvidia-drm.modeset=1`.

**TV**
- A Samsung Tizen TV with token-based network remote control (port 8002).
- On the same network segment as the PC, because Wake-on-LAN does not cross routers.

**Tested with:** Samsung UN43DU7000 (2024) on wired Ethernet, Parrot OS 7 (Debian 13 based), NetworkManager, systemd 257, Python 3.13, AMD GPU (`amdgpu`). Other Tizen models should work but are untested.

## Preparing the TV

> **Author's recommendation:** prefer a wired (Ethernet) connection over Wi-Fi. It is more stable, and both Wake-on-LAN and the power-off commands depend on the TV always being reachable on the network. It is the setup I use daily and the one this project was tested with.

Menu names and paths vary by model, firmware and language.

| Setting | Where to find it | Suggested value |
|---|---|---|
| Power On with Mobile | Settings → All Settings → Connection → Network → Expert Settings | **On**: allows turning it on over the network |
| Access Notification | Settings → All Settings → Connection → External Device Manager → Device Connection Manager | **First Time Only**. With "Always", the prompt may come back; do not set it to "Off" |
| Device List | Same menu | **"PC" allowed**. It shows up after installing |

Also:

- **Fixed IP:** reserve the TV's IP address in your router's DHCP settings.
- **Power:** do not cut the TV's mains power (with a power strip, for example): Wake-on-LAN needs it.
- **HDMI input:** note which remote keys lead from the home screen, right after the TV turns on, to the PC. They go in `keys`.

### Optional: disable the home screen on the TV

Instead of having the program skip the home screen with key presses, the TV can start directly on the last input used. This is untested in this project.

Under *Settings → All Settings → General & Privacy → Start Screen Options*, turn off:

- **Start with Smart Hub Home** (or "Autorun Smart Hub").
- **Autorun Last App**, if present.

If you do this, **set `keys = disable`**: otherwise the keys are still sent, outside the home screen.

| | Key presses (`keys`) | Home screen disabled |
|---|---|---|
| Turning it on with the remote | The home screen shows, as usual | No home screen: you have to press the Home button |
| Input when the PC turns on | Whichever the keys select | The last one used, which may not be the PC |
| If Samsung rearranges the home screen | `keys` needs adjusting | Not affected |

If other people use the TV, key presses are the better choice.

## Installation

With the **TV on**:

```sh
git clone https://github.com/afimpel/samsung-tv-power-sync.git
cd samsung-tv-power-sync
```

Find the TV's details (replace the IP with yours):

```sh
ping -c1 192.168.1.50
ip neigh show 192.168.1.50    # MAC: the value after "lladdr"
ip -4 addr                    # broadcast: the value after "brd"
```

Put them in `tv-samsung.conf` **before** installing:

```sh
nano tv-samsung.conf
sudo ./install.sh
```

The first time, a prompt appears on the TV: choose **Allow** with the remote. You have 60 seconds.

The installer starts the service, so the next PC shutdown already turns the TV off. Check it with:

```sh
tv-samsung status
systemctl status tv-samsung
```

| Installed file | What it is |
|---|---|
| `/usr/local/bin/tv-samsung` | The program |
| `/etc/tv-samsung.conf` | The configuration in effect |
| `/etc/tv-samsung.token` | The TV's permission token (readable by root only) |
| `/etc/systemd/system/tv-samsung.service` | The service |

**Updating:** `git pull && sudo ./install.sh`. It does not overwrite the configuration or token in `/etc`. If you edited the repo's `tv-samsung.conf`, discard that change first with `git checkout tv-samsung.conf`.

## Configuration

It lives in `/etc/tv-samsung.conf` and is read on every use: nothing needs restarting.

| Option | What it is | Example |
|---|---|---|
| `ip` | The TV's IP address | `192.168.1.50` |
| `mac` | MAC of the interface the TV uses (wired or Wi-Fi) | `aa:bb:cc:dd:ee:ff` |
| `broadcast` | Your network's broadcast address | `192.168.1.255` |
| `tv-on` | Turn it on with the PC: `yes` or `no` | `yes` |
| `tv-off` | Turn it off with the PC: `yes` or `no` | `yes` |
| `keys` | Keys to send on the home screen | `down, down, ok` |

`keys` accepts these, separated by commas or spaces:

| Word | Key |
|---|---|
| `up` `down` `left` `right` | `KEY_UP` `KEY_DOWN` `KEY_LEFT` `KEY_RIGHT` |
| `ok` | `KEY_ENTER` |
| `back` | `KEY_RETURN` |
| `home` | `KEY_HOME` |
| any `KEY_*` | sent as is |

`keys = disable`, with no other keys, sends nothing: use it if you turned off the Smart Hub home screen on the TV, or if you prefer to stay on the home screen. Leaving it empty (`keys =`) does the same. Comments go on their own line, starting with `#`.

After editing, run `tv-samsung status`: it reports any error. While the file has an error, the TV will not turn on or off automatically.

## Commands

| Command | What it does |
|---|---|
| `tv-samsung status` | Shows the configuration and what it detects |
| `tv-samsung on` | Turns the TV on, ignoring `tv-on` and HDMI |
| `sudo tv-samsung off` | Turns the TV off, ignoring `tv-off`, HDMI and apps |
| `sudo tv-samsung pair /etc/tv-samsung.token` | Asks the TV for permission again |
| `tv-samsung boot` | Used by the service at startup |
| `tv-samsung shutdown` | Used by the service at shutdown |

## How it works

**When the PC turns on**
1. It waits up to 30 s for a Samsung device on an HDMI output, recognized by the `SAM` manufacturer ID in the EDID.
2. It waits up to 15 s for an IP address and asks the TV whether it is already on (`http://IP:8001/api/v2/`, `PowerState` field).
3. It sends Wake-on-LAN, as a raw Ethernet frame (`0x0842`) and over UDP, until the TV confirms it is on. It gives up after 90 s.
4. If the TV was off, it connects to the network remote control (`wss://IP:8002`) and sends `keys`, 0.6 s apart.

**When the PC shuts down**
1. systemd stops services in reverse order. This one starts after the network, so it stops before the network goes down.
2. It checks systemd's jobs to tell a shutdown from a reboot.
3. It checks HDMI and that no known app is on screen: Netflix, YouTube, Prime Video, Disney+, Max, Apple TV, Paramount+, Spotify, Plex or Twitch. The list is `APPS` in `tv-samsung.py`.
4. It sends `KEY_POWER`, only if the TV is on, because that key is a toggle.

**Why not `KEY_HDMI2`:** on the DU7000 it does nothing, and `KEY_HDMI` cycles through inputs. Navigating the home screen is what worked.

## Troubleshooting

Start with the log:

```sh
sudo journalctl -b -u tv-samsung       # this boot
sudo journalctl -b -1 -u tv-samsung    # the previous one, including its shutdown
```

| Symptom | What to check |
|---|---|
| It does not turn on | `mac` and `broadcast`; the TV's network power-on option; that both are on the same segment. Try `sudo tv-samsung on` |
| "la TV no está conectada por HDMI" (TV not connected over HDMI) | `cat /sys/class/drm/card*-HDMI-A-*/status`. Some TVs stop announcing themselves when off |
| It opens something else | The home screen changed: adjust `keys` |
| It stays on the home screen | That `keys` is not `disable` or empty, and the log |
| "la TV no dio permiso" (the TV did not grant permission) | Someone chose Deny, or nobody answered. Allow the "PC" device in the TV's device list and run `sudo tv-samsung pair /etc/tv-samsung.token` |
| "Permission denied" with `off` | Use `sudo`: only root can read the token |
| It does not turn off | That it was not a reboot, that no app was on screen, and the previous boot's log |

## Known limitations

- The TV does not report its active input. If someone is watching broadcast TV, TV Plus or another HDMI input when the PC shuts down, the TV turns off anyway.
- `keys` is positional: if Samsung rearranges the home screen, it needs adjusting.
- Any Samsung device on HDMI counts as the TV, including a monitor.
- Only HDMI outputs are checked, not DisplayPort or USB-C.
- It handles a single TV.
- Program messages are in Spanish.

## Security

- The token allows controlling the TV from your network. It is stored with `600` permissions, and `.gitignore` excludes the `token` file. Do not publish it.
- The connection is encrypted, but the certificate is not verified because the TV's is self-signed. Use it on a network you trust.
- It connects to nothing outside your network.

## Uninstall

```sh
sudo systemctl disable --now tv-samsung
sudo rm /etc/systemd/system/tv-samsung.service /usr/local/bin/tv-samsung
sudo rm /etc/tv-samsung.conf /etc/tv-samsung.token
sudo systemctl daemon-reload
```

To remove the permission too, delete "PC" from the TV's device list.

---

Licencia / License: [MIT](LICENSE)

Proyecto no oficial, sin relación con Samsung. / Unofficial project, not affiliated with Samsung.
