# PractiBot · Buscador de prácticas en Chile

Bot de Telegram (y página web local) que busca ofertas de **práctica profesional** en varios portales chilenos a la vez, filtra las que realmente son prácticas y avisa cuando aparecen nuevas.

## Qué hace
- Escribes tu carrera (ej. `informatica`) y te muestra las ofertas encontradas, paginadas de a 6.
- **Detalle** de cada oferta con un toque: empresa, ubicación, fechas de publicación y cierre, duración, jornada, modalidad, gratificación y descripción.
- **Link directo** a la oferta original para postular, y botón para guardarla.
- **Resumir con IA** (Google Gemini): requisitos clave, condiciones, qué destacar en tu CV y alertas de la oferta.
- **Filtros**: modalidad, ubicación, remuneración, tipo, portal y palabra o empresa.
- **/avisos `carrera`**: revisa cada 6 horas y te avisa de ofertas nuevas.
- **/guardadas**: tus ofertas guardadas. **/cancelar**: detiene los avisos.

## Capturas
| Búsqueda | Detalle de la oferta | Filtros |
|---|---|---|
| ![Búsqueda](docs/busqueda.png) | ![Detalle](docs/detalle.png) | ![Filtros](docs/filtros.png) |

## Fuentes
Chiletrabajos, Computrabajo y GetOnBoard (API), además de enlaces de búsqueda a FirstJob, LinkedIn, Indeed, Laborum, Jooble, Acciontrabajo y Trabajando.

## Cómo funciona
| Archivo | Rol |
|---|---|
| `buscador_practicas.py` | Descarga y analiza los portales en paralelo, normaliza texto y detecta si una oferta es práctica |
| `detalle.py` | Obtiene el detalle de una oferta |
| `ia.py` | Resume ofertas con Google Gemini (prompt con formato fijo, caché y manejo de límites) |
| `bot.py` | Bot de Telegram (API HTTP, sin librerías extra): búsqueda, filtros, guardadas y avisos |
| `app.py` + `estilo.py` | Interfaz web local en `http://127.0.0.1:8000` |
| `diagnostico.py`, `probar_firstjob.py` | Scripts para probar fuentes |

Tecnologías: Python 3.12, `requests`, `BeautifulSoup`, Docker.

## Instalación local
```bash
pip install -r requirements.txt
export TELEGRAM_TOKEN=tu_token   # en Windows: set TELEGRAM_TOKEN=tu_token
export GEMINI_API_KEY=tu_clave   # opcional: activa el resumen con IA
python bot.py        # bot de Telegram
python app.py        # página web local
```
El token se obtiene creando un bot con [@BotFather](https://t.me/BotFather). **Nunca lo subas al repositorio** (`token.txt` y `.env` están en `.gitignore`).

## Despliegue en una VM con Docker
```bash
cp .env.example .env      # pega tu token y (opcional) tu clave de Gemini
docker compose up -d                    # página web
docker compose --profile bot up -d      # bot de Telegram
```
Los contenedores se reinician solos (`restart: unless-stopped`), así el bot funciona 24/7 sin depender del PC.

## Próximas mejoras
- Puntaje de compatibilidad con tu perfil usando IA (/perfil).
- Persistencia en base de datos en vez de `datos.json`.
