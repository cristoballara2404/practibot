"""Interfaz web local del buscador. Ejecutar: python app.py"""
import html
import os
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

import buscador_practicas as b
import detalle as d
from estilo import HEAD

HOST = os.getenv("HOST", "127.0.0.1")
PUERTO = int(os.getenv("PUERTO", "8000"))

FORMULARIO = """<form class="buscar" method="get" action="/"
 onsubmit="this.querySelector('button').textContent='Buscando…'">
<input name="carrera" value="{valor}" placeholder="Tu carrera, por ejemplo informática" aria-label="Carrera" required>
<button>Buscar</button></form>"""

INICIO = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Prácticas</title>{head}</head>
<body class="inicio"><h1>Encuentra tu <mark>práctica</mark></h1>{formulario}</body></html>"""


CACHE = {}


class Manejador(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/detalle":
            oferta = parse_qs(url.query).get("url", [""])[0]
            if d.permitido(oferta):
                self.responder(d.pagina_detalle(oferta))
            else:
                self.send_error(400)
            return
        if url.path != "/":
            self.send_error(404)
            return
        carrera = parse_qs(url.query).get("carrera", [""])[0].strip()[:80]
        formulario = FORMULARIO.format(valor=html.escape(carrera))
        if carrera:
            momento, pagina = CACHE.get(carrera, (0, ""))
            if time.time() - momento > 600:
                ofertas, avisos = b.buscar(carrera)
                d.agregar_datos(ofertas)
                ofertas = d.limpiar(ofertas)
                pagina = b.crear_pagina(carrera, ofertas, avisos,
                                        enlace=lambda u: "/detalle?url=" + quote(u, safe=""))
                pagina = pagina.replace("<h1>", formulario + "<h1>", 1)
                if ofertas:
                    CACHE[carrera] = (time.time(), pagina)
        else:
            pagina = INICIO.format(head=HEAD, formulario=formulario)
        self.responder(pagina)

    def responder(self, pagina):
        datos = pagina.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)


if __name__ == "__main__":
    servidor = ThreadingHTTPServer((HOST, PUERTO), Manejador)
    print(f"Abre http://localhost:{PUERTO}  (cierra esta ventana para detener)")
    if HOST == "127.0.0.1":
        threading.Timer(1, webbrowser.open, [f"http://localhost:{PUERTO}"]).start()
    servidor.serve_forever()
