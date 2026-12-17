import { Box, Typography } from "@mui/material";
import { Fragment, type ReactNode } from "react";

import { wrapText } from "./common";

/**
 * Cevap metni için küçük, güvenli Markdown gösterici: `**kalın**`, `` `kod` ``, "- " maddeler ve
 * "1. " numaralı liste. Yalnızca React öğeleri üretir; HTML ve tanınmayan biçim düz metin kalır.
 */
const BULLET = /^\s*[-*] +(.*)$/;
const NUMBERED = /^\s*(\d{1,9})[.)] +(.*)$/;

/** `numbers`: numaralı listede metindeki numara; liste bölünse de 1'den yeniden başlamaz. */
type Block = { kind: "p" | "ul" | "ol"; lines: string[]; numbers: number[] };

function blocks(text: string): Block[] {
  const result: Block[] = [];
  let blank = true;
  for (const line of text.replace(/\r\n?/g, "\n").split("\n")) {
    if (line.trim() === "") {
      blank = true;
      continue;
    }
    const bullet = BULLET.exec(line);
    const numbered = bullet ? null : NUMBERED.exec(line);
    const kind = bullet ? "ul" : numbered ? "ol" : "p";
    const content = (bullet ? bullet[1] : numbered ? numbered[2] : line) ?? "";
    let last = result.at(-1);
    // Liste öğeleri arasındaki boş satır listeyi bölmez; paragrafları ise ayırır.
    if (!last || last.kind !== kind || (kind === "p" && blank)) {
      last = { kind, lines: [], numbers: [] };
      result.push(last);
    }
    last.lines.push(content);
    if (numbered) last.numbers.push(Number(numbered[1]));
    blank = false;
  }
  return result;
}

function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/).map((part, i) => {
    if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) {
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    }
    if (part.length > 2 && part.startsWith("`") && part.endsWith("`")) {
      return (
        <Box key={i} component="code" sx={{ fontFamily: "monospace", bgcolor: "action.hover", px: 0.5, borderRadius: 1 }}>
          {part.slice(1, -1)}
        </Box>
      );
    }
    return part;
  });
}

export function Markdown({ text }: { text: string }) {
  return (
    <Box sx={{ ...wrapText, "& > :first-of-type": { mt: 0 }, "& > :last-child": { mb: 0 } }}>
      {blocks(text).map((block, i) =>
        block.kind === "p" ? (
          <Typography key={i} component="p" sx={{ my: 1 }}>
            {block.lines.map((line, j) => (
              <Fragment key={j}>
                {j > 0 && <br />}
                {inline(line)}
              </Fragment>
            ))}
          </Typography>
        ) : (
          <Box key={i} component={block.kind} sx={{ my: 1, pl: 8 }}>
            {block.lines.map((line, j) => (
              <li key={j} value={block.numbers[j]}>
                {inline(line)}
              </li>
            ))}
          </Box>
        ),
      )}
    </Box>
  );
}
