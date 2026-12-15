"""Resumen de ofertas con IA (Google Gemini). Necesita la variable GEMINI_API_KEY."""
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


def disponible():
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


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
    try:
        texto = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, ValueError):
        raise RuntimeError("La IA no pudo resumir esta oferta.") from None
    texto = texto.replace("**", "").replace("* ", "• ")
    if len(CACHE) > 300:
        CACHE.clear()
    CACHE[url] = texto
    return texto
