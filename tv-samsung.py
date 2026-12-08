#!/usr/bin/python3 -I
"""Control de la TV Samsung: tv-samsung on | off | boot | shutdown | status | pair <archivo>

on        Wake-on-LAN, reintenta hasta que la TV confirme PowerState=on
off       la apaga (KEY_POWER), solo si está prendida
boot      como on, pero solo si la TV está conectada a la PC por HDMI; si estaba
          apagada, además elige la PC en la home
shutdown  como off, pero solo si la PC se está apagando (no en reinicios),
          la TV está conectada por HDMI y no hay una app en pantalla
status    muestra lo que detecta
pair      pide permiso en la pantalla de la TV y guarda el token

Configuración: /etc/tv-samsung.conf
"""
import base64
import configparser
import glob
import ipaddress
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import time
import urllib.request

CONFIG_FILE = "/etc/tv-samsung.conf"
# Valen para lo que falte en el archivo, o si no existe.
DEFAULTS = {
    "ip": "192.168.1.50",
    "mac": "aa:bb:cc:dd:ee:ff",
    "broadcast": "192.168.1.255",
    "tv-on": "yes",
    "tv-off": "yes",
    # En la home, dos abajo y OK elige la PC (HDMI2). Las teclas directas no sirven:
    # KEY_HDMI2 no hace nada y KEY_HDMI rota entre entradas.
    "keys": "down, down, ok",
}
KEYS = {
    "up": "KEY_UP",
    "down": "KEY_DOWN",
    "left": "KEY_LEFT",
    "right": "KEY_RIGHT",
    "ok": "KEY_ENTER",
    "back": "KEY_RETURN",
    "home": "KEY_HOME",
}
TOKEN_FILE = "/etc/tv-samsung.token"
# La TV no informa la entrada activa; sí informa si una app está en pantalla.
APPS = {
    "3201907018807": "Netflix",
    "111299001912": "YouTube",
    "3201910019365": "Prime Video",
    "3201901017640": "Disney+",
    "3202301029760": "Max",
    "3201807016597": "Apple TV",
    "3201710014981": "Paramount+",
    "3201606009684": "Spotify",
    "3201512006963": "Plex",
    "3202203026841": "Twitch",
}


def load_config():
    global HOST, MAC, BROADCAST, TV_ON, TV_OFF, HOME_KEYS
    parser = configparser.ConfigParser(interpolation=None)
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            parser.read_string("[tv]\n" + f.read())
        conf = dict(parser["tv"])
    except FileNotFoundError:
        conf = {}
    except configparser.Error as e:
        raise ValueError(f"{CONFIG_FILE}: {e}")
    if unknown := conf.keys() - DEFAULTS.keys():
        raise ValueError(f"{CONFIG_FILE}: opción desconocida: {', '.join(sorted(unknown))}")
    conf = DEFAULTS | conf

    def yes_no(name):
        value = conf[name].lower()
        if value not in ("yes", "no"):
            raise ValueError(f"{CONFIG_FILE}: {name} tiene que ser yes o no, no {value!r}")
        return value != "no"

    for name in ("ip", "broadcast"):
        try:
            ipaddress.IPv4Address(conf[name])
        except ValueError:
            raise ValueError(f"{CONFIG_FILE}: {name} inválida: {conf[name]!r}")
    if not re.fullmatch(r"([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", conf["mac"]):
        raise ValueError(f"{CONFIG_FILE}: mac inválida: {conf['mac']!r}")
    HOST, MAC, BROADCAST = conf["ip"], conf["mac"], conf["broadcast"]
    TV_ON, TV_OFF = yes_no("tv-on"), yes_no("tv-off")
    HOME_KEYS = []
    words = conf["keys"].replace(",", " ").split()
    if [word.lower() for word in words] == ["disable"]:
        words = []
    for word in words:
        key = KEYS.get(word.lower(), word.upper())
        if not re.fullmatch(r"KEY_[A-Z0-9_]+", key):
            raise ValueError(f"{CONFIG_FILE}: tecla desconocida: {word!r}")
        HOME_KEYS.append(key)


def hdmi_connected():
    """True si hay un equipo Samsung (EDID "SAM") en una salida HDMI de la PC."""
    for path in glob.glob("/sys/class/drm/card*-HDMI-A-*"):
        try:
            with open(path + "/status") as f:
                if f.read().strip() != "connected":
                    continue
            with open(path + "/edid", "rb") as f:
                if f.read(10)[8:10] == b"\x4c\x2d":
                    return True
        except OSError:
            pass
    return False


def visible_app():
    for app, name in APPS.items():
        try:
            with urllib.request.urlopen(f"http://{HOST}:8001/api/v2/applications/{app}", timeout=1) as r:
                if json.load(r).get("visible"):
                    return name
        except (OSError, ValueError):
            pass  # no instalada o sin respuesta
    return None


def power_state():
    try:
        with urllib.request.urlopen(f"http://{HOST}:8001/api/v2/", timeout=2) as r:
            return json.load(r)["device"].get("PowerState")
    except (OSError, ValueError, KeyError):
        return None


def wake():
    """Manda el paquete mágico; devuelve True si salió por algún lado."""
    magic = bytes.fromhex(MAC.replace(":", ""))
    packet = b"\xff" * 6 + magic * 16
    ok = False
    # Trama Ethernet directa: alcanza con tener enlace, sin esperar DHCP. Requiere root.
    if os.geteuid() == 0:
        for dev in glob.glob("/sys/class/net/*/device"):
            iface = dev.split("/")[-2]
            try:
                with open(f"/sys/class/net/{iface}/carrier") as f:
                    if f.read().strip() != "1":
                        continue
                with open(f"/sys/class/net/{iface}/address") as f:
                    src = bytes.fromhex(f.read().strip().replace(":", ""))
                with socket.socket(socket.AF_PACKET, socket.SOCK_RAW) as s:
                    s.bind((iface, 0))
                    s.send(b"\xff" * 6 + src + b"\x08\x42" + packet)
                ok = True
            except (OSError, ValueError):
                pass  # interfaz caída o sin dirección Ethernet
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            for port in (9, 7):
                s.sendto(packet, (BROADCAST, port))
        ok = True
    except OSError:
        pass  # todavía sin IP
    return ok


def on(timeout=90):
    start = time.monotonic()
    sent = 0
    while time.monotonic() - start < timeout:
        # Primero el envío: si ya está prendida, no le hace nada.
        if wake():
            if not sent:
                print(f"primer envío WoL a los {time.monotonic() - start:.1f}s", flush=True)
            sent += 1
        if power_state() == "on":
            print(f"TV prendida a los {time.monotonic() - start:.1f}s ({sent} envíos WoL)")
            return
        time.sleep(0.3)
    sys.exit(f"la TV no confirmó encendido en {timeout}s ({sent} envíos WoL)")


class Denied(OSError):
    """La TV negó el permiso, o nadie respondió el cartel."""


class Remote:
    """Cliente WebSocket mínimo para el canal de control remoto."""

    def __init__(self, token="", timeout=4):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE  # la TV usa un certificado autofirmado
        raw = socket.create_connection((HOST, 8002), timeout=timeout)
        self.sock = ctx.wrap_socket(raw)
        self.rx = self.sock.makefile("rb")
        path = "/api/v2/channels/samsung.remote.control?name=" + base64.b64encode(b"PC").decode()
        if token:
            path += "&token=" + token
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall(
            f"GET {path} HTTP/1.1\r\nHost: {HOST}:8002\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n".encode())
        status = self.rx.readline()
        if b" 101 " not in status:
            raise OSError(f"handshake rechazado: {status!r}")
        while self.rx.readline() not in (b"\r\n", b""):
            pass
        while True:
            msg = self.recv()
            event = msg.get("event")
            if event == "ms.channel.connect":
                self.token = (msg.get("data") or {}).get("token")
                return
            if event in ("ms.channel.unauthorized", "ms.channel.timeOut"):
                raise Denied(f"la TV no dio permiso ({event})")

    def _read(self, n):
        data = self.rx.read(n)
        if len(data) < n:
            raise OSError("la TV cerró la conexión")
        return data

    def recv(self):
        while True:
            op, size = self._read(2)
            size &= 0x7F
            if size == 126:
                size = int.from_bytes(self._read(2), "big")
            elif size == 127:
                size = int.from_bytes(self._read(8), "big")
            data = self._read(size)
            if op & 0x0F == 8:
                raise OSError("la TV cerró la conexión")
            if op & 0x0F == 1:
                return json.loads(data)

    def key(self, name):
        data = json.dumps({"method": "ms.remote.control", "params": {
            "Cmd": "Click", "DataOfCmd": name, "Option": "false",
            "TypeOfRemote": "SendRemoteKey"}}).encode()
        mask = os.urandom(4)
        body = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(b"\x81\xfe" + len(data).to_bytes(2, "big") + mask + body)


def save_token(path, token):
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(f"{token}\n")


def connect():
    with open(TOKEN_FILE) as f:
        token = f.read().strip()
    # Con un token vencido tarda varios segundos, o espera el "Permitir" en pantalla.
    remote = Remote(token, timeout=20)
    # La TV manda un token solo si el que recibió ya no le sirve.
    if remote.token and str(remote.token) != token:
        try:
            save_token(TOKEN_FILE, remote.token)
            print("la TV cambió el token: guardado", flush=True)
        except OSError as e:
            print(f"la TV cambió el token y no pude guardarlo: {e}", flush=True)
    return remote


def off():
    # KEY_POWER alterna: si ya está apagada, la prendería.
    state = power_state()
    if state != "on":
        print(f"la TV no está prendida (PowerState={state})")
        return
    start = time.monotonic()
    remote = connect()
    print(f"conectado a la TV en {time.monotonic() - start:.1f}s", flush=True)
    remote.key("KEY_POWER")
    time.sleep(1)  # cerrar enseguida puede descartar la tecla
    print("KEY_POWER enviado")


def boot(timeout=30):
    if not TV_ON:
        print("tv-on = no: no la prendo")
        return
    # La placa de video puede tardar en detectar la salida.
    end = time.monotonic() + timeout
    while not hdmi_connected():
        if time.monotonic() > end:
            print("la TV no está conectada por HDMI: no la prendo")
            return
        time.sleep(0.2)
    # Sin IP no se puede saber si ya estaba prendida, y en ese caso no hay que
    # cambiarle la entrada a quien la esté mirando.
    end = time.monotonic() + 15
    while not (ip := has_ip()) and time.monotonic() < end:
        time.sleep(0.1)
    was_off = ip and power_state() != "on"
    on()
    if was_off and HOME_KEYS:
        skip_home()
    elif was_off:
        print("keys = disable: no mando teclas")
    else:
        print("la TV ya estaba prendida, o no lo sé: no toco nada")


def has_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((HOST, 9))  # no manda nada: solo busca la ruta
        return True
    except OSError:
        return False


def skip_home(timeout=30):
    start = time.monotonic()
    while True:
        try:
            remote = connect()
            break
        except Denied:
            raise  # reintentar volvería a mostrar el cartel
        except OSError as e:
            # Recién prendida puede no aceptar conexiones todavía.
            if time.monotonic() - start > timeout:
                sys.exit(f"no pude saltar la home: {e}")
            time.sleep(0.5)
    print(f"salto la home a los {time.monotonic() - start:.1f}s de prendida", flush=True)
    for name in HOME_KEYS:
        remote.key(name)
        time.sleep(0.6)


def status():
    print(f"IP: {HOST}  MAC: {MAC}  broadcast: {BROADCAST}")
    print(f"tv-on: {'yes' if TV_ON else 'no'}  tv-off: {'yes' if TV_OFF else 'no'}")
    print(f"keys: {' '.join(HOME_KEYS) or 'disable'}")
    print(f"HDMI conectado: {'sí' if hdmi_connected() else 'no'}")
    print(f"PowerState: {power_state()}")
    print(f"App en pantalla: {visible_app() or 'ninguna'}")


def shutdown():
    if not TV_OFF:
        print("tv-off = no: dejo la TV como está")
        return
    jobs = subprocess.run(["/usr/bin/systemctl", "list-jobs", "--no-legend", "--plain"],
                          capture_output=True, text=True, timeout=3).stdout
    if "poweroff.target" not in jobs and "halt.target" not in jobs:
        print("la PC no se está apagando: dejo la TV como está")
    elif not hdmi_connected():
        print("la TV no está conectada por HDMI: la dejo como está")
    elif app := visible_app():
        print(f"{app} en pantalla: dejo la TV como está")
    else:
        off()


def pair(path):
    token = Remote(timeout=60).token
    if not token:
        sys.exit("la TV aceptó pero no mandó token")
    save_token(path, token)
    print(f"emparejado, token guardado en {path}")


commands = {"on": on, "off": off, "boot": boot, "shutdown": shutdown, "status": status}
try:
    load_config()
    if len(sys.argv) == 3 and sys.argv[1] == "pair":
        pair(sys.argv[2])
    elif len(sys.argv) == 2 and sys.argv[1] in commands:
        commands[sys.argv[1]]()
    else:
        sys.exit(__doc__)
except (OSError, ValueError, subprocess.SubprocessError) as e:
    sys.exit(f"error: {e}")
