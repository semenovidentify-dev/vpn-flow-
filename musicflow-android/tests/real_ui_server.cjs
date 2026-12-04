// Full, unmodified packaged Mac 0.38.1 UI; only the backend/media are synthetic.
const http = require('node:http'), fs = require('node:fs'), path = require('node:path');
const KEY = '0123456789abcdef0123456789abcdef';
const names = ['Тёплый горизонт', 'Синяя тишина', 'Последний свет', 'Лесной маршрут', 'Солнечный берег', 'Ночная волна'];
function createServer(options={}) {
  const tracks = Array.from({length: 30}, (_, i) => ({id: String(100+i), title: names[i%6], artist: 'MusicFlow · тестовая коллекция', cover: 'https://avatars.yandex.net/get-music-content/test-'+i+'/400x400', selectable: true}));
  const state = {index: 8, playing: true, progress: 47, volume: 50, repeat: 'none', online: true, result: {}, delay: 0, delays: {}, missing: false, requests: [], commands: []};
  function snapshot() { return {online: state.online, ack_wait: true, pending: 0, result: state.result, state: {track: state.missing ? {} : tracks[state.index], playing: state.playing, progress: state.progress, duration: 180, volume: state.volume, repeat: state.repeat, capabilities: {seek: true, queue: true}, playlist: {source: 'queue', items: tracks}, lyrics: 'Город засыпает в тёплом свете\nТихий ритм останется со мной\nМы идём навстречу новому рассвету\nСквозь огни над сонною рекой', lyricsActive: Math.min(3, Math.floor(state.progress/40))}}; }
  const server = http.createServer(async (req, res) => {
    const u = new URL(req.url, 'http://127.0.0.1');
    const send = (status, data, type='application/json') => {res.writeHead(status, {'Content-Type': type, 'Cache-Control':'no-store', 'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'"+(options.strictStyle?"":" 'unsafe-inline'")+"; img-src 'self' blob:; connect-src 'self'"});res.end(data);};
    const body = async () => {let text='';for await (const part of req) text+=part;return JSON.parse(text||'{}');};
    if(u.pathname==='/__test__/state') {if(req.method==='POST')Object.assign(state,await body());send(200,JSON.stringify(state));return;}
    if(u.pathname.startsWith('/api/')) {
      const ua=req.headers['user-agent']||'';
      const entry={at:Date.now(),path:u.pathname,native:ua.startsWith('MusicFlow-Native/')||ua.startsWith('Dalvik/'),authorized:req.headers.authorization==='Bearer '+KEY};state.requests.push(entry);
      if(!entry.authorized){send(401,'{"error":"Wrong key"}');return;}
      if(u.pathname==='/api/status'){send(200,JSON.stringify(snapshot()));return;}
      if(u.pathname.startsWith('/api/cover')) {
        const src=u.searchParams.get('src')||decodeURIComponent(req.headers['x-musicflow-cover-key']||tracks[state.index].cover);
        entry.src=src;const index=Number(/test-(\d+)/.exec(src)?.[1]||0);
        const delay=state.delays[src]??state.delay;
        setTimeout(()=>{entry.finished=Date.now();send(200,fs.readFileSync(path.join(__dirname,'fixtures/covers',String(index%6)+'.png')),'image/png');},delay);return;
      }
      if(u.pathname==='/api/command'&&req.method==='POST') {
        const c=await body();state.commands.push({...c,at:Date.now()});
        if(c.action==='next') {state.index=Math.min(29,state.index+1);state.progress=0;}
        if(c.action==='previous') {state.index=Math.max(0,state.index-1);state.progress=0;}
        if(c.action==='select_track'){state.index=tracks.findIndex(t=>t.id===c.value);state.progress=0;}
        if(c.action==='toggle')state.playing=!state.playing;
        if(c.action==='play')state.playing=true;
        if(c.action==='pause')state.playing=false;
        if(c.action==='seek')state.progress=c.value;
        if(c.action==='volume')state.volume=c.value;
        if(c.action==='repeat')state.repeat=c.value;
        state.result={id:String(state.commands.length),ok:true};send(200,JSON.stringify({id:state.result.id}));return;
      }
      send(404,'{}');return;
    }
    const name=u.pathname==='/'?'remote.html':u.pathname.slice(1);
    if(!['remote.html','remote.js','remote.css','optics-map.png'].includes(name)){send(404,'{}');return;}
    const types={'.html':'text/html; charset=utf-8','.js':'application/javascript','.css':'text/css','.png':'image/png'};
    let asset=fs.readFileSync(path.join(__dirname,'fixtures/mac-0.38.1',name));
    if(name==='remote.css'&&options.staticMacLayout)asset=require('../mac-resource-patch/prepare-layout.cjs').makeMacCss(asset);
    send(200,asset,types[path.extname(name)]);
  });
  return {server,state,tracks,snapshot};
}
module.exports={createServer,KEY};
if(require.main===module){const {server}=createServer();server.listen(Number(process.env.PORT||18766),'127.0.0.1',()=>console.log('Full Mac UI test server ready on '+server.address().port));}
