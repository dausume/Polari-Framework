import {admission} from './browser_budget.mjs';
// Display selection uses appearance and resource budgets only. Clearance/contact/
// interference results belong to full-fidelity simulation geometry and never gate LODs.
// fidelity.passed is exclusively a visual-appearance result.
export function chooseDisplayAsset(candidates,{profile='balanced',requireFidelity=true}={}) {
  const acceptable=candidates.filter(c=>admission(c.stats,profile).allowed&&(!requireFidelity||c.fidelity?.passed===true));
  if(!acceptable.length)return {mode:'still-preview',reason:'No asset satisfies both resource and visual-fidelity criteria'};
  acceptable.sort((a,b)=>a.stats.downloadBytes-b.stats.downloadBytes);
  return {mode:'interactive',asset:acceptable[0]};
}
export function projectedErrorPixels(errorMm,viewSpanMm,pixelSpan) {
  if(![errorMm,viewSpanMm,pixelSpan].every(Number.isFinite)||errorMm<0||viewSpanMm<=0||pixelSpan<=0)throw Error('Invalid projection dimensions');
  return errorMm/viewSpanMm*pixelSpan;
}
