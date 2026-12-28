import os

from app.fiscal.mexico.pac import sw_sapien, formas_digitales


def timbrar_cfdi(xml_firmado: bytes) -> dict:
    proveedor = os.getenv("PAC_PROVIDER", "sw_sapien").lower()

    if proveedor == "sw_sapien":
        token = os.getenv("SW_TOKEN")
        if not token:
            raise ValueError("Falta SW_TOKEN")

        return sw_sapien.timbrar_cfdi(xml_firmado, token)

    if proveedor == "formas_digitales":
        token = os.getenv("FORMAS_DIGITALES_TOKEN")
        if not token:
            raise ValueError("Falta FORMAS_DIGITALES_TOKEN")

        return formas_digitales.timbrar_cfdi(xml_firmado, token)

    raise ValueError(f"PAC desconocido: {proveedor}")