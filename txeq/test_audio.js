const assert=require('node:assert/strict'),fs=require('node:fs');
const noop=()=>{};
const e=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(__dirname+'/txeq.wasm')),
 {env:{sin:Math.sin,cos:Math.cos,log:Math.log,pow:Math.pow,line:noop,rect:noop,dot:noop,label:noop}}).exports;
assert.equal(e.configure(10000),0);
let worst=0,packedError=0,cases=0;
for(const rate of [12000,16000,48000]){
 assert.equal(e.configure(rate),1);
 for(let i=0;i<5;i++){
  e.reset_eq();
  for(let db=-5;db<=5;db++)for(let dial=0;dial<=100;dial++){
   e.edit(i,db,dial);
   assert(Math.abs(e.response(e.frequency(i),-1)-db)<1e-6);
   cases++;
  }
  e.edit(i,5,0);let wide=e.response(.8*e.frequency(i),-1);
  e.edit(i,5,100);assert(wide>e.response(.8*e.frequency(i),-1));
 }
 for(let q of [0,10,100]){
  for(let i=0;i<5;i++)e.edit(i,i%2? -5:5,q);
  const b=new Float32Array(e.memory.buffer,e.export_cascade(),21);
  const z=new Float64Array(10);
  const freqs=[50,70,160,320,1000,2400,5000,5500];
  const bins=freqs.map(f=>[0,0,0,0]);
  for(let n=0;n<rate;n++){
   let y=e.tx_sample(n===0?1:0),v=n===0?b[0]:0;
   for(let i=0;i<5;i++){
    let k=4*i+1,j=2*i;
    const a=v+b[k]*z[j]+b[k+1]*z[j+1];
    v=a+b[k+2]*z[j]+b[k+3]*z[j+1];
    z[j]=z[j+1];z[j+1]=a;
   }
   freqs.forEach((f,i)=>{let a=2*Math.PI*f*n/rate,c=Math.cos(a),s=Math.sin(a);
    bins[i][0]+=y*c;bins[i][1]+=y*s;bins[i][2]+=v*c;bins[i][3]+=v*s});
  }
  freqs.forEach((f,i)=>{let [a,b,c,d]=bins[i],db=e.response(f,-1);
    worst=Math.max(worst,Math.abs(db-20*Math.log10(Math.hypot(a,b))));
    packedError=Math.max(packedError,Math.abs(db-20*Math.log10(Math.hypot(c,d))))});
 }
 e.bypass(1);assert.equal(e.tx_sample(.23),.23);e.bypass(0);
}
console.log({cases,worst,packedError});
assert(worst<.001 && packedError<.1);

for(const rate of [12000,16000,48000]){
 e.configure(rate);
 for(const f of [40,100,750,3100,5500,6000].filter(f=>2*f<rate)){
  e.reset_eq();e.set_frequency(2,f);e.edit(2,4,17);
  assert.equal(e.frequency(2),f);
  assert(Math.abs(e.response(f,-1)-4)<1e-5);
 }
}
e.set_frequency(0,-1);assert.equal(e.frequency(0),40);
e.set_frequency(4,99999);assert.equal(e.frequency(4),6000);
e.reset_eq();assert.deepEqual([0,1,2,3,4].map(i=>e.frequency(i)),[70,160,320,2400,5000]);
console.log('Adjustable frequencies, limits and defaults passed');
