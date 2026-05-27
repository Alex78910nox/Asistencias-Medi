import os
import base64
from datetime import date, datetime, timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.db.models import Count
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response

from .models import Doctor, Horario, Asistencia, CambioHorario
from .serializers import (
    DoctorSerializer, HorarioSerializer, AsistenciaSerializer, AsistenciaBasicaSerializer, UserSerializer, CambioHorarioSerializer
)
from .geocoding import get_address_from_coordinates


def _decode_base64_image(image_data):
    if not image_data:
        return None
    if ',' in image_data:
        image_data = image_data.split(',')[1]
    return base64.b64decode(image_data)


def _save_image_bytes(image_bytes, folder_name, year, month, day, filename):
    carpeta_relativa = os.path.join(folder_name, str(year), str(month).zfill(2), str(day).zfill(2))
    carpeta_absoluta = os.path.join(settings.MEDIA_ROOT, carpeta_relativa)
    os.makedirs(carpeta_absoluta, exist_ok=True)

    ruta_relativa = os.path.join(carpeta_relativa, filename)
    ruta_absoluta = os.path.join(settings.MEDIA_ROOT, ruta_relativa)

    with open(ruta_absoluta, 'wb') as file_obj:
        file_obj.write(image_bytes)

    return ruta_relativa


# =============================================================================
# LISTA DE DOCTORES PARA FIRMAR (PÚBLICO)
# =============================================================================
@api_view(['GET'])
@permission_classes([AllowAny])
def api_lista_doctores(request):
    hoy = timezone.localdate()
    dia_semana = hoy.weekday()  # 0=Lunes ... 6=Domingo
    doctores = Doctor.objects.filter(activo=True).prefetch_related('horarios')

    resultado = []
    for doctor in doctores:
        horarios_hoy = doctor.horarios.filter(dia_semana=dia_semana).order_by('hora_entrada_esperada')
        turnos = []
        for horario in horarios_hoy:
            asistencia = Asistencia.objects.filter(
                doctor=doctor, fecha=hoy, horario=horario
            ).first()
            turnos.append({
                'horario': HorarioSerializer(horario).data,
                'firmo_entrada': asistencia.firmo_entrada if asistencia else False,
                'firmo_salida': asistencia.firmo_salida if asistencia else False,
                'hora_entrada': asistencia.hora_entrada if asistencia else None,
                'hora_salida': asistencia.hora_salida if asistencia else None,
            })

        if turnos:  # Solo mostrar doctores que tienen horario hoy
            resultado.append({
                'doctor': DoctorSerializer(doctor).data,
                'turnos': turnos,
            })

    return Response({
        'doctores_info': resultado,
        'fecha_hoy': hoy.isoformat(),
        'dia_semana': dia_semana,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_doctor_horarios_hoy(request):
    """Retorna solo los horarios del doctor autenticado para HOY"""
    try:
        doctor = request.user.doctor_profile
    except Doctor.DoesNotExist:
        return Response({'error': 'No eres un doctor'}, status=status.HTTP_403_FORBIDDEN)
    
    hoy = timezone.localdate()
    dia_semana = hoy.weekday()
    
    horarios_hoy = doctor.horarios.filter(dia_semana=dia_semana).order_by('hora_entrada_esperada')
    turnos = []
    
    for horario in horarios_hoy:
        asistencia = Asistencia.objects.filter(
            doctor=doctor, fecha=hoy, horario=horario
        ).first()
        turnos.append({
            'horario': HorarioSerializer(horario).data,
            'firmo_entrada': asistencia.firmo_entrada if asistencia else False,
            'firmo_salida': asistencia.firmo_salida if asistencia else False,
            'hora_entrada': asistencia.hora_entrada if asistencia else None,
            'hora_salida': asistencia.hora_salida if asistencia else None,
        })
    
    return Response({
        'doctor': DoctorSerializer(doctor).data,
        'turnos': turnos,
        'fecha_hoy': hoy.isoformat(),
        'dia_semana': dia_semana,
    })


# =============================================================================
# FIRMAR (ENTRADA O SALIDA)
# =============================================================================
@api_view(['POST'])
@permission_classes([AllowAny])
def api_firmar(request, doctor_id, horario_id, tipo):
    hoy = timezone.localdate()
    ahora = timezone.now()

    if tipo not in ['entrada', 'salida']:
        return Response({'error': 'Tipo inválido'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        doctor = Doctor.objects.get(id=doctor_id, activo=True)
    except Doctor.DoesNotExist:
        return Response({'error': 'Doctor no encontrado'}, status=status.HTTP_404_NOT_FOUND)

    try:
        horario = Horario.objects.get(id=horario_id, doctor=doctor)
    except Horario.DoesNotExist:
        return Response({'error': 'Horario no encontrado'}, status=status.HTTP_404_NOT_FOUND)

    # Validar que el día de hoy coincida con el día del horario
    dia_semana_hoy = hoy.weekday()
    if horario.dia_semana != dia_semana_hoy:
        return Response(
            {'error': 'No puede firmar en un día que no corresponde a su horario'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Validar que no firme entrada antes de su horario (15 min de tolerancia)
    if tipo == 'entrada':
        ahora_local = timezone.localtime(ahora)
        entrada_dt = timezone.make_aware(
            datetime.combine(hoy, horario.hora_entrada_esperada),
            timezone.get_current_timezone()
        )
        limite = entrada_dt - timedelta(minutes=15)
        if ahora_local < limite:
            return Response(
                {'error': f'Aún no puede firmar entrada. Su turno inicia a las {horario.hora_entrada_esperada.strftime("%H:%M")}'},
                status=status.HTTP_400_BAD_REQUEST
            )

    # Obtener o crear asistencia del día para este horario
    asistencia, created = Asistencia.objects.get_or_create(
        doctor=doctor, fecha=hoy, horario=horario
    )

    if tipo == 'entrada' and asistencia.firmo_entrada:
        return Response({'error': 'Ya firmó entrada en este turno'}, status=status.HTTP_400_BAD_REQUEST)
    if tipo == 'salida' and asistencia.firmo_salida:
        return Response({'error': 'Ya firmó salida en este turno'}, status=status.HTTP_400_BAD_REQUEST)
    if tipo == 'salida' and not asistencia.firmo_entrada:
        return Response({'error': 'Debe firmar entrada primero'}, status=status.HTTP_400_BAD_REQUEST)

    firma_data = request.data.get('firma')
    if not firma_data:
        return Response({'error': 'No se recibió la firma'}, status=status.HTTP_400_BAD_REQUEST)

    foto_data = request.data.get('foto')
    if not foto_data:
        return Response({'error': 'No se recibió la foto'}, status=status.HTTP_400_BAD_REQUEST)

    # NUEVO: Recibir coordenadas GPS
    latitud = request.data.get('latitud')
    longitud = request.data.get('longitud')
    
    if not latitud or not longitud:
        return Response({'error': 'GPS no disponible. Activa tu ubicación'}, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        latitud = float(latitud)
        longitud = float(longitud)
    except (ValueError, TypeError):
        return Response({'error': 'Coordenadas GPS inválidas'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        firma_bytes = _decode_base64_image(firma_data)
        foto_bytes = _decode_base64_image(foto_data)
    except Exception:
        return Response({'error': 'Firma o foto inválida'}, status=status.HTTP_400_BAD_REQUEST)

    if not firma_bytes or not foto_bytes:
        return Response({'error': 'Firma inválida'}, status=status.HTTP_400_BAD_REQUEST)

    fecha_str = hoy.strftime('%Y-%m-%d')
    firma_filename = f"{doctor.id}-{horario.id}-{fecha_str}-{tipo}.png"
    foto_filename = f"{doctor.id}-{horario.id}-{fecha_str}-{tipo}-foto.png"

    firma_path = _save_image_bytes(
        firma_bytes, 'firmas', hoy.year, hoy.month, hoy.day, firma_filename
    )
    foto_path = _save_image_bytes(
        foto_bytes, 'fotos', hoy.year, hoy.month, hoy.day, foto_filename
    )

    # NUEVO: Obtener dirección del GPS (reverse geocoding)
    direccion = get_address_from_coordinates(latitud, longitud)

    if tipo == 'entrada':
        asistencia.firma_entrada = firma_path
        asistencia.foto_entrada = foto_path
        asistencia.hora_entrada = ahora
        asistencia.latitud_entrada = latitud
        asistencia.longitud_entrada = longitud
        asistencia.direccion_entrada = direccion
    else:
        asistencia.firma_salida = firma_path
        asistencia.foto_salida = foto_path
        asistencia.hora_salida = ahora
        asistencia.latitud_salida = latitud
        asistencia.longitud_salida = longitud
        asistencia.direccion_salida = direccion

    asistencia.save()

    return Response({
        'success': True,
        'mensaje': f'Firma de {tipo} registrada correctamente',
        'hora': ahora.strftime('%H:%M:%S'),
        'ubicacion': direccion or f"{latitud}, {longitud}",
    })


# =============================================================================
# AUTH
# =============================================================================
@api_view(['POST'])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def api_login(request):
    identifier = request.data.get('identifier', '').strip()  # Puede ser C.I. o username
    password = request.data.get('password', '')
    
    if not identifier or not password:
        return Response({'error': 'C.I./Usuario y contraseña son requeridos'}, 
                       status=status.HTTP_401_UNAUTHORIZED)
    
    user = None
    doctor = None
    tipo_usuario = 'admin'
    
    # Intentar login por C.I. si es solo números (doctor)
    if identifier.isdigit():
        doctor = Doctor.objects.filter(ci=identifier).first()
        if doctor and doctor.user:
            user = doctor.user
            tipo_usuario = doctor.tipo
    
    # Si no es doctor, intentar login por username (admin)
    if user is None:
        user = authenticate(request, username=identifier, password=password)
    
    if user is None:
        return Response({'error': 'C.I./Usuario o contraseña incorrectos'}, 
                       status=status.HTTP_401_UNAUTHORIZED)
    
    # Verificar contraseña si es login por C.I.
    if doctor and doctor.user and not user.check_password(password):
        return Response({'error': 'C.I./Usuario o contraseña incorrectos'}, 
                       status=status.HTTP_401_UNAUTHORIZED)
    
    # Verificar que el usuario esté activo
    if not user.is_active:
        return Response({'error': 'Usuario inactivo'}, status=status.HTTP_401_UNAUTHORIZED)
    
    # Login del usuario
    login(request, user)
    # Grabar timestamp de inicio del servidor en la sesión
    request.session['server_start_time'] = settings.SERVER_START_TIME
    
    return Response({
        'success': True,
        'user': UserSerializer(user).data,
        'tipo_usuario': tipo_usuario,
        'doctor_id': doctor.id if doctor else None,
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_logout(request):
    logout(request)
    return Response({'success': True})


@api_view(['GET'])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def api_me(request):
    if request.user.is_authenticated:
        return Response({
            'authenticated': True, 
            'user': UserSerializer(request.user).data
        })
    return Response({'authenticated': False})


# =============================================================================
# DASHBOARD
# =============================================================================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_dashboard(request):
    from django.db.models import Q
    
    hoy = timezone.localdate()

    fecha_desde = request.query_params.get('fecha_desde', (hoy - timedelta(days=30)).isoformat())
    fecha_hasta = request.query_params.get('fecha_hasta', hoy.isoformat())
    doctor_id = request.query_params.get('doctor_id', '')
    doctor_ci = request.query_params.get('doctor_ci', '')
    doctor_nombre = request.query_params.get('doctor_nombre', '')

    try:
        f_desde = date.fromisoformat(fecha_desde)
        f_hasta = date.fromisoformat(fecha_hasta)
    except ValueError:
        f_desde = hoy - timedelta(days=30)
        f_hasta = hoy

    asistencias = Asistencia.objects.select_related('doctor', 'horario').filter(
        fecha__gte=f_desde, fecha__lte=f_hasta
    )
    
    # Filtrar por ID, CI o nombre
    if doctor_id:
        asistencias = asistencias.filter(doctor_id=doctor_id)
    elif doctor_ci:
        asistencias = asistencias.filter(doctor__ci__icontains=doctor_ci)
    elif doctor_nombre:
        asistencias = asistencias.filter(
            Q(doctor__nombres__icontains=doctor_nombre) | 
            Q(doctor__apellidos__icontains=doctor_nombre)
        )

    total_doctores = Doctor.objects.filter(activo=True).count()
    firmaron_hoy_entrada = Asistencia.objects.filter(
        fecha=hoy, firma_entrada__isnull=False
    ).exclude(firma_entrada='').values('doctor').distinct().count()
    firmaron_hoy_salida = Asistencia.objects.filter(
        fecha=hoy, firma_salida__isnull=False
    ).exclude(firma_salida='').values('doctor').distinct().count()
    no_firmaron_hoy = total_doctores - firmaron_hoy_entrada

    doctores = Doctor.objects.filter(activo=True).order_by('apellidos', 'nombres')

    return Response({
        'asistencias': AsistenciaSerializer(
            asistencias.order_by('-fecha', 'doctor__apellidos'), many=True
        ).data,
        'doctores': DoctorSerializer(doctores, many=True).data,
        'total_doctores': total_doctores,
        'firmaron_hoy_entrada': firmaron_hoy_entrada,
        'firmaron_hoy_salida': firmaron_hoy_salida,
        'no_firmaron_hoy': no_firmaron_hoy,
        'fecha_desde': f_desde.isoformat(),
        'fecha_hasta': f_hasta.isoformat(),
        'doctor_id_filtro': doctor_id,
        'doctor_ci_filtro': doctor_ci,
        'doctor_nombre_filtro': doctor_nombre,
        'fecha_hoy': hoy.isoformat(),
        'media_url': settings.MEDIA_URL,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_dashboard_charts(request):
    hoy = timezone.localdate()
    hace_7_dias = hoy - timedelta(days=6)

    asistencias_por_dia = []
    for i in range(7):
        dia = hace_7_dias + timedelta(days=i)
        count = Asistencia.objects.filter(
            fecha=dia, firma_entrada__isnull=False
        ).exclude(firma_entrada='').count()
        asistencias_por_dia.append({
            'fecha': dia.strftime('%d/%m'),
            'cantidad': count,
        })

    hace_30_dias = hoy - timedelta(days=30)
    top_doctores = (
        Asistencia.objects
        .filter(fecha__gte=hace_30_dias, firma_entrada__isnull=False)
        .exclude(firma_entrada='')
        .values('doctor__nombres', 'doctor__apellidos')
        .annotate(total=Count('id'))
        .order_by('-total')[:5]
    )

    return Response({
        'asistencias_por_dia': asistencias_por_dia,
        'top_doctores': list(top_doctores),
    })


# =============================================================================
# EXPORTACIONES (CSV / Excel) — se mantienen como antes, retornan archivos
# =============================================================================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_exportar_csv(request):
    from django.db.models import Q
    import csv
    from django.http import HttpResponse

    hoy = timezone.localdate()
    fecha_desde = request.query_params.get('fecha_desde', (hoy - timedelta(days=30)).isoformat())
    fecha_hasta = request.query_params.get('fecha_hasta', hoy.isoformat())
    doctor_id = request.query_params.get('doctor_id', '')
    doctor_ci = request.query_params.get('doctor_ci', '')
    doctor_nombre = request.query_params.get('doctor_nombre', '')

    try:
        f_desde = date.fromisoformat(fecha_desde)
        f_hasta = date.fromisoformat(fecha_hasta)
    except ValueError:
        f_desde = hoy - timedelta(days=30)
        f_hasta = hoy

    asistencias = Asistencia.objects.select_related('doctor', 'horario').filter(
        fecha__gte=f_desde, fecha__lte=f_hasta
    )
    
    # Filtrar por ID, CI o nombre
    if doctor_id:
        asistencias = asistencias.filter(doctor_id=doctor_id)
    elif doctor_ci:
        asistencias = asistencias.filter(doctor__ci__icontains=doctor_ci)
    elif doctor_nombre:
        asistencias = asistencias.filter(
            Q(doctor__nombres__icontains=doctor_nombre) | 
            Q(doctor__apellidos__icontains=doctor_nombre)
        )

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="asistencias_{f_desde}_{f_hasta}.csv"'
    response.write('\ufeff')

    writer = csv.writer(response)
    writer.writerow(['Doctor', 'CI', 'Fecha', 'Turno', 'Hora Entrada', 'Ubicación Entrada',
                     'Hora Salida', 'Ubicación Salida', 'Firma Entrada', 'Foto Entrada', 
                     'Firma Salida', 'Foto Salida'])

    for a in asistencias.order_by('-fecha', 'doctor__apellidos'):
        turno = ''
        if a.horario:
            turno = f"{a.horario.hora_entrada_esperada.strftime('%H:%M')}-{a.horario.hora_salida_esperada.strftime('%H:%M')}"
        
        # Mostrar dirección si existe, si no mostrar coordenadas
        ubicacion_entrada = a.direccion_entrada or (f"{a.latitud_entrada}, {a.longitud_entrada}" if a.latitud_entrada else 'N/A')
        ubicacion_salida = a.direccion_salida or (f"{a.latitud_salida}, {a.longitud_salida}" if a.latitud_salida else 'N/A')
        
        writer.writerow([
            a.doctor.nombre_completo,
            a.doctor.ci,
            a.fecha.strftime('%d/%m/%Y'),
            turno,
            a.hora_entrada.strftime('%H:%M:%S') if a.hora_entrada else 'N/A',
            ubicacion_entrada,
            a.hora_salida.strftime('%H:%M:%S') if a.hora_salida else 'N/A',
            ubicacion_salida,
            a.firma_entrada or 'N/A',
            a.foto_entrada or 'N/A',
            a.firma_salida or 'N/A',
            a.foto_salida or 'N/A',
        ])

    return response


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_exportar_excel(request):
    from django.db.models import Q
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from django.http import HttpResponse

    hoy = timezone.localdate()
    fecha_desde = request.query_params.get('fecha_desde', (hoy - timedelta(days=30)).isoformat())
    fecha_hasta = request.query_params.get('fecha_hasta', hoy.isoformat())
    doctor_id = request.query_params.get('doctor_id', '')
    doctor_ci = request.query_params.get('doctor_ci', '')
    doctor_nombre = request.query_params.get('doctor_nombre', '')

    try:
        f_desde = date.fromisoformat(fecha_desde)
        f_hasta = date.fromisoformat(fecha_hasta)
    except ValueError:
        f_desde = hoy - timedelta(days=30)
        f_hasta = hoy

    asistencias = Asistencia.objects.select_related('doctor', 'horario').filter(
        fecha__gte=f_desde, fecha__lte=f_hasta
    )
    
    # Filtrar por ID, CI o nombre
    if doctor_id:
        asistencias = asistencias.filter(doctor_id=doctor_id)
    elif doctor_ci:
        asistencias = asistencias.filter(doctor__ci__icontains=doctor_ci)
    elif doctor_nombre:
        asistencias = asistencias.filter(
            Q(doctor__nombres__icontains=doctor_nombre) | 
            Q(doctor__apellidos__icontains=doctor_nombre)
        )

    wb = Workbook()
    ws = wb.active
    ws.title = "Asistencias"

    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="1A1F71", end_color="1A1F71", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin'),
    )

    ws.merge_cells('A1:J1')
    title_cell = ws['A1']
    title_cell.value = f"Reporte de Asistencias - {f_desde.strftime('%d/%m/%Y')} al {f_hasta.strftime('%d/%m/%Y')}"
    title_cell.font = Font(bold=True, size=14, color="1A1F71")
    title_cell.alignment = Alignment(horizontal="center")

    ws.merge_cells('A2:J2')
    subtitle_cell = ws['A2']
    subtitle_cell.value = "Facultad de Medicina - U.M.S.A."
    subtitle_cell.font = Font(size=10, color="8B1A1A", italic=True)
    subtitle_cell.alignment = Alignment(horizontal="center")

    headers = ['Doctor', 'CI', 'Fecha', 'Turno', 'Hora Entrada', 'Ubicación Entrada', 
               'Hora Salida', 'Ubicación Salida', 'Firma Entrada', 'Foto Entrada', 'Firma Salida', 'Foto Salida']
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=4, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = thin_border

    for row_idx, a in enumerate(asistencias.order_by('-fecha', 'doctor__apellidos'), 5):
        turno = ''
        if a.horario:
            turno = f"{a.horario.hora_entrada_esperada.strftime('%H:%M')}-{a.horario.hora_salida_esperada.strftime('%H:%M')}"
        
        # Mostrar dirección si existe, si no mostrar coordenadas
        ubicacion_entrada = a.direccion_entrada or (f"{a.latitud_entrada}, {a.longitud_entrada}" if a.latitud_entrada else '—')
        ubicacion_salida = a.direccion_salida or (f"{a.latitud_salida}, {a.longitud_salida}" if a.latitud_salida else '—')
        
        datos = [
            a.doctor.nombre_completo,
            a.doctor.ci,
            a.fecha.strftime('%d/%m/%Y'),
            turno,
            a.hora_entrada.strftime('%H:%M:%S') if a.hora_entrada else '—',
            ubicacion_entrada,
            a.hora_salida.strftime('%H:%M:%S') if a.hora_salida else '—',
            ubicacion_salida,
            '—',
            '—',
            '—',
            '—',
        ]
        for col, valor in enumerate(datos, 1):
            cell = ws.cell(row=row_idx, column=col, value=valor)
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="center", wrap_text=True)

        ws.row_dimensions[row_idx].height = 32

        image_map = {
            9: a.firma_entrada,
            10: a.foto_entrada,
            11: a.firma_salida,
            12: a.foto_salida,
        }
        for col, image_path in image_map.items():
            if not image_path:
                continue
            ruta_absoluta = os.path.join(settings.MEDIA_ROOT, image_path)
            if not os.path.exists(ruta_absoluta):
                continue
            try:
                img = XLImage(ruta_absoluta)
                img.width = 70
                img.height = 30
                ws.add_image(img, f"{chr(64 + col)}{row_idx}")
            except Exception:
                ws.cell(row=row_idx, column=col, value=image_path)

    anchos = [30, 15, 15, 18, 15, 25, 15, 25, 16, 16, 16, 16]
    for i, ancho in enumerate(anchos, 1):
        ws.column_dimensions[chr(64 + i)].width = ancho

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="asistencias_{f_desde}_{f_hasta}.xlsx"'
    wb.save(response)
    return response


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_exportar_pdf(request):
    from django.db.models import Q
    from io import BytesIO
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib.units import inch, cm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image as RLImage
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from django.http import HttpResponse

    hoy = timezone.localdate()
    fecha_desde = request.query_params.get('fecha_desde', (hoy - timedelta(days=30)).isoformat())
    fecha_hasta = request.query_params.get('fecha_hasta', hoy.isoformat())
    doctor_id = request.query_params.get('doctor_id', '')
    doctor_ci = request.query_params.get('doctor_ci', '')
    doctor_nombre = request.query_params.get('doctor_nombre', '')

    try:
        f_desde = date.fromisoformat(fecha_desde)
        f_hasta = date.fromisoformat(fecha_hasta)
    except ValueError:
        f_desde = hoy - timedelta(days=30)
        f_hasta = hoy

    asistencias = Asistencia.objects.select_related('doctor', 'horario').filter(
        fecha__gte=f_desde, fecha__lte=f_hasta
    )
    
    # Filtrar por ID, CI o nombre
    if doctor_id:
        asistencias = asistencias.filter(doctor_id=doctor_id)
    elif doctor_ci:
        asistencias = asistencias.filter(doctor__ci__icontains=doctor_ci)
    elif doctor_nombre:
        asistencias = asistencias.filter(
            Q(doctor__nombres__icontains=doctor_nombre) | 
            Q(doctor__apellidos__icontains=doctor_nombre)
        )

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter),
                            topMargin=1.5 * cm, bottomMargin=1.5 * cm,
                            leftMargin=1 * cm, rightMargin=1 * cm)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('CustomTitle', parent=styles['Title'],
                                  fontSize=16, textColor=colors.HexColor('#1a1f71'))
    subtitle_style = ParagraphStyle('CustomSubtitle', parent=styles['Normal'],
                                     fontSize=10, textColor=colors.HexColor('#8b1a1a'),
                                     alignment=1)
    cell_style = ParagraphStyle('CellStyle', parent=styles['Normal'], fontSize=7,
                                 alignment=1)

    elements = []

    # Título
    elements.append(Paragraph(
        f"Reporte de Asistencias — {f_desde.strftime('%d/%m/%Y')} al {f_hasta.strftime('%d/%m/%Y')}",
        title_style
    ))
    elements.append(Paragraph("Facultad de Medicina — U.M.S.A.", subtitle_style))
    elements.append(Spacer(1, 0.4 * cm))

    # Encabezados de tabla
    header_data = ['Doctor', 'CI', 'Fecha', 'Turno', 'H. Entrada', 'Ubicación Entrada',
                   'H. Salida', 'Ubicación Salida', 'Firma Entrada', 'Foto Entrada', 
                   'Firma Salida', 'Foto Salida']
    table_data = [header_data]

    firma_height = 28
    firma_width = 60

    for a in asistencias.order_by('-fecha', 'doctor__apellidos'):
        turno = ''
        if a.horario:
            turno = f"{a.horario.hora_entrada_esperada.strftime('%H:%M')}-{a.horario.hora_salida_esperada.strftime('%H:%M')}"

        # Mostrar dirección si existe, si no mostrar coordenadas
        ubicacion_entrada = a.direccion_entrada or (f"{a.latitud_entrada}, {a.longitud_entrada}" if a.latitud_entrada else '—')
        ubicacion_salida = a.direccion_salida or (f"{a.latitud_salida}, {a.longitud_salida}" if a.latitud_salida else '—')

        # Intentar cargar imágenes de firma
        firma_ent_cell = '—'
        if a.firma_entrada:
            ruta = os.path.join(settings.MEDIA_ROOT, a.firma_entrada)
            if os.path.exists(ruta):
                try:
                    firma_ent_cell = RLImage(ruta, width=firma_width, height=firma_height)
                except Exception:
                    firma_ent_cell = 'Sí'

        firma_sal_cell = '—'
        if a.firma_salida:
            ruta = os.path.join(settings.MEDIA_ROOT, a.firma_salida)
            if os.path.exists(ruta):
                try:
                    firma_sal_cell = RLImage(ruta, width=firma_width, height=firma_height)
                except Exception:
                    firma_sal_cell = 'Sí'

        foto_ent_cell = '—'
        if a.foto_entrada:
            ruta = os.path.join(settings.MEDIA_ROOT, a.foto_entrada)
            if os.path.exists(ruta):
                try:
                    foto_ent_cell = RLImage(ruta, width=firma_width, height=firma_height)
                except Exception:
                    foto_ent_cell = 'Sí'

        foto_sal_cell = '—'
        if a.foto_salida:
            ruta = os.path.join(settings.MEDIA_ROOT, a.foto_salida)
            if os.path.exists(ruta):
                try:
                    foto_sal_cell = RLImage(ruta, width=firma_width, height=firma_height)
                except Exception:
                    foto_sal_cell = 'Sí'

        row = [
            Paragraph(a.doctor.nombre_completo, cell_style),
            a.doctor.ci,
            a.fecha.strftime('%d/%m/%Y'),
            turno,
            a.hora_entrada.strftime('%H:%M:%S') if a.hora_entrada else '—',
            Paragraph(ubicacion_entrada, cell_style),
            a.hora_salida.strftime('%H:%M:%S') if a.hora_salida else '—',
            Paragraph(ubicacion_salida, cell_style),
            firma_ent_cell,
            foto_ent_cell,
            firma_sal_cell,
            foto_sal_cell,
        ]
        table_data.append(row)

    if len(table_data) == 1:
        elements.append(Paragraph("No hay registros para el rango seleccionado.", styles['Normal']))
    else:
        col_widths = [3.2 * cm, 2 * cm, 2.2 * cm, 2.5 * cm, 1.7 * cm, 2.5 * cm, 1.7 * cm, 2.5 * cm, 1.8 * cm, 1.8 * cm, 1.8 * cm, 1.8 * cm]
        tabla = Table(table_data, colWidths=col_widths, repeatRows=1)
        tabla.setStyle(TableStyle([
            # Encabezado
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1f71')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 8),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            # Cuerpo
            ('FONTSIZE', (0, 1), (-1, -1), 7),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8f9fa')]),
            ('TOPPADDING', (0, 1), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
        ]))
        elements.append(tabla)

    elements.append(Spacer(1, 0.5 * cm))
    elements.append(Paragraph(
        f"Total de registros: {len(table_data) - 1} — Generado el {hoy.strftime('%d/%m/%Y')}",
        ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8,
                       textColor=colors.grey, alignment=2)
    ))

    doc.build(elements)
    buffer.seek(0)

    response = HttpResponse(buffer, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="asistencias_{f_desde}_{f_hasta}.pdf"'
    return response


# =============================================================================
# GESTIÓN DE DOCTORES
# =============================================================================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_listar_doctores(request):
    doctores = Doctor.objects.all().order_by('apellidos', 'nombres').prefetch_related('horarios')
    return Response(DoctorSerializer(doctores, many=True).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_crear_doctor(request):
    nombres = request.data.get('nombres', '').strip()
    apellidos = request.data.get('apellidos', '').strip()
    ci = request.data.get('ci', '').strip()
    especialidad = request.data.get('especialidad', '').strip()
    activo = request.data.get('activo', True)

    if not nombres or not apellidos or not ci:
        return Response({'error': 'Nombres, apellidos y CI son obligatorios.'},
                        status=status.HTTP_400_BAD_REQUEST)

    if Doctor.objects.filter(ci=ci).exists():
        return Response({'error': f'Ya existe un doctor con CI "{ci}".'},
                        status=status.HTTP_400_BAD_REQUEST)

    doctor = Doctor.objects.create(
        nombres=nombres, apellidos=apellidos, ci=ci,
        especialidad=especialidad or None, activo=activo,
    )
    return Response(DoctorSerializer(doctor).data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def api_editar_doctor(request, doctor_id):
    doctor = Doctor.objects.filter(id=doctor_id).first()
    if not doctor:
        return Response({'error': 'Doctor no encontrado'}, status=status.HTTP_404_NOT_FOUND)

    nombres = request.data.get('nombres', '').strip()
    apellidos = request.data.get('apellidos', '').strip()
    ci = request.data.get('ci', '').strip()
    especialidad = request.data.get('especialidad', '').strip()
    activo = request.data.get('activo', True)

    if not nombres or not apellidos or not ci:
        return Response({'error': 'Nombres, apellidos y CI son obligatorios.'},
                        status=status.HTTP_400_BAD_REQUEST)

    if Doctor.objects.filter(ci=ci).exclude(id=doctor_id).exists():
        return Response({'error': f'Ya existe otro doctor con CI "{ci}".'},
                        status=status.HTTP_400_BAD_REQUEST)

    doctor.nombres = nombres
    doctor.apellidos = apellidos
    doctor.ci = ci
    doctor.especialidad = especialidad or None
    doctor.activo = activo
    doctor.save()

    return Response(DoctorSerializer(doctor).data)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def api_eliminar_doctor(request, doctor_id):
    doctor = Doctor.objects.filter(id=doctor_id).first()
    if not doctor:
        return Response({'error': 'Doctor no encontrado'}, status=status.HTTP_404_NOT_FOUND)
    doctor.delete()
    return Response({'success': True})


# =============================================================================
# GESTIÓN DE HORARIOS
# =============================================================================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_listar_horarios(request, doctor_id):
    horarios = Horario.objects.filter(doctor_id=doctor_id).order_by('dia_semana', 'hora_entrada_esperada')
    return Response(HorarioSerializer(horarios, many=True).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_crear_horario(request, doctor_id):
    doctor = Doctor.objects.filter(id=doctor_id).first()
    if not doctor:
        return Response({'error': 'Doctor no encontrado'}, status=status.HTTP_404_NOT_FOUND)

    dia_semana = request.data.get('dia_semana')
    hora_entrada = request.data.get('hora_entrada_esperada')
    hora_salida = request.data.get('hora_salida_esperada')
    asignatura = request.data.get('asignatura', '')

    if dia_semana is None or not hora_entrada or not hora_salida:
        return Response({'error': 'Día, hora entrada y hora salida son obligatorios.'},
                        status=status.HTTP_400_BAD_REQUEST)

    horario = Horario.objects.create(
        doctor=doctor,
        dia_semana=int(dia_semana),
        hora_entrada_esperada=hora_entrada,
        hora_salida_esperada=hora_salida,
        asignatura=asignatura,
    )
    return Response(HorarioSerializer(horario).data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def api_editar_horario(request, horario_id):
    horario = Horario.objects.filter(id=horario_id).first()
    if not horario:
        return Response({'error': 'Horario no encontrado'}, status=status.HTTP_404_NOT_FOUND)

    dia_semana = request.data.get('dia_semana')
    hora_entrada = request.data.get('hora_entrada_esperada')
    hora_salida = request.data.get('hora_salida_esperada')
    asignatura = request.data.get('asignatura', '')

    if dia_semana is None or not hora_entrada or not hora_salida:
        return Response({'error': 'Día, hora entrada y hora salida son obligatorios.'},
                        status=status.HTTP_400_BAD_REQUEST)

    # Registrar cambio si hay algo diferente
    if (horario.dia_semana != int(dia_semana) or 
        horario.hora_entrada_esperada != hora_entrada or 
        horario.hora_salida_esperada != hora_salida):
        
        CambioHorario.objects.create(
            horario=horario,
            admin=request.user,
            dia_semana_anterior=horario.dia_semana,
            hora_entrada_anterior=horario.hora_entrada_esperada,
            hora_salida_anterior=horario.hora_salida_esperada,
            dia_semana_nuevo=int(dia_semana),
            hora_entrada_nueva=hora_entrada,
            hora_salida_nueva=hora_salida,
        )

    horario.dia_semana = int(dia_semana)
    horario.hora_entrada_esperada = hora_entrada
    horario.hora_salida_esperada = hora_salida
    horario.asignatura = asignatura
    horario.save()
    return Response(HorarioSerializer(horario).data)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def api_eliminar_horario(request, horario_id):
    horario = Horario.objects.filter(id=horario_id).first()
    if not horario:
        return Response({'error': 'Horario no encontrado'}, status=status.HTTP_404_NOT_FOUND)
    horario.delete()
    return Response({'success': True})


# =============================================================================
# REPORTES DE CAMBIOS DE HORARIO
# =============================================================================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_listar_cambios_horarios(request):
    fecha_desde = request.query_params.get('fecha_desde', '')
    fecha_hasta = request.query_params.get('fecha_hasta', '')
    doctor_id = request.query_params.get('doctor_id', '')

    cambios = CambioHorario.objects.select_related('horario__doctor', 'admin').all()

    if fecha_desde:
        try:
            f_desde = datetime.fromisoformat(fecha_desde)
            cambios = cambios.filter(fecha_cambio__gte=f_desde)
        except:
            pass

    if fecha_hasta:
        try:
            f_hasta = datetime.fromisoformat(fecha_hasta)
            f_hasta = f_hasta.replace(hour=23, minute=59, second=59)
            cambios = cambios.filter(fecha_cambio__lte=f_hasta)
        except:
            pass

    if doctor_id:
        cambios = cambios.filter(horario__doctor_id=doctor_id)

    cambios = cambios.order_by('-fecha_cambio')
    return Response(CambioHorarioSerializer(cambios, many=True).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_exportar_cambios_pdf(request):
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib import colors
    from io import BytesIO
    from django.http import HttpResponse

    fecha_desde = request.query_params.get('fecha_desde', '')
    fecha_hasta = request.query_params.get('fecha_hasta', '')
    doctor_id = request.query_params.get('doctor_id', '')

    cambios = CambioHorario.objects.select_related('horario__doctor', 'admin').all()

    if fecha_desde:
        try:
            f_desde = datetime.fromisoformat(fecha_desde)
            cambios = cambios.filter(fecha_cambio__gte=f_desde)
        except:
            pass

    if fecha_hasta:
        try:
            f_hasta = datetime.fromisoformat(fecha_hasta)
            f_hasta = f_hasta.replace(hour=23, minute=59, second=59)
            cambios = cambios.filter(fecha_cambio__lte=f_hasta)
        except:
            pass

    if doctor_id:
        cambios = cambios.filter(horario__doctor_id=doctor_id)

    cambios = cambios.order_by('-fecha_cambio')

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
    story = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#1a1f71'),
        spaceAfter=6,
        alignment=1,
    )
    subtitle_style = ParagraphStyle(
        'SubtitleStyle',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#666'),
        spaceAfter=12,
        alignment=1,
    )

    story.append(Paragraph("REPORTE DE CAMBIOS DE HORARIOS", title_style))
    story.append(Paragraph("Facultad de Medicina - U.M.S.A.", subtitle_style))
    story.append(Spacer(1, 0.2*inch))

    DIAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']

    data = [['Doctor', 'C.I.', 'Día Anterior', 'Hora Anterior', 'Día Nuevo', 'Hora Nueva', 'Admin', 'Fecha']]
    for cambio in cambios:
        doctor = cambio.horario.doctor
        data.append([
            f"{doctor.apellidos} {doctor.nombres}",
            doctor.ci,
            DIAS[cambio.dia_semana_anterior],
            f"{cambio.hora_entrada_anterior.strftime('%H:%M')}-{cambio.hora_salida_anterior.strftime('%H:%M')}",
            DIAS[cambio.dia_semana_nuevo],
            f"{cambio.hora_entrada_nueva.strftime('%H:%M')}-{cambio.hora_salida_nueva.strftime('%H:%M')}",
            cambio.admin.username if cambio.admin else 'N/A',
            cambio.fecha_cambio.strftime('%d/%m/%Y %H:%M'),
        ])

    table = Table(data, colWidths=[1.2*inch, 0.9*inch, 1*inch, 1*inch, 1*inch, 1*inch, 0.9*inch, 1.2*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1f71')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f0f0f0')]),
    ]))
    story.append(table)

    doc.build(story)
    buffer.seek(0)

    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="cambios_horarios.pdf"'
    return response


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_exportar_cambios_excel(request):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from django.http import HttpResponse

    fecha_desde = request.query_params.get('fecha_desde', '')
    fecha_hasta = request.query_params.get('fecha_hasta', '')
    doctor_id = request.query_params.get('doctor_id', '')

    cambios = CambioHorario.objects.select_related('horario__doctor', 'admin').all()

    if fecha_desde:
        try:
            f_desde = datetime.fromisoformat(fecha_desde)
            cambios = cambios.filter(fecha_cambio__gte=f_desde)
        except:
            pass

    if fecha_hasta:
        try:
            f_hasta = datetime.fromisoformat(fecha_hasta)
            f_hasta = f_hasta.replace(hour=23, minute=59, second=59)
            cambios = cambios.filter(fecha_cambio__lte=f_hasta)
        except:
            pass

    if doctor_id:
        cambios = cambios.filter(horario__doctor_id=doctor_id)

    cambios = cambios.order_by('-fecha_cambio')

    wb = Workbook()
    ws = wb.active
    ws.title = "Cambios de Horarios"

    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="1A1F71", end_color="1A1F71", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin'),
    )

    ws.merge_cells('A1:H1')
    title_cell = ws['A1']
    title_cell.value = "REPORTE DE CAMBIOS DE HORARIOS"
    title_cell.font = Font(bold=True, size=14, color="1A1F71")
    title_cell.alignment = Alignment(horizontal="center")

    ws.merge_cells('A2:H2')
    subtitle_cell = ws['A2']
    subtitle_cell.value = "Facultad de Medicina - U.M.S.A."
    subtitle_cell.font = Font(size=10, color="8B1A1A", italic=True)
    subtitle_cell.alignment = Alignment(horizontal="center")

    headers = ['Doctor', 'C.I.', 'Día Anterior', 'Hora Anterior', 'Día Nuevo', 'Hora Nueva', 'Admin', 'Fecha']
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=4, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = thin_border

    DIAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']

    for row_idx, cambio in enumerate(cambios, 5):
        doctor = cambio.horario.doctor
        datos = [
            f"{doctor.apellidos} {doctor.nombres}",
            doctor.ci,
            DIAS[cambio.dia_semana_anterior],
            f"{cambio.hora_entrada_anterior.strftime('%H:%M')}-{cambio.hora_salida_anterior.strftime('%H:%M')}",
            DIAS[cambio.dia_semana_nuevo],
            f"{cambio.hora_entrada_nueva.strftime('%H:%M')}-{cambio.hora_salida_nueva.strftime('%H:%M')}",
            cambio.admin.username if cambio.admin else 'N/A',
            cambio.fecha_cambio.strftime('%d/%m/%Y %H:%M'),
        ]
        for col, valor in enumerate(datos, 1):
            cell = ws.cell(row=row_idx, column=col, value=valor)
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="center")

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="cambios_horarios.xlsx"'
    wb.save(response)
    return response



# =============================================================================
# GESTIÓN DE ADMINISTRADORES
# =============================================================================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_listar_admins(request):
    admins = User.objects.filter(is_staff=True).order_by('username')
    return Response(UserSerializer(admins, many=True).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_crear_admin(request):
    username = request.data.get('username', '').strip()
    email = request.data.get('email', '').strip()
    password = request.data.get('password', '')
    password2 = request.data.get('password2', '')

    if not username or not password:
        return Response({'error': 'Usuario y contraseña son obligatorios.'},
                        status=status.HTTP_400_BAD_REQUEST)
    if password != password2:
        return Response({'error': 'Las contraseñas no coinciden.'},
                        status=status.HTTP_400_BAD_REQUEST)
    if User.objects.filter(username=username).exists():
        return Response({'error': f'El usuario "{username}" ya existe.'},
                        status=status.HTTP_400_BAD_REQUEST)

    user = User.objects.create_user(username=username, email=email, password=password)
    user.is_staff = True
    user.save()
    return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def api_editar_admin(request, user_id):
    # Solo el súper administrador puede editar otros admins
    if not request.user.is_superuser:
        return Response(
            {'error': 'Solo el súper administrador puede editar admins.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    user = User.objects.filter(id=user_id, is_staff=True).first()
    if not user:
        return Response({'error': 'Admin no encontrado'}, status=status.HTTP_404_NOT_FOUND)

    username = request.data.get('username', '').strip()
    email = request.data.get('email', '').strip()
    password = request.data.get('password', '')
    password2 = request.data.get('password2', '')

    # Validar username único (si se está cambiando)
    if username and username != user.username:
        if User.objects.filter(username=username).exists():
            return Response({'error': f'El usuario "{username}" ya existe.'},
                            status=status.HTTP_400_BAD_REQUEST)
        user.username = username

    # Actualizar email
    if email:
        user.email = email

    # Actualizar contraseña
    if password:
        if password != password2:
            return Response({'error': 'Las contraseñas no coinciden.'},
                            status=status.HTTP_400_BAD_REQUEST)
        user.set_password(password)

    user.save()
    return Response(UserSerializer(user).data)


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def api_cambiar_password(request, user_id):
    # Solo el súper administrador puede cambiar contraseñas
    if not request.user.is_superuser:
        return Response(
            {'error': 'Solo el súper administrador puede cambiar contraseñas.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    target_user = User.objects.filter(id=user_id, is_staff=True).first()
    if not target_user:
        return Response({'error': 'Admin no encontrado'}, status=status.HTTP_404_NOT_FOUND)

    new_password = request.data.get('new_password', '')
    new_password2 = request.data.get('new_password2', '')

    if not new_password:
        return Response({'error': 'La contraseña no puede estar vacía.'},
                        status=status.HTTP_400_BAD_REQUEST)
    if new_password != new_password2:
        return Response({'error': 'Las contraseñas no coinciden.'},
                        status=status.HTTP_400_BAD_REQUEST)

    target_user.set_password(new_password)
    target_user.save()

    if target_user == request.user:
        update_session_auth_hash(request, target_user)

    return Response({'success': True})


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def api_eliminar_admin(request, user_id):
    return Response(
        {'error': 'No está permitido eliminar cuentas de administrador.'},
        status=status.HTTP_403_FORBIDDEN
    )


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def api_toggle_admin_status(request, user_id):
    """
    Habilitar/deshabilitar un admin. Solo el súper admin puede hacerlo.
    """
    if not request.user.is_superuser:
        return Response(
            {'error': 'Solo el súper administrador puede cambiar el estado de otros admins.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    target_user = User.objects.filter(id=user_id, is_staff=True).first()
    if not target_user:
        return Response({'error': 'Admin no encontrado'}, status=status.HTTP_404_NOT_FOUND)
    
    # No permitir deshabilitar al super admin
    if target_user.is_superuser:
        return Response(
            {'error': 'No se puede deshabilitar el súper administrador.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    target_user.is_active = not target_user.is_active
    target_user.save()
    
    return Response({
        'success': True,
        'user': UserSerializer(target_user).data,
        'mensaje': f'Admin {"habilitado" if target_user.is_active else "deshabilitado"} correctamente.'
    })


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def api_toggle_superuser(request, user_id):
    """
    Promover/degradar un admin a Super Admin. Solo el súper admin puede hacerlo.
    No se puede ejecutar sobre uno mismo.
    """
    if not request.user.is_superuser:
        return Response(
            {'error': 'Solo el súper administrador puede cambiar roles.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    if user_id == request.user.id:
        return Response(
            {'error': 'No se puede cambiar tu propio rol.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    target_user = User.objects.filter(id=user_id, is_staff=True).first()
    if not target_user:
        return Response({'error': 'Admin no encontrado'}, status=status.HTTP_404_NOT_FOUND)
    
    target_user.is_superuser = not target_user.is_superuser
    target_user.save()
    
    return Response({
        'success': True,
        'user': UserSerializer(target_user).data,
        'mensaje': f'Admin {"promovido a Super Admin" if target_user.is_superuser else "degradado a admin regular"} correctamente.'
    })


# =============================================================================
# CALENDARIO DE DOCTORES
# =============================================================================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_calendario_doctores(request):
    """
    Obtiene los doctores con sus horarios para el calendario.
    Parámetro opcional: fecha (formato YYYY-MM-DD) para obtener horarios de ese día
    Si no se proporciona fecha, retorna el día actual.
    """
    fecha_str = request.query_params.get('fecha', timezone.localdate().isoformat())
    
    try:
        fecha = date.fromisoformat(fecha_str)
    except ValueError:
        fecha = timezone.localdate()
    
    dia_semana = fecha.weekday()  # 0=Lunes ... 6=Domingo
    
    doctores = Doctor.objects.filter(activo=True).prefetch_related('horarios').order_by('apellidos', 'nombres')
    
    resultado = []
    for doctor in doctores:
        horarios_dia = doctor.horarios.filter(dia_semana=dia_semana).order_by('hora_entrada_esperada')
        
        if horarios_dia.exists():
            turnos = []
            for horario in horarios_dia:
                asistencia = Asistencia.objects.filter(
                    doctor=doctor, fecha=fecha, horario=horario
                ).first()
                turnos.append({
                    'horario_id': horario.id,
                    'hora_entrada': horario.hora_entrada_esperada.strftime('%H:%M'),
                    'hora_salida': horario.hora_salida_esperada.strftime('%H:%M'),
                    'firmo_entrada': asistencia.firmo_entrada if asistencia else False,
                    'firmo_salida': asistencia.firmo_salida if asistencia else False,
                    'asistio': asistencia.firmo_entrada if asistencia else False,
                })
            
            resultado.append({
                'doctor_id': doctor.id,
                'nombre': doctor.nombre_completo,
                'ci': doctor.ci,
                'especialidad': doctor.especialidad or 'N/A',
                'turnos': turnos,
            })
    
    return Response({
        'fecha': fecha.isoformat(),
        'dia_semana': fecha.strftime('%A'),  # Nombre del día
        'doctores': resultado,
        'total_doctores': len(resultado),
    })


# =============================================================================
# VISTAS PARA DOCTORES (Dashboard personal)
# =============================================================================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_asistencias_doctor(request):
    """
    Obtiene las asistencias del doctor autenticado (solo datos básicos).
    Parámetros: fecha_desde, fecha_hasta (YYYY-MM-DD)
    """
    try:
        doctor_profile = request.user.doctor_profile
    except:
        return Response(
            {'error': 'El usuario no está vinculado a un doctor.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    hoy = timezone.localdate()
    fecha_desde = request.query_params.get('fecha_desde', (hoy - timedelta(days=30)).isoformat())
    fecha_hasta = request.query_params.get('fecha_hasta', hoy.isoformat())
    
    try:
        f_desde = date.fromisoformat(fecha_desde)
        f_hasta = date.fromisoformat(fecha_hasta)
    except ValueError:
        f_desde = hoy - timedelta(days=30)
        f_hasta = hoy
    
    asistencias = Asistencia.objects.filter(
        doctor=doctor_profile,
        fecha__gte=f_desde,
        fecha__lte=f_hasta
    ).order_by('-fecha')
    
    return Response({
        'doctor': DoctorSerializer(doctor_profile).data,
        'asistencias': AsistenciaBasicaSerializer(asistencias, many=True).data,
        'total_asistencias': asistencias.count(),
        'fecha_desde': f_desde.isoformat(),
        'fecha_hasta': f_hasta.isoformat(),
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_resumen_doctor(request):
    """
    Obtiene un resumen de asistencias del doctor (este mes, horas, etc.)
    """
    try:
        doctor_profile = request.user.doctor_profile
    except:
        return Response(
            {'error': 'El usuario no está vinculado a un doctor.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    hoy = timezone.localdate()
    inicio_mes = hoy.replace(day=1)
    
    asistencias_mes = Asistencia.objects.filter(
        doctor=doctor_profile,
        fecha__gte=inicio_mes,
        fecha__lte=hoy
    )
    
    total_dias = asistencias_mes.count()
    dias_con_entrada = asistencias_mes.filter(hora_entrada__isnull=False).count()
    dias_con_salida = asistencias_mes.filter(hora_salida__isnull=False).count()
    
    return Response({
        'doctor': DoctorSerializer(doctor_profile).data,
        'mes': hoy.strftime('%B %Y'),
        'total_registros': total_dias,
        'dias_con_entrada': dias_con_entrada,
        'dias_con_salida': dias_con_salida,
        'fecha_hoy': hoy.isoformat(),
    })


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def api_cambiar_password_doctor(request):
    """
    Permite que un doctor cambie su propia contraseña.
    Requiere: password_actual, password_nuevo en el body
    """
    try:
        doctor_profile = request.user.doctor_profile
    except:
        return Response(
            {'error': 'El usuario no está vinculado a un doctor.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    password_actual = request.data.get('password_actual', '').strip()
    password_nuevo = request.data.get('password_nuevo', '').strip()
    
    if not password_actual or not password_nuevo:
        return Response(
            {'error': 'La contraseña actual y la nueva son requeridas.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    if len(password_nuevo) < 6:
        return Response(
            {'error': 'La nueva contraseña debe tener al menos 6 caracteres.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Verificar que la contraseña actual sea correcta
    if not request.user.check_password(password_actual):
        return Response(
            {'error': 'La contraseña actual es incorrecta.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Cambiar la contraseña
    request.user.set_password(password_nuevo)
    request.user.save()
    update_session_auth_hash(request, request.user)  # Mantener la sesión activa
    
    return Response({
        'success': True,
        'mensaje': 'Contraseña actualizada correctamente.'
    })


# =============================================================================
# GESTIÓN DE USUARIOS PARA DOCTORES (Admin)
# =============================================================================
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_asignar_usuario_doctor(request, doctor_id):
    """
    Asigna un usuario existente a un doctor.
    Requiere: user_id en el body
    Solo para admin
    """
    if not request.user.is_staff:
        return Response(
            {'error': 'Solo administradores pueden asignar usuarios.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    doctor = Doctor.objects.filter(id=doctor_id).first()
    if not doctor:
        return Response({'error': 'Doctor no encontrado'}, status=status.HTTP_404_NOT_FOUND)
    
    user_id = request.data.get('user_id')
    if not user_id:
        return Response({'error': 'user_id es requerido'}, status=status.HTTP_400_BAD_REQUEST)
    
    user = User.objects.filter(id=user_id).first()
    if not user:
        return Response({'error': 'Usuario no encontrado'}, status=status.HTTP_404_NOT_FOUND)
    
    # Verificar que el usuario no esté ya asignado a otro doctor
    try:
        if user.doctor_profile and user.doctor_profile.id != doctor_id:
            return Response(
                {'error': f'Este usuario ya está asignado a otro doctor.'},
                status=status.HTTP_400_BAD_REQUEST
            )
    except Doctor.DoesNotExist:
        # El usuario no tiene doctor_profile asignado, eso está bien
        pass
    
    doctor.user = user
    doctor.tipo = 'doctor'
    doctor.save()
    
    return Response({
        'success': True,
        'doctor': DoctorSerializer(doctor).data,
        'mensaje': f'Usuario "{user.username}" asignado a {doctor.nombre_completo}'
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_desasignar_usuario_doctor(request, doctor_id):
    """
    Desvincula un usuario de un doctor.
    Solo para admin
    """
    if not request.user.is_staff:
        return Response(
            {'error': 'Solo administradores pueden desasignar usuarios.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    doctor = Doctor.objects.filter(id=doctor_id).first()
    if not doctor:
        return Response({'error': 'Doctor no encontrado'}, status=status.HTTP_404_NOT_FOUND)
    
    if not doctor.user:
        return Response(
            {'error': 'Este doctor no tiene usuario asignado.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    usuario_anterior = doctor.user.username
    doctor.user = None
    doctor.save()
    
    return Response({
        'success': True,
        'doctor': DoctorSerializer(doctor).data,
        'mensaje': f'Usuario "{usuario_anterior}" desvinculado de {doctor.nombre_completo}'
    })
