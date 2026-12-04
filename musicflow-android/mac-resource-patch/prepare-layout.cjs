// Resource-only candidate. It does NOT patch or sign an installed Mac binary.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..');
const fixture=path.join(root,'tests/fixtures/mac-0.38.1');
const provenance=require(path.join(fixture,'provenance.json'));
function layoutRules(){
 const java=fs.readFileSync(path.join(root,'app/src/main/java/media/musicflow/remote/NativePlayerScript.java'),'utf8');
 const block=java.match(/static final String CONTROL_LAYOUT = """\n([\s\S]*?)\n""";/);
 if(!block)throw Error('CONTROL_LAYOUT missing');
 const start='style.textContent='+String.fromCharCode(96);
 const end=String.fromCharCode(96)+';\n';
 const parts=block[1].split(start);
 if(parts.length!==2||!parts[1].includes(end))throw Error('Layout stylesheet missing');
 const rules=parts[1].split(end)[0];
 if(!rules.includes('grid-area:2/3/3/4')||!rules.includes('grid-area:2/4/3/5'))throw Error('Expected two-row layout missing');
 return rules.replace(/html #player-screen/g,'html.native-app #player-screen');
}
function makeMacCss(original){
 const input=Buffer.isBuffer(original)?original:Buffer.from(original);
 const expected=provenance.files.find(f=>f.name==='remote.css').sha256;
 const actual=crypto.createHash('sha256').update(input).digest('hex');
 if(actual!==expected)throw Error('Original remote.css does not match verified Mac 0.38.1 asset; no patch generated');
 return Buffer.concat([input,Buffer.from('\n/* MusicFlow native layout candidate — static same-origin stylesheet, no inline style element. */\n'+layoutRules()+'\n')]);
}
if(require.main===module){
 const [input,output]=process.argv.slice(2);
 if(!input||!output)throw Error('Usage: node mac-resource-patch/prepare-layout.cjs ORIGINAL_REMOTE_CSS NEW_REMOTE_CSS');
 const result=makeMacCss(fs.readFileSync(input));
 fs.writeFileSync(output,result,{flag:'wx'});
 console.log('Prepared resource only:',output,'SHA256',crypto.createHash('sha256').update(result).digest('hex'));
}
module.exports={makeMacCss,layoutRules};
