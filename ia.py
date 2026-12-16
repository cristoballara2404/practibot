"""Resumen y filtro de ofertas con IA (Google Gemini). Necesita la variable GEMINI_API_KEY."""
import json
import os
import time

import requests

MODELO = os.getenv("GEMINI_MODELO", "gemini-2.5-flash")
URL = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
INSTRUCCIONES = (
    "Eres un orientador laboral para estudiantes en Chile. Resume esta oferta de práctica "
    "en español, breve y concreto, con exactamente estas 4 secciones en texto plano:\n"
    "Requisitos clave: (máximo 3 puntos)\n"
    "Condiciones: modalidad, ubicación, duración y si es remunerada\n"
    "Qué destacar en tu CV: (2 consejos concretos)\n"
    "Ojo: algo importante o dudoso de la oferta, o 'Nada que destacar'\n"
    "Si un dato no aparece, escribe 'No indicado'. No inventes información."
)
CACHE = {}
INSTRUCCIONES_FILTRO = (
    "Recibes una carrera y una lista numerada de ofertas de práctica en Chile. Indica cuáles "
    "claramente NO sirven a un estudiante de esa carrera (por ejemplo, una práctica de enfermería "
    "para alguien de informática). Considera áreas afines como válidas. Si el título es genérico "
    "o tienes dudas, NO la descartes. Responde solo un arreglo JSON con los números a descartar, "
    "por ejemplo [2, 7]. Si todas sirven, responde []."
)
LOTE = 80
VEREDICTOS = {}  # (carrera, url) -> True si la oferta se relaciona con la carrera


def disponible():
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def _llamar(cuerpo, clave):
    """Envía la consulta a Gemini y devuelve el texto. Lanza RuntimeError si la llamada falla."""
    for intento in range(2):
        try:
            r = requests.post(URL.format(modelo=MODELO), json=cuerpo, timeout=60,
                              headers={"x-goog-api-key": clave})
        except requests.RequestException:
            raise RuntimeError("No se pudo conectar con la IA. Intenta de nuevo.") from None
        if r.status_code == 429 and intento == 0:
            time.sleep(5)
            continue
        break
    if r.status_code == 429:
        raise RuntimeError("La IA está ocupada (límite de uso). Prueba en un minuto.")
    if not r.ok:
        raise RuntimeError(f"La IA respondió con un error ({r.status_code}).")
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def filtrar_carrera(carrera, ofertas):
    """Separa las ofertas en (relacionadas, descartadas) según la carrera.

    Si la IA no está configurada o falla, no descarta nada: es preferible mostrar
    una oferta de más que esconder una buena.
    """
    clave = os.getenv("GEMINI_API_KEY", "").strip()
    carrera = carrera.strip().lower()
    if not clave or not carrera:
        return list(ofertas), []
    pendientes = [o for o in ofertas if (carrera, o["url"]) not in VEREDICTOS]
    for inicio in range(0, len(pendientes), LOTE):
        lote = pendientes[inicio:inicio + LOTE]
        lista = "\n".join(
            f"{n}. {o['titulo'][:150]}" + (f" | {empresa[:60]}" if (empresa := _empresa(o)) else "")
            for n, o in enumerate(lote, 1))
        cuerpo = {"system_instruction": {"parts": [{"text": INSTRUCCIONES_FILTRO}]},
                  "contents": [{"role": "user", "parts": [{"text": f"Carrera: {carrera}\n\nOfertas:\n{lista}"}]}],
                  "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
        try:
            numeros = json.loads(_llamar(cuerpo, clave))
            if not isinstance(numeros, list) or not all(type(n) is int and 1 <= n <= len(lote) for n in numeros):
                raise ValueError("respuesta inesperada")
        except (RuntimeError, KeyError, IndexError, TypeError, ValueError) as ex:
            print("Filtro IA omitido:", ex)
            continue  # este lote queda sin veredicto y se muestra completo
        if len(numeros) > len(lote) * 0.8:  # descartar casi todo suele ser un error de la IA
            print("Filtro IA omitido: descartaba casi todas las ofertas")
            continue
        if len(VEREDICTOS) > 5000:
            VEREDICTOS.clear()
        for n, o in enumerate(lote, 1):
            VEREDICTOS[(carrera, o["url"])] = n not in numeros
    relacionadas = [o for o in ofertas if VEREDICTOS.get((carrera, o["url"]), True)]
    descartadas = [o for o in ofertas if not VEREDICTOS.get((carrera, o["url"]), True)]
    return relacionadas, descartadas


def _empresa(oferta):
    return oferta.get("campos", {}).get("Empresa") or oferta.get("detalle") or ""


def resumir(url, titulo, campos, descripcion):
    """Devuelve el resumen en texto plano. Lanza RuntimeError con un mensaje para el usuario."""
    if url in CACHE:
        return CACHE[url]
    clave = os.getenv("GEMINI_API_KEY", "").strip()
    if not clave:
        raise RuntimeError("La IA no está configurada (falta GEMINI_API_KEY).")
    oferta = f"Título: {titulo}\n" + "\n".join(f"{k}: {v}" for k, v in campos.items())
    oferta += f"\n\nDescripción:\n{descripcion[:6000]}"
    cuerpo = {"system_instruction": {"parts": [{"text": INSTRUCCIONES}]},
              "contents": [{"role": "user", "parts": [{"text": oferta}]}],
              "generationConfig": {"temperature": 0.3}}
    try:
        texto = _llamar(cuerpo, clave).strip()
    except (KeyError, IndexError, ValueError):
        raise RuntimeError("La IA no pudo resumir esta oferta.") from None
    texto = texto.replace("**", "").replace("* ", "• ")
    if len(CACHE) > 300:
        CACHE.clear()
    CACHE[url] = texto
    return texto
