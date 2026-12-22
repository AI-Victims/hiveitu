"""Ayazağa yerleşkesi başlangıç lokasyonları (T-08.1, #26).

Koordinatlar OpenStreetMap'teki bina ve alanların merkezinden alındı (2026-12-13). Yarıçaplar
büyük binalar ve kapalı alandaki GPS hatası için geniş başlar; saha testinden sonra (WBS-9.4,
#38) yönetici panelinden ayarlanır (ADR-0010 §1). Liste değişirse yalnızca yeni `code`'lar
eklenir: `seed_campus_locations` var olan satırlara dokunmaz.
"""

from dataclasses import dataclass

from .models import LocationCategory


@dataclass(frozen=True)
class SeedLocation:
    code: str
    name: str
    category: LocationCategory
    latitude: float
    longitude: float
    checkin_radius_m: int


_C = LocationCategory

AYAZAGA_LOCATIONS: tuple[SeedLocation, ...] = (
    SeedLocation(
        "mustafa-inan-kutuphanesi", "Mustafa İnan Kütüphanesi", _C.LIBRARY, 41.103665, 29.021151, 60
    ),
    SeedLocation("merkezi-derslik-a", "Merkezi Derslik A", _C.ACADEMIC, 41.105556, 29.023471, 60),
    SeedLocation("merkezi-derslik-b", "Merkezi Derslik B", _C.ACADEMIC, 41.102676, 29.028016, 60),
    SeedLocation("merkezi-derslik-c", "Merkezi Derslik C", _C.ACADEMIC, 41.103784, 29.018598, 60),
    SeedLocation(
        "elektrik-elektronik",
        "Elektrik-Elektronik Fakültesi",
        _C.ACADEMIC,
        41.104043,
        29.024711,
        80,
    ),
    SeedLocation(
        "bilgisayar-bilisim",
        "Bilgisayar ve Bilişim Fakültesi",
        _C.ACADEMIC,
        41.103184,
        29.025840,
        60,
    ),
    SeedLocation("insaat", "İnşaat Fakültesi", _C.ACADEMIC, 41.104514, 29.018763, 80),
    SeedLocation("maden", "Maden Fakültesi", _C.ACADEMIC, 41.104303, 29.026031, 60),
    SeedLocation(
        "kimya-metalurji", "Kimya-Metalurji Fakültesi", _C.ACADEMIC, 41.103901, 29.027327, 70
    ),
    SeedLocation("fen-edebiyat", "Fen-Edebiyat Fakültesi", _C.ACADEMIC, 41.106767, 29.025230, 70),
    SeedLocation(
        "ucak-uzay", "Uçak ve Uzay Bilimleri Fakültesi", _C.ACADEMIC, 41.101310, 29.021624, 70
    ),
    SeedLocation(
        "gemi-insaati",
        "Gemi İnşaatı ve Deniz Bilimleri Fakültesi",
        _C.ACADEMIC,
        41.102494,
        29.026988,
        60,
    ),
    SeedLocation("ari-teknokent", "ARI Teknokent", _C.RESEARCH, 41.107492, 29.027876, 80),
    SeedLocation("rektorluk", "İTÜ Rektörlüğü", _C.ADMINISTRATION, 41.107469, 29.021479, 60),
    SeedLocation(
        "ogrenci-isleri",
        "Öğrenci İşleri Daire Başkanlığı",
        _C.ADMINISTRATION,
        41.107944,
        29.020230,
        40,
    ),
    SeedLocation("sdkm", "Süleyman Demirel Kültür Merkezi", _C.SOCIAL, 41.107066, 29.023068, 70),
    SeedLocation(
        "ogrenci-sosyal-merkezi",
        "75. Yıl Öğrenci Sosyal Merkezi (Yemekhane)",
        _C.DINING,
        41.104082,
        29.022014,
        60,
    ),
    SeedLocation("gunes-saati-parki", "Güneş Saati Parkı", _C.SOCIAL, 41.107843, 29.022938, 50),
    SeedLocation("merkez-spor-salonu", "Merkez Spor Salonu", _C.SPORTS, 41.102955, 29.021335, 60),
    SeedLocation("stadyum", "İTÜ Stadyumu", _C.SPORTS, 41.101483, 29.023341, 120),
    SeedLocation("olimpik-havuz", "Olimpik Yüzme Havuzu", _C.SPORTS, 41.101264, 29.026540, 70),
    SeedLocation(
        "vadi-yurtlari-yemekhanesi",
        "Vadi Yurtları Yemekhanesi",
        _C.DINING,
        41.108461,
        29.035687,
        60,
    ),
    SeedLocation(
        "metro-itu-ayazaga", "İTÜ-Ayazağa Metro İstasyonu", _C.TRANSPORT, 41.108072, 29.020969, 60
    ),
)
