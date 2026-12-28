from pathlib import Path
from lxml import etree


BASE_DIR = Path(__file__).resolve().parent

XSD_PATH = BASE_DIR / "esquemas" / "cfdv40.xsd"


def load_cfdi_schema() -> etree.XMLSchema:

    if not XSD_PATH.is_file():
        raise FileNotFoundError(
            f"No se encontró el esquema: {XSD_PATH}"
        )

    schema_document = etree.parse(str(XSD_PATH))

    return etree.XMLSchema(schema_document)

def validate_cfdi_xml(xml_content: bytes) -> tuple[bool, list[str]]:
    schema = load_cfdi_schema()

    try:
        xml_document = etree.fromstring(
            xml_content,
            parser=etree.XMLParser(
                resolve_entities=False,
                no_network=True
            )
        )

    except etree.XMLSyntaxError as error:
        return False, [str(error)]

    is_valid = schema.validate(xml_document)

    if is_valid:
        return True, []

    errors = [
        error.message
        for error in schema.error_log
    ]

    return False, errors