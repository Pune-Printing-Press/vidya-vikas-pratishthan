import {
  AlignmentType,
  BorderStyle,
  Document,
  Packer,
  Paragraph,
  Table,
  TableCell,
  TableRow,
  TextRun,
  WidthType,
} from "docx";

function safeFileName(title) {
  return title.replace(/[\\/:*?"<>|]+/g, "-").trim();
}

function downloadBlob(blob, title) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${safeFileName(title)}.docx`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function textParagraph(text, options = {}) {
  const lines = String(text || "").split("\n");
  return lines.map((line, index) => new Paragraph({
    text: line,
    spacing: { after: index === lines.length - 1 ? options.after ?? 160 : 80 },
    alignment: options.alignment,
    keepNext: options.keepNext,
  }));
}

function duration(minutes, language) {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  const hourText = language === "mr" ? "तास" : "hrs";
  const minuteText = language === "mr" ? "मिनिटे" : "min";
  return [
    hours ? `${hours} ${hourText}` : "",
    rest ? `${rest} ${minuteText}` : "",
  ].filter(Boolean).join(" ");
}

function addHeader(children, paper, content, language, answerKey) {
  const keyText = language === "mr" ? "उत्तरसूची" : "Answer key";
  if (paper.pages > 0) {
    children.push(new Paragraph({
      children: [
        new TextRun({ text: language === "mr" ? "आसन क्रमांक: __________________" : "Seat No. __________________", size: 20 }),
        new TextRun({ text: `\t${language === "mr" ? "पाने" : "Pages"}: ${paper.pages}`, size: 20 }),
      ],
      spacing: { after: 100 },
    }));
  }
  children.push(
    new Paragraph({
      children: [new TextRun({
        text: `${paper.board} · ${paper.subject}`,
        size: 20,
        color: "64748B",
      })],
      alignment: AlignmentType.CENTER,
    }),
    new Paragraph({
      children: [new TextRun({
        text: `${content.title}${answerKey ? ` – ${keyText}` : ""}`,
        bold: true,
        size: 32,
      })],
      alignment: AlignmentType.CENTER,
      spacing: { after: 160 },
    }),
  );
}

export async function downloadPaperAsWord({ paper, content, language, showDifficulty, answerKey }) {
  const children = [];
  addHeader(children, paper, content, language, answerKey);

  if (!answerKey) {
    children.push(
      new Paragraph({
        children: [
          new TextRun({
            text: language === "mr" ? `वेळ: ${duration(paper.duration_minutes, language)}` : `Time: ${duration(paper.duration_minutes, language)}`,
            bold: true,
          }),
          new TextRun({
            text: language === "mr" ? `\tएकूण गुण: ${paper.total_marks}` : `\tTotal Marks: ${paper.total_marks}`,
            bold: true,
          }),
        ],
        spacing: { after: 180 },
      }),
    );

    if (content.general_instructions?.length) {
      children.push(new Paragraph({
        text: language === "mr" ? "सूचना:" : "General instructions:",
        bold: true,
      }));
      content.general_instructions.forEach((line, index) => {
        children.push(new Paragraph({ text: `${index + 1}. ${line}`, spacing: { after: 40 } }));
      });
    }
  } else {
    const source = language === "mr"
      ? "उत्तरे नवनीत मार्गदर्शकातून"
      : "Answers from the Navneet guide";
    children.push(new Paragraph({
      text: `${language === "mr" ? "एकूण गुण" : "Total Marks"}: ${paper.total_marks} · ${source}`,
      alignment: AlignmentType.CENTER,
      spacing: { after: 180 },
    }));
  }

  const original = new Map(
    paper.sections.flatMap((section) =>
      section.questions.map((question) => [question.id, question.answer]),
    ),
  );
  let number = 0;

  content.sections.forEach((section) => {
    const sectionMarks = section.questions.reduce((sum, question) => sum + question.marks, 0);
    children.push(new Paragraph({
      children: [
        new TextRun({ text: section.title, bold: true, size: 26 }),
        new TextRun({ text: `  [${sectionMarks}]`, bold: true, size: 22, color: "475569" }),
      ],
      spacing: { before: 220, after: 80 },
      keepNext: true,
      border: {
        bottom: { style: BorderStyle.SINGLE, size: 6, color: "CBD5E1" },
      },
    }));
    if (section.instructions) {
      children.push(new Paragraph({
        text: section.instructions,
        italics: true,
        spacing: { after: 100 },
      }));
    }

    section.questions.forEach((question) => {
      number += 1;
      if (answerKey) {
        const answer = question.answer || original.get(question.id);
        const missing = language === "mr"
          ? "नवनीत मार्गदर्शकात उत्तर सापडले नाही."
          : "Answer not found in the Navneet guide.";
        const markText = language === "mr"
          ? `(${question.marks} गुण)`
          : `(${question.marks} ${question.marks === 1 ? "mark" : "marks"})`;
        children.push(
          new Table({
            width: { size: 100, type: WidthType.PERCENTAGE },
            borders: {
              top: { style: BorderStyle.SINGLE, size: 4, color: "E2E8F0" },
              bottom: { style: BorderStyle.SINGLE, size: 4, color: "E2E8F0" },
              left: { style: BorderStyle.SINGLE, size: 4, color: "E2E8F0" },
              right: { style: BorderStyle.SINGLE, size: 4, color: "E2E8F0" },
              insideHorizontal: { style: BorderStyle.SINGLE, size: 4, color: "E2E8F0" },
              insideVertical: { style: BorderStyle.SINGLE, size: 4, color: "E2E8F0" },
            },
            rows: [
              new TableRow({
                cantSplit: true,
                children: [
                  new TableCell({
                    width: { size: 7, type: WidthType.PERCENTAGE },
                    children: [...textParagraph(`${number}.`, { after: 0 })],
                    margins: { top: 100, bottom: 100, left: 100, right: 100 },
                  }),
                  new TableCell({
                    width: { size: 78, type: WidthType.PERCENTAGE },
                    children: [
                      ...textParagraph(question.text, { after: 80 }),
                      ...textParagraph(answer || missing, { after: 0 }),
                    ],
                    margins: { top: 100, bottom: 100, left: 100, right: 100 },
                    shading: { fill: "F8FAFC" },
                  }),
                  new TableCell({
                    width: { size: 15, type: WidthType.PERCENTAGE },
                    children: [new Paragraph({
                      children: [new TextRun({ text: markText, bold: true, color: "475569", size: 20 })],
                      alignment: AlignmentType.RIGHT,
                    })],
                    margins: { top: 100, bottom: 100, left: 100, right: 100 },
                  }),
                ],
              }),
            ],
          }),
          new Paragraph({ text: "", spacing: { after: 80 } }),
        );
      } else {
        const markText = language === "mr"
          ? `${question.marks} गुण`
          : `(${question.marks} ${question.marks === 1 ? "mark" : "marks"})`;
        children.push(...textParagraph(`${number}. ${question.text}`, { after: 40 }));
        children.push(new Paragraph({
          children: [
            new TextRun({ text: markText, italics: true, color: "475569" }),
            showDifficulty
              ? new TextRun({ text: `  ·  ${question.difficulty}`, italics: true, color: "475569" })
              : new TextRun({ text: "" }),
          ],
          spacing: { after: 120 },
        }));
      }
    });
  });

  const document = new Document({
    sections: [{
      properties: {
        page: {
          margin: {
            top: 900,
            right: 900,
            bottom: 900,
            left: 900,
          },
        },
      },
      children,
    }],
  });
  const blob = await Packer.toBlob(document);
  const name = `${content.title}${language === "mr" ? " (Marathi)" : ""}${answerKey ? " - Answer key" : ""}`;
  downloadBlob(blob, name);
}
