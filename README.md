# API REST SaaS de Facturación Electrónica para México

**Proyecto académico de maestría**  
**Autores:** José Abraham Molina Reyes, Gerardo Jose Sol, José Francisco Fontánez
**Tecnología principal:** Python 3.12, FastAPI y PostgreSQL  
**Estándar fiscal:** CFDI 4.0 (México)

## Descripción

Prototipo de API REST orientada a integraciones con sistemas ERP externos. Recibe facturas en JSON, valida datos, calcula importes e impuestos, almacena borradores, genera XML CFDI 4.0 y permite firmarlo con un Certificado de Sello Digital (CSD) de pruebas.

El cliente HTTP para timbrado mediante Formas Digitales está implementado, pero **no se ha confirmado un timbrado real** debido a errores HTTP 503 observados en el entorno externo de pruebas. El proyecto se presenta como **solución parcialmente funcional**.

## Funcionalidades comprobadas

- Autenticación JWT y permisos por empresa.
- Registro de facturas JSON con validación Pydantic.
- Persistencia de facturas, conceptos, impuestos y receptores en PostgreSQL.
- Generación de XML CFDI 4.0, firma con CSD de pruebas y validación XSD.
- Descarga de XML firmado y consulta del estado interno.
- Manejo controlado de indisponibilidad del PAC.
- 46 pruebas automatizadas locales superadas en la última ejecución reportada.

**Limitaciones:** el XML firmado no es un CFDI timbrado; la consulta `/status` refleja el estado interno almacenado, no una consulta en línea al SAT. La persistencia automática del timbrado, la consulta fiscal externa y la verificación criptográfica completa del timbre no están integradas para producción.

## Tecnologías

Python 3.12.10, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL (Neon), PyJWT, Argon2, lxml, httpx y pytest. Las versiones concretas se encuentran en `backend/requirements.txt`.

## Estructura principal

```text
facturacion-saas-SAT/
├── backend/
│   ├── app/
│   │   ├── api/v1/              # Rutas REST
│   │   ├── core/                # Seguridad y configuración fiscal
│   │   ├── db/                  # Sesión y modelos base
│   │   ├── models/              # Modelos SQLAlchemy
│   │   ├── schemas/             # Modelos Pydantic
│   │   ├── services/            # Lógica de facturación
│   │   └── fiscal/mexico/       # Generación, firma, XSD y cliente PAC
│   ├── alembic/                 # Migraciones
│   ├── tests/                   # Pruebas automatizadas
│   └── requirements.txt
└── README.md
```

## Instalación local

Requisitos: Python 3.12, PostgreSQL accesible y credenciales de un entorno de desarrollo.

Desde la raíz del proyecto, en PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

Crear un archivo `.env` en la **raíz del proyecto**. Configurar las variables utilizadas por los módulos de conexión y autenticación existentes, incluidas `DATABASE_URL`, `JWT_SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES` y, para la firma de pruebas:

```dotenv
CFDI_CERT_PATH=app/fiscal/mexico/certificates/test/archivo.cer
CFDI_KEY_PATH=app/fiscal/mexico/certificates/test/archivo.key
CFDI_KEY_PASSWORD=REEMPLAZAR_LOCALMENTE
PAC_ENVIRONMENT=test
PAC_TOKEN=
```

Los nombres de las variables de base de datos deben verificarse contra `app/db/database.py` antes de desplegar. **No subir `.env`, llaves privadas ni credenciales al repositorio.** Las rutas `CFDI_*_PATH` son relativas a `backend/`; el `.env` se carga desde la raíz del proyecto.

Con el entorno configurado:

```powershell
cd backend
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

Abrir la documentación local en [Swagger UI](http://127.0.0.1:8000/docs). Para usar endpoints protegidos, iniciar sesión y pulsar **Authorize** con el JWT del SaaS (no con el token del PAC).

## Endpoints principales

| Método | Ruta | Propósito |
|---|---|---|
| POST | `/api/v1/invoices` | Registrar borrador a partir de JSON |
| GET | `/api/v1/invoices/{invoice_id}` | Consultar factura |
| POST | `/api/v1/invoices/{invoice_id}/sign` | Generar y descargar XML firmado |
| POST | `/api/v1/invoices/{invoice_id}/stamp` | Solicitar timbrado; bloqueado sin token PAC |
| GET | `/api/v1/invoices/{invoice_id}/status` | Consultar estado interno |

Otros endpoints de autenticación, empresas, países y perfiles fiscales se describen en `/docs`.

## Ejemplo de factura JSON

El ejemplo presupone una empresa de pruebas con ID `3`, perfil fiscal activo y usuario con rol `admin` o `issuer`. Usar un número de factura nuevo en cada prueba.

```json
{
  "company_id": 3,
  "invoice_number": "FAC-DEMO-005",
  "currency": "MXN",
  "invoice_type": "I",
  "receiver_rfc": "XAXX010101000",
  "receiver_name": "PUBLICO EN GENERAL",
  "receiver_tax_regime": "616",
  "receiver_postal_code": "44960",
  "cfdi_use": "S01",
  "payment_method": "PUE",
  "payment_form": "03",
  "items": [
    {
      "product_code": "43211503",
      "unit_code": "H87",
      "description": "Equipo de computo de prueba",
      "quantity": 1,
      "unit_price": 1000.00,
      "discount": 0,
      "taxes": [
        {
          "tax_code": "002",
          "tax_type": "traslado",
          "factor_type": "Tasa",
          "rate": 0.16,
          "base": 1000.00,
          "amount": 160.00
        }
      ]
    }
  ]
}
```

**Datos exclusivamente demostrativos.** La aceptación por la API no garantiza por sí sola el cumplimiento de todas las reglas fiscales del SAT.

## Recorrido de demostración

1. Iniciar sesión con una cuenta de pruebas autorizada para la empresa.
2. Enviar el JSON a `POST /api/v1/invoices` y guardar el `id` recibido.
3. Consultar `GET /api/v1/invoices/{id}`.
4. Ejecutar `POST /api/v1/invoices/{id}/sign` y descargar el XML firmado.
5. Consultar `GET /api/v1/invoices/{id}/status`: sin timbrado confirmado, debe permanecer como borrador.
6. Si `PAC_TOKEN` está vacío, `/stamp` devuelve HTTP 503 controlado y no envía el comprobante al proveedor.

En una prueba local se registró `FAC-DEMO-004` con HTTP 201, se descargó su XML firmado con HTTP 200 y se consultó su estado interno con HTTP 200.

## Pruebas automatizadas

Desde `backend/`:

```powershell
python -m pytest tests/test_cfdi_timbrado.py tests/test_invoice_persistence.py tests/test_xml_comparison.py tests/test_pac_client.py -v
```

Último resultado comunicado: **46 passed**. Las pruebas emplean dobles y XML sintéticos: no generan timbres fiscales auténticos ni modifican registros reales de Neon.

## Seguridad y despliegue

- Mantener el repositorio privado durante la evaluación.
- No versionar `.env`, `.key`, archivos de certificados privados ni `test_output/`.
- Configurar secretos y certificados de prueba de forma segura en el alojamiento.
- Utilizar un usuario de demostración de permisos limitados, nunca una cuenta personal o de administración global.
- Validar la conexión a Neon, migraciones, autenticación, firma y Swagger desde la URL pública antes de entregar.
- El despliegue en Northflank está **pendiente de configurar y verificar**; no se proporciona una URL pública hasta que exista.

## Alcance y trabajo pendiente

- Timbrado real con PAC y comprobación fiscal ante SAT.
- Verificación criptográfica integral del timbre y protección frente a solicitudes concurrentes.
- Persistencia automática segura del resultado de certificación.
- Gestión robusta de credenciales por empresa para un SaaS multiemisor.
- Despliegue público y pruebas externas de disponibilidad.

## Referencias

- [Portal del SAT](https://www.sat.gob.mx/)
- [Documentación para desarrolladores de Formas Digitales](https://forsedi.facturacfdi.mx/developers/)

Este repositorio es un prototipo académico. No debe utilizarse para emitir comprobantes fiscales de producción sin completar las validaciones, credenciales y certificación correspondientes.
