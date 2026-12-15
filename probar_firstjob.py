"""Descubre qué parámetro de búsqueda usa FirstJob. Uso: python probar_firstjob.py"""
import re

import requests

import buscador_practicas as b


def ids(params):
    try:
        r = requests.get("https://firstjob.me/ofertas", params=params, headers=b.HEADERS, timeout=20)
    except requests.RequestException as e:
        return None, type(e).__name__
    return tuple(dict.fromkeys(re.findall(r"/oferta/(\d+)/", r.text))), r.url


base, _ = ids({})
print("sin parámetros:", len(base or ()), "ofertas")
for p in ["q", "search", "query", "keyword", "keywords", "busqueda", "texto", "s", "cargo", "text"]:
    a, _ = ids({p: "enfermeria"})
    c, url = ids({p: "informatica"})
    cambia = a is not None and c is not None and a != c
    print(f"{p:10} {'FUNCIONA' if cambia else 'no cambia'}  ({len(c or ())} ofertas)", url[:80] if cambia else "")
