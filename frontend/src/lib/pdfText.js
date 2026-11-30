/**
 * Reads the text of each PDF page in the browser.
 *
 * Pages with a text layer are read directly with pdf.js. Scanned pages, and Marathi
 * pages typed in old non-Unicode fonts (whose text comes out as gibberish), are run
 * through OCR with tesseract.js, which downloads its English/Marathi data on first use.
 */
import * as pdfjs from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { linesFromContent, needsOcr } from "./pageText.js";

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;

const OCR_WIDTH_PX = 1800;

export async function openPdf(file) {
  const data = new Uint8Array(await file.arrayBuffer());
  try {
    return await pdfjs.getDocument({ data }).promise;
  } catch (error) {
    if (error?.name === "PasswordException") {
      throw new Error("This PDF needs a password to open. Remove the password and upload it again.");
    }
    throw new Error("This file could not be opened as a PDF.");
  }
}

async function renderPage(page) {
  const base = page.getViewport({ scale: 1 });
  const viewport = page.getViewport({ scale: Math.min(3, OCR_WIDTH_PX / base.width) });
  const canvas = document.createElement("canvas");
  canvas.width = Math.ceil(viewport.width);
  canvas.height = Math.ceil(viewport.height);
  const context = canvas.getContext("2d");
  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  await page.render({ canvas, canvasContext: context, viewport }).promise;
  return canvas;
}

export function createOcr(language, onStatus) {
  let workerPromise = null;
  return {
    async read(page) {
      if (!workerPromise) {
        workerPromise = import("tesseract.js").then(({ createWorker }) =>
          createWorker(language === "mr" ? ["mar", "eng"] : ["eng"], 1, {
            logger: (message) => {
              if (message.status?.includes("load") && typeof message.progress === "number") {
                onStatus?.(`Downloading OCR language data… ${Math.round(message.progress * 100)}%`);
              }
            },
          }),
        );
      }
      const worker = await workerPromise;
      const canvas = await renderPage(page);
      const { data } = await worker.recognize(canvas);
      return data.text;
    },
    async close() {
      if (workerPromise) (await workerPromise).terminate();
      workerPromise = null;
    },
  };
}

/** Text of one page; uses OCR when needed (or always, with `forceOcr`). */
export async function readPage(pdf, number, { language, forceOcr, ocr }) {
  const page = await pdf.getPage(number);
  try {
    let text = forceOcr ? "" : linesFromContent(await page.getTextContent());
    let usedOcr = false;
    if (forceOcr || needsOcr(text, language)) {
      text = await ocr.read(page);
      usedOcr = true;
    }
    return { page: number, text: text.slice(0, 60000), ocr: usedOcr };
  } finally {
    page.cleanup();
  }
}
