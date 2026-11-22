import fs from 'node:fs';import {inspectGlb} from './budgeted_glb.mjs';import {admission,PROFILES} from './browser_budget.mjs';
const [input,output,profile="low"]=process.argv.slice(2);if(!input||!output)throw Error('Usage: inspect_preview.mjs INPUT.glb REPORT.json');
const stats=inspectGlb(fs.readFileSync(input)),gate=admission(stats,profile);
fs.writeFileSync(output,JSON.stringify({profile,stats,budget:PROFILES[profile],gate,device_benchmarked:false},null,2)+'\n');
console.log(JSON.stringify({stats,gate}));if(!gate.allowed)process.exitCode=1;
