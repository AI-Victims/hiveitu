import { Alert, Button } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import {
  PETITION_TYPE_LABELS,
  type PetitionType,
  useExistingPetitions,
  useExistingUnoffered,
} from "../api";
import { coursePetitionsPath, petitionDetailPath, usePetitionsBasePath } from "../paths";

interface NoticeProps {
  message: string;
  linkLabel: string;
  to: string;
}

function Notice({ message, linkLabel, to }: NoticeProps) {
  return (
    <Alert
      severity="info"
      role="status"
      aria-label="Mevcut dilekçe"
      action={
        <Button
          component={RouterLink}
          to={to}
          color="inherit"
          size="small"
          sx={{ minHeight: 44, whiteSpace: { sm: "nowrap" } }}
        >
          {linkLabel}
        </Button>
      }
    >
      {message}
    </Alert>
  );
}

interface ExistingPetitionNoticeProps {
  type: PetitionType;
  courseId: number;
}

/**
 * Aynı ders ve türde dilekçe varsa haber verir; imzalar bölünmesin diye (#440). Yayımlamayı
 * engellemez. Yüklenirken ve hata olursa görünmez: uyarı olmadan da form kullanılabilir.
 */
export function ExistingPetitionNotice({ type, courseId }: ExistingPetitionNoticeProps) {
  const basePath = usePetitionsBasePath();
  const { data: petitions = [] } = useExistingPetitions(type, courseId);
  const [petition] = petitions;
  if (!petition) return null;

  const label = `${petition.course_code} için "${PETITION_TYPE_LABELS[type]}" türünde`;
  if (petitions.length > 1) {
    return (
      <Notice
        message={`${label} birden çok dilekçe var. Yenisini açmak yerine birini imzalayabilirsiniz.`}
        linkLabel="Dilekçeleri gör"
        to={coursePetitionsPath(basePath, courseId)}
      />
    );
  }
  return (
    <Notice
      message={
        petition.my_signature
          ? `${label} bir dilekçe var ve onu zaten imzaladınız.`
          : `${label} zaten bir dilekçe var (${petition.signature_count} imza). Yenisini açmak yerine onu imzalayabilirsiniz.`
      }
      linkLabel="Dilekçeyi gör"
      to={petitionDetailPath(basePath, petition.id)}
    />
  );
}

/**
 * Katalogda olmayan ders için aynı kodla dilekçe varsa haber verir (#444). Backend ikincisini
 * 409 ile reddeder; öğrenci bunu formu doldurmadan öğrenir.
 */
export function ExistingUnofferedNotice({ courseCode }: { courseCode: string }) {
  const basePath = usePetitionsBasePath();
  const { data: petition } = useExistingUnoffered(courseCode);
  if (!petition) return null;

  return (
    <Notice
      message={
        petition.my_signature
          ? `${petition.course_code} için bir dilekçe var ve onu zaten imzaladınız. Aynı ders için ikincisi açılamaz.`
          : `${petition.course_code} için zaten bir dilekçe var (${petition.signature_count} imza). Aynı ders için ikincisi açılamaz; onu imzalayabilirsiniz.`
      }
      linkLabel="Dilekçeyi gör"
      to={petitionDetailPath(basePath, petition.id)}
    />
  );
}
