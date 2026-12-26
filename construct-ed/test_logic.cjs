const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
class Element {constructor(){this.style={};this.children=[];this.disabled=false;}replaceChildren(){this.children=[]}append(x){this.children.push(x)}setAttribute(){}focus(){}}
const el=new Map(),document={documentElement:{lang:"en"},getElementById(id){if(!el.has(id))el.set(id,new Element());return el.get(id)},createElement(){return new Element()}};
const src=fs.readFileSync(require("node:path").join(__dirname,"constructed-practice.html"),"utf8").match(/<script>([\s\S]*?)<\/script>/)[1];
vm.runInNewContext(src,{document});
const get=id=>document.getElementById(id);
assert(get("next").disabled);get("choices").children[1].onclick();assert.match(get("feedback").textContent,/Correct/);
get("lang").onclick();assert.equal(document.documentElement.lang,"hi");assert.match(get("feedback").textContent,/सही/);
get("next").onclick();get("choices").children[0].onclick();assert.match(get("feedback").textContent,/फिर सोचें/);
get("next").onclick();get("choices").children[2].onclick();get("next").onclick();assert.match(get("question").textContent,/2\/3/);
get("reset").onclick();assert(get("next").disabled);assert.equal(get("bar").style.width,"0%");
console.log("PASS: quiz state, bilingual continuity, feedback, score and reset (DOM stub; not browser layout)");
