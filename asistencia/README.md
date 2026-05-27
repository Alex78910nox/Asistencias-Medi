# Sistema de Asistencia

Sistema de asistencia desarrollado con Django y PostgreSQL.

## Requisitos previos

- Python 3.8+
- PostgreSQL instalado y corriendo
- Git

## Instalación

### 1. Clonar el repositorio

```bash
git clone https://github.com/TU_USUARIO/sistema-de-asistencia.git
cd sistema-de-asistencia
```

### 2. Crear y activar el entorno virtual

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate
```

**Windows (Git Bash):**
```bash
python -m venv venv
source venv/Scripts/activate
```

**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configurar la base de datos

1. Abre PostgreSQL y crea una base de datos:

```sql
CREATE DATABASE asistencia_db;
```

2. Edita el archivo `asistencia/settings.py` y ajusta los datos de conexión si es necesario:

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'asistencia_db',
        'USER': 'postgres',
        'PASSWORD': 'TU_CONTRASEÑA',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}
```

### 5. Ejecutar migraciones

```bash
python manage.py migrate
```

Esto creará automáticamente las tablas de autenticación de Django (usuarios, grupos, permisos, sesiones).

### 6. Crear superusuario (admin)

```bash
python manage.py createsuperuser
```

Sigue las instrucciones para ingresar usuario, email y contraseña.

### 7. Ejecutar el servidor

```bash
python manage.py runserver
```

El servidor estará disponible en: [http://127.0.0.1:8000](http://127.0.0.1:8000)

El panel de administración en: [http://127.0.0.1:8000/admin](http://127.0.0.1:8000/admin)

## Estructura del proyecto

```
asistencia2/
├── asistencia/          # Configuración principal del proyecto Django
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── mi_app/              # Aplicación principal
│   ├── models.py
│   ├── views.py
│   ├── admin.py
│   └── ...
├── manage.py
├── requirements.txt
└── README.md
```

## Tecnologías

- **Backend:** Django 4.2
- **Base de datos:** PostgreSQL
- **Lenguaje:** Python 3.8+
