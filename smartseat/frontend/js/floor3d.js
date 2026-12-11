/* ================= 3D dining room ================= */
function Floor3D(host,tables,onPick){
 const api={ok:false,set(){},focus(){},view(){}};
 if(!window.THREE||!THREE.OrbitControls)return api;
 let R;try{R=new THREE.WebGLRenderer({antialias:true});if(!R.getContext())return api}catch(e){return api}
 const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
 R.setPixelRatio(Math.min(devicePixelRatio||1,1.5));R.shadowMap.enabled=true;R.shadowMap.type=THREE.PCFSoftShadowMap;
 host.appendChild(R.domElement);
 const ov=document.createElement('div');ov.className='ov';host.appendChild(ov);
 const sc=new THREE.Scene();const bgc=new THREE.Color(getComputedStyle(document.body).backgroundColor);sc.background=bgc;sc.fog=new THREE.Fog(bgc,150,260);
 const cam=new THREE.PerspectiveCamera(30,1,1,600);
 const ctl=new THREE.OrbitControls(cam,R.domElement);ctl.enableDamping=true;ctl.dampingFactor=.08;ctl.enablePan=false;ctl.enableZoom=false;ctl.rotateSpeed=.6;ctl.minPolarAngle=.05;ctl.maxPolarAngle=1.15;
 const M=(c,o)=>new THREE.MeshStandardMaterial(Object.assign({color:c,roughness:.75,metalness:0},o||{}));
 const B=(c,o)=>new THREE.MeshBasicMaterial(Object.assign({color:c,transparent:true,depthWrite:false},o||{}));
 const add=(p,geo,mat,x,y,z,cast)=>{const m=new THREE.Mesh(geo,mat);m.position.set(x||0,y||0,z||0);if(cast!==false){m.castShadow=true}m.receiveShadow=true;p.add(m);return m};
 const W=v=>(v-500)/10,Z=v=>(v-310)/10;
 sc.add(new THREE.HemisphereLight(0xfffaf2,0xd9ccb8,.78));
 const sun=new THREE.DirectionalLight(0xfff0dc,.62);sun.position.set(-30,70,40);sun.castShadow=true;sun.shadow.mapSize.set(1536,1536);
 Object.assign(sun.shadow.camera,{left:-60,right:60,top:45,bottom:-45,near:10,far:200});sun.shadow.radius=4;sun.shadow.bias=-.0006;sc.add(sun);
 // marble floor
 const cv=document.createElement('canvas');cv.width=1536;cv.height=928;const x=cv.getContext('2d');
 x.fillStyle='#F3EEE6';x.fillRect(0,0,1536,928);let sd=7;const rnd=()=>(sd=(sd*16807)%2147483647)/2147483647;
 for(let i=0;i<46;i++){x.strokeStyle=`rgba(${150+rnd()*40|0},${135+rnd()*30|0},${115+rnd()*30|0},${.06+rnd()*.12})`;x.lineWidth=.6+rnd()*2.2;x.beginPath();let px=rnd()*1536,py=rnd()*928;x.moveTo(px,py);for(let k=0;k<6;k++){const nx=px+(rnd()-.3)*420,ny=py+(rnd()-.5)*260;x.quadraticCurveTo((px+nx)/2+(rnd()-.5)*160,(py+ny)/2+(rnd()-.5)*160,nx,ny);px=nx;py=ny}x.stroke()}
 x.strokeStyle='rgba(120,100,80,.08)';x.lineWidth=2;for(let i=0;i<=1536;i+=128){x.beginPath();x.moveTo(i,0);x.lineTo(i,928);x.stroke()}for(let j=0;j<=928;j+=128){x.beginPath();x.moveTo(0,j);x.lineTo(1536,j);x.stroke()}
 const tex=new THREE.CanvasTexture(cv);tex.anisotropy=4;
 const fl=add(sc,new THREE.PlaneGeometry(96,58),M(0xffffff,{map:tex,roughness:.35}),0,0,0,false);fl.rotation.x=-Math.PI/2;
 add(sc,new THREE.BoxGeometry(97,1.2,59),M(0xD9CDBD,{roughness:.9}),0,-.62,0,false);
 const wallM=M(0xEFE7DB,{roughness:.9});
 add(sc,new THREE.BoxGeometry(.6,2.4,58),wallM,-48,1.2,0);add(sc,new THREE.BoxGeometry(.6,2.4,58),wallM,48,1.2,0);
 add(sc,new THREE.BoxGeometry(53,2.4,.6),wallM,-21.5,1.2,29);add(sc,new THREE.BoxGeometry(28,2.4,.6),wallM,34,1.2,29);
 add(sc,new THREE.BoxGeometry(96,.5,.6),M(0xB08D57,{metalness:.55,roughness:.35}),0,.25,-29);
 add(sc,new THREE.BoxGeometry(70,6,.25),new THREE.MeshStandardMaterial({color:0xDCE6E4,transparent:true,opacity:.28,roughness:.1}),-12,3.2,-29,false);
 add(sc,new THREE.BoxGeometry(70,.3,.5),M(0xB08D57,{metalness:.55,roughness:.35}),-12,6.2,-29);
 for(let i=0;i<8;i++)add(sc,new THREE.BoxGeometry(.3,6,.4),M(0xB08D57,{metalness:.5,roughness:.4}),-47+i*10,3.2,-29);
 add(sc,new THREE.BoxGeometry(1.6,1.4,48),M(0x6B5140,{roughness:.6}),24,.7,-2.5);
 const leaf=M(0x7E9A7A,{roughness:.9});for(let z=-25;z<=21;z+=2.3)add(sc,new THREE.SphereGeometry(1+((z*7)%3)*.15,10,8),leaf,24+((z*13)%2)*.3,1.9,z);
 add(sc,new THREE.BoxGeometry(36,3.4,4),M(0x5B4332,{roughness:.5}),-26,1.7,24.4);
 add(sc,new THREE.BoxGeometry(37,.3,4.6),M(0xC9A86A,{metalness:.5,roughness:.3}),-26,3.55,24.4);
 for(let i=0;i<9;i++){const sx=-42+i*4;add(sc,new THREE.CylinderGeometry(.18,.18,2.4,8),M(0xB08D57,{metalness:.5}),sx,1.2,20.4);add(sc,new THREE.CylinderGeometry(.8,.8,.35,16),M(0xE6DACA),sx,2.5,20.4)}
 add(sc,new THREE.BoxGeometry(13,3,3.2),M(0xEFE7DB),12.5,1.5,24.6);add(sc,new THREE.BoxGeometry(13.4,.25,3.6),M(0xC9A86A,{metalness:.5,roughness:.3}),12.5,3.1,24.6);
 // gradient texture for auras
 const gc=document.createElement('canvas');gc.width=gc.height=128;const gx=gc.getContext('2d');const gr=gx.createRadialGradient(64,64,0,64,64,64);gr.addColorStop(0,'rgba(255,255,255,1)');gr.addColorStop(.55,'rgba(255,255,255,.45)');gr.addColorStop(1,'rgba(255,255,255,0)');gx.fillStyle=gr;gx.fillRect(0,0,128,128);const gtex=new THREE.CanvasTexture(gc);
 const rr=(w,h,r)=>{const s=new THREE.Shape(),a=-w/2,b=-h/2;s.moveTo(a+r,b);s.lineTo(a+w-r,b);s.quadraticCurveTo(a+w,b,a+w,b+r);s.lineTo(a+w,b+h-r);s.quadraticCurveTo(a+w,b+h,a+w-r,b+h);s.lineTo(a+r,b+h);s.quadraticCurveTo(a,b+h,a,b+h-r);s.lineTo(a,b+r);s.quadraticCurveTo(a,b,a+r,b);return s};
 const COL={avail:0x6F8C6B,free:0x6F8C6B,sel:0xB08D57,held:0xB08D57,occ:0xB86A4E,clean:0x8E85AA,late:0x8C2F3C,taken:0xBDB3A6,unfit:0xBDB3A6,idle:0xBDB3A6};
 const SKIN=[0x8C7B6B,0xB9A48A,0x6F7F8C,0xA7836F,0x5F6B5A,0x9A8FA8];
 const pick=[],TB={};
 for(const t of tables){
  const g=new THREE.Group();g.position.set(W(t.x),0,Z(t.y));sc.add(g);
  const lift=new THREE.Group();g.add(lift);
  const mats={cloth:M(0xFBF8F2,{roughness:.95}),wood:M(0x5B4332,{roughness:.5}),cush:M(0xE6DACA,{roughness:.95}),plate:M(0xffffff,{roughness:.25}),brass:M(0xC9A86A,{metalness:.6,roughness:.3})};
  Object.values(mats).forEach(m=>m.transparent=true);
  let fw,fd,round=t.sh==='r';
  if(round){const r=t.seats>2?3.2:2.4;fw=fd=r;add(lift,new THREE.CylinderGeometry(r,r,.16,48),mats.cloth,0,3,0);add(lift,new THREE.CylinderGeometry(r+.02,r+.32,1.1,48,1,true),mats.cloth,0,2.4,0).material.side=THREE.DoubleSide;add(lift,new THREE.TorusGeometry(r+.02,.05,6,48),mats.brass,0,3.06,0,false).rotation.x=Math.PI/2}
  else{const w=t.sh==='s'?(t.seats>2?5.6:4.6):11.2,d=t.sh==='s'?w:5;fw=w/2;fd=d/2;add(lift,new THREE.BoxGeometry(w,.16,d),mats.cloth,0,3,0);add(lift,new THREE.BoxGeometry(w+.3,1.1,d+.3),mats.cloth,0,2.42,0)}
  add(lift,new THREE.CylinderGeometry(.3,.45,1.9,12),mats.wood,0,.95,0);
  add(lift,new THREE.CylinderGeometry(.22,.22,.7,12),mats.cush,0,3.43,0);
  const flame=add(lift,new THREE.SphereGeometry(.17,10,8),new THREE.MeshBasicMaterial({color:0xFFB45A}),0,3.95,0,false);
  const glow=new THREE.Sprite(new THREE.SpriteMaterial({map:gtex,color:0xFFC27A,transparent:true,opacity:.0,depthWrite:false}));glow.scale.set(3.4,3.4,1);glow.position.set(0,3.95,0);lift.add(glow);
  const chairs=chairPos(t),figs=[];
  chairs.forEach(([cx,cy],i)=>{const dx=(cx-t.x)/10,dz=(cy-t.y)/10,a=Math.atan2(dx,dz);
   const c=new THREE.Group();c.position.set(dx*1.05,0,dz*1.05);c.rotation.y=a;g.add(c);
   add(c,new THREE.BoxGeometry(1.5,.28,1.5),mats.cush,0,1.55,0);add(c,new THREE.BoxGeometry(1.5,2,.22),mats.wood,0,2.5,.68);
   [[-.6,-.6],[.6,-.6],[-.6,.6],[.6,.6]].forEach(([lx,lz])=>add(c,new THREE.BoxGeometry(.14,1.45,.14),mats.wood,lx,.72,lz,false));
   const len=Math.hypot(dx,dz)||1,ux=dx/len,uz=dz/len;let px,pz;if(round){px=ux*(fw-.85);pz=uz*(fw-.85)}else{px=Math.max(-fw+.8,Math.min(fw-.8,dx*.75));pz=Math.max(-fd+.8,Math.min(fd-.8,dz*.75))}
   add(lift,new THREE.CylinderGeometry(.6,.5,.06,20),mats.plate,px,3.11,pz,false);
   const fm=M(SKIN[(t.id+i)%SKIN.length],{roughness:.8,transparent:true,opacity:0});const f=new THREE.Group();f.position.set(dx*1.05,0,dz*1.05);f.visible=false;g.add(f);
   add(f,new THREE.CylinderGeometry(.45,.62,1.7,14),fm,0,2.55,0);add(f,new THREE.SphereGeometry(.42,14,12),fm,0,3.75,0);figs.push({f,m:fm});});
  const pad=round?2.5:2.4;let ringGeo;
  if(round)ringGeo=new THREE.RingGeometry(fw+pad,fw+pad+.34,72);else{const s=rr(fw*2+pad*2+.68,fd*2+pad*2+.68,2.4);s.holes.push(rr(fw*2+pad*2,fd*2+pad*2,2.1));ringGeo=new THREE.ShapeGeometry(s,16)}
  const ring=new THREE.Mesh(ringGeo,B(0x6F8C6B,{opacity:.9}));ring.rotation.x=-Math.PI/2;ring.position.y=.05;g.add(ring);
  const aura=new THREE.Mesh(new THREE.PlaneGeometry(1,1),B(0x6F8C6B,{map:gtex,opacity:0}));aura.rotation.x=-Math.PI/2;aura.position.y=.03;aura.scale.set((fw+5)*2.2,(fd+5)*2.2,1);g.add(aura);
  const dome=new THREE.Mesh(new THREE.SphereGeometry(1,40,20,0,Math.PI*2,0,Math.PI/2),B(0xB08D57,{opacity:0,side:THREE.DoubleSide}));dome.scale.set(fw+pad+.6,5.2,fd+pad+.6);g.add(dome);
  const domeEdge=new THREE.Mesh(new THREE.TorusGeometry(1,.012,6,72),B(0xB08D57,{opacity:0}));domeEdge.rotation.x=Math.PI/2;domeEdge.scale.set(fw+pad+.6,fd+pad+.6,1);domeEdge.position.y=.08;g.add(domeEdge);
  const sp=new THREE.Group();g.add(sp);for(let i=0;i<10;i++){const a=i/10*Math.PI*2;add(sp,new THREE.SphereGeometry(.16,8,6),B(0x8E85AA,{opacity:.9}),Math.cos(a)*(fw+pad),.6+(i%2)*.5,Math.sin(a)*(fd+pad),false)}sp.visible=false;
  g.traverse(o=>{if(o.isMesh)o.userData.id=t.id});pick.push(g);
  const lbl=document.createElement('button');lbl.type='button';lbl.className='l3';lbl.dataset.id=t.id;lbl.innerHTML=`<b>${t.n}</b><small></small>`;ov.appendChild(lbl);
  TB[t.id]={t,g,lift,mats,ring,aura,dome,domeEdge,sp,figs,flame,glow,lbl,fw,fd,st:'idle',ly:0,tl:0,op:1,top:1,party:0,dis:false};
 }
 ov.addEventListener('click',e=>{const b=e.target.closest('.l3');if(b)onPick(+b.dataset.id)});
 function chairPos(t){const c=[];if(t.sh==='r'){const r=(t.seats>2?32:24)+14;for(let i=0;i<t.seats;i++){const a=-Math.PI/2+i*2*Math.PI/t.seats;c.push([t.x+r*Math.cos(a),t.y+r*Math.sin(a)])}}
  else if(t.sh==='s'){const h=(t.seats>2?28:23)+13;c.push([t.x,t.y-h],[t.x,t.y+h]);if(t.seats>2)c.push([t.x-h,t.y],[t.x+h,t.y])}else[-36,0,36].forEach(dx=>c.push([t.x+dx,t.y-38],[t.x+dx,t.y+38]));return c}
 // camera framing
 let az=0,el=.92,tgt=new THREE.Vector3(0,0,2),tween=null,started=false,w=0,h=0,hover=0;
 function fitD(e){const vf=cam.fov*Math.PI/180,hf=2*Math.atan(Math.tan(vf/2)*cam.aspect);const side=Math.abs(Math.sin(az))>.5;const hw=side?31:50,hh=(side?50:31)*Math.max(Math.sin(e),.55)+4;return Math.max(hw/Math.tan(hf/2),hh/Math.tan(vf/2))*(e<1.3?.9:1.02)}
 function camAt(a,e,d,tg){cam.position.set(tg.x+Math.sin(a)*Math.cos(e)*d,tg.y+Math.sin(e)*d,tg.z+Math.cos(a)*Math.cos(e)*d);cam.lookAt(tg)}
 function cur(){const v=cam.position.clone().sub(ctl.target);const d=v.length();return{a:Math.atan2(v.x,v.z),e:Math.asin(v.y/d),d,t:ctl.target.clone()}}
 function go(a,e,d,tg,ms){const f=cur();tween={f,to:{a,e,d,t:tg.clone()},t0:performance.now(),ms:reduce?1:ms};ctl.enabled=false}
 function resize(){const r=host.getBoundingClientRect();if(r.width<10||r.height<10)return false;if(r.width===w&&r.height===h)return true;w=r.width;h=r.height;R.setSize(w,h,false);host.classList.toggle('narrow',w<560);cam.aspect=w/h;cam.updateProjectionMatrix();
  az=cam.aspect<1.1?-Math.PI/2:0;ctl.minAzimuthAngle=az-.85;ctl.maxAzimuthAngle=az+.85;
  if(!started){started=true;camAt(az,1.5,fitD(1.5)*1.15,tgt);ctl.target.copy(tgt);ctl.update();go(az,el,fitD(el),tgt,1800)}else{camAt(az,cur().e,fitD(cur().e),ctl.target);ctl.update()}return true}
 new ResizeObserver(()=>{resize()}).observe(host);
 let vis=true;new IntersectionObserver(es=>{vis=es[0].isIntersecting}).observe(host);
 // picking
 const ray=new THREE.Raycaster(),mv=new THREE.Vector2();let down=null;
 function hit(e){const r=R.domElement.getBoundingClientRect();mv.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);ray.setFromCamera(mv,cam);const o=ray.intersectObjects(pick,true)[0];return o?o.object.userData.id:0}
 R.domElement.addEventListener('pointerdown',e=>{down=[e.clientX,e.clientY]});
 R.domElement.addEventListener('pointerup',e=>{if(down&&Math.hypot(e.clientX-down[0],e.clientY-down[1])<6){const id=hit(e);if(id)onPick(id)}down=null});
 R.domElement.addEventListener('pointermove',e=>{if(e.buttons)return;const id=hit(e);hover=id&&!TB[id].dis?id:0;R.domElement.style.cursor=hover?'pointer':'grab'});
 R.domElement.addEventListener('pointerleave',()=>{hover=0});
 const v3=new THREE.Vector3(),ease=k=>k<.5?4*k*k*k:1-Math.pow(-2*k+2,3)/2;
 function frame(now){requestAnimationFrame(frame);if(!vis||document.hidden||!w)return;const s=now/1000;
  if(tween){let k=Math.min(1,(now-tween.t0)/tween.ms);const q=ease(k),f=tween.f,o=tween.to;const tg=f.t.clone().lerp(o.t,q);camAt(f.a+(o.a-f.a)*q,f.e+(o.e-f.e)*q,f.d+(o.d-f.d)*q,tg);ctl.target.copy(tg);if(k>=1){tween=null;ctl.enabled=true}}
  ctl.update();
  for(const id in TB){const b=TB[id],st=b.st,pulse=reduce?.5:(Math.sin(s*2.6+b.t.id)+1)/2;
   b.tl=(st==='sel'?.55:0)+(+id===hover?.25:0);b.ly+=(b.tl-b.ly)*.12;b.lift.position.y=b.ly;
   b.op+=(b.top-b.op)*.1;for(const k in b.mats)b.mats[k].opacity=b.op;
   const rb=st==='unfit'||st==='idle'?.25:st==='taken'?.45:.9;b.ring.material.opacity=(st==='held'||st==='sel'?.55+.45*pulse:rb)*b.op;
   b.ring.scale.setScalar(st==='sel'?1+.03*pulse:1);
   b.aura.material.opacity=({sel:.55,held:.38+.2*pulse,occ:.32,late:.45,clean:.25,avail:.18,free:.16}[st]||0)*b.op;
   b.dome.material.opacity=st==='held'?.05+.07*pulse:0;b.domeEdge.material.opacity=st==='held'?.5:0;b.dome.visible=st==='held';
   b.sp.visible=st==='clean';if(!reduce)b.sp.rotation.y=s*1.4;
   const lit=st==='occ'||st==='held'||st==='sel'||st==='late';b.flame.visible=lit;b.glow.material.opacity=lit?.5+.15*Math.sin(s*9+b.t.id*3):0;if(!reduce)b.flame.scale.y=1+.18*Math.sin(s*11+b.t.id);
   b.figs.forEach((f,i)=>{const on=st==='occ'&&i<b.party;f.f.visible=on||f.m.opacity>.02;f.m.opacity+=((on?1:0)-f.m.opacity)*.08});
   v3.set(b.g.position.x,6.4+b.ly,b.g.position.z).project(cam);b.lbl.style.transform=`translate(${((v3.x+1)/2*w).toFixed(1)}px,${((1-v3.y)/2*h).toFixed(1)}px) translate(-50%,-100%)`}
  R.render(sc,cam)}
 requestAnimationFrame(frame);
 api.ok=true;
 api.set=infos=>{for(const t of tables){const b=TB[t.id],i=infos[t.id];b.st=i.st;b.party=i.party||0;b.dis=!!i.dis;b.top=i.st==='unfit'?.3:i.st==='idle'?.55:1;
  const c=COL[i.st]||0x6F8C6B;b.ring.material.color.setHex(c);b.aura.material.color.setHex(c);b.mats.cloth.color.setHex(i.st==='taken'?0xE4DCD1:0xFBF8F2);
  b.lbl.className='l3 '+i.st+(i.isnew?' isnew':'');b.lbl.querySelector('small').textContent=i.sub||'';b.lbl.setAttribute('aria-label',`${t.n}, ${t.seats} seats, ${t.zone}. ${i.aria||''}`);b.lbl.setAttribute('aria-disabled',i.dis?'true':'false')}};
 api.focus=id=>{if(!started)return;const b=TB[id];if(!b)return;const c=cur();go(c.a,c.e,fitD(c.e)*.97,new THREE.Vector3(b.g.position.x*.25,0,b.g.position.z*.25+2),900)};
 api.view=m=>{if(!started)return;const e=m==='top'?1.5:el;go(az,e,fitD(e),new THREE.Vector3(0,0,m==='top'?0:2),900)};
 return api}
