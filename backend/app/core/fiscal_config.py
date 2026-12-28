import os

from pathlib import Path
from dotenv import load_dotenv


# Directorio principal del backend
BASE_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = BASE_DIR / "backend"

# Cargar variables de entorno
load_dotenv(BASE_DIR / ".env")


def get_cfdi_config() -> dict:

    # Leer las variables
    cert_path = os.getenv("CFDI_CERT_PATH")
    key_path = os.getenv("CFDI_KEY_PATH")
    key_password = os.getenv("CFDI_KEY_PASSWORD")
    pac_token = os.getenv("PAC_TOKEN", "")

    # Validar configuración obligatoria
    if not cert_path:
        raise ValueError(
            "CFDI_CERT_PATH no está configurado"
        )

    if not key_path:
        raise ValueError(
            "CFDI_KEY_PATH no está configurado"
        )

    if not key_password:
        raise ValueError(
            "CFDI_KEY_PASSWORD no está configurado"
        )

    # Convertir rutas relativas a absolutas
    certificate_path = (
        BACKEND_DIR / cert_path
    ).resolve()

    private_key_path = (
        BACKEND_DIR / key_path
    ).resolve()

    # Verificar archivos
    if not certificate_path.is_file():
        raise FileNotFoundError(
            "No se encontró el certificado CSD"
        )

    if not private_key_path.is_file():
        raise FileNotFoundError(
            "No se encontró la llave privada CSD"
        )

    return {
        "certificate_path": certificate_path,
        "key_path": private_key_path,
        "password": key_password.encode("utf-8"),
        "pac_token": pac_token
    }