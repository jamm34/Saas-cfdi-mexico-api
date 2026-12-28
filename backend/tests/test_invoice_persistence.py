from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from lxml import etree

from app.services import invoice_service


# ==========================================================
# DATOS SIMULADOS
# ==========================================================

UUID_PRUEBA = str(uuid4())

RFC_EMISOR = "EWE1709045U0"
RFC_RECEPTOR = "XAXX010101000"

CFDI_NS = "http://www.sat.gob.mx/cfd/4"
TFD_NS = "http://www.sat.gob.mx/TimbreFiscalDigital"


# ==========================================================
# FIXTURES
# ==========================================================

@pytest.fixture
def invoice():
    return SimpleNamespace(
        id=3,
        company_id=3,
        status="draft",
        external_uuid=None,
        xml_content=None,
        stamped_at=None,
        pac_message=None,
        subtotal=Decimal("1000.00"),
        total=Decimal("1160.00"),
        currency="MXN",
        invoice_type="I",
        receiver=SimpleNamespace(
            tax_identifier=RFC_RECEPTOR,
            tax_regime="616",
            postal_code="44960"
        )
    )


@pytest.fixture
def tax_profile():
    return SimpleNamespace(
        company_id=3,
        tax_identifier=RFC_EMISOR,
        tax_regime="601",
        is_active=True
    )


@pytest.fixture
def db(monkeypatch, invoice, tax_profile):

    session = MagicMock()

    membership = SimpleNamespace(
        role="issuer",
        is_active=True
    )

    session.scalar.side_effect = [
        membership,
        tax_profile
    ]

    monkeypatch.setattr(
        invoice_service,
        "get_invoice",
        lambda **kwargs: invoice
    )

    return session


# ==========================================================
# GENERADOR DE XML SIMULADO
# ==========================================================

def crear_xml(
    uuid=UUID_PRUEBA,
    rfc_emisor=RFC_EMISOR,
    rfc_receptor=RFC_RECEPTOR,
    subtotal="1000.00",
    total="1160.00",
    moneda="MXN",
    regimen_emisor="601",
    regimen_receptor="616",
    codigo_postal="44960",
    tipo_comprobante="I",
    incluir_timbre=True
):

    root = etree.Element(
        f"{{{CFDI_NS}}}Comprobante",
        nsmap={
            "cfdi": CFDI_NS,
            "tfd": TFD_NS
        }
    )

    root.set("Version", "4.0")
    root.set("SubTotal", subtotal)
    root.set("Total", total)
    root.set("Moneda", moneda)
    root.set("TipoDeComprobante", tipo_comprobante)

    emisor = etree.SubElement(
        root,
        f"{{{CFDI_NS}}}Emisor"
    )

    emisor.set("Rfc", rfc_emisor)
    emisor.set("RegimenFiscal", regimen_emisor)

    receptor = etree.SubElement(
        root,
        f"{{{CFDI_NS}}}Receptor"
    )

    receptor.set("Rfc", rfc_receptor)
    receptor.set(
        "RegimenFiscalReceptor",
        regimen_receptor
    )
    receptor.set(
        "DomicilioFiscalReceptor",
        codigo_postal
    )

    if incluir_timbre:

        complemento = etree.SubElement(
            root,
            f"{{{CFDI_NS}}}Complemento"
        )

        timbre = etree.SubElement(
            complemento,
            f"{{{TFD_NS}}}TimbreFiscalDigital"
        )

        timbre.set("UUID", uuid)
        timbre.set(
            "FechaTimbrado",
            "2026-09-11T18:39:18"
        )

    return etree.tostring(
        root,
        encoding="unicode"
    )


# ==========================================================
# EJECUTAR PERSISTENCIA
# ==========================================================

def guardar(db, xml=None, uuid=UUID_PRUEBA):

    if xml is None:
        xml = crear_xml()

    return invoice_service.save_stamped_invoice(
        db=db,
        invoice_id=3,
        user_id=1,
        xml_timbrado=xml,
        uuid=uuid
    )


def verificar_rechazo(db, codigo, xml=None, uuid=UUID_PRUEBA):

    with pytest.raises(HTTPException) as exc:
        guardar(
            db=db,
            xml=xml,
            uuid=uuid
        )

    assert exc.value.status_code == codigo

    db.commit.assert_not_called()


# ==========================================================
# PRUEBA 1: XML MAL FORMADO
# ==========================================================

def test_rechazar_xml_invalido(db):

    verificar_rechazo(
        db,
        422,
        xml="<xml-invalido>"
    )


# ==========================================================
# PRUEBA 2: USUARIO SIN PERMISOS
# ==========================================================

def test_usuario_sin_permisos(db):

    db.scalar.side_effect = None
    db.scalar.return_value = None

    verificar_rechazo(
        db,
        403
    )


# ==========================================================
# PRUEBA 3: FACTURA YA TIMBRADA
# ==========================================================

def test_factura_ya_timbrada(db, invoice):

    invoice.external_uuid = UUID_PRUEBA

    verificar_rechazo(
        db,
        409
    )


# ==========================================================
# PRUEBA 4: PENDIENTE DE VERIFICACION
# ==========================================================

def test_factura_pendiente(db, invoice):

    invoice.status = "pendiente_verificacion"

    verificar_rechazo(
        db,
        409
    )


# ==========================================================
# PRUEBA 5: XML SIN TIMBRE
# ==========================================================

def test_xml_sin_timbre(db):

    xml = crear_xml(
        incluir_timbre=False
    )

    verificar_rechazo(
        db,
        422,
        xml=xml
    )


# ==========================================================
# PRUEBA 6: UUID INCORRECTO
# ==========================================================

def test_uuid_incorrecto(db):

    xml = crear_xml(
        uuid=str(uuid4())
    )

    verificar_rechazo(
        db,
        422,
        xml=xml
    )


# ==========================================================
# PRUEBA 7: RFC EMISOR INCORRECTO
# ==========================================================

def test_rfc_emisor_incorrecto(db):

    xml = crear_xml(
        rfc_emisor="AAA010101AAA"
    )

    verificar_rechazo(
        db,
        422,
        xml=xml
    )


# ==========================================================
# PRUEBA 8: RFC RECEPTOR INCORRECTO
# ==========================================================

def test_rfc_receptor_incorrecto(db):

    xml = crear_xml(
        rfc_receptor="BBB010101BBB"
    )

    verificar_rechazo(
        db,
        422,
        xml=xml
    )


# ==========================================================
# PRUEBA 9: SUBTOTAL INCORRECTO
# ==========================================================

def test_subtotal_incorrecto(db):

    xml = crear_xml(
        subtotal="900.00"
    )

    verificar_rechazo(
        db,
        422,
        xml=xml
    )


# ==========================================================
# PRUEBA 10: TOTAL INCORRECTO
# ==========================================================

def test_total_incorrecto(db):

    xml = crear_xml(
        total="1200.00"
    )

    verificar_rechazo(
        db,
        422,
        xml=xml
    )


# ==========================================================
# PRUEBA 11: MONEDA INCORRECTA
# ==========================================================

def test_moneda_incorrecta(db):

    xml = crear_xml(
        moneda="USD"
    )

    verificar_rechazo(
        db,
        422,
        xml=xml
    )


# ==========================================================
# PRUEBA 12: REGIMEN EMISOR INCORRECTO
# ==========================================================

def test_regimen_emisor_incorrecto(db):

    xml = crear_xml(
        regimen_emisor="603"
    )

    verificar_rechazo(
        db,
        422,
        xml=xml
    )


# ==========================================================
# PRUEBA 13: REGIMEN RECEPTOR INCORRECTO
# ==========================================================

def test_regimen_receptor_incorrecto(db):

    xml = crear_xml(
        regimen_receptor="601"
    )

    verificar_rechazo(
        db,
        422,
        xml=xml
    )


# ==========================================================
# PRUEBA 14: CODIGO POSTAL INCORRECTO
# ==========================================================

def test_codigo_postal_incorrecto(db):

    xml = crear_xml(
        codigo_postal="01000"
    )

    verificar_rechazo(
        db,
        422,
        xml=xml
    )


# ==========================================================
# PRUEBA 15: TIPO COMPROBANTE INCORRECTO
# ==========================================================

def test_tipo_comprobante_incorrecto(db):

    xml = crear_xml(
        tipo_comprobante="E"
    )

    verificar_rechazo(
        db,
        422,
        xml=xml
    )


# ==========================================================
# PRUEBA 16: UUID CON FORMATO INVALIDO
# ==========================================================

def test_uuid_formato_invalido(db):

    xml = crear_xml(
        uuid="UUID-INVALIDO"
    )

    verificar_rechazo(
        db,
        422,
        xml=xml,
        uuid="UUID-INVALIDO"
    )


# ==========================================================
# PRUEBA 17: XML VACIO
# ==========================================================

def test_xml_vacio(db):

    verificar_rechazo(
        db,
        422,
        xml=""
    )


# ==========================================================
# PRUEBA 18: PERSISTENCIA SIMULADA EXITOSA
# ==========================================================

def test_guardado_exitoso_simulado(db, invoice):

    xml = crear_xml()

    result = guardar(
        db,
        xml=xml
    )

    assert result.status == "timbrado"
    assert result.external_uuid == UUID_PRUEBA
    assert result.xml_content == xml
    assert result.stamped_at is not None

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(invoice)