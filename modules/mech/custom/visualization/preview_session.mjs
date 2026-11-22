import {PreviewGovernor,pixelRatio,PROFILES} from './browser_budget.mjs';
// Adapter for an existing browser renderer. One active scene; no idle rendering.
export function attachPreview({canvas,renderer,render,onFallback,profile='low',documentRef=document,raf=requestAnimationFrame,caf=cancelAnimationFrame,clock=()=>performance.now()}) {
  if(typeof render!=='function'||typeof onFallback!=='function')throw Error('Render and still-fallback callbacks are required');
  if(renderer.shadowMap)renderer.shadowMap.enabled=false;
  const governor=new PreviewGovernor(profile);let frame=null,animating=false,disposed=false,lastRenderedAt=null;
  const schedule=()=>{if(!disposed&&frame===null&&!documentRef.hidden&&!governor.paused)frame=raf(tick);};
  function tick(now){frame=null;if(disposed)return;
    if(governor.shouldRender(now,{visible:!documentRef.hidden,animating})){
      const interval=animating&&lastRenderedAt!==null?now-lastRenderedAt:0;lastRenderedAt=now;
      const started=clock();try{render();}catch(error){governor.paused=true;onFallback('render-failed');return;}const action=governor.sample(Math.max(clock()-started,interval));
      const stats=renderer.info?.render;const budget=PROFILES[governor.profile];
      if(stats&&(stats.calls>budget.drawCalls||stats.triangles>budget.triangles)){governor.paused=true;onFallback('scene-budget-exceeded');}
      else if(action!=='keep'){governor.paused=true;onFallback(action);}
    }
    if((animating||governor.dirty)&&!governor.paused)schedule();
  }
  const lost=e=>{e.preventDefault();governor.loseContext();if(frame!==null)caf(frame);frame=null;onFallback('context-lost');};
  const visibility=()=>{if(documentRef.hidden){if(frame!==null)caf(frame);frame=null;}else{governor.invalidate();schedule();}};
  canvas.addEventListener('webglcontextlost',lost);documentRef.addEventListener('visibilitychange',visibility);
  return {governor,invalidate(){governor.invalidate();schedule();},setAnimating(value){animating=!!value;lastRenderedAt=null;governor.invalidate();schedule();},
    resize(width,height,dpr=1){const ratio=pixelRatio(width,height,dpr,governor.profile);if(!ratio)return;renderer.setPixelRatio(ratio);renderer.setSize(width,height,false);governor.invalidate();schedule();},
    // Caller unloads old GPU resources and admits the replacement before resuming.
    resumeAfterReplacement(){governor.retry();schedule();},
    dispose(){disposed=true;if(frame!==null)caf(frame);canvas.removeEventListener('webglcontextlost',lost);documentRef.removeEventListener('visibilitychange',visibility);}
  };
}
