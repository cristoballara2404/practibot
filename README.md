# PractiBot · Buscador de prácticas en Chile

Proyecto personal de **Cristobal Lara**: bot de Telegram que reúne ofertas de práctica profesional, permite revisarlas y filtrarlas, guarda favoritas, avisa de nuevas publicaciones y genera resúmenes con Google Gemini. Incluye una interfaz web local como alternativa.

El bot se ejecuta en una VM Ubuntu de **Oracle Cloud**, con Python y `systemd`, sin depender del PC del desarrollador. La VM actual **no es un clon Git** y **no usa Docker**.

## Funcionalidades

- Búsqueda por carrera, por ejemplo `informatica`, con resultados paginados de a **6 ofertas**.
- Detalle: empresa, ubicación, fechas de publicación y cierre, duración, jornada, modalidad, gratificación y descripción, cuando la fuente los informa.
- Enlace a la publicación original para revisar y postular; el bot no realiza postulaciones.
- Filtros por modalidad, ubicación, remuneración, tipo, portal y palabra o empresa.
- Guardar ofertas y consultarlas con `/guardadas`.
- Avisos de nuevas ofertas por carrera, con revisión aproximadamente cada **6 horas** mientras el bot está activo.
- Botón **Resumir con IA**: requisitos clave, condiciones, consejos para el CV y datos importantes o faltantes.
- **Filtro por carrera con IA**: tras cada búsqueda, Gemini revisa los títulos en una sola consulta y oculta las prácticas que claramente no corresponden a la carrera. El bot indica cuántas ocultó y permite volver a mostrarlas con un botón. Si la IA no está configurada o falla, se muestran todas.

## Uso en Telegram

| Acción | Comando o botón |
|---|---|
| Iniciar | `/start` |
| Buscar | Escribir la carrera, por ejemplo `informatica` |
| Ver detalle | Pulsar el número de la oferta |
| Ajustar búsqueda | `Filtrar` y luego `Ver resultados` |
| Abrir publicación | `Ver original y postular` |
| Resumir | `Resumir con IA` (requiere configuración de Gemini) |
| Guardar | `Guardar` |
| Consultar favoritas | `/guardadas` |
| Activar avisos | `/avisos informatica` o el botón de avisos |
| Detener avisos | `/cancelar` |

## Capturas

| Búsqueda | Detalle de la oferta | Filtros |
|---|---|---|
| ![Búsqueda](docs/busqueda.png) | ![Detalle](docs/detalle.png) | ![Filtros](docs/filtros.png) |

## Fuentes y alcance

Consulta Chiletrabajos y Computrabajo mediante extracción de HTML, y GetOnBoard mediante API. Además, ofrece enlaces de búsqueda a FirstJob, LinkedIn, Indeed, Laborum, Jooble, Acciontrabajo y Trabajando: **estos enlaces no equivalen a extracción automática de todos esos portales**.

La detección de prácticas usa reglas de texto; puede omitir ofertas o incluir resultados incorrectos. La disponibilidad y precisión dependen de las publicaciones y de cambios en los portales. Siempre debe verificarse la información en la fuente original y respetarse sus condiciones de uso.

## Arquitectura

```text
Usuario de Telegram
        |
        v
bot.py ----> buscador_practicas.py ----> Portales / API de GetOnBoard
  |
  +--------> detalle.py -------------> Publicación original
  |
  +--------> ia.py ------------------> API de Google Gemini
  |
  +--------> datos.json -------------> Guardadas, avisos y referencias de ofertas

systemd mantiene el proceso en la VM Ubuntu de Oracle Cloud.
app.py + estilo.py ofrecen una interfaz web local independiente.
```

| Archivo | Responsabilidad |
|---|---|
| `bot.py` | API HTTP de Telegram con long polling, búsqueda, botones, filtros, guardadas y avisos |
| `buscador_practicas.py` | Consulta fuentes en paralelo, normaliza resultados y detecta prácticas |
| `detalle.py` | Extrae los detalles de las ofertas |
| `ia.py` | Llama a Gemini: resume ofertas (en memoria por URL) y filtra resultados según la carrera (`filtrar_carrera`) |
| `prueba_filtro.py` | Prueba el filtro por carrera con respuestas simuladas de Gemini, incluidos los casos de error |
| `app.py`, `estilo.py` | Interfaz web local |
| `datos.json` | Datos operativos locales; no se versiona |
| `diagnostico.py`, `probar_firstjob.py` | Diagnóstico manual de fuentes, no una suite automatizada de pruebas |
| `Dockerfile`, `docker-compose.yml` | Alternativa de ejecución en contenedores |

**Tecnologías:** Python, `requests`, Beautiful Soup, API de Telegram, API de Gemini, Linux y `systemd`. El Dockerfile utiliza Python 3.12.

## Instalación local (Linux / macOS)

```bash
git clone https://github.com/cristoballara2404/practibot.git
cd practibot
python3 -m venv venv
. venv/bin/activate
python -m pip install -r requirements.txt
python bot.py
```

Si falta `TELEGRAM_TOKEN` y la terminal es interactiva, el bot solicita el token y lo guarda en `token.txt`. Esa entrada **se ve en la terminal**: no grabar ni compartir ese paso. El token se obtiene en [@BotFather](https://t.me/BotFather). Para servidores y entrada privada de credenciales, seguir la [guía de Oracle](docs/oracle.md).

Para ejecutar únicamente la página web, desde otra terminal con el entorno activado:

```bash
python app.py
```

Abrir `http://127.0.0.1:8000`. La página no inicia por sí sola el bot de Telegram.

## Configuración

| Variable | Uso |
|---|---|
| `TELEGRAM_TOKEN` | Token del bot; si no está definido se intenta leer `token.txt` |
| `GEMINI_API_KEY` | Opcional; habilita el botón de resumen con IA |
| `GEMINI_MODELO` | Modelo para `generateContent`; en la VM se configuró `gemini-3.5-flash-lite` |

**Importante:** el valor por defecto en `ia.py` sigue siendo `gemini-2.5-flash`. La VM lo reemplaza mediante `systemd`; descargar el código no cambia ese valor por defecto. Un archivo `.env` no se carga automáticamente al ejecutar `python bot.py`.

### Resúmenes con Gemini

La clave se obtiene en [Google AI Studio](https://aistudio.google.com/apikey). La disponibilidad, cuotas y posibles cargos dependen de Google y de la cuenta; no se garantiza uso gratuito ilimitado.

- Se envían a Google el título, los campos y hasta 6.000 caracteres de la descripción de la oferta, no el CV ni el perfil del usuario desde esta función.
- El prompt pide cuatro secciones y exige marcar datos ausentes como **No indicado**, sin inventar información.
- Los resúmenes se almacenan en memoria por URL y se pierden al reiniciar; pueden quedar desactualizados si la publicación cambia.
- Ante HTTP 429, se realiza un reintento tras 5 segundos; los demás fallos HTTP se muestran con su código.
- Una respuesta de IA puede contener errores: sirve como apoyo y no reemplaza la oferta original.

**Comprobación realizada:** el resumen se probó desde el botón real de Telegram con una oferta de Soporte TI y `gemini-3.5-flash-lite`; mostró requisitos, condiciones, consejos para el CV y advertencias sobre remuneración y duración no informadas. Esto no equivale a una suite automatizada ni a una evaluación general de precisión.

## Despliegue en Oracle Cloud

Ver [la guía completa de instalación, actualización, respaldo y diagnóstico](docs/oracle.md).

El despliegue actual usa `bot-practicas.service`, un entorno virtual y una carpeta de código en el servidor. **No ejecutar `git pull` en esa carpeta si no contiene un repositorio Git**. Las actualizaciones pueden descargarse y copiarse después de respaldar los datos.

## Docker (alternativa, no el despliegue actual)

Requiere Docker y Compose instalados. Copiar `.env.example` a `.env` y completar las credenciales en privado. El Compose actual transmite `TELEGRAM_TOKEN` y `GEMINI_API_KEY`, pero **no `GEMINI_MODELO`**: antes de usarlo con IA, añadir esta entrada al bloque `environment` del servicio `bot`:

```yaml
GEMINI_MODELO: ${GEMINI_MODELO:-gemini-3.5-flash-lite}
```

También agregar `GEMINI_MODELO=gemini-3.5-flash-lite` al `.env` local. Son ajustes necesarios para esta alternativa; esta actualización de documentación no modifica los archivos de ejecución.

```bash
docker compose up -d --build                 # página web
docker compose --profile bot up -d --build   # página web y bot
```

El Compose incluido **no tiene un volumen para `datos.json`**: recrear el contenedor puede perder guardadas y avisos. Añadir persistencia y respaldar los datos antes de adoptar esta opción. `restart: unless-stopped` permite recuperar procesos, pero no garantiza disponibilidad continua.

## Seguridad y privacidad

- Nunca publicar `token.txt`, `.env`, archivos de credenciales, claves SSH ni `datos.json`.
- `datos.json` contiene identificadores de chats y preferencias; limitar permisos y respaldarlo en privado.
- `.gitignore` evita nuevas inclusiones, pero no elimina secretos del historial Git: si un token se expuso, revocarlo en BotFather; si una clave de Gemini se expuso, reemplazarla en Google.
- No incluir credenciales en capturas, comandos compartidos o documentación.
- Ejecutar una sola instancia del bot por token para evitar conflictos de long polling.

## Validación manual

1. Iniciar el bot y buscar `informatica`.
2. Abrir una oferta y verificar su enlace original.
3. Aplicar un filtro y revisar los resultados.
4. Guardar una oferta y consultarla con `/guardadas`.
5. Activar `/avisos informatica`, comprobar la confirmación y cancelar con `/cancelar`.
6. Pulsar `Resumir con IA` y contrastar el resultado con el detalle original.
7. Reiniciar el servicio y comprobar que las guardadas siguen disponibles.

El paso 5 comprueba la suscripción, no la entrega de una oferta nueva: para validar esa entrega hace falta que transcurra el intervalo y aparezca una publicación no vista.

## Posibles mejoras (no implementadas)

- Pruebas automatizadas de filtros, guardadas y avisos.
- Mensajes específicos para errores de Gemini y selección más robusta de modelos.
- `/perfil` para comparar habilidades y preferencias con ofertas de forma explicada.
- Persistencia más robusta que el archivo JSON y volumen de datos para Docker.

## Autor

[Cristobal Lara](https://github.com/cristoballara2404). Proyecto personal para demostrar integración de APIs, automatización, uso aplicado de IA y despliegue en una VM.
