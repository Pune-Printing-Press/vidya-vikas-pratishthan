/**
 * Prints the element marked `.print-area` (see index.css). The browser's print
 * dialog has "Save as PDF", which also renders Marathi (Devanagari) correctly.
 */
export function printDocument(fileTitle) {
  const previousTitle = document.title;
  document.title = fileTitle.replace(/[\\/:*?"<>|]+/g, "-");
  const restore = () => {
    document.title = previousTitle;
    window.removeEventListener("afterprint", restore);
  };
  window.addEventListener("afterprint", restore);
  window.print();
}
