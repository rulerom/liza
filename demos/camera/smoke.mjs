// Run from the private demo directory. Pin only this demo's certificate.
import {spawn} from 'node:child_process';
import {X509Certificate, createHash} from 'node:crypto';
import {mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {once} from 'node:events';

const cert=new X509Certificate(readFileSync('fullchain.pem'));
const pin=createHash('sha256').update(cert.publicKey.export({format:'der',type:'spki'})).digest('base64');
const profile=mkdtempSync(join(tmpdir(),'liza-chrome-'));
const chrome=spawn(process.env.CHROME || 'chromium', [
  '--headless','--no-first-run','--no-proxy-server','--user-data-dir='+profile,
  '--remote-debugging-pipe','--ignore-certificate-errors-spki-list='+pin
], {stdio:['ignore','ignore','inherit','pipe','pipe']});
const exited=once(chrome,'exit');
let id=0, buf='';
const pending=new Map();
chrome.stdio[4].setEncoding('utf8').on('data',data=>{
  buf+=data;
  for(let n; (n=buf.indexOf('\0'))>=0;){
    const msg=JSON.parse(buf.slice(0,n));
    buf=buf.slice(n+1);
    const task=pending.get(msg.id);
    if(!task) continue;
    pending.delete(msg.id);
    if(msg.error) task.reject(Error(msg.error.message));
    else task.resolve(msg.result);
  }
});
function call(method,params={},sessionId){
  return new Promise((resolve,reject)=>{
    pending.set(++id,{resolve,reject});
    chrome.stdio[3].write(JSON.stringify({id,method,params,sessionId})+'\0');
  });
}
async function tab(){
  const {targetId}=await call('Target.createTarget',{url:'about:blank'});
  const {sessionId}=await call('Target.attachToTarget',{targetId,flatten:true});
  async function run(expression){
    const result=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true},sessionId);
    if(result.exceptionDetails) throw Error(result.exceptionDetails.text);
    return result.result.value;
  }
  await call('Page.navigate',{url:'https://localhost:18443/'},sessionId);
  for(let i=0;i<30;i++){
    await delay(200);
    if(await run('!!document.querySelector("button")')) break;
  }
  return {
    run,
    click:()=>run('document.querySelector("button").click()'),
    stats:()=>run("fetch('/stats').then(r=>r.json())"),
    frames:()=>run('document.querySelector("video").getVideoPlaybackQuality().totalVideoFrames'),
    status:()=>run('document.querySelector("output").textContent')
  };
}
async function progress(viewer){
  const first=await viewer.frames();
  for(let i=0;i<24;i++){
    await delay(800);
    const frames=await viewer.frames();
    if(frames>=first+15){
      console.log(await viewer.status(),first,frames,await viewer.stats());
      return;
    }
  }
  throw Error('Playback failed: '+await viewer.status());
}
async function exercise(){
  const a=await tab();
  const baseline=await a.stats();
  console.log('Initial',baseline);
  await a.click();
  await progress(a);
  const b=await tab();
  await b.click();
  await Promise.all([progress(a),progress(b)]);
  const both=await a.stats();
  if(both.active<2 || both.active>both.limit) throw Error('Unexpected viewer count');
  if(both.limit===2){
    const c=await tab();
    await c.click();
    await delay(1000);
    if(!(await c.status()).includes('лимит')) throw Error('Missing admission limit');
    console.log('Third viewer rejected');
  }
  await b.click();
  await delay(1000);
  await progress(a);
  if((await a.stats()).active!==both.active-1) throw Error('Slot not released');
  await b.click();
  await progress(b);
  await a.click();
  await b.click();
  await delay(1000);
  console.log('Final',await a.stats());
}
let timer;
try{
  await Promise.race([
    exercise(),
    new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Timeout')),90000)}),
    exited.then(()=>{throw Error('Chrome exited')})
  ]);
} finally {
  clearTimeout(timer);
  chrome.kill();
  await exited.catch(()=>{});
  rmSync(profile,{recursive:true,force:true,maxRetries:3});
}
