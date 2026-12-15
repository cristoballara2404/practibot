"""Muestra qué responde cada portal. Uso: python diagnostico.py informatica"""
import re
import sys

import requests
from bs4 import BeautifulSoup

import buscador_practicas as b

carrera = " ".join(sys.argv[1:]) or "informatica"
q = b.quote_plus(f"practica {carrera}")
slug = b.quote(b.normalizar(f"practica {carrera}").replace(" ", "-"))
URLS = {
    "computrabajo": f"https://cl.computrabajo.com/trabajo-de-{slug}",
    
    "firstjob": b.GENERICOS["FirstJob"].format(q=q, slug=slug),
    "getonboard": f"https://www.getonbrd.com/api/v0/search/jobs?query={q}&country_code=CL&per_page=50",
}
for nombre, url in URLS.items():
    print(f"\n=== {nombre}: {url}")
    try:
        r = requests.get(url, headers=b.HEADERS, timeout=20)
    except requests.RequestException as e:
        print("  error:", type(e).__name__, str(e)[:150])
        continue
    print(f"  estado {r.status_code}, {len(r.content)} bytes, termina en {r.url[:90]}")
    if nombre == "getonboard":
        try:
            datos = r.json().get("data", [])
            print(f"  ofertas en la API: {len(datos)}")
            for j in datos[:5]:
                print("   -", j.get("attributes", {}).get("title"))
        except ValueError:
            print("  no es JSON:", r.text[:150].replace("\n", " "))
        continue
    sopa = BeautifulSoup(r.text, "html.parser")
    print("  título de la página:", (sopa.title.string or "").strip()[:100] if sopa.title else "-")
    enlaces = [(" ".join(a.get_text(" ").split()), a["href"]) for a in sopa.find_all("a", href=True)]
    con = [(t, h) for t, h in enlaces if b.es_practica(t)]
    print(f"  enlaces: {len(enlaces)}, con 'práctica' en el texto: {len(con)}")
    for t, h in con[:5]:
        print(f"   - {t[:60]} -> {h[:80]}")
    print("  ¿pide verificación?", bool(re.search(r"captcha|cloudflare|robot|just a moment", r.text, re.I)))
