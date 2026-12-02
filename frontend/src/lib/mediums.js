/** Mediums of instruction and the subjects each one takes (shared by the bank and paper pages). */

// Marathi / Semi-English schools get each paper in English and Marathi: the questions (and the
// Navneet answers) come from the English books and the paper page adds the Marathi translation.
export const MEDIUMS = [
  { id: "en", label: "English" },
  { id: "mr", label: "Marathi / Semi" },
];
export const SUBJECT_MR = {
  English: "इंग्रजी",
  Geography: "भूगोल",
  "History and Political Science": "इतिहास व राज्यशास्त्र",
  "Mathematics Part 1": "गणित भाग १",
  "Mathematics Part 2": "गणित भाग २",
  "Science and Technology Part 1": "विज्ञान व तंत्रज्ञान भाग १",
  "Science and Technology Part 2": "विज्ञान व तंत्रज्ञान भाग २",
  Marathi: "मराठी",
  "English (H.L)": "इंग्रजी (उच्चस्तर)",
  "English (L.L)": "इंग्रजी (निम्नस्तर)",
  "Marathi (H.L)": "मराठी (उच्चस्तर)",
  "Marathi (L.L)": "मराठी (निम्नस्तर)",
  Hindi: "हिंदी",
};

// Language subjects by medium: English-medium schools take English (H.L) and Marathi (L.L);
// Marathi and Semi-English schools take Marathi (H.L) and English (L.L).
export const NOT_IN_MEDIUM = {
  en: ["English (L.L)", "Marathi (H.L)"],
  mr: ["English (H.L)", "Marathi (L.L)"],
};

export function subjectsFor(medium, subjects) {
  return subjects.filter((subject) => !NOT_IN_MEDIUM[medium].includes(subject));
}

export function subjectName(subject, medium) {
  return medium === "mr" && SUBJECT_MR[subject] ? `${SUBJECT_MR[subject]} (${subject})` : subject;
}

// Marathi language papers come from the Marathi books; every other paper from the English ones.
export function bankLanguage(medium, subject) {
  return /marathi|मराठी/i.test(subject) ? "mr" : "en";
}

/** The books a medium's question bank shows: language subjects in their own language, every other
 * subject from that medium's books (Marathi / Semi: the Marathi-medium books). */
export function bookLanguage(medium, subject) {
  if (/english|इंग्रजी/i.test(subject)) return "en";
  if (/marathi|मराठी/i.test(subject)) return "mr";
  return medium;
}
