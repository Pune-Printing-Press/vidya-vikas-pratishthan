/** Page-text helpers shared by the PDF reader (no browser APIs, so they can be tested in Node). */

/** Rebuilds lines from positioned text items (top to bottom, left to right). */
export function linesFromContent(content) {
  const rows = [];
  for (const item of content.items) {
    if (!item.str || !item.str.trim()) continue;
    const x = item.transform[4];
    const y = item.transform[5];
    const tolerance = Math.max(2, (item.height || 10) * 0.5);
    let row = rows.find((candidate) => Math.abs(candidate.y - y) <= tolerance);
    if (!row) {
      row = { y, items: [] };
      rows.push(row);
    }
    row.items.push({ x, str: item.str, end: x + (item.width || 0) });
  }
  rows.sort((a, b) => b.y - a.y);
  return rows
    .map((row) => {
      row.items.sort((a, b) => a.x - b.x);
      let line = "";
      let end = null;
      for (const item of row.items) {
        if (end !== null && item.x - end > 1.5 && !line.endsWith(" ") && !item.str.startsWith(" ")) line += " ";
        line += item.str;
        end = item.end;
      }
      return line.trim();
    })
    .filter(Boolean)
    .join("\n");
}

/** True when the page's text layer is missing or unusable for the PDF's language. */
export function needsOcr(text, language) {
  const letters = (text.match(/\p{L}/gu) || []).length;
  if (letters < 25) return true;
  if (language === "mr") {
    const devanagari = (text.match(/[ऀ-ॿ]/g) || []).length;
    return devanagari < letters * 0.3;
  }
  return false;
}
