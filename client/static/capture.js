const token=location.pathname.split('/').pop();
const $=id=>document.getElementById(id);
let imageData=null,stream=null;
const esc=v=>String(v??'').replace(/[&<>"]/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[x]));
async function info(){
 try{const r=await fetch('/api/capture/'+token);const d=await r.json();
  $('session-info').textContent=r.ok?`${d.course} · ${d.title} · ${d.date} · link valid ${Math.ceil(d.expires_in/60)} min`:(d.error||'Link expired');
 }catch{$('session-info').textContent='Could not reach the laptop. Check same Wi-Fi.';}
}
function setImage(data){imageData=data;const p=$('preview');p.src=data;p.hidden=false;$('send-btn').disabled=false;$('result').textContent='Photo ready. Tap Send.';}
function downscale(img){
 const scale=Math.min(1,1920/Math.max(img.naturalWidth,img.naturalHeight));
 const c=document.createElement('canvas');c.width=Math.round(img.naturalWidth*scale);c.height=Math.round(img.naturalHeight*scale);
 c.getContext('2d').drawImage(img,0,0,c.width,c.height);return c.toDataURL('image/jpeg',0.88);
}
$('photo')?.addEventListener('change',async e=>{
 const file=e.target.files[0];if(!file)return;
 if(file.size>16000000){$('result').textContent='Photo too large. Try again.';return;}
 const url=URL.createObjectURL(file);const img=new Image();img.src=url;await img.decode();setImage(downscale(img));URL.revokeObjectURL(url);
});
$('live-btn')?.addEventListener('click',async()=>{
 try{
  if(!navigator.mediaDevices?.getUserMedia)throw new Error('Live camera needs HTTPS or localhost. Use Take class photo instead.');
  stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:'environment',width:{ideal:1920},height:{ideal:1080}},audio:false});
  const v=$('live');v.srcObject=stream;v.hidden=false;await v.play();$('snap-btn').hidden=false;
 }catch(e){$('result').textContent=e.message;}
});
$('snap-btn')?.addEventListener('click',()=>{
 const v=$('live');if(!v.videoWidth)return;
 const c=document.createElement('canvas');const s=Math.min(1,1920/v.videoWidth);
 c.width=Math.round(v.videoWidth*s);c.height=Math.round(v.videoHeight*s);
 c.getContext('2d').drawImage(v,0,0,c.width,c.height);setImage(c.toDataURL('image/jpeg',0.88));
});
$('send-btn')?.addEventListener('click',async()=>{
 if(!imageData)return;const b=$('send-btn');b.disabled=true;$('result').textContent='Checking faces…';
 try{
  const r=await fetch('/api/capture/'+token+'/class-photo',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({image:imageData})});
  const d=await r.json();if(!r.ok)throw new Error(d.error||'Failed');
  $('result').innerHTML=`<p><strong>${d.marked} students marked present.</strong> ${d.results.length} faces detected.</p>`+
   d.results.map(x=>`<p>Face ${x.face}: ${esc(x.name||'Unidentified')} — ${esc(x.reason)}</p>`).join('')+
   '<p>Teacher can correct attendance on the laptop.</p>';
 }catch(e){$('result').textContent=e.message;}
 finally{b.disabled=false;}
});
window.addEventListener('pagehide',()=>stream?.getTracks().forEach(t=>t.stop()));
if($('session-info'))info();
