export const BOARDS = [
  { id: "SSC", label: "SSC", description: "Maharashtra State Board" },
  { id: "CBSE", label: "CBSE", description: "Central Board" },
];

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

/** Where a bank question came from: the keys of each lesson's question lists. */
export const BANK_PARTS = [
  { id: "textbook", label: "Textbook", title: "Textbook Questions", heading: "Textbook questions", headingMr: "पाठ्यपुस्तकातील प्रश्न" },
  { id: "guide", label: "Navneet", title: "Navneet Questions", heading: "Navneet guide questions", headingMr: "नवनीत मार्गदर्शकातील प्रश्न" },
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
