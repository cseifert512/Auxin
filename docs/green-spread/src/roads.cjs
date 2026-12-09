// Write the drawn road's triangles (plan metres) from the website's city.glb, for Auxin's site checks.
const fs=require("fs");const [glb,out]=process.argv.slice(2);
const b=fs.readFileSync(glb),jl=b.readUInt32LE(12),j=JSON.parse(b.slice(20,20+jl).toString()),bin=b.slice(20+jl+8);
const n=j.nodes.find(n=>n.name==="road_ground"),prim=j.meshes[n.mesh].primitives[0];
const acc=(i)=>{const a=j.accessors[i],v=j.bufferViews[a.bufferView];const C={SCALAR:1,VEC3:3}[a.type];const S={5122:2,5123:2,5125:4,5126:4}[a.componentType];const st=v.byteStride||C*S;const o=(v.byteOffset||0)+(a.byteOffset||0);const r=[];for(let k=0;k<a.count;k++){const e=[];for(let c=0;c<C;c++){const p=o+k*st+c*S;let x=a.componentType===5126?bin.readFloatLE(p):a.componentType===5122?bin.readInt16LE(p):a.componentType===5123?bin.readUInt16LE(p):bin.readUInt32LE(p);if(a.normalized&&a.componentType===5122)x=Math.max(x/32767,-1);e.push(x)}r.push(e)}return r};
const P=acc(prim.attributes.POSITION).map(p=>[+(n.translation[0]+n.scale[0]*p[0]).toFixed(2),+(-(n.translation[2]+n.scale[2]*p[2])).toFixed(2)]);
const I=acc(prim.indices).map(e=>e[0]);const T=[];for(let k=0;k<I.length;k+=3)T.push([I[k],I[k+1],I[k+2]]);
fs.writeFileSync(out,JSON.stringify({note:"The road surface drawn in the website's public/world/city.glb (node road_ground), as triangles in the hollow's plan metres (x east, y north). Measured by docs/green-spread/src/roads.cjs; used by bower-blender/scripts/street_site.py to keep every block and its facade off the road.",points:P,triangles:T}));
console.log(P.length,"points",T.length,"triangles");
