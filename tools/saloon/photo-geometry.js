// SPDX-License-Identifier: AGPL-3.0-or-later
// Geometry measured in the passenger frame (+X forward, +Z door side).
import * as T from 'three';

export function photoGeometry(scene) {
  const interior = scene.getObjectByName('Interior');
  const records = interior?.userData.passengerSeats;
  if (!records?.length) return null;
  scene.rotation.y = Math.PI / 2;
  scene.updateMatrixWorld(true);
  const floors = [scene.getObjectByName('Interior_Floor')];
  const walls = scene.getObjectByName('Interior_Interior_laminate');
  const cushions = [], boxes = [];
  interior.traverse(o => {
    if (/^(Red_seat_cushion|.*_moulded_seat)$/.test(o.material?.name)) cushions.push(o);
  });
  const ray = new T.Raycaster(), point = new T.Vector3(), down = new T.Vector3(0,-1,0);
  function height(x,z,meshes) {
    ray.set(point.set(x,3,z), down);
    return ray.intersectObjects(meshes,false)[0]?.point.y;
  }
  const seats = records.map((r,i) => {
    // The exported extras identify each chair in the batched cushion meshes.
    // Measure its bounds, including the back, in a bay centred on that chair.
    const box = new T.Box3();
    for (const mesh of cushions) {
      const p = mesh.geometry.attributes.position;
      for (let j=0;j<p.count;j++) {
        point.fromBufferAttribute(p,j).applyMatrix4(mesh.matrixWorld);
        if (Math.sign(point.z) === -Math.sign(r.x) && Math.abs(point.x-r.z)<.35) box.expandByPoint(point);
      }
    }
    if (box.isEmpty()) throw new Error('Missing cushion for photo seat '+(i+1));
    const x=r.z, z=(box.min.z+box.max.z)/2, y=height(x,z,cushions);
    if (!Number.isFinite(y)) throw new Error('Missing cushion surface for photo seat '+(i+1));
    boxes.push({mesh:'seat-'+(i+1),xMin:box.min.x,xMax:box.max.x,zMin:box.min.z,zMax:box.max.z});
    const facing=r.facing==='rearward'?-1:1;
    return {id:'seat-'+(i+1),anchor:{x,y,z},forward:{x:facing,z:0},heading:facing<0?Math.PI:0,width:box.max.z-box.min.z};
  }).sort((a,b)=>a.anchor.x-b.anchor.x||a.anchor.z-b.anchor.z);

  // Tall vertical tubes batched into the handrail mesh are floor-mounted poles.
  const rods = scene.getObjectByName('Interior_Handrails');
  const p = rods.geometry.attributes.position, indices = rods.geometry.index, poles = [];
  for (let i=0;i<(indices?.count??p.count);i+=3) {
    const tri = new T.Box3();
    for(let k=i;k<i+3;k++) tri.expandByPoint(point.fromBufferAttribute(p,indices?indices.getX(k):k).applyMatrix4(rods.matrixWorld));
    if (tri.min.y>.94 || tri.max.y<2.25 || tri.max.x-tri.min.x>.05 || tri.max.z-tri.min.z>.05) continue;
    const existing=poles.find(b=>Math.abs(b.min.x-tri.min.x)<.06 && Math.abs(b.min.z-tri.min.z)<.06);
    if(existing) existing.union(tri);
    else poles.push(tri);
  }
  for (const b of poles)
    boxes.push({mesh:'pole',xMin:b.min.x-.01,xMax:b.max.x+.01,zMin:b.min.z-.01,zMax:b.max.z+.01});

  const doors=['Front','Middle','Rear'].map((id,i)=>{
    const node=scene.getObjectByName('Door_'+(i+1)), b=new T.Box3().setFromObject(node);
    const x = node.getWorldPosition(new T.Vector3()).x;
    const hinges = [];
    node.traverse(o => {
      if (o.userData.axis === 'Y' && o.userData.range) {
        hinges.push([o,o.rotation.y]);
        o.rotation.y = o.userData.range[1];
      }
    });
    node.updateWorldMatrix(true,true);
    const inward = new T.Vector3(0,0,-1);
    function freeEdge(sign) {
      for (let mm=0;mm<=700;mm+=5) {
        const dx = sign * mm / 1000;
        for (const y of [1.25,1.65,2.1]) {
          ray.set(point.set(x+dx,y,1.55),inward);
          if (ray.intersectObject(node,true).length) return dx;
        }
      }
      throw new Error('Missing open door leaf at '+id);
    }
    const left=freeEdge(-1), right=freeEdge(1);
    for (const [o,rotation] of hinges) o.rotation.y=rotation;
    node.updateWorldMatrix(true,true);
    if (right-left<.90) throw new Error('Two shoulder widths do not fit at '+id);
    // Keep a 44 cm shoulder envelope and 1 cm clearance at each folded leaf.
    const laneOffsets=[left+.23,right-.23].map(v=>Math.round(v*1000)/1000);
    return {id,x,openingWidth:b.max.x-b.min.x,laneOffsets};
  });
  // Trace the saloon-facing laminate across the cab. The last points carry
  // the measured partition out beyond the hull on each side.
  const edge=[];
  for(let i=-20;i<=20;i++){
    const z=i*.05;
    ray.set(point.set(4.85,1.42,z),new T.Vector3(1,0,0));
    const h=ray.intersectObject(walls,false)[0];
    if (!h || h.point.x>6.35) throw new Error('Missing cab divider at '+z);
    edge.push([h.point.x-.02,z]);
  }
  const polygon=[[edge[0][0],-1.4],...edge,[edge.at(-1)[0],1.4],[7.3,1.4],[7.3,-1.4]];
  return {floors, seats, boxes, doors, exclusions:[{id:'driver-cab',polygon}],
    shell:scene.getObjectByName('Body_Prague_red_enamel')};
}
