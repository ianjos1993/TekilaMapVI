import fs from 'node:fs';
import {BatchTranslator, TranslatorBacking} from './node_modules/@browsermt/bergamot-translator/translator.js';
const D='./node_modules/@langle/mt-en-pt/';
class Local extends TranslatorBacking {
  async loadModelRegistery(){ return [{from:'en',to:'pt',files:{model:{name:'model'},lex:{name:'lex'},vocab:{name:'vocab'}}}]; }
  async fetch(name){
    const parts = name==='model'?[1,2,3,4].map(i=>D+'model.enpt.intgemm.alphas.bin.'+i): name==='lex'?[D+'lex.50.50.enpt.s2t.bin']:[D+'vocab.enpt.spm'];
    const b=Buffer.concat(parts.map(p=>fs.readFileSync(p))); return b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);
  }
}
const inp=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const t=new BatchTranslator({workers:1, batchSize:32}, new Local({pivotLanguage:null}));
const out={}; let n=0;
await Promise.all(inp.map(async s=>{ const r=await t.translate({from:'en',to:'pt',text:s,html:true}); out[s]=r.target.text; if(++n%500==0) process.stderr.write(n+'\n'); }));
fs.writeFileSync(process.argv[3],JSON.stringify(out,null,0)); t.delete();
