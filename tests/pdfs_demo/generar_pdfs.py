"""Genera los PDF de demostracion y tests/datos_demo.json. Deterministas: mismo contenido en cada corrida.

Cada PDF lleva una linea "PATENTE: X TIPO: Y VENCE: AAAA-MM-DD" que el lector simulado entiende
(servicio/logica.py::extraer_simulado) y que Gemini tambien puede leer en modo real.

Uso:  python tests/pdfs_demo/generar_pdfs.py
"""
import hashlib
import json
import os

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


def main():
    hashes = {}
    for nombre, lineas in PDFS.items():
        contenido = pdf_minimo(lineas)
        with open(os.path.join(CARPETA, nombre), "wb") as f:
            f.write(contenido)
        hashes[nombre] = hashlib.sha256(contenido).hexdigest()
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
