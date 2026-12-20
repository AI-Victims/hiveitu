import { Avatar } from "@mui/material";

import { initialsOf } from "./session";

/** Baş harfli profil yuvarlağı; sunucuda profil fotoğrafı yok (#363). Ekran okuyucudan gizli. */
export function UserAvatar({ name, size = 40 }: { name: string | undefined; size?: number }) {
  return (
    <Avatar
      aria-hidden
      sx={{
        width: size,
        height: size,
        fontSize: size * 0.4,
        fontWeight: 700,
        bgcolor: "primary.main",
        color: "primary.contrastText",
      }}
    >
      {initialsOf(name)}
    </Avatar>
  );
}
