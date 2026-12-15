"""Buscador de prácticas laborales en Chile.

Instalar:  pip install requests beautifulsoup4
Usar:      python buscador_practicas.py informatica
"""
import html
import re
import sys
import unicodedata
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, quote_plus, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from estilo import HEAD

HEADERS = {"User-Agent": "Mozilla/5.0 (buscador personal de practicas)",
           "Accept-Language": "es-CL,es;q=0.9"}
ES_PRACTICA = re.compile(r"\b(practica|practicante|pasantia|pasante|intern|internship)\b")
# "Buenas prácticas" o "con práctica" no son ofertas de práctica
FALSO = re.compile(r"buenas practicas")


def normalizar(texto):
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.lower().strip()


def es_practica(titulo):
    t = normalizar(titulo)
    return bool(ES_PRACTICA.search(t)) and not FALSO.search(t)


def descargar(url, **kwargs):
    r = requests.get(url, headers=HEADERS, timeout=20, **kwargs)
    r.raise_for_status()
    return r


def extraer_enlaces(pagina, base, patron, fuente):
    """Toma los enlaces cuya URL tiene forma de oferta y cuyo título es de práctica."""
    ofertas = []
    for a in BeautifulSoup(pagina, "html.parser").find_all("a", href=True):
        url = urljoin(base, a["href"]).split("#")[0]
        titulo = " ".join(a.get_text(" ").split())
        if re.search(patron, url) and es_practica(titulo):
            ofertas.append({"titulo": titulo, "url": url, "fuente": fuente, "detalle": ""})
    return ofertas


# ---------- Fuentes. Para agregar una página, crea otra función así ----------

def chiletrabajos(carrera):
    base = "https://www.chiletrabajos.cl/encuentra-un-empleo"
    r = descargar(base, params={"2": f"practica {carrera}", "filterSearch": "Buscar"})
    return extraer_enlaces(r.text, base, r"chiletrabajos\.cl/trabajo/(?!postular)[^?]*\d+$",
                           "Chiletrabajos")


def computrabajo(carrera):
    slug = quote(normalizar(f"practica {carrera}").replace(" ", "-"))
    url = f"https://cl.computrabajo.com/trabajo-de-{slug}"
    return extraer_enlaces(descargar(url).text, url, r"/ofertas-de-trabajo/", "Computrabajo")


def getonboard(carrera):
    # API pública. Es un portal de tecnología: sirve sobre todo para carreras TI.
    r = descargar("https://www.getonbrd.com/api/v0/search/jobs",
                  params={"query": f"practica {carrera}", "country_code": "CL",
                          "per_page": 50, "expand": '["company"]'})
    ofertas = []
    for job in r.json().get("data", []):
        datos = job.get("attributes", {})
        titulo = datos.get("title", "")
        url = job.get("links", {}).get("public_url", "")
        if not url or not es_practica(titulo):
            continue
        empresa = datos.get("company") or {}
        nombre = (empresa.get("data") or {}).get("attributes", {}).get("name", "")
        ofertas.append({"titulo": titulo, "url": url, "fuente": "Get on Board", "detalle": nombre})
    return ofertas


# Portales leídos de forma genérica: se descarga su página de búsqueda y se toman los enlaces
# a ofertas (misma página, con números en la dirección) cuyo título es de práctica.
# Si un portal da "0 resultados", ajusta su dirección de búsqueda aquí.
GENERICOS = {
    "FirstJob": "https://www.firstjob.me/ofertas?q={q}",
}


# Portales cuya búsqueda no se puede usar por dirección: devuelven siempre la misma lista,
# así que cada oferta se revisa después leyendo su texto (ver detalle.agregar_datos).
SIN_BUSQUEDA = {"FirstJob"}


def generico(nombre, carrera):
    q = quote_plus(f"practica {carrera}")
    slug = quote(normalizar(f"practica {carrera}").replace(" ", "-"))
    url = GENERICOS[nombre].format(q=q, slug=slug)
    host = urlparse(url).hostname.removeprefix("www.")
    ofertas = [o for o in extraer_enlaces(descargar(url).text, url, r"", nombre)
               if (urlparse(o["url"]).hostname or "").removeprefix("www.") == host
               and re.search(r"\d", urlparse(o["url"]).path)
               and urlparse(o["url"]).path.rstrip("/") != urlparse(url).path.rstrip("/")]
    if nombre in SIN_BUSQUEDA:
        for o in ofertas:
            o["terminos"] = [normalizar(carrera)]
    return ofertas


def _fuente(nombre):
    def f(carrera):
        return generico(nombre, carrera)
    f.__name__ = nombre.lower()
    return f


FUENTES = [chiletrabajos, computrabajo, getonboard] + [_fuente(n) for n in GENERICOS]


def enlaces_manuales(carrera):
    """Portales que suelen bloquear bots: se dejan como búsqueda de un clic."""
    q = quote_plus(f"practica {carrera}")
    slug = quote(normalizar(f"practica {carrera}").replace(" ", "-"))
    return {
        "LinkedIn": f"https://www.linkedin.com/jobs/search/?keywords={q}&location=Chile",
        "Indeed": f"https://cl.indeed.com/jobs?q={q}",
        "Laborum": f"https://www.laborum.cl/empleos-busqueda-{slug}.html",
        "Jooble": f"https://cl.jooble.org/trabajo-{slug}",
        "Acciontrabajo": f"https://cl.acciontrabajo.com/ofertas-de-trabajo/?q={q}",
        "Trabajando": f"https://www.trabajando.cl/trabajo-empleo/{slug}",
    }


# (palabras que identifican la carrera, términos que se buscan)
SINONIMOS = [
    (r"informatic|computacion|software|\bti\b", ["informatica", "computacion", "ti", "programacion"]),
    (r"industrial", ["ingenieria industrial", "procesos", "logistica"]),
    (r"comercial|administracion", ["administracion", "ingenieria comercial", "finanzas"]),
    (r"contab|auditor", ["contabilidad", "auditoria"]),
    (r"psicolog|recursos humanos|rrhh", ["psicologia", "recursos humanos"]),
    (r"derecho|juridic", ["derecho", "juridica"]),
    (r"periodis|comunicacion|publicidad", ["periodismo", "comunicaciones", "marketing"]),
    (r"electri|electroni", ["electricidad", "electronica"]),
]


def terminos(carrera):
    t = normalizar(carrera)
    for patron, lista in SINONIMOS:
        if re.search(patron, t):
            return lista
    return [re.sub(r"^(ingenieria|tecnico)( civil| en ejecucion)?( en)? ", "", t) or t]


def buscar(carrera):
    ofertas, avisos, vistas = [], [], set()
    tareas = [(fuente, t) for fuente in FUENTES for t in terminos(carrera)]

    def correr(tarea):
        fuente, termino = tarea
        try:
            return fuente.__name__, fuente(termino), ""
        except (requests.RequestException, ValueError) as e:
            return fuente.__name__, [], str(e)

    with ThreadPoolExecutor(max_workers=4) as grupo:
        resultados = list(grupo.map(correr, tareas))
    for fuente in FUENTES:
        propios = [r for r in resultados if r[0] == fuente.__name__]
        errores = [r[2] for r in propios if r[2]]
        if not any(r[1] for r in propios):
            avisos.append(f"{fuente.__name__}: " + (f"no respondió ({errores[0]})" if errores else "0 resultados"))
        for _, nuevas, _ in propios:
            for o in nuevas:
                if o["url"] not in vistas:
                    vistas.add(o["url"])
                    ofertas.append(o)
                elif o.get("terminos"):  # misma oferta pedida con otro sinónimo
                    previa = next(x for x in ofertas if x["url"] == o["url"])
                    previa["terminos"] = list(dict.fromkeys(previa.get("terminos", []) + o["terminos"]))
    return ofertas, avisos


FILTROS = {"modalidad": "Modalidad", "ubicacion": "Ubicación", "pago": "Remuneración",
           "tipo": "Tipo", "fuente": "Página"}

SCRIPT = """<script>
const tarjetas = [...document.querySelectorAll("li[data-fuente]")];
const campos = [...document.querySelectorAll("#f, select[data-k]")];
const clave = "filtros" + location.search;
const partes = (li, k) => k === "modalidad" ? li.dataset[k].split(" / ") : [li.dataset[k]];
document.querySelectorAll("select[data-k]").forEach(s => {
  const valores = new Set(tarjetas.flatMap(li => partes(li, s.dataset.k)).filter(Boolean));
  [...valores].sort().forEach(v => s.add(new Option(v, v)));
  s.parentElement.hidden = valores.size === 0;
});
function filtrar() {
  let visibles = 0;
  tarjetas.forEach(li => {
    li.hidden = !campos.every(c => !c.value || (c.id === "f"
      ? li.textContent.toLowerCase().includes(c.value.toLowerCase())
      : partes(li, c.dataset.k).includes(c.value)));
    if (!li.hidden) visibles++;
  });
  document.getElementById("n").textContent = visibles;
  try { sessionStorage.setItem(clave, JSON.stringify(campos.map(c => c.value))); } catch (e) {}
}
try { JSON.parse(sessionStorage.getItem(clave) || "[]").forEach((v, i) => campos[i].value = v); } catch (e) {}
campos.forEach(c => c.oninput = filtrar);
document.getElementById("limpiar").onclick = () => { campos.forEach(c => c.value = ""); filtrar(); };
filtrar();
</script>"""


def crear_pagina(carrera, ofertas, avisos, enlace=lambda url: url):
    e = html.escape

    def tarjeta(o):
        filtros = {**o.get("filtros", {}), "fuente": o["fuente"]}
        datos = " ".join(f'data-{k}="{e(v)}"' for k, v in filtros.items())
        c = o.get("campos", {})
        datos_visibles = [c.get("Empresa") or o["detalle"], filtros.get("ubicacion"), filtros.get("modalidad")]
        meta = "".join(f"<span>{e(v)}</span>" for v in datos_visibles
                       if v and v not in ("No indicado", "No indicada"))
        if filtros.get("pago") == "Menciona pago":
            meta += "<span><mark>Menciona pago</mark></span>"
        elif filtros.get("pago") == "Sin pago":
            meta += "<span>Sin pago</span>"
        return (f'<li {datos}><a href="{e(enlace(o["url"]))}">{e(o["titulo"])}</a>'
                f'<div class="meta">{meta}<span>{e(o["fuente"])}</span></div></li>')

    tarjetas = "".join(map(tarjeta, ofertas)) or (
        "<li>No se encontraron ofertas. Prueba otra palabra o usa los enlaces de abajo.</li>")
    selects = "".join(f'<label>{nombre}<select data-k="{k}"><option value="">Todas</option></select></label>'
                      for k, nombre in FILTROS.items())
    manuales = "".join(f'<a href="{e(u)}" target="_blank">{n}</a>'
                          for n, u in enlaces_manuales(carrera).items())
    errores = "".join(f"<p><small>{e(a)}</small></p>" for a in avisos)
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Prácticas</title>
{HEAD}</head><body>
<h1>Prácticas: {e(carrera)}</h1>
<p class="suave">Mostrando <span id="n">{len(ofertas)}</span> de {len(ofertas)} ofertas, actualizado a las {datetime.now():%H:%M}</p>
<input id="f" placeholder="Filtrar por palabra o empresa">
<div class="filtros">{selects}<button type="button" id="limpiar">Limpiar filtros</button></div>
<ul>{tarjetas}</ul>
<footer><p>Buscar también en</p>{manuales}{errores}</footer>
{SCRIPT}</body></html>"""


def main():
    carrera = " ".join(sys.argv[1:]).strip() or input("Carrera (ej: informatica): ").strip()
    if not carrera:
        sys.exit("Debes indicar una carrera.")
    ofertas, avisos = buscar(carrera)
    for o in ofertas:
        print(f"[{o['fuente']}] {o['titulo']}\n   {o['url']}")
    for a in avisos:
        print("Aviso -", a)
    salida = Path(__file__).with_name("practicas.html")
    salida.write_text(crear_pagina(carrera, ofertas, avisos), encoding="utf-8")
    print(f"\n{len(ofertas)} ofertas. Abriendo {salida}")
    webbrowser.open(salida.resolve().as_uri())


if __name__ == "__main__":
    main()
