// Проверка сборки на отсутствие внешних сетевых ресурсов (CDN, шрифты, картинки).
// Разрешены только XML-неймспейсы (не загружаются браузером) и текст ссылок в сообщениях об ошибках React.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const DIST = new URL("../dist/", import.meta.url).pathname;
const ALLOWED = [
  /^http:\/\/www\.w3\.org\//, // пространства имён SVG/XHTML/MathML
  /^https:\/\/reactjs\.org\/docs\/error-decoder\.html/, // текст сообщения об ошибке
  /^http:\/\/fb\.me\//, // текст предупреждения prop-types
];

const files = [];
const walk = (dir) => readdirSync(dir).forEach((f) => {
  const p = join(dir, f);
  statSync(p).isDirectory() ? walk(p) : /\.(html|js|css|svg|json)$/.test(f) && files.push(p);
});
walk(DIST);

let bad = 0;
for (const file of files) {
  const text = readFileSync(file, "utf8");
  for (const m of text.matchAll(/https?:\/\/[^\s"'`)<>]+/g)) {
    if (!ALLOWED.some((re) => re.test(m[0]))) {
      console.error(`ВНЕШНИЙ URL: ${m[0]}  (${file.replace(DIST, "dist/")})`);
      bad++;
    }
  }
  if (/\.(css)$/.test(file) && /@import\s+url\(\s*["']?https?:/.test(text)) bad++;
}
if (bad) {
  console.error(`\nНайдено внешних ссылок: ${bad}`);
  process.exit(1);
}
console.log(`OK: ${files.length} файлов сборки, внешних ресурсов не найдено (шрифты Inter — локально в dist/assets).`);
