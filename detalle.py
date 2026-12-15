"""Lee una oferta y arma la pestaña con sus detalles."""
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from urllib.parse import urlparse

from bs4 import BeautifulSoup

import buscador_practicas as b
from estilo import HEAD

SITIOS = ("chiletrabajos.cl", "computrabajo.com", "getonbrd.com", "jooble.org", "firstjob.me",
          "acciontrabajo.cl", "trabajando.cl")


def permitido(url):
    p = urlparse(url)
    host = p.hostname or ""
    return p.scheme == "https" and any(host == s or host.endswith("." + s) for s in SITIOS)


def texto(fragmento):
    sopa = BeautifulSoup(html.unescape(str(fragmento)), "html.parser")
    for t in sopa(["br", "p", "li", "div", "h2", "h3", "h4", "tr"]):
        t.append("\n")
    lineas = (" ".join(l.split()) for l in sopa.get_text().split("\n"))
    return "\n".join(l for l in lineas if l)


def buscar_jobposting(dato):
    if isinstance(dato, list):
        return next(filter(None, map(buscar_jobposting, dato)), None)
    if isinstance(dato, dict):
        if "JobPosting" in str(dato.get("@type")):
            return dato
        return buscar_jobposting(dato.get("@graph", []))
    return None


def dic(valor):
    if isinstance(valor, list):
        valor = valor[0] if valor else {}
    return valor if isinstance(valor, dict) else {}


def extraer(pagina):
    sopa = BeautifulSoup(pagina, "html.parser")
    titulo = texto(sopa.h1 or sopa.title or "Oferta")
    campos, descripcion = {}, ""

    # 1) Datos estructurados (JSON-LD), si el portal los publica
    for script in sopa.find_all("script", type="application/ld+json"):
        try:
            job = buscar_jobposting(json.loads(script.string or "", strict=False))
        except ValueError:
            continue
        if not job:
            continue
        titulo = job.get("title") or titulo
        lugar = dic(dic(job.get("jobLocation")).get("address"))
        sueldo = dic(job.get("baseSalary"))
        monto = dic(sueldo.get("value"))
        campos = {
            "Empresa": dic(job.get("hiringOrganization")).get("name"),
            "Ubicación": ", ".join(str(lugar[k]) for k in ("addressLocality", "addressRegion") if lugar.get(k)),
            "Sueldo": monto.get("value") or monto.get("minValue"),
            "Publicada": str(job.get("datePosted", ""))[:10],
            "Cierra": str(job.get("validThrough", ""))[:10],
            "Tipo": ", ".join(TIPOS.get(str(t), str(t)) for t in
                              (job.get("employmentType") if isinstance(job.get("employmentType"), list)
                               else [job.get("employmentType")]) if t),
            "Modalidad": "Remota" if job.get("jobLocationType") == "TELECOMMUTE" else "",
        }
        descripcion = texto(job.get("description", ""))
        break

    # 2) Respaldo: tabla de datos y bloque "Descripción" de la página
    for basura in sopa(["script", "style", "nav", "header", "footer", "form", "aside"]):
        basura.decompose()
    nombres = {"buscado": "Empresa", "ubicacion": "Ubicación", "salario": "Sueldo", "fecha": "Publicada",
               "expira": "Cierra", "duracion": "Duración", "tipo": "Tipo", "modalidad": "Modalidad"}
    for fila in sopa.find_all("tr"):
        celdas = [texto(c) for c in fila.find_all(["td", "th"], recursive=False)]
        if len(celdas) == 2 and b.normalizar(celdas[0]) in nombres:
            nombre = nombres[b.normalizar(celdas[0])]
            campos[nombre] = campos.get(nombre) or celdas[1]
    if not descripcion:
        marca = sopa.find(["h2", "h3", "h4"], string=re.compile("descripci", re.I))
        bloque = marca.parent if marca else (sopa.find("main") or sopa.find("article") or sopa.body or sopa)
        descripcion = texto(bloque)[:6000]
    return titulo, {k: v for k, v in campos.items() if v}, descripcion


ORDEN = ["Empresa", "Ubicación", "Publicada", "Cierra", "Duración", "Tipo", "Modalidad", "Gratificación"]
TIPOS = {"FULL_TIME": "Jornada completa", "PART_TIME": "Jornada parcial", "INTERN": "Práctica",
         "CONTRACTOR": "Contrato por obra", "TEMPORARY": "Temporal", "OTHER": "Otro"}
PAGO = re.compile(r"gratificaci|remunera|asignaci[oó]n|colaci[oó]n|movilizaci[oó]n|\bbonos?\b|"
                  r"\bsueldo|\brenta\b|aporte econ|\$ ?\d", re.I)


def completar(campos, descripcion):
    """Completa lo que el portal no entrega como dato, leyendo el texto de la oferta."""
    campos = dict(campos)
    nota = " (según el texto)"
    if "Duración" not in campos or b.normalizar(str(campos["Duración"])) == "a definir":
        m = (re.search(r"duraci[oó]n[^\n.]{0,40}?(\d+(?: ?(?:a|-) ?\d+)? ?(?:meses|semanas|horas))", descripcion, re.I)
             or re.search(r"(\d+(?: ?(?:a|-) ?\d+)? ?(?:meses|horas cronol[oó]gicas|horas de pr[aá]ctica))(?! de experiencia)",
                          descripcion, re.I))
        if m:
            campos["Duración"] = m.group(1) + nota
    if "Modalidad" not in campos:
        t = b.normalizar(descripcion)
        formas = [nombre for nombre, patron in (("Híbrida", r"\bhibrid"), ("Remota", r"\bremot|teletrabajo"),
                                                ("Presencial", r"\bpresencial")) if re.search(patron, t)]
        if formas:
            campos["Modalidad"] = " / ".join(formas) + nota
    # Frases textuales sobre pago, para no confundir "sin remuneración" con un sí
    frases = [f.strip(" -•·*") for f in re.split(r"\n|(?<=[.!?;]) ", descripcion) if PAGO.search(f)]
    sueldo = str(campos.pop("Sueldo", ""))
    partes = [] if b.normalizar(sueldo) in ("", "0", "en detalles", "a convenir") else [sueldo]
    partes += list(dict.fromkeys(frases))[:4]
    if partes:
        campos["Gratificación"] = "\n".join(partes)
    return {k: campos.get(k, "No indicado") for k in ORDEN}


CACHE = {}


def leer(url):
    """Devuelve (título, campos, descripción, error). Guarda cada lectura 30 minutos."""
    momento, dato = CACHE.get(url, (0, None))
    if time.time() - momento < 1800:
        return dato
    try:
        r = b.descargar(url)
        if not permitido(r.url):
            raise ValueError("la oferta redirige a otro sitio")
        titulo, campos, descripcion = extraer(r.content)
    except (b.requests.RequestException, ValueError) as ex:
        return "Oferta", {}, "", f"No se pudieron leer los detalles ({ex}). Ábrela en el sitio original."
    dato = titulo, completar(campos, descripcion), descripcion, ""
    if len(CACHE) > 800:  # la VM tiene poca memoria
        CACHE.clear()
    CACHE[url] = (time.time(), dato)
    return dato


def categoria_pago(texto_pago):
    t = b.normalizar(texto_pago)
    if t == "no indicado":
        return "No indicada"
    if re.search(r"sin remuneracion|no remunerad|sin (goce|pago)|no (se )?(ofrece|considera|incluye|contempla)", t):
        return "Sin pago"
    return "Menciona pago"


def agregar_datos(ofertas):
    """Lee las ofertas en paralelo para poder filtrarlas."""
    with ThreadPoolExecutor(max_workers=5) as grupo:
        lecturas = grupo.map(leer, [o["url"] for o in ofertas])
        for oferta, (_, campos, descripcion, _) in zip(ofertas, lecturas):
            campos = {k: str(v) for k, v in campos.items()}
            if campos.get("Empresa", "No indicado") == "No indicado" and oferta["detalle"]:
                campos["Empresa"] = oferta["detalle"]
            ubicacion = re.sub(r"\s+CL$", "", campos.get("Ubicación", "No indicado").split(",")[0]).strip()
            modalidad = campos.get("Modalidad", "No indicado").replace(" (según el texto)", "")
            oferta["campos"] = campos
            if oferta.get("terminos"):
                texto_completo = b.normalizar(oferta["titulo"] + " " + (descripcion or ""))
                oferta["coincide"] = any(re.search(r"\b" + re.escape(t) + r"\b", texto_completo)
                                         for t in oferta["terminos"])
            oferta["filtros"] = {
                "ubicacion": ubicacion,
                "modalidad": "No indicada" if modalidad == "No indicado" else modalidad,
                "pago": categoria_pago(campos.get("Gratificación", "No indicado")),
                "tipo": campos.get("Tipo", "No indicado"),
            }


def vencida(oferta):
    m = re.search(r"\d{4}-\d{2}-\d{2}", oferta.get("campos", {}).get("Cierra", ""))
    return bool(m) and m.group() < date.today().isoformat()


def clave(oferta):
    """Identifica la misma oferta publicada en dos portales. Sin empresa no se puede saber."""
    empresa = oferta.get("campos", {}).get("Empresa") or oferta["detalle"]
    if not empresa or empresa == "No indicado":
        return oferta["url"]
    return re.sub(r"[^a-z0-9]", "", b.normalizar(oferta["titulo"])) + "|" + re.sub(r"[^a-z0-9]", "", b.normalizar(empresa))


def limpiar(ofertas):
    unicas = {}
    for o in ofertas:
        if not vencida(o) and (not o.get("terminos") or o.get("coincide")):
            unicas.setdefault(clave(o), o)
    return list(unicas.values())


def pagina_detalle(url):
    e = html.escape
    titulo, campos, descripcion, error = leer(url)
    filas = "".join(
        f"<dt>{e(k)}</dt><dd>" + (f"<mark>{e(str(v))}</mark>" if k == "Gratificación" and categoria_pago(str(v)) == "Menciona pago"
                                  else e(str(v))) + "</dd>" for k, v in campos.items())
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(str(titulo))}</title>
{HEAD}</head><body>
<p><a href="/" onclick="if(history.length>1){{history.back();return false}}">&larr; Volver a los resultados</a></p>
<h1>{e(str(titulo))}</h1><dl>{filas}</dl>
<p><a class="boton" href="{e(url)}" rel="noreferrer">Ver original y postular</a></p>
<h2>Descripción y qué ofrece</h2>
<div class="texto">{e(error or descripcion or "Sin descripción disponible.")}</div>
</body></html>"""
