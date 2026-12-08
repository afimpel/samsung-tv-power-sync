#!/bin/sh
# Se copia fuera de este disco porque puede no estar montado al arrancar.
set -e
cd "$(dirname "$0")"
install -m 755 tv-samsung.py /usr/local/bin/tv-samsung
install -m 644 tv-samsung.service /etc/systemd/system/tv-samsung.service
# La de /etc es la que vale: no pisar lo que se haya cambiado ahí.
[ -f /etc/tv-samsung.conf ] || install -m 644 tv-samsung.conf /etc/tv-samsung.conf
# Corta acá si la configuración tiene un error.
/usr/local/bin/tv-samsung status
# El servicio renueva el de /etc cuando la TV lo cambia: no pisarlo con uno más viejo.
if [ token -nt /etc/tv-samsung.token ]; then
    install -m 600 token /etc/tv-samsung.token
elif [ ! -f /etc/tv-samsung.token ]; then
    echo "Aceptá el permiso en la pantalla de la TV..."
    /usr/local/bin/tv-samsung pair /etc/tv-samsung.token
fi
systemctl daemon-reload
# Arrancarlo ya hace que el próximo apagado también apague la TV.
systemctl enable tv-samsung.service
systemctl restart tv-samsung.service
