'use strict';
// Editor-only bridge. No external npm dependencies; never used by the engine.
const {spawn} = require('node:child_process');
const {EventEmitter} = require('node:events');
class Framer {
  constructor(emit) { this.buf=Buffer.alloc(0); this.emit=emit; }
  push(chunk) {
    this.buf=Buffer.concat([this.buf,chunk]);
    for (;;) {
      const at=this.buf.indexOf('\r\n\r\n');
      if(at<0) { if(this.buf.length>256) throw Error('LSP header limit'); return; }
      if(at>256) throw Error('LSP header limit');
      const h=this.buf.subarray(0,at).toString('ascii');
      const m=/^Content-Length: ([0-9]+)$/i.exec(h);
      if(!m) throw Error('Invalid LSP header');
      const n=Number(m[1]);
      if(!Number.isSafeInteger(n)||n<=0||n>65536) throw Error('LSP frame limit');
      if(this.buf.length<at+4+n) return;
      const body=JSON.parse(this.buf.subarray(at+4,at+4+n).toString('utf8'));
      this.buf=this.buf.subarray(at+4+n);
      this.emit(body);
    }
  }
}
function frame(message) {
  const body=Buffer.from(JSON.stringify({jsonrpc:'2.0',...message}),'utf8');
  if(body.length>8192) throw Error('NoeQL server message exceeds 8192 bytes');
  return Buffer.concat([Buffer.from('Content-Length: '+body.length+'\r\n\r\n'),body]);
}
class Client extends EventEmitter {
  constructor(proc) {
    super(); this.proc=proc; this.pending=new Map(); this.next=0; this.closed=false;
    const framer=new Framer(m=>{
      if(Object.hasOwn(m,'id')) {
        const p=this.pending.get(m.id); if(!p) return;
        this.pending.delete(m.id); clearTimeout(p.timer);
        if(m.error) p.reject(Error(m.error.message)); else p.resolve(m.result);
      } else if(m.method) this.emit('notification',m);
    });
    proc.stdout.on('data',chunk=>{try{framer.push(chunk);}catch(e){this.close(e);proc.kill();}});
    proc.on('error',e=>this.close(e));
    proc.on('exit',()=>this.close(Error('NoeQL server exited')));
    proc.stdin.on('error',e=>this.close(e));
  }
  send(msg) {
    if(this.closed) throw Error('NoeQL server closed');
    this.proc.stdin.write(frame(msg));
  }
  notify(method,params) {this.send({method,params});}
  request(method,params) {
    if(this.pending.size>=32) return Promise.reject(Error('Too many pending LSP requests'));
    return new Promise((resolve,reject)=>{
      const id=++this.next;
      const timer=setTimeout(()=>{this.pending.delete(id);reject(Error('NoeQL request timed out'));},10000);
      this.pending.set(id,{resolve,reject,timer});
      try{this.send({id,method,params});}catch(e){clearTimeout(timer);this.pending.delete(id);reject(e);}
    });
  }
  close(error) {
    if(this.closed) return;
    this.closed=true;
    for(const p of this.pending.values()){clearTimeout(p.timer);p.reject(error);}
    this.pending.clear();this.emit('closed',error);
  }
  async stop() {
    if(!this.closed) {
      try{await this.request('shutdown');this.notify('exit');this.proc.stdin.end();}catch{}
      this.proc.kill();
    }
  }
}
let client;
async function activate(context) {
  const v=require('vscode');
  if(!v.workspace.isTrusted) return;
  const log=v.window.createOutputChannel('NoeQL');
  const diagnostics=v.languages.createDiagnosticCollection('noeql');
  context.subscriptions.push(log,diagnostics);
  const path=v.workspace.getConfiguration('noeql').get('serverPath','noesql');
  const proc=spawn(path,['lsp'],{shell:false,stdio:['pipe','pipe','pipe'],windowsHide:true});
  client=new Client(proc);
  proc.stderr.on('data',d=>log.append(d.toString()));
  client.on('closed',e=>{diagnostics.clear();log.appendLine(e.message);});
  const pos=p=>new v.Position(p.line,p.character);
  const range=r=>new v.Range(pos(r.start),pos(r.end));
  client.on('notification',m=>{
    if(m.method!=='textDocument/publishDiagnostics')return;
    const p=m.params, uri=v.Uri.parse(p.uri);
    const doc=v.workspace.textDocuments.find(d=>d.uri.toString()===p.uri);
    if(!doc||doc.version!==p.version)return;
    diagnostics.set(uri,p.diagnostics.map(d=>new v.Diagnostic(range(d.range),d.message,Math.max(0,(d.severity||1)-1))));
  });
  const info=await client.request('initialize',{processId:process.pid,capabilities:{general:{positionEncodings:['utf-16']}}});
  client.notify('initialized',{});
  const selector={language:'noeql'};
  const opened=new Map();
  const td=d=>({uri:d.uri.toString()});
  const safe=(fn)=>{try{fn();}catch(e){log.appendLine(e.message);}};
  const open=d=>{
    if(d.languageId!=='noeql'||opened.has(d.uri.toString())||opened.size>=8||Buffer.byteLength(d.getText())>4096)return;
    client.notify('textDocument/didOpen',{textDocument:{...td(d),languageId:'noeql',version:d.version,text:d.getText()}});
    opened.set(d.uri.toString(),d.version);
  };
  const close=d=>{
    if(!opened.has(d.uri.toString()))return;
    client.notify('textDocument/didClose',{textDocument:td(d)});
    opened.delete(d.uri.toString());diagnostics.delete(d.uri);
  };
  for(const d of v.workspace.textDocuments)safe(()=>open(d));
  context.subscriptions.push(v.workspace.onDidOpenTextDocument(d=>safe(()=>open(d))),
    v.workspace.onDidCloseTextDocument(d=>safe(()=>close(d))),
    v.workspace.onDidChangeTextDocument(e=>safe(()=>{
      const d=e.document;if(d.languageId!=='noeql')return;
      if(Buffer.byteLength(d.getText())>4096){close(d);return;}
      if(!opened.has(d.uri.toString())){open(d);return;}
      client.notify('textDocument/didChange',{textDocument:{...td(d),version:d.version},contentChanges:[{text:d.getText()}]});
      opened.set(d.uri.toString(),d.version);
    })));
  const request=async(d,method,params={})=>{
    if(opened.get(d.uri.toString())!==d.version)return null;
    const version=d.version;
    try{
      const result=await client.request(method,{textDocument:td(d),...params});
      return d.version===version && opened.get(d.uri.toString())===version ? result : null;
    }catch(e){log.appendLine(e.message);return null;}
  };
  context.subscriptions.push(v.languages.registerCompletionItemProvider(selector,{provideCompletionItems:async(d,p)=>{
    const items=await request(d,'textDocument/completion',{position:{line:p.line,character:p.character}});
    return (items||[]).map(x=>{const c=new v.CompletionItem(x.label,(x.kind||1)-1);c.detail=x.detail;return c;});
  }},'.'),v.languages.registerDefinitionProvider(selector,{provideDefinition:async(d,p)=>{
    const r=await request(d,'textDocument/definition',{position:{line:p.line,character:p.character}});
    return r?new v.Location(v.Uri.parse(r.uri),range(r.range)):null;
  }}),v.languages.registerHoverProvider(selector,{provideHover:async(d,p)=>{
    const r=await request(d,'textDocument/hover',{position:{line:p.line,character:p.character}});
    return r?new v.Hover(r.contents.value):null;
  }}),v.languages.registerDocumentFormattingEditProvider(selector,{provideDocumentFormattingEdits:async(d,options)=>{
    const r=await request(d,'textDocument/formatting',{options});
    return (r||[]).map(x=>v.TextEdit.replace(range(x.range),x.newText));
  }}));
  const legend=info.capabilities.semanticTokensProvider?.legend;
  if(legend)context.subscriptions.push(v.languages.registerDocumentSemanticTokensProvider(selector,{
    provideDocumentSemanticTokens:async d=>{
      const r=await request(d,'textDocument/semanticTokens/full');
      return new v.SemanticTokens(Uint32Array.from(r?.data||[]));
    }
  },new v.SemanticTokensLegend(legend.tokenTypes,legend.tokenModifiers)));
}
async function deactivate(){if(client)await client.stop();}
module.exports={activate,deactivate,Framer,frame,Client};
