from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User


class Doctor(models.Model):
    TIPO_CHOICES = [
        ('doctor', 'Doctor'),
        ('admin', 'Administrador'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True, related_name='doctor_profile')
    nombres = models.CharField(max_length=100)
    apellidos = models.CharField(max_length=100)
    ci = models.CharField(max_length=20, unique=True, verbose_name='Cédula de Identidad')
    especialidad = models.CharField(max_length=100, blank=True, null=True)
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES, default='doctor', help_text='Determina si es doctor o administrador')
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = 'app_doctor'
        ordering = ['apellidos', 'nombres']
        verbose_name = 'Doctor'
        verbose_name_plural = 'Doctores'

    def __str__(self):
        return f"Dr(a). {self.nombres} {self.apellidos}"

    @property
    def nombre_completo(self):
        return f"{self.nombres} {self.apellidos}"
    
    @property
    def es_admin(self):
        return self.tipo == 'admin'
    
    @property
    def es_doctor(self):
        return self.tipo == 'doctor'


class Horario(models.Model):
    DIAS_SEMANA = [
        (0, 'Lunes'),
        (1, 'Martes'),
        (2, 'Miércoles'),
        (3, 'Jueves'),
        (4, 'Viernes'),
        (5, 'Sábado'),
        (6, 'Domingo'),
    ]

    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='horarios')
    dia_semana = models.IntegerField(choices=DIAS_SEMANA)
    hora_entrada_esperada = models.TimeField()
    hora_salida_esperada = models.TimeField()
    asignatura = models.CharField(max_length=255, blank=True, null=True, 
                                  help_text='Nombre de la materia/asignatura (ej: Cardiología, Cirugía General)')

    class Meta:
        db_table = 'app_horario'
        ordering = ['dia_semana', 'hora_entrada_esperada']
        verbose_name = 'Horario'
        verbose_name_plural = 'Horarios'

    def __str__(self):
        asig_text = f" - {self.asignatura}" if self.asignatura else ""
        return f"{self.doctor} - {self.get_dia_semana_display()}: {self.hora_entrada_esperada} a {self.hora_salida_esperada}{asig_text}"


class Asistencia(models.Model):
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='asistencias')
    horario = models.ForeignKey(Horario, on_delete=models.CASCADE, related_name='asistencias', null=True, blank=True)
    fecha = models.DateField(default=timezone.localdate)

    # Entrada
    firma_entrada = models.CharField(max_length=255, blank=True, null=True,
                                     help_text='Ruta de la imagen de firma de entrada')
    foto_entrada = models.CharField(max_length=255, blank=True, null=True,
                                    help_text='Ruta de la foto de entrada')
    hora_entrada = models.DateTimeField(blank=True, null=True)
    latitud_entrada = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitud_entrada = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    direccion_entrada = models.CharField(max_length=300, blank=True, null=True,
                                        help_text='Dirección obtenida del GPS (reverse geocoding)')

    # Salida
    firma_salida = models.CharField(max_length=255, blank=True, null=True,
                                    help_text='Ruta de la imagen de firma de salida')
    foto_salida = models.CharField(max_length=255, blank=True, null=True,
                                   help_text='Ruta de la foto de salida')
    hora_salida = models.DateTimeField(blank=True, null=True)
    latitud_salida = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitud_salida = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    direccion_salida = models.CharField(max_length=300, blank=True, null=True,
                                       help_text='Dirección obtenida del GPS (reverse geocoding)')

    class Meta:
        db_table = 'app_asistencia'
        unique_together = ['doctor', 'fecha', 'horario']
        ordering = ['-fecha', '-hora_entrada']
        verbose_name = 'Asistencia'
        verbose_name_plural = 'Asistencias'

    def __str__(self):
        return f"{self.doctor} - {self.fecha}"

    @property
    def firmo_entrada(self):
        return self.firma_entrada is not None and self.firma_entrada != ''

    @property
    def firmo_salida(self):
        return self.firma_salida is not None and self.firma_salida != ''


class CambioHorario(models.Model):
    horario = models.ForeignKey(Horario, on_delete=models.CASCADE, related_name='cambios')
    admin = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='cambios_horarios')
    
    # Valores anteriores
    dia_semana_anterior = models.IntegerField()
    hora_entrada_anterior = models.TimeField()
    hora_salida_anterior = models.TimeField()
    
    # Valores nuevos
    dia_semana_nuevo = models.IntegerField()
    hora_entrada_nueva = models.TimeField()
    hora_salida_nueva = models.TimeField()
    
    fecha_cambio = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'app_cambio_horario'
        ordering = ['-fecha_cambio']
        verbose_name = 'Cambio de Horario'
        verbose_name_plural = 'Cambios de Horario'

    def __str__(self):
        return f"Cambio en horario de {self.horario.doctor} - {self.fecha_cambio}"
