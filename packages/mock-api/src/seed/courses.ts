/**
 * Ders, dönem ve ders talebi seed'i (#44). Ders kodları İTÜ biçimindedir; eğitmen adları uydurmadır.
 * `base_demand` ve `base_preferences`, demo hesapların dışındaki öğrencilerin talepleridir.
 */
import type { Schemas } from "../http.ts";

export const CURRENT_TERM: Schemas["TermOut"] = { code: "2026-bahar", name: "2026 Bahar" };

export interface SeedCourse {
  id: number;
  code: string;
  name: string;
  sections: Schemas["SectionOut"][];
  base_demand: number;
  /** Eğitmen → onun şubesini tercih eden (demo dışı) öğrenci sayısı. */
  base_preferences: Record<string, number>;
}

export const SEED_COURSES: readonly SeedCourse[] = [
  {
    id: 101,
    code: "BLG 102E",
    name: "Introduction to Scientific and Engineering Computation",
    sections: [
      { crn: "21001", instructor: "Selin Demir" },
      { crn: "21002", instructor: "Okan Er" },
    ],
    base_demand: 46,
    base_preferences: { "Selin Demir": 21, "Okan Er": 12 },
  },
  {
    id: 102,
    code: "BLG 223E",
    name: "Data Structures",
    sections: [
      { crn: "21010", instructor: "Okan Er" },
      { crn: "21011", instructor: "Ayla Tunç" },
    ],
    base_demand: 64,
    base_preferences: { "Okan Er": 30, "Ayla Tunç": 25 },
  },
  {
    id: 103,
    code: "BLG 335E",
    name: "Analysis of Algorithms I",
    sections: [{ crn: "21020", instructor: "Murat Gül" }],
    base_demand: 38,
    base_preferences: { "Murat Gül": 20 },
  },
  {
    id: 104,
    code: "BLG 411E",
    name: "Software Engineering",
    sections: [
      { crn: "21030", instructor: "Ayla Tunç" },
      { crn: "21031", instructor: "Selin Demir" },
    ],
    base_demand: 52,
    base_preferences: { "Ayla Tunç": 18, "Selin Demir": 22 },
  },
  {
    id: 105,
    code: "MAT 103E",
    name: "Mathematics I",
    sections: [
      { crn: "22001", instructor: "Hakan Koç" },
      { crn: "22002", instructor: "Nur Ateş" },
      { crn: "22003", instructor: "Hakan Koç" },
    ],
    base_demand: 120,
    base_preferences: { "Hakan Koç": 55, "Nur Ateş": 40 },
  },
  {
    id: 106,
    code: "MAT 281E",
    name: "Linear Algebra",
    sections: [{ crn: "22010", instructor: "Nur Ateş" }],
    base_demand: 33,
    base_preferences: { "Nur Ateş": 19 },
  },
  {
    id: 107,
    code: "FIZ 101E",
    name: "Physics I",
    sections: [
      { crn: "23001", instructor: "Cem Uysal" },
      { crn: "23002", instructor: "Berna Ok" },
    ],
    base_demand: 88,
    base_preferences: { "Cem Uysal": 30, "Berna Ok": 35 },
  },
  {
    id: 108,
    code: "ING 201E",
    name: "Academic Writing",
    sections: [{ crn: "24001", instructor: "Lale Er" }],
    base_demand: 17,
    base_preferences: {},
  },
  {
    id: 109,
    code: "EKO 201",
    name: "Mühendislik Ekonomisi",
    sections: [{ crn: "25001", instructor: "Tamer Bilgin" }],
    base_demand: 25,
    base_preferences: { "Tamer Bilgin": 9 },
  },
  {
    id: 110,
    code: "BLG 454E",
    name: "Learning From Data",
    sections: [{ crn: "21040", instructor: "Murat Gül" }],
    base_demand: 71,
    base_preferences: { "Murat Gül": 44 },
  },
];

/** Başlangıçtaki talepler: `[kullanıcı, ders, crn]` (crn `null` = eğitmen seçilmedi). */
export const SEED_DEMANDS: readonly [number, number, string | null][] = [
  [1, 102, "21011"],
  [1, 110, null],
  [2, 105, "22002"],
  [5, 102, "21010"],
];
