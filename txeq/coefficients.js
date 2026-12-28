// Generate the firmware cascade with the exact same C implementation as the panel.
const fs=require('node:fs'), assert=require('node:assert/strict');
const profile=JSON.parse(fs.readFileSync(process.argv[2],'utf8').replace(/^\uFEFF/,''));
const noop=()=>{};
const e=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(__dirname+'/txeq.wasm')),
 {env:{pow:Math.pow,cos:Math.cos,sin:Math.sin,log:Math.log,rect:noop,dot:noop,line:noop,label:noop}}).exports;
assert.equal(profile.format,'IC705-TXEQ-1');
assert.equal(profile.hz.length,5);
assert.equal(profile.gainDb.length,5);
assert.equal(profile.qTenths.length,5);
const fsHz=Number(process.argv[3]);
assert.equal(e.configure(fsHz),1);
for(let i=0;i<5;i++){
 const db=profile.gainDb[i],q=profile.qTenths[i];
 assert(Number.isInteger(db*2)&&Math.abs(db)<=18);
 assert(Number.isInteger(q)&&q>=0&&q<=100);
 assert(Number.isInteger(profile.hz[i])&&profile.hz[i]>=40&&profile.hz[i]<=6000&&2*profile.hz[i]<fsHz);
 e.set_frequency(i,profile.hz[i]);
 e.edit(i,db*2,q);
}
const packed=Array.from(new Float32Array(e.memory.buffer,e.export_cascade(),21));
const expected=profile.hz.map(f=>e.response(f,-1));
console.log(JSON.stringify({fsHz,profile,packed,expected}));
