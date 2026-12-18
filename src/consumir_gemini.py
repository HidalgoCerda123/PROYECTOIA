import os
import requests
from dotenv import load_dotenv

import time

load_dotenv()

#Constantes 
MODELO = "gemini-flash-latest"
URL_BASE = "https://generativelanguage.googleapis.com/v1beta/models/"
API_KEY = os.getenv("GEMINI_API_KEY")

#funcion para crear la solicitud 
def armar_peticion(pregunta, nombre_modelo=MODELO): #pregunta= "Confirma la conexion"
    if not pregunta:
        raise ValueError("La pregunta no puede estar vacía.")
    url = f"{URL_BASE}{nombre_modelo}:generateContent"  # la llave va en un header, no en la URL
    body = {
    "contents": [
        {
            "parts": [
                {"text": pregunta}
            ]
        }
    ]
    }
    return url, body
#arma_peticion_openai -> url, body

#error que vale la pena reintentar (sobrecarga, limite de uso, timeout)
class ErrorTransitorio(RuntimeError):
    pass

CODIGOS_TRANSITORIOS = (429, 500, 503, 504)

#funcion envia la peticion 
def enviar_peticion(url, body, timeout=30, headers=None):
    # headers permite enviar la llave en x-goog-api-key y no en la URL (las URL terminan en logs)
    if headers is None and API_KEY:
        headers = {"x-goog-api-key": API_KEY}
    try:
        respuesta= requests.post(url, json=body, timeout=timeout, headers=headers)
    except requests.exceptions.ConnectionError:
        raise ErrorTransitorio("No se pudo conectar con el servicio. Intenta de nuevo en unos momentos.")
    except requests.exceptions.Timeout:
        raise ErrorTransitorio("Se agoto el tiempo. Intenta de nuevo en unos momentos.")

    if respuesta.status_code in CODIGOS_TRANSITORIOS:
        raise ErrorTransitorio(f"Servicio no disponible por ahora. Status Code: {respuesta.status_code}")
    if respuesta.status_code != 200:
        raise RuntimeError(f"Error en la solicitud. Status Code: {respuesta.status_code}")
    
    try:
        return respuesta.json()
    except requests.exceptions.JSONDecodeError:
        raise RuntimeError("La respuesta del servicio no llego en el formato esperado.") 

#funcion procesa y extrae dato 
def extraer_texto(datos):
    """Une todas las partes de texto del primer candidato (Gemini puede partir la respuesta en varias);
    omite las partes de razonamiento interno (thought)."""
    try:
        partes = datos["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError):
        raise RuntimeError("La respuesta no recibe el texto generado en el lugar definido.")
    texto = "".join(p["text"] for p in partes if "text" in p and not p.get("thought"))
    if not texto:
        raise RuntimeError("La respuesta no recibe el texto generado en el lugar definido.")
    return texto
    
def obtener_dato_prueba(pregunta):
    url, body = armar_peticion(pregunta)

    inicio = time.perf_counter() #inicia contador de tiempo

    datos = enviar_peticion(url, body)
    fin = time.perf_counter() #termina contador de tiempo
    latencia= fin - inicio
    print(f"Latencia: {latencia:.2f} segundos")

    costo = calcular_costo(datos, 0.00000075, 0.00000375)
    print(f"Costo de la solicitud: ${costo:.6f} USD")
    return extraer_texto(datos)

def calcular_costo(datos, precio_entrada, precio_salida):
    uso = datos["usageMetadata"]
    tokens_entrada = uso["promptTokenCount"]
    tokens_salida = uso["candidatesTokenCount"]
    tokens_razonamiento = uso["thoughtsTokenCount"]
    costo = (tokens_entrada * precio_entrada) + ((tokens_salida + tokens_razonamiento) * precio_salida)
    return costo


if __name__ == "__main__":
        try:
                print(obtener_dato_prueba("Confirma en una frase corta que esta conexion funciona correctamente"))
        except (ValueError, RuntimeError) as error:
                print("No se pudo completar la petición: ", error)

