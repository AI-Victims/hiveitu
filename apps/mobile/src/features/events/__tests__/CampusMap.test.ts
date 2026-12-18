import { AYAZAGA_REGION } from "../components/CampusMap";

// Ayazağa seed'inin (services/api/app/modules/locations/seed.py) en uç lokasyonları:
// en güney, en batı, en kuzey ve en doğu (Vadi Yurtları ikisini birden tutar).
const EXTREMES: [string, number, number][] = [
  ["Olimpik Yüzme Havuzu", 41.101264, 29.02654],
  ["Merkezî Derslik C", 41.103784, 29.018598],
  ["Vadi Yurtları Yemekhanesi", 41.108461, 29.035687],
];

test.each(EXTREMES)("ilk açılışta %s haritada görünür", (_name, latitude, longitude) => {
  const { latitude: lat, longitude: lon, latitudeDelta, longitudeDelta } = AYAZAGA_REGION;
  expect(Math.abs(latitude - lat)).toBeLessThan(latitudeDelta / 2);
  expect(Math.abs(longitude - lon)).toBeLessThan(longitudeDelta / 2);
});
