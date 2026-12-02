# backup-verify

Comprueba que el último snapshot de [restic](https://restic.net/) es reciente y,
opcionalmente, verifica la integridad del repositorio. Pensado para un timer de systemd:
si el backup nocturno no se ejecuta, el servicio falla y salta la alerta.

## Qué demuestra

- Que un backup no se da por bueno hasta que se comprueba.
- Que sé integrar una verificación en systemd y devolver códigos de salida útiles.
- Que distingo antigüedad, integridad y error de configuración.
- Que puedo montar una alerta real, no solo un script.

## Qué hace

1. Lee `restic snapshots --json` y toma el más reciente.
2. Calcula su antigüedad y falla si supera `--max-age-hours` (26 por defecto).
3. Con `--check`, ejecuta `restic check` y, si se indica, relee un porcentaje de datos.

## Uso

```bash
export RESTIC_REPOSITORY=/srv/backup
export RESTIC_PASSWORD_FILE=/etc/restic/password

./backup_verify.py                      # solo antigüedad
./backup_verify.py --check              # + restic check
./backup_verify.py --check --read-data-subset=5%
./backup_verify.py --json               # salida para monitorización
```

Códigos de salida: `0` correcto, `1` fallo de backup o integridad, `2` error de
configuración (falta `restic` o el repositorio).

## systemd

Copia el script a `/usr/local/bin/` y los units a `/etc/systemd/system/`:

```bash
sudo install -m 0755 backup_verify.py /usr/local/bin/
sudo install -m 0644 systemd/backup-verify.service systemd/backup-verify.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now backup-verify.timer
```

`/etc/backup-verify.env`:

```ini
RESTIC_REPOSITORY=/srv/backup
RESTIC_PASSWORD_FILE=/etc/restic/password
```

El timer se ejecuta a las 06:30 y recupera la ejecución si el equipo estaba apagado
(`Persistent=true`).

## Requisitos

Python 3.9+ y `restic` en `PATH`.

## Estado

Probado con **restic en Debian 13** y un timer de systemd en 2026.

## Límites

- Verifica el repositorio, no una restauración completa en un entorno limpio.
- La prueba de restauración real se documenta aparte.
- No sustituye una política de copias 3-2-1: comprueba que la copia existe y es íntegra.

## Licencia

MIT.
