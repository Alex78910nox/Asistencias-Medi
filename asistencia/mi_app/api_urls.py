from django.urls import path
from . import api_views

urlpatterns = [
    # Auth
    path('auth/login/', api_views.api_login, name='api_login'),
    path('auth/logout/', api_views.api_logout, name='api_logout'),
    path('auth/me/', api_views.api_me, name='api_me'),

    # Lista pública de doctores (para firmar)
    path('doctores-hoy/', api_views.api_lista_doctores, name='api_lista_doctores'),

    # Horarios privados del doctor autenticado
    path('doctor/horarios-hoy/', api_views.api_doctor_horarios_hoy, name='api_doctor_horarios_hoy'),

    # Firmar
    path('firmar/<int:doctor_id>/<int:horario_id>/<str:tipo>/', api_views.api_firmar, name='api_firmar'),

    # Dashboard
    path('dashboard/', api_views.api_dashboard, name='api_dashboard'),
    path('dashboard/charts/', api_views.api_dashboard_charts, name='api_dashboard_charts'),

    # Exportaciones
    path('exportar/csv/', api_views.api_exportar_csv, name='api_exportar_csv'),
    path('exportar/excel/', api_views.api_exportar_excel, name='api_exportar_excel'),
    path('exportar/pdf/', api_views.api_exportar_pdf, name='api_exportar_pdf'),

    # Gestión de doctores
    path('doctores/', api_views.api_listar_doctores, name='api_listar_doctores'),
    path('doctores/crear/', api_views.api_crear_doctor, name='api_crear_doctor'),
    path('doctores/<int:doctor_id>/editar/', api_views.api_editar_doctor, name='api_editar_doctor'),
    path('doctores/<int:doctor_id>/eliminar/', api_views.api_eliminar_doctor, name='api_eliminar_doctor'),

    # Gestión de horarios
    path('doctores/<int:doctor_id>/horarios/', api_views.api_listar_horarios, name='api_listar_horarios'),
    path('doctores/<int:doctor_id>/horarios/crear/', api_views.api_crear_horario, name='api_crear_horario'),
    path('horarios/<int:horario_id>/editar/', api_views.api_editar_horario, name='api_editar_horario'),
    path('horarios/<int:horario_id>/eliminar/', api_views.api_eliminar_horario, name='api_eliminar_horario'),

    # Reportes de cambios de horario
    path('cambios-horarios/', api_views.api_listar_cambios_horarios, name='api_listar_cambios_horarios'),
    path('cambios-horarios/exportar-pdf/', api_views.api_exportar_cambios_pdf, name='api_exportar_cambios_pdf'),
    path('cambios-horarios/exportar-excel/', api_views.api_exportar_cambios_excel, name='api_exportar_cambios_excel'),

    # Gestión de admins
    path('admins/', api_views.api_listar_admins, name='api_listar_admins'),
    path('admins/crear/', api_views.api_crear_admin, name='api_crear_admin'),
    path('admins/<int:user_id>/editar/', api_views.api_editar_admin, name='api_editar_admin'),
    path('admins/<int:user_id>/cambiar-password/', api_views.api_cambiar_password, name='api_cambiar_password'),
    path('admins/<int:user_id>/toggle-status/', api_views.api_toggle_admin_status, name='api_toggle_admin_status'),
    path('admins/<int:user_id>/toggle-superuser/', api_views.api_toggle_superuser, name='api_toggle_superuser'),
    path('admins/<int:user_id>/eliminar/', api_views.api_eliminar_admin, name='api_eliminar_admin'),
    
    # Calendario
    path('calendario/', api_views.api_calendario_doctores, name='api_calendario_doctores'),

    # Vistas para doctores (personal)
    path('doctor/asistencias/', api_views.api_asistencias_doctor, name='api_asistencias_doctor'),
    path('doctor/resumen/', api_views.api_resumen_doctor, name='api_resumen_doctor'),
    path('doctor/cambiar-password/', api_views.api_cambiar_password_doctor, name='api_cambiar_password_doctor'),

    # Gestión de usuarios para doctores (admin)
    path('doctores/<int:doctor_id>/asignar-usuario/', api_views.api_asignar_usuario_doctor, name='api_asignar_usuario_doctor'),
    path('doctores/<int:doctor_id>/desasignar-usuario/', api_views.api_desasignar_usuario_doctor, name='api_desasignar_usuario_doctor'),
]
