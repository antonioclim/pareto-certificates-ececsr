// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Antonio Clim

/* Offline tests for the supplied standalone page. Node.js, no npm dependencies.
   Minimal element stubs exercise handlers. Browser rendering and native event
   dispatch are outside this test. All capacities are fixed by the example.
*/
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const strict=require('node:assert/strict');
const html=fs.readFileSync(path.join(__dirname,'price_explorer.html'),'utf8');
const digest=crypto.createHash('sha256').update(html).digest('hex');
strict.equal(digest,'4bfeb381442f4311765d0f49e4330d3a8882bdae2a9bf5ce6b404b44e61b5182','The page has changed');
const ids=Object.create(null);
function element(){
  return {
    children:[],attributes:{},hidden:false,value:'',textContent:'',innerHTML:'',
    setAttribute(k,v){this.attributes[k]=String(v);},
    focus(){this.focused=true;},
    appendChild(child){this.children.push(child);}
  };
}
const [head,script]=html.split('<script>');
for(const [,id] of head.matchAll(/ id="([^"]+)"/g)){
  if(ids[id]) throw Error('Duplicate id '+id);
  ids[id]=element();
}
const document={
  createElement:()=>element(),
  getElementById(id){if(!ids[id])throw Error('Missing id '+id);return ids[id];}
};
const data=head.match(/<option value="([A-Z]+)" selected>/);
ids.dataset.value=data[1];
const source=script.split('</script>')[0];
const {calculate,parseCap,profiles}=new Function('document',source+
  '\nreturn {calculate,parseCap,profiles}')(document);
const table={A:[1000000,5],B:[1600000,1],D:[1400000,4],E:[1100000,6],F:[900000,5],G:[1500000,3]};
const catalogues=['ABDE','ABDEF','ABDEG'];
const expected=[
  [[1600000,1725000]],
  [[1600000,1762500]],
  [[1500000,1575000],[1675000,1725000]]
];
catalogues.forEach((s,i)=>strict.deepEqual(profiles[s].intervals,expected[i]));
function event(key,props={}){
  return {key,...props,preventDefault(){this.prevented=true;}};
}
function submit(value){
  ids.amount.value=value;ids.amount.oninput();
  strict.ok(ids.results.hidden);
  const e=event('Enter');ids.controls.onsubmit(e);strict.ok(e.prevented);
}
function display(cap,tick,status){
  strict.equal(ids.results.hidden,false);
  strict.equal(ids.amount.value,(cap/100).toFixed(2));
  strict.equal(ids.slider.value,String(cap));
  strict.equal(ids.amount.attributes['aria-invalid'],'false');
  strict.equal(ids.error.textContent,'');
  strict.equal(ids.tick.textContent,tick);
  strict.equal(ids.status.textContent,status);
  strict.equal((ids.rows.innerHTML.match(/<tr /g)||[]).length,ids.dataset.value.length);
  const selected=ids.chart.innerHTML.match(/<circle id="selected-point" [^>]+fill="([^"]+)"/);
  strict.equal(selected[1]==='white',status==='Infimum unattained');
  strict.ok(ids.heading.textContent.includes(ids.slider.attributes['aria-valuetext']));
  strict.equal(ids.jump.children.filter(b=>b.attributes['aria-pressed']==='true').length,
    Number(ids.jump.children.some(b=>Number(b.value)===cap)));
}
const closed='Minimum attained', open='Infimum unattained';
strict.equal(ids.dataset.value,'ABDEG');
display(1650000,'€750.00',closed);
strict.ok(ids.witness.textContent.includes('€2,500.00'));
strict.ok(ids.witness.textContent.includes('€23,250.00'));

const reject=['',' ','14000.','15000,','16749.999','13999.99','19000.01','19001',
  '14000.000','1.65e4','15 000','16,500','16,500.00','16.500,00','1650','+16500',
  '014000','NaN','Infinity','-16500','17000e0','17000€','17000..1','16600-','<script>'];
for(const raw of reject){
  strict.equal(parseCap(raw),null);
  const previous=ids.slider.value;
  submit(raw);
  strict.ok(ids.results.hidden && ids.error.textContent.length);
  strict.equal(ids.amount.value,raw);
  strict.equal(ids.slider.value,previous);
  strict.equal(ids.amount.attributes['aria-invalid'],'true');
  ids.dataset.onchange();
  strict.ok(ids.results.hidden);
  const e=event('Escape');ids.amount.onkeydown(e);strict.ok(e.prevented);
  display(1650000,'€750.00',closed);
}
const accept=[['14000',1400000],[' 15000.0 ',1500000],['19000.00',1900000],
  ['16749.99',1674999],['16750,0',1675000],['16750.1',1675010],['16750,01',1675001]];
for(const [raw,cap] of accept){
  strict.equal(parseCap(raw),cap);
  submit(raw);
  strict.equal(ids.slider.value,String(cap));
}
submit('16749.99');display(1674999,'€750.00',closed);
let keys=0;
function move(key,target){
  const e=event(key);
  ids.slider.onkeydown(e);keys++;
  strict.ok(e.prevented);
  strict.equal(Number(ids.slider.value),target);
  strict.equal(ids.amount.value,(target/100).toFixed(2));
}
move('ArrowRight',1675000);
display(1675000,'€750.01',open);
strict.ok(ids.reason.textContent.includes('bid B')&&ids.reason.textContent.includes('bid A'));
strict.ok(ids.witness.textContent.includes('€23,249.99'));
strict.ok(ids.rows.innerHTML.includes('Above cap'));
move('ArrowUp',1675001);display(1675001,'€750.02',open);
move('ArrowDown',1675000);move('ArrowLeft',1674999);
move('PageUp',1684999);move('PageDown',1674999);
move('Home',1400000);move('ArrowDown',1400000);
move('End',1900000);move('ArrowUp',1900000);
for(const e of [event('Tab'),event('End',{shiftKey:true}),event('Home',{ctrlKey:true})]){
  ids.slider.onkeydown(e);strict.equal(e.prevented,undefined);
}
let presetChecks=0;
for(const s of catalogues){
  ids.dataset.value=s;ids.dataset.onchange();
  for(const button of ids.jump.children){
    button.onclick();presetChecks++;
    strict.equal(ids.slider.value,button.value);
    strict.equal(button.attributes['aria-pressed'],'true');
    strict.equal(ids.jump.children.filter(v=>v.attributes['aria-pressed']==='true').length,1);
  }
  ids.slider.value='1675000';ids.slider.oninput();
  display(1675000,'€750.01',open);
  ids.amount.value='17250';ids.amount.onchange();
  display(1725000, s==='ABDEF'?'€1,250.01':'€1,250.00',s==='ABDEF'?open:closed);
}
strict.equal(presetChecks,27);
strict.throws(()=>calculate('ABDEFG',1650000));
strict.throws(()=>calculate('ABDE',1650000.1));

// Independent feasibility check for D. Radius b/2 cents may be a half-cent.
// Intersect the interval restrictions on the continuous daily rate by integer
// cross-products. An open cap check is the limit immediately to the right.
// The fixed-list comparison applies the cap before adjustment.
function feasible(rows,c,b,rule){
  if(b<0)return false;
  let ln=0,ld=1,hn=1,hd=0;
  for(const [p,d] of rows){
    if(rule===0 ? p>c : rule===1 ? 2*p+b>2*c : 2*p+b>=2*c) continue;
    if(d===4){
      if(p+b<1400000)return false;
    }else if(d>4){
      const num=1400000-p-b,den=d-4;
      if(num*ld>ln*den){ln=num;ld=den;}
    }else{
      const num=p+b-1400000,den=4-d;
      if(!hd||num*hd<hn*den){hn=num;hd=den;}
    }
  }
  return !hd||ln*hd<=hn*ld;
}

let count=0;
const unavailable={};
for(const set of catalogues){
  const rivals=Array.from(set).filter(j=>j!=='D').map(j=>table[j]);
  let missed=0;
  for(let c=1400000;c<=1900000;c++){
    const z=calculate(set,c), open=Boolean(z.blocking);
    count++;missed+=Number(open);
    const r=2*z.r, tick=2*z.increment, fixed=2*z.fixed;
    if(!feasible(rivals,c,tick,1)||feasible(rivals,c,tick-2,1))
      throw Error('Grid '+set+' '+c);
    if(feasible(rivals,c,r,1)===open||!feasible(rivals,c,r,2)||feasible(rivals,c,r-1,1))
      throw Error('Continuous '+set+' '+c);
    if(!feasible(rivals,c,fixed,0)||feasible(rivals,c,fixed-1,0))
      throw Error('Fixed '+set+' '+c);
    const cost=1400000-z.increment+4*z.rate;
    if(cost!==z.costD||z.rate<0||!Number.isSafeInteger(z.rate))throw Error('Cost');
    for(const [p,d] of rivals){
      if(p+z.increment<=c&&p+z.increment+d*z.rate<cost)throw Error('Price witness');
    }
    if(z.rows.length!==set.length)throw Error('Rows');
    for(const row of z.rows){
      const [p,d]=table[row.j], q=p+(row.j==='D'?-z.increment:z.increment);
      if(p!==row.p || d!==row.d || q!==row.adjusted || row.cost!==(q>c?null:q+d*z.rate))
        throw Error('Readout');
    }
  }
  unavailable[set]=missed;
}
strict.deepEqual(unavailable,{ABDE:125000,ABDEF:162500,ABDEG:125000});
strict.equal(count,1500003);
console.log(JSON.stringify({sha256:digest,environment:process.version,
  mode:'Node.js with minimal DOM stubs. Native keyboard dispatch and layout untested.',
  cent_cases:count,unattained_by_profile:unavailable,presetChecks,keyboard_moves:keys,
  invalid_inputs:reject.length,valid_inputs:accept.length,verdict:'PASS'},null,2));
