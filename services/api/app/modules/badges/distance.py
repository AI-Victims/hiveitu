"""Check-in mesafesi (ADR-0010 §3.1). Saf fonksiyonlar: veritabanı ve log yok.

Konum yalnızca bu hesap için kullanılır ve hiçbir yere yazılmaz (NFR-10).
"""

import math

# Ortalama Dünya yarıçapı (metre). Kampüs ölçeğinde elipsoit farkı yarıçap hatasının çok altında.
EARTH_RADIUS_M = 6_371_000


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """İki nokta arasındaki büyük çember mesafesi (Haversine), metre."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = phi2 - phi1
    d_lambda = math.radians(lon2 - lon1)
    h = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def within_radius(distance: float, radius_m: int) -> bool:
    """Yarıçap dahil: tam sınırdaki nokta içeride sayılır."""
    return distance <= radius_m


def rounded_distance_m(distance: float) -> int:
    """Kullanıcıya gösterilen mesafe: 10 metreye, yukarı yuvarlanmış (UC-13 E1).

    Yukarı: yarıçap dışında reddedilen check-in'de gösterilen değer yarıçaptan büyük kalır
    (60,5 m → 70 m; en yakına yuvarlansa 60 m olur ve yarıçapla aynı görünürdü).
    """
    return math.ceil(distance / 10) * 10
