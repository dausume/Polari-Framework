import {test} from 'node:test';import assert from 'node:assert/strict';import {chooseDisplayAsset,projectedErrorPixels} from './display_quality.mjs';
const low={id:'low',stats:{triangles:65000,drawCalls:16,geometryBytes:5e6,downloadBytes:5e6},fidelity:{passed:false}};
const balanced={id:'balanced',stats:{triangles:108498,drawCalls:16,geometryBytes:4.4e6,downloadBytes:4.4e6},fidelity:{passed:true}};
test('balanced chooses verified visual fidelity',()=>assert.equal(chooseDisplayAsset([low,balanced]).asset.id,'balanced'));
test('weak-device fallback does not silently destroy holes',()=>assert.equal(chooseDisplayAsset([low,balanced],{profile:'low'}).mode,'still-preview'));
test('explicit reduced-detail choice remains available',()=>assert.equal(chooseDisplayAsset([low],{profile:'low',requireFidelity:false}).asset.id,'low'));
test('zoom increases projected error',()=>{assert.equal(projectedErrorPixels(.25,100,800),2);assert.equal(projectedErrorPixels(.25,50,800),4);});

test('simulation clearance status does not gate a display preview',()=>{
  for(const status of ['failed','passed','not_run']) {
    const candidate={...balanced,simulation:{clearance:status,interference:status}};
    assert.equal(chooseDisplayAsset([candidate]).mode,'interactive');
  }
});
