from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from mi_app.models import Doctor


class Command(BaseCommand):
    help = 'Crear usuario y asignarlo a un doctor'

    def add_arguments(self, parser):
        parser.add_argument('--username', type=str, help='Username del usuario', required=True)
        parser.add_argument('--password', type=str, help='Contraseña del usuario', required=True)
        parser.add_argument('--doctor-id', type=int, help='ID del doctor', required=True)
        parser.add_argument('--email', type=str, help='Email del usuario (opcional)', default='')

    def handle(self, *args, **options):
        username = options['username']
        password = options['password']
        email = options['email']
        doctor_id = options['doctor_id']

        # Verificar que el doctor existe
        try:
            doctor = Doctor.objects.get(id=doctor_id)
        except Doctor.DoesNotExist:
            self.stdout.write(self.style.ERROR(f'❌ Doctor con ID {doctor_id} no encontrado'))
            return

        # Verificar que el usuario no existe
        if User.objects.filter(username=username).exists():
            self.stdout.write(self.style.ERROR(f'❌ El usuario "{username}" ya existe'))
            return

        # Crear usuario
        user = User.objects.create_user(username=username, email=email, password=password)
        
        # Asignar usuario al doctor
        doctor.user = user
        doctor.tipo = 'doctor'
        doctor.save()

        self.stdout.write(self.style.SUCCESS(
            f'✅ Usuario "{username}" creado y asignado a {doctor.nombre_completo}'
        ))
        self.stdout.write(self.style.SUCCESS(f'   Doctor: {doctor.nombre_completo}'))
        self.stdout.write(self.style.SUCCESS(f'   Usuario: {username}'))
        self.stdout.write(self.style.SUCCESS(f'   Email: {email or "N/A"}'))
