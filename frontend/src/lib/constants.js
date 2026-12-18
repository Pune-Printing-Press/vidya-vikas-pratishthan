export const BOARDS = [
  { id: "SSC", label: "SSC", description: "Maharashtra State Board" },
  { id: "CBSE", label: "CBSE", description: "Central Board" },
];

/** Standards (classes) 1–12. Uploads made before the standard was recorded are Std 10. */
export const GRADES = Array.from({ length: 12 }, (_, index) => index + 1);
export const DEFAULT_GRADE = 10;

function ordinal(grade) {
  const suffix = grade % 10 === 1 && grade !== 11 ? "st" : grade % 10 === 2 && grade !== 12 ? "nd" : grade % 10 === 3 && grade !== 13 ? "rd" : "th";
  return `${grade}${suffix}`;
}

/** "Std 10" for pickers and lists; with `paper`, the line printed on a question paper. */
export function gradeLabel(grade = DEFAULT_GRADE, { language = "en", paper = false } = {}) {
  if (language === "mr") {
    const suffix = grade === 1 ? "ली" : grade === 2 || grade === 3 ? "री" : grade === 4 ? "थी" : "वी";
    return paper ? `इ. : ${grade} ${suffix}` : `इयत्ता ${grade} ${suffix}`;
  }
  return paper ? `Std. : ${ordinal(grade)}` : `Std ${grade}`;
}

export const LANGUAGES = [
  { id: "en", label: "English" },
  { id: "mr", label: "Marathi" },
];

export const SOURCE_TYPES = [
  {
    id: "textbook",
    label: "Textbook",
    description: "Exercise questions after every lesson.",
  },
  {
    id: "guide",
    label: "Guide",
    description: "Textbook and guide questions, plus model question papers.",
  },
  {
    id: "question_paper",
    label: "Question paper",
    description: "A past or model paper, used as the paper pattern.",
  },
];

/** Where a bank question came from: the keys of each lesson's question lists. Textbook questions
 * come only from the textbook, guide questions only from the guide's own questions. */
export const BANK_PARTS = [
  { id: "textbook", label: "Textbook questions", title: "Textbook Questions", heading: "Textbook questions", headingMr: "पाठ्यपुस्तकातील प्रश्न" },
  { id: "guide", label: "Guide questions", title: "Guide Questions", heading: "Guide questions", headingMr: "मार्गदर्शकातील प्रश्न" },
  { id: "pyq", label: "PYQs", title: "Previous Year Questions", heading: "Previous year questions", headingMr: "मागील वर्षांचे प्रश्न" },
];

export const DIFFICULTIES = [
  { id: "easy", label: "Easy", badge: "bg-green-50 text-green-700 ring-green-200" },
  { id: "medium", label: "Medium", badge: "bg-amber-50 text-amber-700 ring-amber-200" },
  { id: "hard", label: "Difficult", badge: "bg-red-50 text-red-700 ring-red-200" },
];

export function label(list, id) {
  return list.find((item) => item.id === id)?.label || id;
}
