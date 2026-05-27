from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from mi_app.models import Doctor


class Command(BaseCommand):
    help = 'Crea datos iniciales: Admin y Doctor de prueba'

    def handle(self, *args, **options):
        # Crear usuario Admin
        if not User.objects.filter(username='admin').exists():
            admin_user = User.objects.create_user(
                username='admin',
                email='admin@gmail.com',
                password='admin123',
                is_staff=True,
                is_superuser=True
            )
            self.stdout.write(
                self.style.SUCCESS('✅ Admin creado: usuario=admin, contraseña=admin123')
            )
        else:
            self.stdout.write(self.style.WARNING('⚠️  Admin ya existe'))

        # Crear usuario Doctor
        doctor_username = 'alexsapereyra'
        if not User.objects.filter(username=doctor_username).exists():
            doctor_user = User.objects.create_user(
                username=doctor_username,
                email='alexsapereyra@gmail.com',
                password='1234'
            )
            self.stdout.write(
                self.style.SUCCESS(f'✅ Usuario Doctor creado: usuario={doctor_username}, contraseña=1234')
            )
        else:
            doctor_user = User.objects.get(username=doctor_username)
            self.stdout.write(self.style.WARNING(f'⚠️  Usuario Doctor ya existe'))

        # Crear Doctor
        if not Doctor.objects.filter(ci='9160014').exists():
            doctor = Doctor.objects.create(
                nombres='Alex',
                apellidos='Sánchez Pereyra',
                ci='9160014',
                especialidad='Medicina General',
                user=doctor_user,
                activo=True,
                tipo='doctor'
            )
            self.stdout.write(
                self.style.SUCCESS(f'✅ Doctor creado: {doctor.nombres} {doctor.apellidos}, CI={doctor.ci}')
            )
        else:
            self.stdout.write(self.style.WARNING('⚠️  Doctor ya existe'))

        self.stdout.write(self.style.SUCCESS('\n✨ Seeder completado. Datos iniciales listos para usar.'))
