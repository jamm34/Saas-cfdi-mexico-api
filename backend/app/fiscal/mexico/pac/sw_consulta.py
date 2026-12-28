import httpx


BASE_URL = "https://api.test.sw.com.mx"


def consultar_cfdi_sw(
    uuid: str,
    token: str
) -> dict:

    url = f"{BASE_URL}/datawarehouse/v1/live/{uuid}"

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json"
    }

    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            url,
            headers=headers
        )

    response.raise_for_status()

    result = response.json()

    if not isinstance(result, dict):
        raise ValueError(
            "Respuesta inválida de SW Sapien"
        )

    if result.get("status") != "success":
        raise ValueError(
            "SW Sapien no confirmó la consulta"
        )

    data = result.get("data")

    if not isinstance(data, dict):
        raise ValueError(
            "SW Sapien no devolvió datos válidos"
        )

    records = data.get("records")

    if not isinstance(records, list):
        raise ValueError(
            "SW Sapien no devolvió una lista de comprobantes"
        )

    for record in records:
        if (
            isinstance(record, dict)
            and str(record.get("uuid", "")).lower()
            == uuid.lower()
        ):
            return {
                "found": True,
                "uuid": record["uuid"],
                "provider": "SW Sapien",
                "cfdi_version": record.get("version"),
                "stamped_at": record.get("fechaTimbrado"),
                "sat_status_code": record.get("statusSAT"),
                "message": "CFDI encontrado en SW Sapien"
            }

    return {
        "found": False,
        "uuid": uuid,
        "provider": "SW Sapien",
        "message": "CFDI no encontrado en la respuesta del PAC"
    }