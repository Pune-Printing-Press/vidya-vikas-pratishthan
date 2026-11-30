/** Page-text helpers shared by the PDF reader (no browser APIs, so they can be tested in Node). */

// Text drawn in symbol fonts comes out as the Latin letters at the same codes ("q" for θ).
// These tables translate it, by font family (Adobe Symbol encoding, Wingdings, rupee fonts).
const SYMBOL_FONT = {
  a: "α", b: "β", c: "□", d: "δ", D: "Δ", f: "φ", g: "γ", l: "λ", m: "μ", p: "π", q: "θ", s: "σ", w: "ω",
  W: "Ω", "^": "⊥", "´": "×", "¹": "≠", "\\": "∴", "£": "≤", "³": "≥", "±": "±", "¸": "÷", "Ö": "√",
  "Ð": "∠", "»": "≈", "º": "≡", "®": "→", "¥": "∞", "|": "|", "½": "|", "¾": "—", "Î": "∈", "Ç": "∩",
  "È": "∪", "Ì": "⊂", "Æ": "∅", "•": "•", "-": "−",
};
const WINGDINGS = { "«": "★", "ê": "★" }; // stars mark challenging questions; other glyphs are ornaments
const FALLBACK_ITEMS = { "\\": "∴", "`": "₹" }; // fonts unknown: only when the item is this character alone
const FALLBACK_CHARS = { "´": "×", "¹": "≠" };
const SUPERSCRIPT = { 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹", "+": "⁺", "-": "⁻", n: "ⁿ" };

function itemText(str, font) {
  const name = (font || "").replace(/^[A-Z]{6}\+/, "").toLowerCase();
  if (name.includes("symbol")) return [...str].map((ch) => SYMBOL_FONT[ch] || ch).join("");
  if (name.includes("wingding") || name.includes("dingbat")) return [...str].map((ch) => WINGDINGS[ch] || " ").join("");
  if (name.includes("rupee")) return str.replace(/`/g, "₹");
  if (font) return str;
  const trimmed = str.trim();
  if (FALLBACK_ITEMS[trimmed]) return str.replace(trimmed, FALLBACK_ITEMS[trimmed]);
  return str.replace(/[´¹]/g, (ch) => FALLBACK_CHARS[ch]);
}

function superscript(str) {
  const text = str.trim();
  return [...text].every((ch) => SUPERSCRIPT[ch]) ? [...text].map((ch) => SUPERSCRIPT[ch]).join("") : `^(${text})`;
}

/**
 * Rebuilds lines from positioned text items (top to bottom, left to right).
 * Small raised items right after a character (exponents such as the 2 in x²) are kept
 * on their line instead of becoming a line of their own.
 * `fontNames` maps pdf.js font ids to real font names, to translate symbol fonts.
 */
export function linesFromContent(content, fontNames = {}) {
  const items = content.items
    .filter((item) => item.str && item.str.trim())
    .map((item) => ({
      x: item.transform[4],
      y: item.transform[5],
      height: item.height || 10,
      str: itemText(item.str, fontNames[item.fontName]),
      end: item.transform[4] + (item.width || 0),
    }))
    .filter((item) => item.str.trim());
  const heights = items.map((item) => item.height).sort((a, b) => a - b);
  const typical = heights[Math.floor(heights.length / 2)] || 10;

  const rows = [];
  const small = [];
  for (const item of items) {
    if (item.height < typical * 0.75 && /^(?:[\dn+\-]{1,3}|st|nd|rd|th)$/.test(item.str.trim())) {
      small.push(item);
      continue;
    }
    const tolerance = Math.max(2, item.height * 0.5);
    let row = rows.find((candidate) => Math.abs(candidate.y - item.y) <= tolerance);
    if (!row) {
      row = { y: item.y, items: [] };
      rows.push(row);
    }
    row.items.push(item);
  }
  for (const item of small) {
    // An exponent sits a little above its line and starts where the previous character ends.
    const host = rows.find(
      (row) =>
        item.y > row.y &&
        item.y - row.y < typical * 0.7 &&
        row.items.some((other) => Math.abs(item.x - other.end) < 2.5 && /[\p{L})\d]$/u.test(other.str)),
    );
    if (host) {
      const ordinal = /^(?:st|nd|rd|th)$/.test(item.str.trim());
      host.items.push({ ...item, str: ordinal ? item.str.trim() : superscript(item.str), sup: true });
    } else {
      let row = rows.find((candidate) => Math.abs(candidate.y - item.y) <= Math.max(2, item.height * 0.5));
      if (!row) {
        row = { y: item.y, items: [] };
        rows.push(row);
      }
      row.items.push(item);
    }
  }

  rows.sort((a, b) => b.y - a.y);
  return rows
    .map((row) => {
      row.items.sort((a, b) => a.x - b.x);
      let line = "";
      let end = null;
      for (const item of row.items) {
        const gap = end !== null && item.x - end > 1.5;
        if (gap && !item.sup && !line.endsWith(" ") && !item.str.startsWith(" ")) line += " ";
        line += item.str;
        end = item.end;
      }
      return line.trim();
    })
    .filter(Boolean)
    .join("\n");
}

/**
 * Share of Devanagari vowel signs and halants that do not follow a consonant. Real text has
 * almost none; text from old non-Unicode Marathi fonts ("खािरीि" for "खालील") has many.
 */
export function garbledDevanagari(text) {
  const signs = (text.match(/[ा-्]/g) || []).length;
  if (signs < 20) return 0;
  const misplaced = (text.match(/(?<![क-हक़-य़़])[ा-्]/g) || []).length;
  return misplaced / signs;
}

/** True when the page's text layer is missing or unusable for the PDF's language. */
export function needsOcr(text, language) {
  const letters = (text.match(/\p{L}/gu) || []).length;
  if (letters < 25) return true;
  if (language === "mr") {
    const devanagari = (text.match(/[ऀ-ॿ]/g) || []).length;
    return devanagari < letters * 0.3 || garbledDevanagari(text) > 0.02;
  }
  return false;
}
