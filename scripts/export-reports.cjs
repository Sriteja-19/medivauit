// Run with the local Node runtime from the repository root.
const { chromium } = require("../.tools/node_modules/playwright-core");
const { pathToFileURL } = require("node:url");
const path = require("node:path");

async function exportReports() {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const page = await browser.newPage();
    await page.goto(pathToFileURL(path.resolve(__dirname, "../docs/PHASE_REPORTS.html")).href);
    await page.emulateMedia({ media: "print" });
    await page.evaluate(async () => {
      await document.fonts.ready;
      if ([...document.images].some(img => !img.naturalWidth)) throw Error("Missing artwork");
      for (const section of document.querySelectorAll("section")) {
        const footer = section.querySelector("footer");
        if (footer.previousElementSibling.getBoundingClientRect().bottom >
            footer.getBoundingClientRect().top - 8) throw Error("Overflow: " + section.querySelector("h1").innerText);
      }
    });
    await page.pdf({
      path: path.resolve(__dirname, "../output/pdf/MediVault-AI-Phase-Reports.pdf"),
      printBackground: true, preferCSSPageSize: true, tagged: true, outline: true,
    });
  } finally {
    await browser.close();
  }
}
exportReports().catch(error => { console.error(error); process.exitCode = 1; });
