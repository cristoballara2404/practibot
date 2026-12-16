"""Bot de Telegram del buscador de prácticas. Ejecutar: python bot.py"""
import hashlib
import html
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

import buscador_practicas as b
import detalle as d
import ia

ARCHIVO_TOKEN = Path(__file__).with_name("token.txt")
ARCHIVO_DATOS = Path(__file__).with_name("datos.json")
POR_PAGINA = 6
HORAS_AVISOS = 6
ESPERA = 20  # segundos entre búsquedas de una misma persona
FILTROS = {"modalidad": "Modalidad", "ubicacion": "Ubicación", "pago": "Remuneración",
           "tipo": "Tipo", "fuente": "Página"}
SALUDO = ("Hola. Escríbeme tu carrera (por ejemplo: <b>informática</b>) y te muestro "
          "las ofertas de práctica que encuentre en Chile.\n\n/avisos informatica: te aviso de ofertas nuevas\n"
          "/guardadas: tus ofertas guardadas\n/cancelar: detener los avisos")
e = html.escape
TOKEN = ""
chats = {}
datos = {"urls": {}, "guardadas": {}, "avisos": {}}
candado = threading.RLock()


def api(metodo, **datos):
    try:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/{metodo}", json=datos, timeout=60).json()
    except (requests.RequestException, ValueError) as ex:
        # El error de requests trae la URL con el token: no se imprime
        raise RuntimeError(f"{metodo}: sin conexión ({type(ex).__name__})") from None
    if not r.get("ok"):
        raise RuntimeError(f"{metodo}: {r.get('description')}")
    return r["result"]


def enviar(chat, texto, botones=None, msg=None):
    """Envía un mensaje, o actualiza el mensaje msg si se indica."""
    datos = {"chat_id": chat, "text": texto, "parse_mode": "HTML", "link_preview_options": {"is_disabled": True},
             "reply_markup": {"inline_keyboard": botones or []}}
    if not msg:
        api("sendMessage", **datos)
        return
    try:
        api("editMessageText", message_id=msg, **datos)
    except RuntimeError as ex:
        if "not modified" not in str(ex):
            api("sendMessage", **datos)


def boton(texto, dato):
    return {"text": texto, "callback_data": dato}


# ---------- Datos que sobreviven a reinicios ----------

def guardar_datos():
    temporal = ARCHIVO_DATOS.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    temporal.replace(ARCHIVO_DATOS)


def cargar_datos():
    if ARCHIVO_DATOS.exists():
        datos.update(json.loads(ARCHIVO_DATOS.read_text(encoding="utf-8")))


def registrar(url):
    """Código corto de una oferta, para usarlo en los botones."""
    codigo = hashlib.sha1(url.encode()).hexdigest()[:12]
    with candado:
        datos["urls"][codigo] = url
        while len(datos["urls"]) > 3000:
            datos["urls"].pop(next(iter(datos["urls"])))
    return codigo


# ---------- Resultados y filtros ----------

def valores(oferta, clave):
    v = oferta["fuente"] if clave == "fuente" else oferta.get("filtros", {}).get(clave, "")
    return v.split(" / ") if clave == "modalidad" else [v]


def filtrar(ofertas, activos):
    """Dentro de un filtro basta con una opción marcada; entre filtros se deben cumplir todos."""
    def pasa(o):
        for clave, elegido in activos.items():
            if clave == "palabra":
                texto = " ".join([o["titulo"], o["detalle"], o.get("campos", {}).get("Empresa", "")])
                if b.normalizar(elegido) not in b.normalizar(texto):
                    return False
            elif not set(elegido) & set(valores(o, clave)):
                return False
        return True
    return [(i, o) for i, o in enumerate(ofertas) if pasa(o)]


def opciones(ofertas, clave):
    return sorted({v for o in ofertas for v in valores(o, clave) if v})[:40]


def resumen(activos):
    nombres = {**FILTROS, "palabra": "Palabra"}
    return "\n".join(f"{nombres[k]}: {e(v if k == 'palabra' else ', '.join(v))}" for k, v in activos.items())


def linea(n, o):
    f = o.get("filtros", {})
    info = [o.get("campos", {}).get("Empresa") or o["detalle"], f.get("ubicacion"),
            f.get("modalidad"), f.get("pago"), o["fuente"]]
    info = ", ".join(x[:60] for x in info if x and x not in ("No indicado", "No indicada"))
    return f"<b>{n}. {e(o['titulo'][:150])}</b>\n{e(info)}"


def mostrar(chat, inicio=0, msg=None):
    estado = chats[chat]
    activos, sid = estado["activos"], estado["id"]
    estado["inicio"] = inicio
    lista = filtrar(estado["ofertas"], activos)
    pagina = list(enumerate(lista[inicio:inicio + POR_PAGINA], inicio + 1))
    botones = [[boton(str(n), f"d:{sid}:{i}") for n, (i, _) in pagina]] if pagina else []
    paso = []
    if inicio:
        paso.append(boton("Anteriores", f"m:{sid}:{max(0, inicio - POR_PAGINA)}"))
    if inicio + POR_PAGINA < len(lista):
        paso.append(boton("Ver más", f"m:{sid}:{inicio + POR_PAGINA}"))
    if paso:
        botones.append(paso)
    fila = [boton(f"Filtrar ({len(activos)})" if activos else "Filtrar", f"f:{sid}")]
    if activos:
        fila.append(boton("Limpiar filtros", f"x:{sid}"))
    botones += [fila, [boton("Avisarme de ofertas nuevas", f"a:{sid}")]]
    ocultas = len(estado.get("ocultas", []))
    if ocultas:
        botones.append([boton(f"Mostrar las {ocultas} ocultas por la IA", f"i:{sid}")])
    cabecera = f"{len(lista)} de {len(estado['ofertas'])} ofertas para {e(estado['carrera'])}."
    if ocultas:
        cabecera += f"\nLa IA ocultó {ocultas} que no parecen de tu carrera."
    if activos:
        cabecera += "\n" + resumen(activos)
    pie = "Toca un número para ver los detalles." if pagina else "No hay ofertas con esos filtros."
    enviar(chat, "\n\n".join([cabecera, *(linea(n, o) for n, (_, o) in pagina), pie]), botones, msg)


def menu_filtros(chat, msg):
    estado = chats[chat]
    sid, activos = estado["id"], estado["activos"]
    botones = [boton(nombre, f"c:{sid}:{k}") for k, nombre in FILTROS.items()]
    botones.append(boton("Palabra o empresa", f"w:{sid}"))
    filas = [botones[i:i + 2] for i in range(0, len(botones), 2)]
    filas.append([boton("Ver resultados", f"m:{sid}:0")])
    enviar(chat, "¿Qué quieres filtrar?" + ("\n\n" + resumen(activos) if activos else ""), filas, msg)


def menu_valores(chat, clave, msg):
    estado = chats[chat]
    sid, marcados = estado["id"], estado["activos"].get(clave, [])
    otros = {k: v for k, v in estado["activos"].items() if k != clave}
    filas = []
    for i, valor in enumerate(opciones(estado["ofertas"], clave)):
        cuantas = len(filtrar(estado["ofertas"], {**otros, clave: [valor]}))
        marca = "✅ " if valor in marcados else ""
        filas.append([boton(f"{marca}{valor[:40]} ({cuantas})", f"v:{sid}:{clave}:{i}")])
    total = len(filtrar(estado["ofertas"], estado["activos"]))
    filas.append([boton("Otro filtro", f"f:{sid}"), boton(f"Ver resultados ({total})", f"m:{sid}:0")])
    enviar(chat, f"{FILTROS[clave]}: puedes marcar varias.", filas, msg)


# ---------- Detalle y guardadas ----------

def ver_detalle(chat, url, msg=None, volver=None):
    titulo, campos, descripcion, error = d.leer(url)
    texto = f"<b>{e(str(titulo)[:200])}</b>\n\n"
    texto += "\n".join(f"{k}: {e(str(v)[:300])}" for k, v in campos.items())
    cuerpo = error or descripcion or "Sin descripción disponible."
    texto += f"\n\n{e(cuerpo[:1200])}{'…' if len(cuerpo) > 1200 else ''}"
    codigo = registrar(url)
    guardada = any(g["url"] == url for g in datos["guardadas"].get(str(chat), []))
    botones = [[{"text": "Ver original y postular", "url": url}],
               [boton("Quitar de guardadas" if guardada else "Guardar", f"g:{codigo}")]]
    if ia.disponible() and not error:
        botones.insert(1, [boton("Resumir con IA", f"ia:{codigo}")])
    if volver:
        botones[-1].append(boton("Volver", volver))
    enviar(chat, texto, botones, msg)


def resumir_ia(chat, url):
    titulo, campos, descripcion, error = d.leer(url)
    if error:
        enviar(chat, e(error))
        return
    api("sendChatAction", chat_id=chat, action="typing")
    try:
        texto = ia.resumir(url, titulo, campos, descripcion)
    except RuntimeError as ex:
        enviar(chat, e(str(ex)))
        return
    enviar(chat, f"<b>Resumen IA: {e(str(titulo)[:150])}</b>\n\n{e(texto[:3500])}",
           [[{"text": "Ver original y postular", "url": url}]])


def alternar_guardada(chat, url):
    with candado:
        lista = datos["guardadas"].setdefault(str(chat), [])
        antes = len(lista)
        lista[:] = [g for g in lista if g["url"] != url]
        if len(lista) < antes:
            aviso = "Quitada de tus guardadas."
        elif antes >= 30:
            aviso = "Ya tienes 30 guardadas. Quita alguna primero."
        else:
            lista.append({"url": url, "titulo": str(d.leer(url)[0])[:150]})
            aviso = "Guardada. Revísalas con /guardadas"
        guardar_datos()
    return aviso


def ver_guardadas(chat):
    lista = datos["guardadas"].get(str(chat), [])
    if not lista:
        enviar(chat, "No tienes ofertas guardadas. Abre una y toca Guardar.")
        return
    filas = [[boton(g["titulo"][:60], f"o:{registrar(g['url'])}")] for g in lista]
    enviar(chat, "Tus ofertas guardadas:", filas)


# ---------- Búsqueda y avisos ----------

def obtener(carrera):
    ofertas, avisos = b.buscar(carrera)
    for aviso in avisos:
        print("Aviso -", aviso)
    d.agregar_datos(ofertas)
    return ia.filtrar_carrera(carrera, d.limpiar(ofertas))  # (relacionadas, ocultas por la IA)


def buscar(chat, carrera):
    if time.time() - chats.get(chat, {}).get("momento", 0) < ESPERA:
        enviar(chat, "Espera unos segundos antes de buscar otra vez.")
        return
    estado = {"momento": time.time(), "ofertas": [], "id": 0, "carrera": carrera, "activos": {}}
    chats[chat] = estado
    enviar(chat, f"Buscando prácticas de {e(carrera)}…")
    ofertas, ocultas = obtener(carrera)
    estado.update(ofertas=ofertas, ocultas=ocultas, id=int(time.time()))
    if ofertas:
        mostrar(chat)
    else:
        enlaces = "\n".join(f'<a href="{e(u)}">{n}</a>' for n, u in b.enlaces_manuales(carrera).items())
        enviar(chat, f"No encontré ofertas. Prueba otra palabra o revisa estos portales:\n{enlaces}")


def vistas_de(ofertas):
    return [x for o in ofertas for x in (o["url"], d.clave(o))]


def suscribir(chat, carrera, ofertas=None):
    if ofertas is None:
        ofertas = sum(obtener(carrera), [])
    with candado:
        datos["avisos"][str(chat)] = {"carrera": carrera, "vistas": vistas_de(ofertas), "revisado": time.time()}
        guardar_datos()
    enviar(chat, f"Listo. Te escribiré cuando aparezcan prácticas nuevas de {e(carrera)}. "
                 f"Reviso cada {HORAS_AVISOS} horas. Para detenerlo: /cancelar")


def revisar_avisos():
    pendientes = [(c, dict(a)) for c, a in list(datos["avisos"].items())
                  if time.time() - a["revisado"] >= HORAS_AVISOS * 3600]
    encontradas = {}
    for chat, aviso in pendientes:
        carrera = aviso["carrera"]
        if carrera not in encontradas:
            encontradas[carrera] = obtener(carrera)[0]
        vistas = set(aviso["vistas"])
        nuevas = [o for o in encontradas[carrera] if o["url"] not in vistas and d.clave(o) not in vistas]
        try:
            if nuevas:
                filas = [[boton(str(n), f"o:{registrar(o['url'])}") for n, o in enumerate(nuevas[:POR_PAGINA], 1)]]
                texto = "\n\n".join([f"{len(nuevas)} ofertas nuevas de {e(carrera)}:",
                                      *(linea(n, o) for n, o in enumerate(nuevas[:POR_PAGINA], 1))])
                if len(nuevas) > POR_PAGINA:
                    texto += f"\n\nEscribe {e(carrera)} para verlas todas."
                enviar(int(chat), texto, filas)
        except RuntimeError as ex:
            print(ex)
            if "blocked" in str(ex) or "not found" in str(ex):
                with candado:
                    datos["avisos"].pop(chat, None)
                    guardar_datos()
            continue
        with candado:
            actual = datos["avisos"].get(chat)
            if actual and actual["carrera"] == carrera:
                actual["vistas"] = list(dict.fromkeys(actual["vistas"] + vistas_de(nuevas)))[-1500:]
                actual["revisado"] = time.time()
                guardar_datos()


def ciclo_avisos():
    while True:
        time.sleep(600)
        try:
            revisar_avisos()
        except Exception as ex:
            print("Error en avisos:", type(ex).__name__, str(ex).replace(TOKEN, "***"))


# ---------- Mensajes ----------

def comando(chat, texto):
    nombre, _, resto = texto.partition(" ")
    nombre, resto = nombre.split("@")[0].lower(), resto.strip()[:60]
    if nombre == "/guardadas":
        ver_guardadas(chat)
    elif nombre == "/avisos" and resto:
        suscribir(chat, resto)
    elif nombre == "/avisos":
        aviso = datos["avisos"].get(str(chat))
        enviar(chat, f"Tienes avisos de {e(aviso['carrera'])}. Para detenerlos: /cancelar" if aviso
               else "Escribe /avisos seguido de tu carrera, por ejemplo: /avisos informatica")
    elif nombre == "/cancelar":
        with candado:
            datos["avisos"].pop(str(chat), None)
            guardar_datos()
        enviar(chat, "No te enviaré más avisos.")
    else:
        enviar(chat, SALUDO)


def pulsar(q):
    chat, msg = q["message"]["chat"]["id"], q["message"]["message_id"]
    tipo, *resto = q["data"].split(":")
    if tipo in ("g", "o", "ia"):  # funcionan aunque el bot se haya reiniciado
        url = datos["urls"].get(resto[0])
        if not url:
            api("answerCallbackQuery", callback_query_id=q["id"], text="Esa oferta ya no está disponible.")
        elif tipo == "ia":
            api("answerCallbackQuery", callback_query_id=q["id"], text="Resumiendo con IA…")
            threading.Thread(target=resumir_ia, args=(chat, url), daemon=True).start()
        elif tipo == "g":
            api("answerCallbackQuery", callback_query_id=q["id"], text=alternar_guardada(chat, url))
        else:
            api("answerCallbackQuery", callback_query_id=q["id"])
            ver_detalle(chat, url)
        return
    api("answerCallbackQuery", callback_query_id=q["id"])
    sid, *resto = resto
    estado = chats.get(chat)
    if not estado or str(estado["id"]) != sid:
        enviar(chat, "Esa búsqueda ya no está disponible. Escribe tu carrera de nuevo.")
        return
    estado.pop("espera_palabra", None)
    if tipo == "d":
        ver_detalle(chat, estado["ofertas"][int(resto[0])]["url"], msg, f"m:{sid}:{estado['inicio']}")
    elif tipo == "m":
        mostrar(chat, int(resto[0]), msg)
    elif tipo == "f":
        menu_filtros(chat, msg)
    elif tipo == "c":
        menu_valores(chat, resto[0], msg)
    elif tipo == "v":
        clave, valor = resto[0], opciones(estado["ofertas"], resto[0])[int(resto[1])]
        marcados = estado["activos"].get(clave, [])
        marcados = [v for v in marcados if v != valor] if valor in marcados else marcados + [valor]
        if marcados:
            estado["activos"][clave] = marcados
        else:
            estado["activos"].pop(clave, None)
        menu_valores(chat, clave, msg)
    elif tipo == "x":
        estado["activos"].clear()
        mostrar(chat, 0, msg)
    elif tipo == "w":
        estado["espera_palabra"] = True
        enviar(chat, "Escribe la palabra o empresa que quieres buscar dentro de estos resultados.", msg=msg)
    elif tipo == "a":
        suscribir(chat, estado["carrera"], estado["ofertas"] + estado.get("ocultas", []))
    elif tipo == "i":  # volver a incluir lo que la IA ocultó
        estado["ofertas"] += estado.get("ocultas", [])
        estado["ocultas"] = []
        mostrar(chat, 0, msg)


def atender(update):
    try:
        procesar(update)
    finally:
        with candado:
            guardar_datos()


def procesar(update):
    try:
        if "callback_query" in update:
            pulsar(update["callback_query"])
            return
        mensaje = update.get("message", {})
        texto = mensaje.get("text", "").strip()
        if not texto:
            return
        chat = mensaje["chat"]["id"]
        if texto.startswith("/"):
            comando(chat, texto)
        elif chats.get(chat, {}).pop("espera_palabra", False):
            chats[chat]["activos"]["palabra"] = texto[:40]
            mostrar(chat)
        else:
            buscar(chat, texto[:60])
    except Exception as ex:  # un error con una persona no debe apagar el bot
        print("Error:", type(ex).__name__, str(ex).replace(TOKEN, "***"))


def obtener_token():
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    if not token and ARCHIVO_TOKEN.exists():
        token = ARCHIVO_TOKEN.read_text(encoding="utf-8").strip()
    if not token and sys.stdin and sys.stdin.isatty():
        token = input("Pega el token que te dio @BotFather y presiona Enter: ").strip()
        if token:
            ARCHIVO_TOKEN.write_text(token, encoding="utf-8")
    if not token:
        sys.exit("Falta el token (variable TELEGRAM_TOKEN o archivo token.txt).")
    return token


def main():
    global TOKEN
    TOKEN = obtener_token()
    cargar_datos()
    try:
        print(f"Bot activo: https://t.me/{api('getMe')['username']}")
    except RuntimeError as ex:
        sys.exit(f"{ex}\nRevisa tu internet y el token (si está mal, borra token.txt).")
    threading.Thread(target=ciclo_avisos, daemon=True).start()
    siguiente = 0
    with ThreadPoolExecutor(max_workers=4) as grupo:
        while True:
            try:
                for update in api("getUpdates", offset=siguiente, timeout=30):
                    siguiente = update["update_id"] + 1
                    grupo.submit(atender, update)
            except RuntimeError as ex:
                print(ex)
                time.sleep(5)


if __name__ == "__main__":
    main()
