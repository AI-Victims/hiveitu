/**
 * PDF'i pdf.js ile sayfaya çizer. Yalnızca PDF sayfası açılınca yüklenir (`import()`): paket büyük.
 * `legacy` derlemesi eski Android Chrome sürümlerinde de çalışır.
 */
import { GlobalWorkerOptions, getDocument } from "pdfjs-dist/legacy/build/pdf.mjs";
import workerUrl from "pdfjs-dist/legacy/build/pdf.worker.min.mjs?url";

GlobalWorkerOptions.workerSrc = workerUrl;

/** Yakınlaştırınca yazı net kalsın. */
const MIN_PIXEL_RATIO = 2;

/** Her sayfa için bir `canvas` döner; genişlikleri `width` CSS pikselidir. */
export async function renderPdf(content: Blob, width: number): Promise<HTMLCanvasElement[]> {
  const task = getDocument({ data: new Uint8Array(await content.arrayBuffer()) });
  try {
    const pdf = await task.promise;
    const canvases: HTMLCanvasElement[] = [];
    for (let number = 1; number <= pdf.numPages; number += 1) {
      const page = await pdf.getPage(number);
      const ratio = Math.max(window.devicePixelRatio, MIN_PIXEL_RATIO);
      const viewport = page.getViewport({
        scale: (width * ratio) / page.getViewport({ scale: 1 }).width,
      });
      const canvas = document.createElement("canvas");
      canvas.width = Math.floor(viewport.width);
      canvas.height = Math.floor(viewport.height);
      canvas.style.width = "100%";
      canvas.style.display = "block";
      canvas.setAttribute("role", "img");
      canvas.setAttribute("aria-label", `Dilekçe PDF'i, sayfa ${number} / ${pdf.numPages}`);
      await page.render({ canvas, viewport }).promise;
      canvases.push(canvas);
    }
    return canvases;
  } finally {
    await task.destroy();
  }
}
