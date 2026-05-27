from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Doctor, Horario, Asistencia, CambioHorario


class HorarioSerializer(serializers.ModelSerializer):
    dia_semana_display = serializers.CharField(source='get_dia_semana_display', read_only=True)

    class Meta:
        model = Horario
        fields = ['id', 'doctor', 'dia_semana', 'dia_semana_display',
                  'hora_entrada_esperada', 'hora_salida_esperada', 'asignatura']


class DoctorSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.CharField(read_only=True)
    horarios = HorarioSerializer(many=True, read_only=True)
    usuario = serializers.CharField(source='user.username', read_only=True)
    email = serializers.CharField(source='user.email', read_only=True, allow_null=True)
    user_id = serializers.SerializerMethodField()

    def get_user_id(self, obj):
        return obj.user.id if obj.user else None

    class Meta:
        model = Doctor
        fields = ['id', 'nombres', 'apellidos', 'ci', 'especialidad',
                  'activo', 'nombre_completo', 'horarios', 'usuario', 'email', 'user_id', 'tipo']


class AsistenciaSerializer(serializers.ModelSerializer):
    doctor_nombre = serializers.CharField(source='doctor.nombre_completo', read_only=True)
    doctor_ci = serializers.CharField(source='doctor.ci', read_only=True)
    horario_detalle = HorarioSerializer(source='horario', read_only=True)
    firmo_entrada = serializers.BooleanField(read_only=True)
    firmo_salida = serializers.BooleanField(read_only=True)

    class Meta:
        model = Asistencia
        fields = ['id', 'doctor', 'doctor_nombre', 'doctor_ci', 'horario',
                  'horario_detalle', 'fecha', 'firma_entrada', 'hora_entrada',
                  'foto_entrada', 'latitud_entrada', 'longitud_entrada', 'direccion_entrada',
                  'firma_salida', 'hora_salida', 'foto_salida',
                  'latitud_salida', 'longitud_salida', 'direccion_salida',
                  'firmo_entrada', 'firmo_salida']


class AsistenciaBasicaSerializer(serializers.ModelSerializer):
    """Serializer para doctores - solo datos básicos"""
    doctor_nombre = serializers.CharField(source='doctor.nombre_completo', read_only=True)
    hora_entrada_formateada = serializers.SerializerMethodField()
    hora_salida_formateada = serializers.SerializerMethodField()
    horario_esperado_entrada = serializers.SerializerMethodField()
    horario_esperado_salida = serializers.SerializerMethodField()
    asignatura = serializers.SerializerMethodField()
    firmo_entrada = serializers.SerializerMethodField()
    firmo_salida = serializers.SerializerMethodField()

    class Meta:
        model = Asistencia
        fields = ['id', 'fecha', 'doctor_nombre', 
                  'horario_esperado_entrada', 'horario_esperado_salida',
                  'asignatura',
                  'hora_entrada', 'hora_entrada_formateada',
                  'hora_salida', 'hora_salida_formateada', 
                  'firmo_entrada', 'firmo_salida']
        read_only_fields = fields

    def get_hora_entrada_formateada(self, obj):
        if obj.hora_entrada:
            return obj.hora_entrada.strftime('%H:%M:%S')
        return None

    def get_hora_salida_formateada(self, obj):
        if obj.hora_salida:
            return obj.hora_salida.strftime('%H:%M:%S')
        return None

    def get_horario_esperado_entrada(self, obj):
        if obj.horario:
            return obj.horario.hora_entrada_esperada.strftime('%H:%M') if obj.horario.hora_entrada_esperada else None
        return None

    def get_horario_esperado_salida(self, obj):
        if obj.horario:
            return obj.horario.hora_salida_esperada.strftime('%H:%M') if obj.horario.hora_salida_esperada else None
        return None

    def get_asignatura(self, obj):
        if obj.horario and obj.horario.asignatura:
            return obj.horario.asignatura
        return None

    def get_firmo_entrada(self, obj):
        return obj.firmo_entrada

    def get_firmo_salida(self, obj):
        return obj.firmo_salida


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'is_staff', 'is_superuser', 'is_active', 'last_login']
        read_only_fields = ['last_login']


class CambioHorarioSerializer(serializers.ModelSerializer):
    doctor_nombre = serializers.CharField(source='horario.doctor.nombre_completo', read_only=True)
    doctor_ci = serializers.CharField(source='horario.doctor.ci', read_only=True)
    admin_nombre = serializers.CharField(source='admin.username', read_only=True)
    dia_semana_anterior_display = serializers.SerializerMethodField()
    dia_semana_nuevo_display = serializers.SerializerMethodField()

    class Meta:
        model = CambioHorario
        fields = ['id', 'horario', 'doctor_nombre', 'doctor_ci', 'admin', 'admin_nombre',
                  'dia_semana_anterior', 'dia_semana_anterior_display',
                  'hora_entrada_anterior', 'hora_salida_anterior',
                  'dia_semana_nuevo', 'dia_semana_nuevo_display',
                  'hora_entrada_nueva', 'hora_salida_nueva', 'fecha_cambio']
        read_only_fields = ['fecha_cambio']

    def get_dia_semana_anterior_display(self, obj):
        DIAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']
        return DIAS[obj.dia_semana_anterior]

    def get_dia_semana_nuevo_display(self, obj):
        DIAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']
        return DIAS[obj.dia_semana_nuevo]
