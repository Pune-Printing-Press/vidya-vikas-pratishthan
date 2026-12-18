/**
 * English -> Marathi translation with the browser's built-in Translator API
 * (Chrome 138+ / Edge on desktop). It runs on the computer: free, no API key.
 */
export const TRANSLATOR_HELP =
  "Marathi translation uses the translator built into Google Chrome (version 138 or newer) or Microsoft Edge on a " +
  "computer. Open this page in one of them and try again. Alternatively, create the paper with “Paper language: " +
  "Marathi” to use questions from your Marathi books.";

export function translatorSupported() {
  return typeof self !== "undefined" && "Translator" in self;
}

/** Must be called from a click handler (the browser requires a user action). */
export async function createMarathiTranslator(onStatus) {
  if (!translatorSupported()) throw new Error(TRANSLATOR_HELP);
  const options = { sourceLanguage: "en", targetLanguage: "mr" };
  const availability = await self.Translator.availability(options);
  if (availability === "unavailable") {
    throw new Error("This browser cannot translate English to Marathi. " + TRANSLATOR_HELP);
  }
  return self.Translator.create({
    ...options,
    monitor(monitor) {
      monitor.addEventListener("downloadprogress", (event) => {
        onStatus?.(`Downloading the Marathi language pack… ${Math.round(event.loaded * 100)}%`);
      });
    },
  });
}

/** Translates a paper's title, instructions, section titles and questions, keeping line breaks. */
export async function translatePaper(translator, paper, onProgress) {
  const total =
    2 +
    paper.general_instructions.length +
    paper.sections.reduce(
      (sum, s) =>
        sum +
        2 +
        s.questions.length +
        s.questions.filter((q) => q.answer).length +
        (s.stimulus ? 1 : 0) +
        (s.stimulus_title ? 1 : 0),
      0,
    );
  let done = 0;
  const step = () => onProgress?.(Math.round((++done / total) * 100));

  async function translate(text) {
    if (!text || !text.trim()) {
      step();
      return text || "";
    }
    const lines = [];
    for (const line of text.split("\n")) {
      lines.push(line.trim() ? await translator.translate(line) : line);
    }
    step();
    return lines.join("\n");
  }

  const result = {
    title: await translate(paper.title),
    general_instructions: [],
    sections: [],
  };
  for (const line of paper.general_instructions) result.general_instructions.push(await translate(line));
  for (const section of paper.sections) {
    const translated = {
      title: await translate(section.title),
      instructions: await translate(section.instructions),
      stimulus_title: section.stimulus_title ? await translate(section.stimulus_title) : "",
      stimulus: section.stimulus ? await translate(section.stimulus) : "",
      questions: [],
    };
    for (const question of section.questions) {
      translated.questions.push({
        id: question.id,
        text: await translate(question.text),
        answer: question.answer ? await translate(question.answer) : "",
      });
    }
    result.sections.push(translated);
  }
  step();
  return result;
}
