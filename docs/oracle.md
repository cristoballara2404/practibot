# PractiBot en Oracle Cloud · Operación con systemd

Esta guía documenta un bot de Telegram ejecutado con Python en Ubuntu. No requiere Docker, un dominio ni un puerto público entrante para Telegram: utiliza long polling y necesita conectividad saliente a Telegram, Google y los portales.

## 1. Despliegue actual

| Elemento | Valor comprobado |
|---|---|
| Sistema | Ubuntu en una VM de Oracle Cloud |
| Usuario del servicio | `ubuntu` |
| Carpeta | `/home/ubuntu/buscador-practicas` |
| Servicio | `bot-practicas.service` |
| Unidad principal | `/etc/systemd/system/bot-practicas.service` |
| Clave de Gemini | `/home/ubuntu/.config/practibot/gemini.env` |
| Configuración de clave | `/etc/systemd/system/bot-practicas.service.d/gemini.conf` |
| Configuración de modelo | `/etc/systemd/system/bot-practicas.service.d/modelo.conf` |
| Modelo probado en Telegram | `gemini-3.5-flash-lite` |

La carpeta del despliegue actual no está vinculada a Git. El repositorio de GitHub sirve como fuente del código y documentación, pero no se sincroniza automáticamente con la VM. El `ExecStart` exacto de la unidad existente no se verificó; consultar su configuración en privado antes de cambiarla.

## 2. Acceder desde el PC

Buscar la IP pública de la instancia en Oracle Cloud → Compute → Instances. Usar la clave privada SSH que corresponde a esa instancia:

```bash
ssh -i /ruta/a/clave-privada.key ubuntu@IP_PUBLICA
```

Sustituir la ruta y la IP. No publicar la clave ni subirla a GitHub. Los ejemplos siguientes se ejecutan **dentro de la VM** con el usuario `ubuntu`.

## 3. Instalación nueva (no ejecutar sobre el despliegue existente)

Solo para una VM nueva o una carpeta que aún no existe. Los comandos usan el mismo nombre de carpeta para mantener consistencia con esta guía:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git curl
git clone https://github.com/cristoballara2404/practibot.git "$HOME/buscador-practicas"
cd "$HOME/buscador-practicas"
python3 -m venv venv
venv/bin/python -m pip install -r requirements.txt
```

Esta instalación nueva sí es un clon Git; eso no transforma la carpeta de la VM actual en un repositorio.

### Guardar credenciales sin mostrarlas

Crear un archivo privado de entorno para Telegram. El campo de entrada no muestra los caracteres; pegar el token y presionar Enter:

```bash
python3 - <<'PY'
from getpass import getpass
from pathlib import Path
import os
os.umask(0o077)
carpeta = Path.home() / '.config/practibot'
carpeta.mkdir(parents=True, exist_ok=True)
carpeta.chmod(0o700)
clave = getpass('Token de Telegram (entrada oculta): ').strip()
if not clave or any(c.isspace() for c in clave):
    raise SystemExit('Token vacío o con espacios; no se escribió el archivo.')
archivo = carpeta / 'telegram.env'
archivo.write_text('TELEGRAM_TOKEN=' + clave + '\n', encoding='utf-8')
archivo.chmod(0o600)
print('Token guardado en privado.')
PY
```

Para Gemini, crear o reemplazar su archivo privado del mismo modo. En un despliegue donde ya funciona, no es necesario volver a introducir la clave:

```bash
python3 - <<'PY'
from getpass import getpass
from pathlib import Path
import os
os.umask(0o077)
carpeta = Path.home() / '.config/practibot'
carpeta.mkdir(parents=True, exist_ok=True)
carpeta.chmod(0o700)
clave = getpass('Clave de Gemini (entrada oculta): ').strip()
if not clave or any(c.isspace() for c in clave):
    raise SystemExit('Clave vacía o con espacios; no se escribió el archivo.')
archivo = carpeta / 'gemini.env'
archivo.write_text('GEMINI_API_KEY=' + clave + '\n', encoding='utf-8')
archivo.chmod(0o600)
print('Clave guardada en privado.')
PY
```

No usar `cat` ni hacer capturas de estos archivos. El código también admite `token.txt` como alternativa para Telegram; no eliminarlo del despliegue existente sin verificar antes cómo recibe el token.

### Unidad de ejemplo para una instalación nueva

**No reemplazar la unidad que ya funciona con este ejemplo.** Para una instalación nueva con ambos archivos de credenciales creados:

```bash
sudo tee /etc/systemd/system/bot-practicas.service >/dev/null <<'UNIT'
[Unit]
Description=Bot de practicas
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/buscador-practicas
EnvironmentFile=/home/ubuntu/.config/practibot/telegram.env
EnvironmentFile=/home/ubuntu/.config/practibot/gemini.env
Environment=GEMINI_MODELO=gemini-3.5-flash-lite
ExecStart=/home/ubuntu/buscador-practicas/venv/bin/python -u /home/ubuntu/buscador-practicas/bot.py
Restart=on-failure
RestartSec=10
UMask=0077

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now bot-practicas.service
```

Si se desea ejecutar sin IA, omitir `EnvironmentFile` de Gemini y la línea del modelo. Los valores de usuario y rutas deben adaptarse si la VM no usa `ubuntu`.

## 4. Configurar Gemini en el servicio existente

Después de guardar `gemini.env`, añadir archivos complementarios sin reemplazar la unidad principal:

```bash
sudo mkdir -p /etc/systemd/system/bot-practicas.service.d
printf '%s\n' '[Service]' 'EnvironmentFile=/home/ubuntu/.config/practibot/gemini.env' | sudo tee /etc/systemd/system/bot-practicas.service.d/gemini.conf >/dev/null
printf '%s\n' '[Service]' 'Environment="GEMINI_MODELO=gemini-3.5-flash-lite"' | sudo tee /etc/systemd/system/bot-practicas.service.d/modelo.conf >/dev/null
sudo systemctl daemon-reload && sudo systemctl restart bot-practicas.service
```

Este cambio reinicia el bot. El modelo se lee al iniciar el proceso: modificar la configuración sin reiniciar no basta.

## 5. Respaldos y actualización del despliegue actual

### Preparar archivos sin detener el bot

Para la actualización de IA, los archivos involucrados son `bot.py` e `ia.py`. Las descargas siguientes toman `main`, que puede cambiar; para una actualización reproducible, reemplazar `main` por el identificador del commit que se quiera instalar.

```bash
mkdir -p "$HOME/actualizacion-practibot"
curl -fL https://raw.githubusercontent.com/cristoballara2404/practibot/main/bot.py -o "$HOME/actualizacion-practibot/bot.py"
curl -fL https://raw.githubusercontent.com/cristoballara2404/practibot/main/ia.py -o "$HOME/actualizacion-practibot/ia.py"
python3 -m py_compile "$HOME/actualizacion-practibot/bot.py" "$HOME/actualizacion-practibot/ia.py"
```

Continuar solo si ambas descargas y la comprobación terminan sin errores. `py_compile` comprueba sintaxis, no que las APIs funcionen. Para otras actualizaciones, revisar qué archivos y dependencias cambiaron; copiar solo estos dos no sirve para todos los cambios futuros.

### Detener, respaldar y copiar

Detener el servicio permite respaldar `datos.json` sin que el proceso lo esté escribiendo. El respaldo puede contener el token y datos personales: se guarda fuera del proyecto y con permisos privados.

```bash
sudo systemctl stop bot-practicas.service
umask 077
mkdir -p "$HOME/respaldos-practibot"
chmod 700 "$HOME/respaldos-practibot"
tar --exclude='buscador-practicas/venv' --exclude='*/__pycache__' -czf "$HOME/respaldos-practibot/practibot-$(date +%Y%m%d-%H%M%S).tar.gz" -C "$HOME" buscador-practicas && echo 'Respaldo creado correctamente'
```

**Si no aparece “Respaldo creado correctamente”, no copiar archivos.** Reiniciar el servicio sin cambios y resolver el problema del respaldo primero.

Después de un respaldo correcto:

```bash
cp "$HOME/actualizacion-practibot/ia.py" "$HOME/buscador-practicas/ia.py" && cp "$HOME/actualizacion-practibot/bot.py" "$HOME/buscador-practicas/bot.py" && sudo systemctl start bot-practicas.service
systemctl is-active bot-practicas.service
```

No borrar ni sobrescribir `datos.json`, `token.txt`, `venv` ni las credenciales. Este respaldo de la carpeta no incluye `~/.config/practibot` ni la configuración de `/etc/systemd`; respaldarlos por separado en privado si se quiere recuperar la VM completa.

## 6. Comprobar el funcionamiento

```bash
systemctl is-active bot-practicas.service
systemctl is-enabled bot-practicas.service
systemctl show bot-practicas.service -p WorkingDirectory -p User -p FragmentPath -p MainPID
```

`active` solo confirma que el proceso está activo; `enabled` indica que está configurado para iniciar al arrancar la VM. Para el servicio existente, si no está habilitado y se desea inicio automático:

```bash
sudo systemctl enable bot-practicas.service
```

Luego comprobar en Telegram:

1. Buscar una carrera.
2. Abrir el detalle de una oferta.
3. Pulsar **Resumir con IA** y verificar una respuesta, no solo la presencia del botón.
4. Revisar que `/guardadas` conserva las ofertas anteriores.

No ejecutar `python bot.py` manualmente mientras el servicio usa el mismo token.

## 7. Diagnóstico

| Síntoma | Comprobación / acción |
|---|---|
| No aparece el botón de IA | Confirmar que el servicio recibe `GEMINI_API_KEY` y reiniciarlo después de configurar el archivo de entorno |
| HTTP 404 de Gemini | Leer el mensaje de Google: un modelo puede aparecer en la lista pero no estar disponible para usuarios nuevos; usar uno disponible para la cuenta y reiniciar |
| HTTP 429 | Revisar cuotas y límites en Google; esperar no resuelve una cuota agotada de forma permanente |
| HTTP 400 o 403 | Revisar la clave, restricciones y permisos según el mensaje de Google; no compartir la clave |
| El servicio no inicia | Revisar rutas del entorno virtual, credenciales, dependencias y permisos |
| Conflicto de Telegram | Comprobar que no hay otra instancia utilizando el mismo token |
| Una fuente deja de dar resultados | Revisar los scripts de diagnóstico; pueden haber cambiado el HTML, la API o el acceso del portal |
| Guardadas o avisos desaparecen | Revisar que se conserva `datos.json` y que el servicio ejecuta la carpeta correcta |

Para consultar registros **en privado**:

```bash
sudo journalctl -u bot-practicas.service -n 50 --no-pager
```

Los registros o la unidad pueden contener información sensible. Revisarlos antes de compartir capturas; no publicar tokens, claves ni identificadores de usuarios. No volcar todo el entorno del proceso.

### Incidente resuelto durante la configuración

Gemini devolvía HTTP 404. Una prueba de `generateContent` confirmó que `gemini-2.5-flash-lite` ya no estaba disponible para usuarios nuevos y recomendaba `gemini-3.5-flash-lite`. Cambiar `GEMINI_MODELO` mediante `systemd` y reiniciar permitió obtener un resumen real en Telegram. La disponibilidad de modelos puede cambiar; este resultado describe la prueba realizada, no una garantía futura.

## 8. Recuperación de una actualización fallida

1. Detener `bot-practicas.service`.
2. Seleccionar el respaldo privado anterior a la actualización e inspeccionar sus entradas con `tar -tzf RUTA_DEL_RESPALDO`.
3. Extraerlo en una carpeta temporal privada, no directamente sobre la instalación.
4. Recuperar los archivos de código anteriores que se reemplazaron, conservando el `datos.json` actual si no está dañado.
5. Reiniciar el servicio y probar Telegram.

Restaurar un `datos.json` antiguo descarta las guardadas y avisos creados después de ese respaldo. No borrar el entorno virtual ni las credenciales para revertir un cambio de código.
