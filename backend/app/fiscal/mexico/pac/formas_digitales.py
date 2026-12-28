import httpx
from lxml import etree
from copy import deepcopy
from app.fiscal.mexico.pac.exceptions import PACRejectedError

TIMBRADO_URL = (
    "https://dev-cfdi-rest.facturacfdi.mx/v40/"
    "metodo-token-1"
)


def timbrar_cfdi(
    xml_firmado: bytes,
    token: str
) -> dict:

    # Convertir el XML firmado a texto UTF-8
    xml_text = xml_firmado.decode("utf-8")

    # Autenticación con el proveedor
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    # Cuerpo requerido por Formas Digitales
    payload = {
        "xmlCfdi": xml_text
    }

    # Enviar la solicitud REST
    with httpx.Client(timeout=30.0) as client:
        response = client.post(
            TIMBRADO_URL,
            headers=headers,
            json=payload
        )

    # Comprobar errores HTTP
    response.raise_for_status()

    # Interpretar la respuesta JSON
    result = response.json()

    # Verificar el estado devuelto por el PAC
    if result.get("status") != 200:
        raise ValueError(
            "El PAC no confirmó el timbrado. "
            f"Respuesta recibida: {result}"
        )

    # Comprobar que se recibió el XML timbrado
    data = result.get("data")

    if not isinstance(data, dict):
        raise ValueError(
            "El PAC no devolvió un objeto de datos válido"
        )

    xml_timbrado = data.get("xmlTimbrado")

    if not isinstance(xml_timbrado, str) or not xml_timbrado.strip():
        raise ValueError(
            "El PAC no devolvió el XML timbrado"
        )

    # Comprobar que el XML recibido corresponde al enviado
    validate_stamped_xml(
        xml_firmado=xml_firmado,
        xml_timbrado=xml_timbrado
    )

    # Extraer el UUID
    uuid = extract_timbre_uuid(xml_timbrado)

    # Añadir el UUID al resultado
    result["uuid"] = uuid

    return result


def extract_timbre_uuid(xml_timbrado: str) -> str:

    # Interpretar el XML devuelto por el PAC
    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True
    )

    root = etree.fromstring(
        xml_timbrado.encode("utf-8"),
        parser=parser
    )

    # Buscar el complemento Timbre Fiscal Digital
    ns = {
        "cfdi": "http://www.sat.gob.mx/cfd/4",
        "tfd": "http://www.sat.gob.mx/TimbreFiscalDigital"
    }

    timbre = root.find(
        "cfdi:Complemento/tfd:TimbreFiscalDigital",
        namespaces=ns
    )

    if timbre is None:
        raise ValueError(
            "La respuesta del PAC no contiene TimbreFiscalDigital"
        )

    uuid = timbre.get("UUID")

    if not uuid:
        raise ValueError(
            "El timbre fiscal no contiene UUID"
        )

    return uuid


def validate_stamped_xml(
    xml_firmado: bytes,
    xml_timbrado: str
) -> bool:

    if not isinstance(xml_firmado, bytes) or not xml_firmado:
        raise ValueError("El XML firmado está vacío o es inválido")

    if not isinstance(xml_timbrado, str) or not xml_timbrado.strip():
        raise ValueError("El XML timbrado está vacío o es inválido")

    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        huge_tree=False,
        remove_blank_text=True
    )

    try:
        original = etree.fromstring(
            xml_firmado,
            parser=parser
        )

        recibido = etree.fromstring(
            xml_timbrado.encode("utf-8"),
            parser=parser
        )

    except (etree.XMLSyntaxError, ValueError, TypeError) as exc:
        raise ValueError("No se pudo interpretar el XML") from exc

    cfdi_ns = "http://www.sat.gob.mx/cfd/4"
    tfd_ns = "http://www.sat.gob.mx/TimbreFiscalDigital"

    comprobante_tag = f"{{{cfdi_ns}}}Comprobante"
    complemento_tag = f"{{{cfdi_ns}}}Complemento"
    addenda_tag = f"{{{cfdi_ns}}}Addenda"
    timbre_tag = f"{{{tfd_ns}}}TimbreFiscalDigital"

    if original.tag != comprobante_tag:
        raise ValueError("El XML original no es un CFDI 4.0")

    if recibido.tag != comprobante_tag:
        raise ValueError("El XML recibido no es un CFDI 4.0")

    complemento_original = original.find(complemento_tag)
    complemento_recibido = recibido.find(complemento_tag)

    if complemento_recibido is None:
        raise ValueError("El XML recibido no contiene Complemento")

    timbres = complemento_recibido.findall(timbre_tag)

    if len(timbres) != 1:
        raise ValueError(
            "El XML recibido debe contener exactamente un TimbreFiscalDigital"
        )

    if not timbres[0].get("UUID"):
        raise ValueError("El TimbreFiscalDigital no contiene UUID")

    # Copias para no modificar los XML originales
    original_copy = deepcopy(original)
    recibido_copy = deepcopy(recibido)

    # Retirar exclusivamente el timbre incorporado por el PAC
    complemento = recibido_copy.find(complemento_tag)

    if complemento is not None:
        for timbre in complemento.findall(timbre_tag):
            complemento.remove(timbre)

        if len(complemento) == 0 and not complemento.attrib:
            recibido_copy.remove(complemento)

    # Normalizar Complemento vacío en el XML original
    complemento = original_copy.find(complemento_tag)

    if complemento is not None:
        if len(complemento) == 0 and not complemento.attrib:
            original_copy.remove(complemento)

    # Addenda no forma parte de la información fiscal firmada
    for root in (original_copy, recibido_copy):
        addenda = root.find(addenda_tag)

        if addenda is not None:
            root.remove(addenda)

    # Comparación canónica de los documentos
    original_c14n = etree.tostring(
        original_copy,
        method="c14n",
        exclusive=True
    )

    recibido_c14n = etree.tostring(
        recibido_copy,
        method="c14n",
        exclusive=True
    )

    if original_c14n != recibido_c14n:
        raise ValueError(
            "El XML timbrado contiene diferencias respecto al XML firmado"
        )

    return True