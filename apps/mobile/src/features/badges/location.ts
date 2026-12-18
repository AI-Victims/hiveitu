/**
 * Check-in için cihaz konumu (NFR-10, ADR-0010). Konum yalnızca kullanıcı check-in düğmesine
 * bastığında, ön plan izniyle ve bir kez okunur. Arka plan izni istenmez, konum izlenmez ve
 * hiçbir yerde saklanmaz; okunan değer yalnızca o check-in isteğinde sunucuya gider.
 */
import * as Location from "expo-location";

export interface Position {
  latitude: number;
  longitude: number;
  /** Cihazın bildirdiği doğruluk (metre); bildirmezse boş. */
  accuracy_m: number | null;
}

/**
 * - `services_off`: cihazın konum servisleri kapalı.
 * - `denied`: izin verilmedi, sonra yeniden sorulabilir.
 * - `blocked`: izin kalıcı olarak reddedildi; yalnızca ayarlardan açılır.
 * - `unavailable`: izin var ama konum alınamadı.
 */
export type LocationErrorKind = "services_off" | "denied" | "blocked" | "unavailable";

export class LocationError extends Error {
  constructor(readonly kind: LocationErrorKind) {
    super(`location: ${kind}`);
    this.name = "LocationError";
  }
}

/** Ön plan iznini ister ve konumu bir kez okur. Hata durumlarında `LocationError` fırlatır. */
export async function readCurrentPosition(): Promise<Position> {
  if (!(await Location.hasServicesEnabledAsync())) throw new LocationError("services_off");

  const permission = await Location.requestForegroundPermissionsAsync();
  if (!permission.granted) {
    throw new LocationError(permission.canAskAgain ? "denied" : "blocked");
  }

  let position: Location.LocationObject;
  try {
    // Orta doğruluk yeterli: yarıçaplar bina ölçeğinde, onlarca metre (ADR-0010 §1).
    position = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
  } catch {
    throw new LocationError("unavailable");
  }
  const { latitude, longitude, accuracy } = position.coords;
  return { latitude, longitude, accuracy_m: accuracy ?? null };
}
