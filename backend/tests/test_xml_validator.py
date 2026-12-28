from app.fiscal.mexico.xml_validator import (
    load_cfdi_schema,
    validate_cfdi_xml
)


def test_cfdi_schema_loads():
    schema = load_cfdi_schema()

    assert schema is not None


def test_invalid_cfdi_structure():
    xml = b"<factura><total>100</total></factura>"

    valid, errors = validate_cfdi_xml(xml)

    assert valid is False
    assert len(errors) > 0


def test_malformed_xml():
    xml = b"<factura><total>100</factura>"

    valid, errors = validate_cfdi_xml(xml)

    assert valid is False
    assert len(errors) > 0