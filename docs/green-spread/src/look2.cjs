const fs = require("fs"), sharp = require(process.argv[2]);
const src = fs.readFileSync("sketch2.js", "utf8");
const D = {};
const sk = new Function(src + "; return makeSketches;")()(D);
const col = { ink: "#081126", soft: "#4a5265", grey: "#9aa1ad", sage: "#5f8450", sagefill: "#e3ecdc", honey: "#a06a28", honeyfill: "#f3e3cc", bg: "#ffffff" };
const css = fs.readFileSync("drawcss.txt", "utf8").replace(/var\(--(\w+)\)/g, (_, k) => col[k]);
(async () => { for (const k of ["C", "E", "L"]) {
  const svg = sk[k].replace(/<svg ([^>]*)>/, (m, a) => `<svg xmlns="http://www.w3.org/2000/svg" width="1000" ${a.replace(/style="[^"]*"/, "")}><style>${css}</style><rect x="-50" y="-60" width="200" height="200" fill="#f5f6f3"/>`);
  await sharp(Buffer.from(svg), { density: 96 }).png().toFile("../views/" + {C: "c-basket", E: "e-cascade", L: "l-tree-house"}[k] + ".png");
  console.log(k, sk[k].length);
} })().catch((e) => { console.error(e.message); process.exit(1); });
