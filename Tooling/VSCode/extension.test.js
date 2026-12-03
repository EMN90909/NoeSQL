'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {EventEmitter} = require('node:events');
const {Framer,frame,Client} = require('./extension.js');

test('split Unicode frame at every byte',()=>{
  const msg={id:9,result:'é😀'};
  const bytes=frame(msg);
  for(let i=0;i<=bytes.length;i++){
    const got=[]; const f=new Framer(x=>got.push(x));
    f.push(bytes.subarray(0,i));f.push(bytes.subarray(i));
    assert.deepEqual(got,[{jsonrpc:'2.0',...msg}]);
  }
});
test('coalesced frames',()=>{
  const got=[];const f=new Framer(x=>got.push(x));
  f.push(Buffer.concat([frame({id:1,result:1}),frame({id:2,result:2})]));
  assert.deepEqual(got.map(x=>x.id),[1,2]);
});
test('invalid or duplicate header rejected',()=>{
  for(const h of ['Content-Length: -1','Content-Length: 999999','Content-Length: 0','Content-Length: 1\r\nContent-Length: 2']){
    assert.throws(()=>new Framer(()=>{}).push(Buffer.from(h+'\r\n\r\n')));
  }
});
test('outbound body limit',()=>{
  assert.throws(()=>frame({method:'big',params:'x'.repeat(8192)}));
});
function mock(){
  const proc=new EventEmitter();
  proc.stdout=new EventEmitter();
  proc.stdin=new EventEmitter();
  proc.sent=[];
  proc.stdin.write=b=>proc.sent.push(b);
  proc.stdin.end=()=>{};
  proc.kill=()=>{};
  return proc;
}
test('out of order replies correlate by request id',async()=>{
  const proc=mock(), c=new Client(proc);
  const a=c.request('a'),b=c.request('b');
  proc.stdout.emit('data',frame({id:2,result:'B'}));
  proc.stdout.emit('data',frame({id:1,result:'A'}));
  assert.deepEqual(await Promise.all([a,b]),['A','B']);
  assert.equal(c.pending.size,0);
});
test('protocol errors reject pending request',async()=>{
  const proc=mock(),c=new Client(proc);
  const p=c.request('bad');
  proc.stdout.emit('data',frame({id:1,error:{code:-32602,message:'invalid'}}));
  await assert.rejects(p,/invalid/);
  assert.equal(c.pending.size,0);
});
test('notifications are dispatched',()=>{
  const proc=mock(),c=new Client(proc);let got;
  c.on('notification',m=>got=m);
  proc.stdout.emit('data',frame({method:'textDocument/publishDiagnostics',params:{diagnostics:[]}}));
  assert.equal(got.method,'textDocument/publishDiagnostics');
});
test('exit rejects pending requests',async()=>{
  const proc=mock(),c=new Client(proc),p=c.request('pending');
  proc.emit('exit',1);
  await assert.rejects(p,/exited/);
  assert.equal(c.pending.size,0);
});
