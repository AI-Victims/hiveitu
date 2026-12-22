import { Alert, Button } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import { PETITION_TYPE_LABELS, type PetitionType, useExistingPetitions } from "../api";
import { coursePetitionsPath, petitionDetailPath, usePetitionsBasePath } from "../paths";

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

  const several = petitions.length > 1;
  const label = `${petition.course_code} için "${PETITION_TYPE_LABELS[type]}" türünde`;

  return (
    <Alert
      severity="info"
      role="status"
      aria-label="Mevcut dilekçe"
      action={
        <Button
          component={RouterLink}
          to={
            several
              ? coursePetitionsPath(basePath, courseId)
              : petitionDetailPath(basePath, petition.id)
          }
          color="inherit"
          size="small"
          sx={{ minHeight: 44, whiteSpace: { sm: "nowrap" } }}
        >
          {several ? "Dilekçeleri gör" : "Dilekçeyi gör"}
        </Button>
      }
    >
      {several
        ? `${label} birden çok dilekçe var. Yenisini açmak yerine birini imzalayabilirsiniz.`
        : petition.my_signature
          ? `${label} bir dilekçe var ve onu zaten imzaladınız.`
          : `${label} zaten bir dilekçe var (${petition.signature_count} imza). Yenisini açmak yerine onu imzalayabilirsiniz.`}
    </Alert>
  );
}
