"""
Funciones para reverse geocoding (convertir coordenadas a dirección)
Usa OpenStreetMap Nominatim (gratis, sin API key)
"""
import requests
from django.core.cache import cache


def get_address_from_coordinates(latitude, longitude, timeout=5):
    """
    Convierte latitud/longitud a dirección usando OpenStreetMap Nominatim.
    
    Args:
        latitude (float): Latitud
        longitude (float): Longitud
        timeout (int): Timeout en segundos
    
    Returns:
        str: Dirección legible o None si hay error
    
    Ejemplo:
        >>> get_address_from_coordinates(-16.5, -68.1)
        'Calle Potosí, La Paz, Bolivia'
    """
    cache_key = f"address_{latitude}_{longitude}"
    cached = cache.get(cache_key)
    if cached:
        return cached
    
    try:
        url = "https://nominatim.openstreetmap.org/reverse"
        params = {
            "lat": latitude,
            "lon": longitude,
            "format": "json",
            "zoom": 18,  # Máximo detalle
            "addressdetails": 1
        }
        headers = {
            "User-Agent": "SistemaAsistencia/1.0"  # Nominatim requiere User-Agent
        }
        
        response = requests.get(url, params=params, headers=headers, timeout=timeout)
        response.raise_for_status()
        
        data = response.json()
        address = data.get("address", {})
        
        # Construir dirección legible
        parts = []
        
        # Prioridad: calle/vía → número → barrio → pueblo → ciudad
        if address.get("road"):
            parts.append(address["road"])
        if address.get("house_number"):
            parts.append(f"#{address['house_number']}")
        if address.get("neighbourhood"):
            parts.append(address["neighbourhood"])
        elif address.get("suburb"):
            parts.append(address["suburb"])
        if address.get("city"):
            parts.append(address["city"])
        elif address.get("town"):
            parts.append(address["town"])
        
        if not parts and address.get("display_name"):
            # Fallback: usar display_name completo
            parts = [address["display_name"].split(",")[0]]
        
        direccion = ", ".join(parts) if parts else None
        
        # Cachear por 24 horas (las coordenadas no cambian)
        if direccion:
            cache.set(cache_key, direccion, 60 * 60 * 24)
        
        return direccion
        
    except requests.timeout:
        print(f"Timeout en reverse geocoding para {latitude}, {longitude}")
        return None
    except requests.RequestException as e:
        print(f"Error en reverse geocoding: {e}")
        return None
    except Exception as e:
        print(f"Error inesperado en reverse geocoding: {e}")
        return None
