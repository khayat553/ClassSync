let csrf='';
export async function api(path,method='GET',data,timeoutMs=30000){
 const controller=new AbortController();
 const timer=setTimeout(()=>controller.abort(),timeoutMs);
 try{
  const response=await fetch('/api'+path,{method,headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:data===undefined?undefined:JSON.stringify(data),signal:controller.signal});
  const result=await response.json();if(result.csrf)csrf=result.csrf;
  if(!response.ok)throw new Error(result.error||'Request failed');return result;
 }catch(e){
  if(e.name==='AbortError')throw new Error('The request timed out after '+Math.round(timeoutMs/1000)+' seconds. Grading runs in the background, so your submission is safe — reopen the assessment to check its status.');
  throw e;
 }finally{clearTimeout(timer);}
}
export function esc(value){return String(value??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));}
export function notify(message){const box=document.querySelector('#toast');box.textContent=message;box.classList.add('visible');setTimeout(()=>box.classList.remove('visible'),6000);}
export function on(id,event,fn){document.getElementById(id)?.addEventListener(event,async e=>{try{await fn(e);}catch(error){notify(error.message);}});}
export function fields(form){return Object.fromEntries(new FormData(form));}
