"""Genera los PDF de demostracion y tests/datos_demo.json. Deterministas: mismo contenido en cada corrida.

Cada PDF lleva una linea "PATENTE: X TIPO: Y VENCE: AAAA-MM-DD" que el lector simulado entiende
(servicio/logica.py::extraer_simulado) y que Gemini tambien puede leer en modo real.

Uso:  python tests/pdfs_demo/generar_pdfs.py
"""
import hashlib
import json
import os
import struct
import zlib

CARPETA = os.path.dirname(os.path.abspath(__file__))
DATOS_DEMO = os.path.join(CARPETA, "..", "datos_demo.json")

PDFS = {
    "soap_abcd12.pdf": ["Comprobante SOAP (documento de demostracion)", "PATENTE: ABCD12 TIPO: SOAP VENCE: 2099-03-31"],
    "soap_abcd12_nueva_fecha.pdf": ["Comprobante SOAP renovado (demostracion)", "PATENTE: ABCD12 TIPO: SOAP VENCE: 2100-03-31"],
    "permiso_efgh34.pdf": ["Permiso de circulacion (demostracion)",
                           "PATENTE: EFGH34 TIPO: Permiso de circulacion VENCE: 2099-03-31"],
    "permiso_abcd12.pdf": ["Permiso de circulacion (demostracion, ya vencido)",
                           "PATENTE: ABCD12 TIPO: Permiso de circulacion VENCE: 2020-03-31"],
    "padron_abcd12.pdf": ["Certificado de inscripcion (demostracion)", "PATENTE: ABCD12 TIPO: Padron VENCE: SIN"],
    "ilegible.pdf": ["Documento de demostracion sin datos de vehiculo."],
    "licencia_juan_perez.pdf": ["Licencia de conducir clase B (demostracion)",
                                "TITULAR: Juan Perez Soto TIPO: Licencia de conducir VENCE: 2099-06-30"],
}
# Foto (PNG) de un certificado: texto visible en pixeles (lo lee Gemini) y en un bloque tEXt (lo lee el simulado)
FOTOS = {
    "foto_revision_efgh34.png": (["REVISION TECNICA", "PATENTE: EFGH34", "VENCE: 2099-07-31"],
                                 "PATENTE: EFGH34 TIPO: Revision tecnica VENCE: 2099-07-31"),
}
# Fuente de mapa de bits 5x7 (solo los caracteres que usan las fotos de demostracion)
FUENTE = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10011", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    " ": ["00000"] * 7,
}
# PDF que crean el estado base de ABCD12 (lo que tambien guarda datos_demo.json)
BASE_ABCD12 = ["soap_abcd12.pdf", "permiso_abcd12.pdf", "padron_abcd12.pdf"]


def pdf_minimo(lineas):
    """PDF 1.4 valido de una pagina con texto en Helvetica (sin compresion)."""
    texto = "BT /F1 12 Tf 50 780 Td 16 TL " + " ".join(f"({l}) Tj T*" for l in lineas) + " ET"
    objetos = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(texto)} >>\nstream\n{texto}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    salida = b"%PDF-1.4\n"
    posiciones = []
    for i, cuerpo in enumerate(objetos, start=1):
        posiciones.append(len(salida))
        salida += f"{i} 0 obj\n{cuerpo}\nendobj\n".encode("latin-1")
    inicio_xref = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    salida += b"".join(f"{p:010d} 00000 n \n".encode() for p in posiciones)
    salida += f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{inicio_xref}\n%%EOF\n".encode()
    return salida


def _bloque(tipo, datos):
    return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)


def png_texto(lineas, texto_oculto, escala=4, margen=24):
    """PNG en escala de grises con las lineas dibujadas (fondo blanco, letras negras) y un bloque tEXt."""
    ancho = max(len(l) for l in lineas) * 6 * escala + 2 * margen
    alto = len(lineas) * 10 * escala + 2 * margen
    pixeles = [[255] * ancho for _ in range(alto)]
    for n, linea in enumerate(lineas):
        for i, caracter in enumerate(linea):
            for fila, bits in enumerate(FUENTE[caracter]):
                for col, bit in enumerate(bits):
                    if bit == "1":
                        for dy in range(escala):
                            for dx in range(escala):
                                y = margen + (n * 10 + fila) * escala + dy
                                x = margen + (i * 6 + col) * escala + dx
                                pixeles[y][x] = 0
    crudo = b"".join(b"\x00" + bytes(f) for f in pixeles)
    return (b"\x89PNG\r\n\x1a\n" + _bloque(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 0, 0, 0, 0))
            + _bloque(b"tEXt", b"Comment\x00" + texto_oculto.encode("latin-1"))
            + _bloque(b"IDAT", zlib.compress(crudo, 9)) + _bloque(b"IEND", b""))


def main():
    hashes = {}
    for nombre, lineas in PDFS.items():
        contenido = pdf_minimo(lineas)
        with open(os.path.join(CARPETA, nombre), "wb") as f:
            f.write(contenido)
        hashes[nombre] = hashlib.sha256(contenido).hexdigest()
    for nombre, (lineas, oculto) in FOTOS.items():
        with open(os.path.join(CARPETA, nombre), "wb") as f:
            f.write(png_texto(lineas, oculto))
    with open(os.path.join(CARPETA, "no_es_pdf.pdf"), "wb") as f:
        f.write(b"Esto es texto plano con extension .pdf, no un PDF.\n")

    # ABCD12: SOAP vigente (es soap_abcd12.pdf), permiso vencido, padron sin vencimiento
    datos = {"ABCD12": {
        "SOAP": {"vencimiento": "2099-03-31", "archivo": "soap_abcd12.pdf", "sha256": hashes["soap_abcd12.pdf"]},
        "Permiso de circulacion": {"vencimiento": "2020-03-31", "archivo": "permiso_abcd12.pdf",
                                   "sha256": hashes["permiso_abcd12.pdf"]},
        "Padron": {"vencimiento": None, "archivo": "padron_abcd12.pdf", "sha256": hashes["padron_abcd12.pdf"]},
    }}
    with open(DATOS_DEMO, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(PDFS) + 1} PDF y datos_demo.json generados en {CARPETA}")


if __name__ == "__main__":
    main()
