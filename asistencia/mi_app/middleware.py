from django.contrib.auth import logout
from django.utils.deprecation import MiddlewareMixin
from django.conf import settings


class SessionValidationMiddleware(MiddlewareMixin):
    """
    Middleware para invalidar sesiones cuando el servidor reinicia
    Compara el timestamp de la sesión con el del servidor
    """

    def process_request(self, request):
        if request.user.is_authenticated:
            # Obtener timestamp de inicio de sesión del usuario
            session_start_time = request.session.get('server_start_time')
            
            # Si no tiene timestamp o es diferente al del servidor, limpiar
            if not session_start_time or session_start_time != settings.SERVER_START_TIME:
                logout(request)

        return None

