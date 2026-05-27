from django import forms
from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password
from django.db import transaction
from .models import Doctor, Horario, Asistencia


class DoctorAdminForm(forms.ModelForm):
    """Formulario personalizado para crear/editar doctores con manejo de usuarios"""
    
    # Campos opcionales para crear usuario
    crear_usuario = forms.BooleanField(
        required=False,
        initial=False,
        label='¿Crear nueva cuenta de usuario?',
        help_text='Marca esto para crear una nueva cuenta. Si desmarco, asigna uno existente.'
    )
    nuevo_username = forms.CharField(
        required=False,
        max_length=150,
        label='Nuevo usuario (username)',
        help_text='Ej: dr_juan, dr_maria'
    )
    nueva_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput,
        label='Contraseña',
        help_text='La contraseña del nuevo usuario'
    )
    nueva_password_confirm = forms.CharField(
        required=False,
        widget=forms.PasswordInput,
        label='Confirmar contraseña'
    )
    nuevo_email = forms.EmailField(
        required=False,
        label='Email (opcional)',
        help_text='Email del doctor'
    )

    class Meta:
        model = Doctor
        fields = ['nombres', 'apellidos', 'ci', 'especialidad', 'user', 'tipo', 'activo']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Si está editando, mostrar usuario actual
        if self.instance.pk:
            self.fields['crear_usuario'].initial = False
            if self.instance.user:
                self.fields['nuevo_username'].initial = self.instance.user.username
                self.fields['nuevo_email'].initial = self.instance.user.email
                self.fields['nuevo_username'].disabled = True
                self.fields['nueva_password'].help_text = 'Dejar en blanco para mantener la contraseña actual'
        
        # Hacer user no requerido si vamos a crear uno nuevo
        self.fields['user'].required = False

    def clean(self):
        cleaned_data = super().clean()
        crear_usuario = cleaned_data.get('crear_usuario')
        nuevo_username = cleaned_data.get('nuevo_username')
        nueva_password = cleaned_data.get('nueva_password')
        nueva_password_confirm = cleaned_data.get('nueva_password_confirm')
        user = cleaned_data.get('user')

        # Si desea crear usuario
        if crear_usuario:
            if not nuevo_username:
                raise forms.ValidationError('Debe ingresar un username para crear usuario.')
            if not nueva_password:
                raise forms.ValidationError('Debe ingresar una contraseña.')
            if nueva_password != nueva_password_confirm:
                raise forms.ValidationError('Las contraseñas no coinciden.')
            
            # Verificar que el username no exista
            if User.objects.filter(username=nuevo_username).exclude(
                pk=self.instance.user.pk if self.instance.user else None
            ).exists():
                raise forms.ValidationError(f'El usuario "{nuevo_username}" ya existe.')
        
        # Si no desea crear usuario, debe seleccionar uno existente o dejar vacío
        if not crear_usuario and not user and self.instance.pk:
            # Al editar, si no marca crear_usuario, puede dejar sin usuario
            pass

        return cleaned_data

    def save(self, commit=True):
        doctor = super().save(commit=False)
        crear_usuario = self.cleaned_data.get('crear_usuario')
        nuevo_username = self.cleaned_data.get('nuevo_username')
        nueva_password = self.cleaned_data.get('nueva_password')
        nuevo_email = self.cleaned_data.get('nuevo_email')

        if crear_usuario and nuevo_username:
            # Crear o actualizar usuario
            user, created = User.objects.get_or_create(
                username=nuevo_username,
                defaults={'email': nuevo_email or ''}
            )
            
            if nueva_password:
                user.set_password(nueva_password)
                user.save()
            
            doctor.user = user
            doctor.tipo = 'doctor'

        if commit:
            doctor.save()
        
        return doctor


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    form = DoctorAdminForm
    list_display = ['id', 'nombres', 'apellidos', 'ci', 'especialidad', 'tipo', 'usuario_asignado', 'activo']
    list_filter = ['activo', 'especialidad', 'tipo']
    search_fields = ['nombres', 'apellidos', 'ci', 'user__username']
    list_editable = ['activo']
    readonly_fields = ['usuario_asignado']
    
    fieldsets = (
        ('Información Personal', {
            'fields': ('nombres', 'apellidos', 'ci', 'especialidad')
        }),
        ('Cuenta de Usuario', {
            'fields': (
                'crear_usuario',
                'nuevo_username',
                'nueva_password',
                'nueva_password_confirm',
                'nuevo_email',
                'user',
                'tipo',
                'usuario_asignado',
            ),
            'description': '<strong>✅ Opción A:</strong> Marca "¿Crear nueva cuenta?" para crear un usuario nuevo<br>' +
                          '<strong>✅ Opción B:</strong> Si ya existe, selecciona en el campo "user"<br>' +
                          '<strong>⚠️ Nota:</strong> Al editar, deja en blanco la contraseña para mantener la actual.'
        }),
        ('Estado', {
            'fields': ('activo',)
        }),
    )
    
    def usuario_asignado(self, obj):
        if obj.user:
            status = '✅' if obj.user.is_active else '❌'
            return f"{status} {obj.user.username} ({obj.user.email})"
        return "❌ No asignado"
    usuario_asignado.short_description = "Usuario Asignado"
    
    actions = ['crear_usuario_para_doctor', 'cambiar_tipo_a_doctor', 'cambiar_tipo_a_admin']
    
    def crear_usuario_para_doctor(self, request, queryset):
        """Action para crear usuarios para múltiples doctores"""
        doctores_sin_usuario = queryset.filter(user__isnull=True)
        count = 0
        for doctor in doctores_sin_usuario:
            # Crear username automático: inicial + apellido
            username = f"{doctor.nombres[0].lower()}{doctor.apellidos.lower().replace(' ', '')}"
            i = 1
            original_username = username
            while User.objects.filter(username=username).exists():
                username = f"{original_username}{i}"
                i += 1
            
            # Crear usuario con contraseña temporal
            password = f"Temporal@{doctor.ci[-4:]}"
            user = User.objects.create_user(username=username, password=password)
            doctor.user = user
            doctor.tipo = 'doctor'
            doctor.save()
            count += 1
        
        self.message_user(request, f'✅ {count} usuarios creados automáticamente')
    crear_usuario_para_doctor.short_description = "Crear usuarios automáticos para doctores sin usuario"
    
    def cambiar_tipo_a_doctor(self, request, queryset):
        """Cambiar tipo a 'doctor'"""
        count = queryset.filter(user__isnull=False).update(tipo='doctor')
        self.message_user(request, f'✅ {count} doctores cambiados a tipo "doctor"')
    cambiar_tipo_a_doctor.short_description = "Cambiar tipo a Doctor"
    
    def cambiar_tipo_a_admin(self, request, queryset):
        """Cambiar tipo a 'admin'"""
        count = queryset.filter(user__isnull=False).update(tipo='admin')
        self.message_user(request, f'✅ {count} doctores cambiados a tipo "admin"')
    cambiar_tipo_a_admin.short_description = "Cambiar tipo a Admin"


class HorarioInline(admin.TabularInline):
    model = Horario
    extra = 1


@admin.register(Horario)
class HorarioAdmin(admin.ModelAdmin):
    list_display = ['doctor', 'dia_semana', 'hora_entrada_esperada', 'hora_salida_esperada']
    list_filter = ['dia_semana', 'doctor']


@admin.register(Asistencia)
class AsistenciaAdmin(admin.ModelAdmin):
    list_display = ['doctor', 'fecha', 'hora_entrada', 'hora_salida', 'firma_entrada', 'firma_salida']
    list_filter = ['fecha', 'doctor']
    search_fields = ['doctor__nombres', 'doctor__apellidos']
    date_hierarchy = 'fecha'
    readonly_fields = ['firma_entrada', 'firma_salida', 'hora_entrada', 'hora_salida']
