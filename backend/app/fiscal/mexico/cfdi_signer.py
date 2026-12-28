import base64
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from lxml import etree
from cryptography.x509.oid import NameOID
from datetime import datetime, timezone

def load_csd_certificate(
    certificate_path: Path
) -> tuple[x509.Certificate, str, str]:

    # Leer el certificado en formato binario
    certificate_bytes = certificate_path.read_bytes()

    # Interpretar el certificado X.509
    certificate = x509.load_der_x509_certificate(
        certificate_bytes
    )

    # Obtener el número de certificado del SAT
    serial_hex = format(certificate.serial_number, "x")

    serial_bytes = bytes.fromhex(serial_hex)

    no_certificado = serial_bytes.decode("ascii")

    # Comprobar el formato del número de certificado
    if len(no_certificado) != 20 or not no_certificado.isdigit():
        raise ValueError(
            "El número de certificado no tiene el formato esperado"
        )

    # Convertir el certificado a Base64
    certificado_base64 = base64.b64encode(
        certificate_bytes
    ).decode("ascii")

    return certificate, no_certificado, certificado_base64

from cryptography.hazmat.primitives.serialization import (
    load_der_private_key
)
from cryptography.hazmat.primitives.asymmetric.rsa import (
    RSAPrivateKey
)


def load_csd_private_key(
    key_path: Path,
    password: bytes
) -> RSAPrivateKey:

    key_data = key_path.read_bytes()

    private_key = load_der_private_key(
        key_data,
        password=password
    )

    if not isinstance(private_key, RSAPrivateKey):
        raise ValueError(
            "La clave privada del CSD debe ser RSA"
        )

    return private_key



def generate_cfdi_sello(
    cadena_original: str,
    private_key: RSAPrivateKey
) -> str:

    # Convertir la cadena original a bytes
    cadena_bytes = cadena_original.encode("utf-8")

    # Firmar utilizando RSA-SHA256
    firma = private_key.sign(
        cadena_bytes,
        padding.PKCS1v15(),
        hashes.SHA256()
    )

    # Convertir la firma a Base64
    sello = base64.b64encode(firma).decode("ascii")

    return sello


class SATXSLTResolver(etree.Resolver):
    def __init__(self, xslt_dir: Path):
        super().__init__()
        self.xslt_dir = xslt_dir.resolve()

    def resolve(self, url, pubid, context):
        prefix = "http://www.sat.gob.mx/sitio_internet/cfd/"

        if not url.startswith(prefix):
            return None

        relative_path = url[len(prefix):]
        local_path = (self.xslt_dir / relative_path).resolve()

        if not local_path.is_relative_to(self.xslt_dir):
            raise ValueError("Ruta XSLT fuera del directorio permitido")

        if not local_path.is_file():
            raise FileNotFoundError(
                f"Dependencia XSLT no encontrada: {relative_path}"
            )

        return self.resolve_filename(str(local_path), context)

def generate_cadena_original(
    root: etree._Element,
    xslt_path: Path
) -> str:

    # Cargar el archivo XSLT
    parser = etree.XMLParser(no_network=True)
    parser.resolvers.add(
        SATXSLTResolver(xslt_path.parent / "xslt")
    )

    xslt_document = etree.parse(str(xslt_path), parser)

    # Compilar la transformación
    transform = etree.XSLT(xslt_document)

    # Aplicar el XSLT al comprobante
    resultado = transform(root)

    # Obtener la cadena original
    cadena_original = str(resultado)

    if not cadena_original.startswith("||4.0|"):
        raise ValueError(
            "No se pudo generar una cadena original CFDI 4.0"
        )

    return cadena_original


def validate_certificate_rfc(
    certificate: x509.Certificate,
    expected_rfc: str
) -> None:

    attributes = certificate.subject.get_attributes_for_oid(
        NameOID.X500_UNIQUE_IDENTIFIER
    )

    if not attributes:
        raise ValueError(
            "El certificado no contiene el identificador del titular"
        )

    certificate_identifier = attributes[0].value

    # El identificador del SAT puede incluir datos adicionales.
    # Separamos el RFC del resto de la información.
    certificate_rfc = certificate_identifier.strip().split()[0].upper()

    expected_rfc = expected_rfc.strip().upper()

    if certificate_rfc != expected_rfc:
        raise ValueError(
            "El RFC del emisor no coincide con el titular del CSD"
        )


def validate_certificate_validity(
    certificate: x509.Certificate
) -> None:

    # Obtener la fecha actual en UTC
    now = datetime.now(timezone.utc)

    # Obtener el periodo de vigencia del certificado
    valid_from = certificate.not_valid_before_utc
    valid_until = certificate.not_valid_after_utc

    # Comprobar que el certificado está vigente
    if not (valid_from <= now <= valid_until):
        raise ValueError(
            "El certificado CSD está fuera de su periodo de vigencia"
        )

    
def sign_cfdi_xml(
    root: etree._Element,
    certificate_path: Path,
    key_path: Path,
    password: bytes,
    xslt_path: Path
) -> etree._Element:

    # 1. Cargar el certificado CSD
    certificate, no_certificado, certificado_base64 = (
        load_csd_certificate(certificate_path)
    )
    # 2. Obtener el RFC del emisor
    ns = {"cfdi": "http://www.sat.gob.mx/cfd/4"}

    emisor = root.find("cfdi:Emisor", namespaces=ns)

    if emisor is None:
        raise ValueError(
            "El XML no contiene el nodo Emisor"
        )

    rfc_emisor = emisor.get("Rfc")

    if not rfc_emisor:
        raise ValueError(
            "El emisor no tiene RFC"
        )

    # 3. Validar que el CSD corresponde al emisor
    validate_certificate_rfc(
        certificate=certificate,
        expected_rfc=rfc_emisor
    )

    validate_certificate_validity(certificate)


    # 4. Cargar la clave privada
    private_key = load_csd_private_key(
        key_path,
        password
    )

    # 5. Comprobar que el CER y la KEY corresponden
    if (
        certificate.public_key().public_numbers()
        != private_key.public_key().public_numbers()
    ):
        raise ValueError(
            "El certificado y la clave privada no corresponden"
        )

    # . Incorporar los datos del certificado
    root.set("NoCertificado", no_certificado)
    root.set("Certificado", certificado_base64)

    # 7. Eliminar un sello anterior, si existe
    root.attrib.pop("Sello", None)

    # 8. Generar la cadena original
    cadena_original = generate_cadena_original(
        root,
        xslt_path
    )

    # 9. Generar el sello digital
    sello = generate_cfdi_sello(
        cadena_original,
        private_key
    )

    # 10. Incorporar el sello al comprobante
    root.set("Sello", sello)

    return root


