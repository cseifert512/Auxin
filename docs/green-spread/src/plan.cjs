const fs=require("fs"), sharp=require(process.argv[2]);
const h=fs.readFileSync(process.argv[3]||"lite.html","utf8");
const D=JSON.parse(h.match(/const D = (.*);\n/)[1]);
const i=h.indexOf("let active"), j=h.indexOf("const items =");
const col={"--ink":"#081126","--soft":"#4a5265","--grey":"#9aa1ad","--sage":"#5f8450","--sagefill":"#e3ecdc","--honey":"#a06a28","--honeyfill":"#f3e3cc","--bg":"#ffffff"};
for (const beat of [4,6,7,8]) {
  const svg={innerHTML:""}, fig={clientWidth:640,clientHeight:660}, camnote={};
  new Function("D","svg","fig","camnote","getComputedStyle","document","act", h.slice(i,j).replace("let active = 6;","let active = act;").replace(/const css = [^\n]*\n/,"const css=(v)=>getComputedStyle(v);\n")+"draw();")(D,svg,fig,camnote,(v)=>col[v],{documentElement:{}},beat);
  sharp(Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="640" height="660"><rect width="640" height="660" fill="#f5f6f3"/>${svg.innerHTML}</svg>`)).png().toFile("../views/plan-beat-"+beat+".png");
}
console.log("plans");
