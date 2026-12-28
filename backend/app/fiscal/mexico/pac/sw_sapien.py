"""Conector de SW Sapien (ambiente de PRUEBAS)."""
import logging

import httpx

from app.fiscal.mexico.pac.formas_digitales import (
    extract_timbre_uuid,
    validate_stamped_xml,
)

from app.fiscal.mexico.pac.exceptions import PACRejectedError

logger = logging.getLogger(__name__)

BASE_URL = "https://services.test.sw.com.mx"


def obtener_token(user: str, password: str) -> str:
    """Token temporal (2 horas), por si no tienes un token infinito."""
    response = httpx.post(
        f"{BASE_URL}/v2/security/authenticate",
        json={"user": user, "password": password},
        timeout=30.0,
    )
    response.raise_for_status()
    return response.json()["data"]["token"]


def timbrar_cfdi(xml_firmado: bytes, token: str) -> dict:
    response = httpx.post(
        f"{BASE_URL}/cfdi33/stamp/v4",  # la ruta dice 33, acepta 4.0
        headers={"Authorization": f"Bearer {token}"},
        files={"xml": ("cfdi.xml", xml_firmado, "text/xml")},
        timeout=30.0,
    )

    if response.is_error:
        # El motivo del rechazo aparece en la consola de uvicorn
        logger.warning("SW HTTP %s: %s", response.status_code, response.text)
    response.raise_for_status()

    result = response.json()

    if result.get("status") == "error":
        mensaje = result.get("message") or "El PAC rechazó el CFDI"
        codigo = result.get("messageDetail")

        logger.warning("SW rechazó el CFDI: %s", mensaje)

        raise PACRejectedError(
            message=mensaje,
            code=str(codigo) if codigo is not None else None
        )

    if result.get("status") != "success":
        raise ValueError("Respuesta del PAC sin estado confirmado")

    data = result.get("data")
    xml_timbrado = data.get("cfdi") if isinstance(data, dict) else None

    if not isinstance(xml_timbrado, str) or not xml_timbrado.strip():
        raise ValueError("SW no devolvió el XML timbrado")

    validate_stamped_xml(xml_firmado=xml_firmado, xml_timbrado=xml_timbrado)

    # Mismo formato que espera cfdi_service.py
    return {
        "status": 200,
        "data": {"xmlTimbrado": xml_timbrado},
        "uuid": extract_timbre_uuid(xml_timbrado),
    }
