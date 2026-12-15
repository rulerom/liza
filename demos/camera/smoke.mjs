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
async function watch(){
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
  await run('document.querySelector("button").click()');
  let first;
  for(let i=0;i<21;i++){
    await delay(1000);
    const [status,width,frames]=await run('[document.querySelector("output").textContent,document.querySelector("video").videoWidth,document.querySelector("video").getVideoPlaybackQuality().totalVideoFrames]');
    console.log(status,width,frames);
    if(width && frames>0) first??=frames;
    if(width && frames>=first+15){
      const codes=await run(`(async()=>{
        const page=await fetch('/',{cache:'no-store',signal:AbortSignal.timeout(2500)});
        const offer=await fetch('/offer',{headers:{'X-Liza-Viewer':'1'},signal:AbortSignal.timeout(2500)});
        return [page.status,offer.status];
      })()`);
      console.log('Concurrent GET / and /offer',codes);
      if(codes?.[0]!==200 || codes?.[1]!==409) throw Error('Active session blocked HTTPS');
      await delay(500);
      if(await run('document.querySelector("video").getVideoPlaybackQuality().totalVideoFrames')<=frames)
        throw Error('Video stalled during concurrent requests');
      await run('document.querySelector("button").click()');
      await delay(500);
      await call('Target.closeTarget',{targetId});
      return;
    }
  }
  throw Error('Video did not progress');
}
let timer;
try{
  await Promise.race([
    (async()=>{await watch();await delay(1500);await watch()})(),
    new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Timeout')),60000)}),
    exited.then(()=>{throw Error('Chrome exited')})
  ]);
} finally {
  clearTimeout(timer);
  chrome.kill();
  await exited.catch(()=>{});
  rmSync(profile,{recursive:true,force:true,maxRetries:3});
}
