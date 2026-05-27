# Sistema de Asistencia — Facultad de Medicina U.M.S.A.

Sistema web para el registro de asistencia de doctores mediante firma digital, captura de fotos y localización GPS.

## Características

- Autenticación inteligente (C.I. para doctores, usuario para admins)
- Firmas digitales con captura de foto automática
- Localización GPS de entrada y salida
- Dashboard personal para doctores
- Reportes avanzados con filtros y exportación (Excel, PDF, CSV)
- Gestión de horarios con asignatura/materia
- Cambio de contraseña para usuarios
- Interfaz responsiva con Bootstrap 5

## Tecnologías

Backend: Django 4.2.29 + Django REST Framework 3.15.2
Frontend: React 18 + Vite + Bootstrap 5
Base de datos: PostgreSQL / SQLite (desarrollo)
Zona horaria: UTC-4 (Bolivia)

## Requisitos Previos

- Python 3.12 o superior
- Node.js 16 o superior
- PostgreSQL 12+ (opcional, SQLite para desarrollo)

## Instalación Rápida

### 1. Preparar Backend

```bash
cd asistencia
python -m venv env
```

Windows (PowerShell):
```bash
.\env\Scripts\Activate.ps1
```

Windows (CMD):
```bash
env\Scripts\activate.bat
```

macOS/Linux:
```bash
source env/bin/activate
```

Instalar dependencias:
```bash
pip install -r requirements.txt
```

Aplicar migraciones:
```bash
python manage.py migrate
```

Crear datos iniciales:
```bash
python manage.py seed_data
```

Esto crea automáticamente:
- Admin: usuario=admin, contraseña=admin123, correo=admin@gmail.com
- Doctor: usuario=alexsapereyra, contraseña=1234, correo=alexsapereyra@gmail.com

### 2. Preparar Frontend

```bash
cd ..\frontend
npm install
```

### 3. Ejecutar el Proyecto

Terminal 1 - Backend:
```bash
cd asistencia
python manage.py runserver
```

Terminal 2 - Frontend:
```bash
cd frontend
npm run dev
```

Acceder en: http://localhost:5173

## Credenciales de Prueba

Administrador
- Usuario: admin
- Contraseña: admin123

Doctor
- Usuario: alexsapereyra
- Contraseña: 1234

## Documentación Completa

Para instrucciones de despliegue detalladas, solución de problemas y configuración avanzada, ver [DEPLOY.md](DEPLOY.md)

## Funcionalidades por Rol

### Doctor
- Firmar entrada y salida con firma digital
- Captura de foto automática con GPS
- Ver dashboard personal con historial de asistencias
- Filtrar reportes por fecha
- Cambiar contraseña

### Administrador
- Gestionar doctores (crear, editar, desactivar)
- Asignar horarios a doctores
- Asignar asignatura/materia a cada horario
- Ver reportes de asistencias con filtros
- Exportar datos (Excel, PDF, CSV)
- Gestionar otros administradores

## Estructura del Proyecto

```
Asistencia-new/
├── asistencia/              # Backend Django
├── frontend/                # Frontend React
├── DEPLOY.md                # Guía de despliegue completa
└── README.md                # Este archivo
```

## Contacto

Para reportar problemas o sugerencias, contactar al equipo de desarrollo.
