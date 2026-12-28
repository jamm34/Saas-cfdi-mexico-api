# SaaS de Facturación Electrónica para México

API REST desarrollada con **Python y FastAPI** para gestionar facturas electrónicas CFDI 4.0. Permite registrar facturas, validar datos fiscales, generar y firmar XML, solicitar el timbrado en el entorno de pruebas de **SW Sapien** y consultar los resultados.

## Tecnologías

* Python 3.12
* FastAPI y Uvicorn
* PostgreSQL
* SQLAlchemy y Alembic
* Autenticación JWT
* HTTPX para integración con SW Sapien
* Pytest para pruebas automatizadas

## Requisitos

* Python 3.12
* PostgreSQL (se puede utilizar Neon)
* Credenciales de acceso al entorno de pruebas de SW Sapien
* Certificado de sello digital y clave privada de pruebas para firmar CFDI

## Instalación

Clona el repositorio y entra en la carpeta del backend:

```powershell
git clone <URL\_DEL\_REPOSITORIO>
cd <NOMBRE\_DEL\_REPOSITORIO>
cd backend
```

Crea y activa un entorno virtual:

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
```

Instala las dependencias del proyecto:

```powershell
python -m pip install -r requirements.txt
```

## Configuración

Crea el archivo `.env` con los valores correspondientes a tu instalación. Configura la conexión a PostgreSQL, los parámetros de autenticación JWT y el proveedor de timbrado.

Variables de integración con SW Sapien:

```dotenv
PAC\_PROVIDER=sw\_sapien
SW\_TOKEN=<TOKEN\_DE\_PRUEBAS>
```

Configura también las rutas del certificado, la clave privada y la contraseña de firma según la configuración del backend.

## Base de datos

Con la conexión a PostgreSQL configurada, aplica las migraciones:

```powershell
python -m alembic upgrade head
```

## Ejecutar la API

Desde `backend`, inicia el servidor:

```powershell
python -m uvicorn app.main:app --reload
```

Abre la documentación interactiva en [Swagger UI](http://127.0.0.1:8000/docs).

## Funcionalidades y flujo

1. Autenticarse y obtener un JWT.
2. Registrar los datos de empresa y perfil fiscal.
3. Crear una factura mediante `POST /api/v1/invoices` con los datos fiscales, receptor, conceptos e impuestos.
4. Generar y firmar el XML CFDI 4.0 mediante `POST /api/v1/invoices/{invoice\_id}/sign`.
5. Solicitar el timbrado mediante `POST /api/v1/invoices/{invoice\_id}/stamp`.
6. Consultar la factura mediante `GET /api/v1/invoices/{invoice\_id}`.
7. Consultar el estado almacenado mediante `GET /api/v1/invoices/{invoice\_id}/status`.
8. Verificar la recuperación del CFDI en SW Sapien mediante `GET /api/v1/invoices/{invoice\_id}/verify`.

Las operaciones protegidas requieren el token JWT del usuario. Las respuestas de timbrado incluyen el estado, el UUID cuando existe y mensajes del proceso.

## Pruebas

Desde `backend`, ejecuta:

```powershell
python -m pytest tests/ -v
```

Las pruebas cubren escenarios de timbrado exitoso, rechazo del PAC, errores de conexión, tiempos de espera y respuestas no confirmadas.

