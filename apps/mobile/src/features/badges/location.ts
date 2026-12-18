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
 * - `imprecise`: yalnızca yaklaşık konum izni var (Android "Yaklaşık", iOS "Kesin Konum" kapalı);
 *   koordinat kilometre ölçeğinde bulanık olur, check-in yarıçapına uymaz.
 * - `unavailable`: izin var ama konum alınamadı ya da zaman sınırı içinde gelmedi.
 */
export type LocationErrorKind = "services_off" | "denied" | "blocked" | "imprecise" | "unavailable";

/**
 * `getCurrentPositionAsync`'in zaman aşımı seçeneği yok; bina içinde cevap hiç gelmeyebilir.
 * Bu süre dolunca konum alınamamış sayılır ve düğme yeniden kullanılabilir.
 */
export const POSITION_TIMEOUT_MS = 20_000;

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
  if (permission.android?.accuracy === "coarse" || permission.ios?.accuracy === "reduced") {
    throw new LocationError("imprecise");
  }

  let position: Location.LocationObject;
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    // Orta doğruluk yeterli: yarıçaplar bina ölçeğinde, onlarca metre (ADR-0010 §1).
    position = await Promise.race([
      Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }),
      new Promise<never>((_, reject) => {
        timer = setTimeout(() => reject(new Error("timeout")), POSITION_TIMEOUT_MS);
      }),
    ]);
  } catch {
    throw new LocationError("unavailable");
  } finally {
    clearTimeout(timer);
  }
  const { latitude, longitude, accuracy } = position.coords;
  return { latitude, longitude, accuracy_m: accuracy ?? null };
}
