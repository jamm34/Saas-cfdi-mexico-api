from copy import deepcopy

import pytest
from lxml import etree

from app.fiscal.mexico.pac.formas_digitales import (
    validate_stamped_xml
)


CFDI_NS = "http://www.sat.gob.mx/cfd/4"
TFD_NS = "http://www.sat.gob.mx/TimbreFiscalDigital"

UUID_PRUEBA = "24AE6C5E-7480-4028-A89F-642C7FAAEE79"


def crear_xml_firmado():

    root = etree.Element(
        f"{{{CFDI_NS}}}Comprobante",
        nsmap={
            "cfdi": CFDI_NS,
            "tfd": TFD_NS
        }
    )

    root.set("Version", "4.0")
    root.set("SubTotal", "1000.00")
    root.set("Total", "1160.00")
    root.set("Moneda", "MXN")
    root.set("TipoDeComprobante", "I")
    root.set("Sello", "SELLO_SIMULADO")
    root.set("NoCertificado", "30001000000500003430")

    emisor = etree.SubElement(
        root,
        f"{{{CFDI_NS}}}Emisor"
    )

    emisor.set("Rfc", "EWE1709045U0")
    emisor.set("RegimenFiscal", "601")

    receptor = etree.SubElement(
        root,
        f"{{{CFDI_NS}}}Receptor"
    )

    receptor.set("Rfc", "XAXX010101000")
    receptor.set("RegimenFiscalReceptor", "616")

    conceptos = etree.SubElement(
        root,
        f"{{{CFDI_NS}}}Conceptos"
    )

    concepto = etree.SubElement(
        conceptos,
        f"{{{CFDI_NS}}}Concepto"
    )

    concepto.set("Descripcion", "Producto de prueba")
    concepto.set("Cantidad", "1")
    concepto.set("ValorUnitario", "1000.00")
    concepto.set("Importe", "1000.00")

    return etree.tostring(
        root,
        encoding="UTF-8",
        xml_declaration=True
    )


def agregar_timbre(xml_firmado):

    root = etree.fromstring(xml_firmado)

    complemento = etree.SubElement(
        root,
        f"{{{CFDI_NS}}}Complemento"
    )

    timbre = etree.SubElement(
        complemento,
        f"{{{TFD_NS}}}TimbreFiscalDigital"
    )

    timbre.set("UUID", UUID_PRUEBA)
    timbre.set("FechaTimbrado", "2026-09-11T18:39:18")

    return etree.tostring(
        root,
        encoding="unicode"
    )


def modificar_xml(xml_timbrado, xpath, atributo, valor):

    root = etree.fromstring(
        xml_timbrado.encode("utf-8")
    )

    elemento = root.find(
        xpath,
        namespaces={
            "cfdi": CFDI_NS,
            "tfd": TFD_NS
        }
    )

    assert elemento is not None

    elemento.set(atributo, valor)

    return etree.tostring(
        root,
        encoding="unicode"
    )


# =====================================================
# 1. XML CORRECTO
# =====================================================

def test_xml_correcto():

    firmado = crear_xml_firmado()
    timbrado = agregar_timbre(firmado)

    assert validate_stamped_xml(
        firmado,
        timbrado
    ) is True


# =====================================================
# 2. TOTAL MODIFICADO
# =====================================================

def test_total_modificado():

    firmado = crear_xml_firmado()
    timbrado = agregar_timbre(firmado)

    root = etree.fromstring(timbrado.encode("utf-8"))
    root.set("Total", "9999.00")

    alterado = etree.tostring(root, encoding="unicode")

    with pytest.raises(ValueError):
        validate_stamped_xml(firmado, alterado)


# =====================================================
# 3. RFC EMISOR MODIFICADO
# =====================================================

def test_rfc_emisor_modificado():

    firmado = crear_xml_firmado()
    timbrado = agregar_timbre(firmado)

    alterado = modificar_xml(
        timbrado,
        "cfdi:Emisor",
        "Rfc",
        "AAA010101AAA"
    )

    with pytest.raises(ValueError):
        validate_stamped_xml(firmado, alterado)


# =====================================================
# 4. RFC RECEPTOR MODIFICADO
# =====================================================

def test_rfc_receptor_modificado():

    firmado = crear_xml_firmado()
    timbrado = agregar_timbre(firmado)

    alterado = modificar_xml(
        timbrado,
        "cfdi:Receptor",
        "Rfc",
        "BBB010101BBB"
    )

    with pytest.raises(ValueError):
        validate_stamped_xml(firmado, alterado)


# =====================================================
# 5. CONCEPTO MODIFICADO
# =====================================================

def test_concepto_modificado():

    firmado = crear_xml_firmado()
    timbrado = agregar_timbre(firmado)

    alterado = modificar_xml(
        timbrado,
        "cfdi:Conceptos/cfdi:Concepto",
        "Descripcion",
        "Producto alterado"
    )

    with pytest.raises(ValueError):
        validate_stamped_xml(firmado, alterado)


# =====================================================
# 6. SELLO MODIFICADO
# =====================================================

def test_sello_modificado():

    firmado = crear_xml_firmado()
    timbrado = agregar_timbre(firmado)

    root = etree.fromstring(timbrado.encode("utf-8"))
    root.set("Sello", "SELLO_ALTERADO")

    alterado = etree.tostring(root, encoding="unicode")

    with pytest.raises(ValueError):
        validate_stamped_xml(firmado, alterado)


# =====================================================
# 7. SIN TIMBRE FISCAL
# =====================================================

def test_sin_timbre():

    firmado = crear_xml_firmado()

    with pytest.raises(ValueError):
        validate_stamped_xml(
            firmado,
            firmado.decode("utf-8")
        )


# =====================================================
# 8. XML MAL FORMADO
# =====================================================

def test_xml_mal_formado():

    firmado = crear_xml_firmado()

    with pytest.raises(ValueError):
        validate_stamped_xml(
            firmado,
            "<xml-invalido>"
        )


# =====================================================
# 9. XML VACÍO
# =====================================================

def test_xml_vacio():

    firmado = crear_xml_firmado()

    with pytest.raises(ValueError):
        validate_stamped_xml(
            firmado,
            ""
        )


# =====================================================
# 10. XML ORIGINAL VACÍO
# =====================================================

def test_original_vacio():

    timbrado = agregar_timbre(crear_xml_firmado())

    with pytest.raises(ValueError):
        validate_stamped_xml(
            b"",
            timbrado
        )


# =====================================================
# 11. CERTIFICADO MODIFICADO
# =====================================================

def test_certificado_modificado():

    firmado = crear_xml_firmado()
    timbrado = agregar_timbre(firmado)

    root = etree.fromstring(timbrado.encode("utf-8"))
    root.set("NoCertificado", "99999999999999999999")

    alterado = etree.tostring(root, encoding="unicode")

    with pytest.raises(ValueError):
        validate_stamped_xml(firmado, alterado)


# =====================================================
# 12. DOS TIMBRES FISCALES
# =====================================================

def test_dos_timbres():

    firmado = crear_xml_firmado()
    timbrado = agregar_timbre(firmado)

    root = etree.fromstring(timbrado.encode("utf-8"))

    complemento = root.find(
        f"{{{CFDI_NS}}}Complemento"
    )

    timbre = complemento.find(
        f"{{{TFD_NS}}}TimbreFiscalDigital"
    )

    complemento.append(deepcopy(timbre))

    alterado = etree.tostring(root, encoding="unicode")

    with pytest.raises(ValueError):
        validate_stamped_xml(firmado, alterado)