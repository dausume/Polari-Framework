// Conservative initial budgets, not guarantees for every device.
export const PROFILES = Object.freeze({
  low: {triangles:80000,drawCalls:100,downloadBytes:8*1024**2,geometryBytes:32*1024**2,maxPixels:600000,maxDpr:1,targetFps:30},
  balanced: {triangles:250000,drawCalls:200,downloadBytes:16*1024**2,geometryBytes:64*1024**2,maxPixels:1000000,maxDpr:1.25,targetFps:30}
});
export function admission(asset, profile='low') {
  const p=PROFILES[profile]; if(!p)throw Error('Unknown profile');
  const blockers=Object.keys(p).filter(k=>['triangles','drawCalls','downloadBytes','geometryBytes'].includes(k))
    .filter(k=>!Number.isFinite(asset[k]) || asset[k]<0 || asset[k]>p[k]);
  return {allowed:blockers.length===0,blockers};
}
export function pixelRatio(width,height,deviceDpr=1,profile='low') {
  if(!(width>0&&height>0&&Number.isFinite(width*height)&&deviceDpr>0&&Number.isFinite(deviceDpr)))return 0;
  const p=PROFILES[profile];if(!p)throw Error('Unknown profile');
  return Math.min(deviceDpr,p.maxDpr,Math.sqrt(p.maxPixels/(width*height)));
}
export class PreviewGovernor {
  constructor(profile='low') {if(!PROFILES[profile])throw Error('Unknown profile');this.profile=profile;this.slowFrames=0;this.paused=false;this.contextLost=false;this.dirty=true;this.lastFrame=-Infinity;}
  sample(frameMs) {
    if(!Number.isFinite(frameMs)||frameMs<0)throw Error('Invalid frame time');
    this.slowFrames=frameMs>1000/PROFILES[this.profile].targetFps*1.3?this.slowFrames+1:Math.max(0,this.slowFrames-1);
    if(this.slowFrames>=30){this.slowFrames=0;if(this.profile==='balanced'){this.profile='low';return 'load-low-lod';}this.paused=true;return 'show-still-preview';}
    return 'keep';
  }
  invalidate(){this.dirty=true;}
  shouldRender(now,{visible=true,animating=false}={}) {
    if(this.paused||this.contextLost||!visible||(!this.dirty&&!animating))return false;
    if(now-this.lastFrame<1000/PROFILES[this.profile].targetFps)return false;
    this.lastFrame=now;this.dirty=false;return true;
  }
  loseContext(){this.contextLost=true;this.paused=true;return 'show-still-preview';}
  // No automatic retry loop after GPU/context failure.
  retry(){this.profile='low';this.contextLost=false;this.paused=false;this.slowFrames=0;this.invalidate();}
}
