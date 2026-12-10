import { useEffect,useRef,type RefObject } from 'react'

type Pt=[number,number]
const mix=(a:number,b:number,t:number)=>a+(b-a)*t
const smooth=(n:number)=>{const t=Math.max(0,Math.min(1,n));return t*t*(3-2*t)}
const targets:Pt[]=[[130,160],[390,105],[430,230],[200,340],[360,405],[105,465]]
const places=['Reception','Nurse station','Emergency alerts','Patient queue','Consultation','Operations']
function ribbon(t:number,lane:number,p:number):Pt{
 const angle=lane*Math.PI/3+t*1.4+p*.3,r=20+290*t*t
 const x=265+Math.cos(angle)*r,y=235+Math.sin(angle)*r+42*Math.sin(t*3)
 const record:Pt=[80+t*365,110+lane*49+Math.sin(2*Math.PI*t+lane)*13]
 const branch:Pt=[70+t*370,245+Math.sin(t*Math.PI*.83)*(lane-2.5)*58]
 const node=targets[lane], end:Pt=[mix(262,node[0],t),mix(270,node[1],t)]
 const a=smooth(p-2),b=smooth(p-3),c=smooth(p-4)
 return [mix(mix(mix(x,record[0],a),branch[0],b),end[0],c),mix(mix(mix(y,record[1],a),branch[1],b),end[1],c)]
}
export default function CareAtlas({timeline,reduced}:{timeline:RefObject<number>;reduced:boolean}){
 const ref=useRef<HTMLCanvasElement>(null)
 useEffect(()=>{
 const canvas=ref.current;if(!canvas)return
 const ctx=canvas.getContext('2d');if(!ctx)return
 let frame=0,last=0
 function draw(now:number){
  frame=0;if(!canvas||!ctx||document.hidden)return
  const p=timeline.current
  if(p<1.15)return
  if(!reduced&&now-last<32){frame=requestAnimationFrame(draw);return}
  last=now
  const w=canvas.width,h=canvas.height,scale=Math.min(w/550,h/560)
  ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,w,h);ctx.translate(w/2-270*scale,h/2-270*scale);ctx.scale(scale,scale)
  const dark=p<2.55,ink=dark?'#eed4c9':'#295f58',flow=dark?'#ffc4a6':'#0b776b'
  const time=reduced?0:now*.00010
  if(p<3){ctx.strokeStyle=dark?'#f4a4a5':'#637e72';ctx.lineWidth=.8
   for(let j=0;j<36;j++){const depth=((j/36+time*.09)%1);const radius=15+365*depth**2
    ctx.globalAlpha=(1-smooth(p-2))*(.14+.48*depth);ctx.beginPath()
    for(let i=0;i<=96;i++){const a=i/96*Math.PI*2;const r=radius*(1+.052*Math.sin(5*a+depth*9));const x=265+r*Math.cos(a),y=235+42*Math.sin(depth*3)+r*.85*Math.sin(a);if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y)}
    ctx.stroke()
   }
  }
  const map=smooth(p-4)
  for(let lane=0;lane<6;lane++){
   ctx.lineWidth=1.25;ctx.globalAlpha=.72;ctx.strokeStyle=ink;ctx.beginPath()
   for(let j=0;j<=60;j++){const [x,y]=ribbon(j/60,lane,p);if(!j)ctx.moveTo(x,y);else ctx.lineTo(x,y)}ctx.stroke()
   for(let k=0;k<4;k++){const [x,y]=ribbon((time+k/4+lane*.16)%1,lane,p);ctx.fillStyle=flow;ctx.globalAlpha=.8;ctx.beginPath();ctx.arc(x,y,k===0?3.5:2,0,Math.PI*2);ctx.fill()}
   if(map>0){
    const [x,y]=targets[lane];ctx.globalAlpha=map
    // Extruded rooms align with the same endpoints as the incoming patient paths.
    for(const [dy,color] of [[10,'#92ada1'],[0,'#dde7d9']] as const){ctx.beginPath();ctx.moveTo(x-34,y+dy);ctx.lineTo(x,y-18+dy);ctx.lineTo(x+34,y+dy);ctx.lineTo(x,y+18+dy);ctx.closePath();ctx.fillStyle=color;ctx.fill();ctx.strokeStyle='#668b7b';ctx.stroke()}
    ctx.fillStyle='#233f38';ctx.textAlign='center';ctx.font='13px system-ui';ctx.fillText(places[lane],x,y+48)
   }
  }
  if(p>=2.65&&p<4.85){const labels=p<3.7?['Complaint','Language','Symptoms','Negation','History','Vitals']:['Safety rules','Emergency alert','Nurse review','Model scores','Department','Manual review']
   ctx.globalAlpha=smooth((p-2.65)*3)*(1-smooth((p-4.5)*3));ctx.font='13px monospace';ctx.textAlign='left';ctx.fillStyle='#234a41'
   labels.forEach((label,i)=>{const [x,y]=ribbon(.12,i,p);ctx.fillText(label,x,y-8)})
  }
  ctx.globalAlpha=1
  if(!reduced&&p<6.4)frame=requestAnimationFrame(draw)
 }
 const wake=()=>{if(!frame)frame=requestAnimationFrame(draw)}
 const resize=new ResizeObserver(()=>{const dpr=Math.min(devicePixelRatio,1.5);canvas.width=canvas.clientWidth*dpr;canvas.height=canvas.clientHeight*dpr;wake()})
 resize.observe(canvas);window.addEventListener('scroll',wake,{passive:true});document.addEventListener('visibilitychange',wake);wake()
 return ()=>{cancelAnimationFrame(frame);resize.disconnect();window.removeEventListener('scroll',wake);document.removeEventListener('visibilitychange',wake)}
 },[timeline,reduced])
 return <canvas className="care-atlas" aria-hidden="true" ref={ref}/>
}