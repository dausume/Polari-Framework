import {admission,PROFILES} from './browser_budget.mjs';
// Deliberately limited to self-contained, untextured display meshes.
export function inspectGlb(bytes) {
  const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
  if(bytes.byteLength<20||v.getUint32(0,true)!==0x46546c67||v.getUint32(4,true)!==2||v.getUint32(8,true)!==bytes.byteLength)throw Error('Invalid GLB');
  const n=v.getUint32(12,true);if(v.getUint32(16,true)!==0x4e4f534a||20+n>bytes.byteLength)throw Error('Invalid GLB JSON');
  const doc=JSON.parse(new TextDecoder().decode(bytes.subarray(20,20+n)));
  if(doc.images?.length||doc.textures?.length||(doc.buffers??[]).some(b=>b.uri))throw Error('Preview must be self-contained and untextured');
  if((doc.extensionsUsed??[]).some(x=>['KHR_materials_transmission','KHR_materials_volume'].includes(x)))throw Error('Expensive refraction is disabled in preview');
  const dimensions={SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT2:4,MAT3:9,MAT4:16};
  const sizes={5120:1,5121:1,5122:2,5123:2,5125:4,5126:4};
  for(const a of doc.accessors??[]){
    const view=doc.bufferViews?.[a.bufferView],element=dimensions[a.type]*sizes[a.componentType];
    if(a.sparse||!view||!element||!Number.isSafeInteger(a.count)||a.count<0)throw Error('Invalid accessor allocation');
    const stride=view.byteStride??element,offset=a.byteOffset??0;
    const required=a.count?offset+stride*(a.count-1)+element:offset;
    const buffer=doc.buffers?.[view.buffer];
    if(!Number.isSafeInteger(required)||required<0||stride<element||offset<0||required>view.byteLength||!buffer||(view.byteOffset??0)<0||(view.byteOffset??0)+view.byteLength>buffer.byteLength)throw Error('Accessor exceeds buffer budget');
  }
  if((doc.nodes??[]).some(n=>n.extensions?.EXT_mesh_gpu_instancing))throw Error('Instanced assets require a separately counted preview budget');
  let triangles=0,drawCalls=0;
  for(const node of doc.nodes??[])if(node.mesh!==undefined){
    const mesh=doc.meshes?.[node.mesh];if(!mesh)throw Error('Missing mesh');
    for(const p of mesh.primitives){
      if((p.mode??4)!==4)throw Error('Only triangle preview meshes supported');
      const count=doc.accessors?.[p.indices??p.attributes?.POSITION]?.count;
      if(!Number.isSafeInteger(count)||count<0||count%3)throw Error('Invalid triangle accessor');
      triangles+=count/3;drawCalls++;
    }
  }
  const geometryBytes=(doc.buffers??[]).reduce((sum,b)=>sum+b.byteLength,0);
  if(!Number.isSafeInteger(geometryBytes)||geometryBytes<0||geometryBytes>bytes.byteLength)throw Error('Invalid buffer size');
  return {triangles,drawCalls,geometryBytes,downloadBytes:bytes.byteLength};
}
export async function loadBudgetedGlb(url,{profile='low',parse,signal,fetchImpl=fetch}={}) {
  const limit=PROFILES[profile]?.downloadBytes;if(!limit)throw Error('Unknown profile');
  const response=await fetchImpl(url,{signal});if(!response.ok)throw Error('Preview download failed');
  const declared=Number(response.headers.get('Content-Length'));
  if(declared>limit){await response.body?.cancel();throw Error('Preview exceeds download budget');}
  const reader=response.body?.getReader();if(!reader)throw Error('Streaming fetch required');
  const chunks=[];let size=0;
  try{for(;;){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>limit)throw Error('Preview exceeds download budget');chunks.push(value);}}
  catch(e){await reader.cancel();throw e;}finally{reader.releaseLock();}
  const bytes=new Uint8Array(size);let offset=0;for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.length;}
  const stats=inspectGlb(bytes);const gate=admission(stats,profile);
  if(!gate.allowed)throw Error('Preview budget exceeded: '+gate.blockers.join(', '));
  // parse/upload is never called before the asset passes admission.
  return {asset:await parse(bytes.buffer),stats};
}
