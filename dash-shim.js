/* Minimal stand-in for the runtime the board was built on: loads the CSVs in /data,
   runs the page's calculations and drawings, and keeps filters in the URL hash. */
(function(){
var DS=['nba_players','nba_injuries','nfl_players','nfl_injuries','nba_gamelogs','nfl_gamelogs','nfl_gamelog_status','history','schedule','team_games','ledger'];
var DEFAULTS={cq:'',gq:'',grp:'',hide:true,hs:'',injAll:false,line:25,picks:'',player:'',q:'',snap:'',sport:'nba',stat:'pts',tab:'board'};
var data={},calcs=[],calcById={},draws={},cbs=[],results={},loaded=false,scheduled=false,running=false,again=false,dom=false;
var params=Object.assign({},DEFAULTS);
try{var h=decodeURIComponent((location.hash||'').slice(1));if(h){var o=JSON.parse(h);Object.keys(o).forEach(function(k){if(k in DEFAULTS)params[k]=o[k]})}}catch(e){}
function parseCSV(t){var rows=[],row=[],f='',q=false,i=0,c;t=t.replace(/^﻿/,'');for(;i<t.length;i++){c=t[i];if(q){if(c==='"'){if(t[i+1]==='"'){f+='"';i++}else q=false}else f+=c}else if(c==='"')q=true;else if(c===','){row.push(f);f=''}else if(c==='\n'||c==='\r'){if(c==='\r'&&t[i+1]==='\n')i++;row.push(f);f='';if(row.length>1||row[0]!=='')rows.push(row);row=[]}else f+=c}if(f!==''||row.length){row.push(f);rows.push(row)}if(!rows.length)return [];var hd=rows[0].map(function(x){return x.trim()});return rows.slice(1).map(function(r){var o={};hd.forEach(function(k,j){o[k]=r[j]==null?'':r[j]});return o})}
function save(){try{var d={};Object.keys(params).forEach(function(k){if(params[k]!==DEFAULTS[k])d[k]=params[k]});history.replaceState(null,'',Object.keys(d).length?'#'+encodeURIComponent(JSON.stringify(d)):location.pathname+location.search)}catch(e){}}
function schedule(){if(scheduled)return;scheduled=true;setTimeout(function(){scheduled=false;run()},0)}
function run(){if(!dom)return;if(running){again=true;return}running=true;try{calcs.forEach(function(c){var args=[],ok=true,wait=false;c.inputs.forEach(function(id){if(data[id]!==undefined&&data[id]!==null)args.push(data[id]);else if(results[id]&&results[id].status==='ok')args.push(results[id].data);else{ok=false;if(!loaded)wait=true}});if(!ok){results[c.id]={status:wait?'loading':'error',data:[]};return}try{results[c.id]={status:'ok',data:c.fn.apply(null,args)}}catch(e){console.error('calc '+c.id,e);results[c.id]={status:'error',data:[]}}});Object.keys(draws).forEach(function(n){var els=document.querySelectorAll('[data-draw="'+n+'"]');draws[n].forEach(function(fn){els.forEach(function(el){try{fn(el)}catch(e){console.error('draw '+n,e)}})})});cbs.forEach(function(cb){try{cb()}catch(e){console.error(e)}})}finally{running=false}if(again){again=false;schedule()}}
window.dash={
calc:function(id,o){var c={id:id,inputs:o.inputs||[],fn:o.fn};if(calcById[id])calcs[calcs.indexOf(calcById[id])]=c;else calcs.push(c);calcById[id]=c;schedule()},
draw:function(n,fn){(draws[n]=draws[n]||[]).push(fn);schedule()},
data:function(id){if(results[id])return results[id];if(data[id])return{status:'ok',data:data[id]};return{status:loaded?'error':'loading',data:[]}},
params:function(){return Object.assign({},params)},
setParams:function(o){var ch=false;Object.keys(o).forEach(function(k){if(params[k]!==o[k]){params[k]=o[k];ch=true}});if(ch){save();schedule()}},
onData:function(cb){cbs.push(cb);schedule()}
};
document.addEventListener('DOMContentLoaded',function(){dom=true;schedule()});
Promise.all(DS.map(function(id){return fetch('data/'+id+'.csv',{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error(r.status);return r.text()}).then(function(t){data[id]=parseCSV(t)}).catch(function(e){console.error('load '+id,e);data[id]=null})})).then(function(){loaded=true;schedule()});
fetch('data/meta.json',{cache:'no-cache'}).then(function(r){return r.json()}).then(function(m){var el=document.getElementById('stamp');if(el&&m.updated)el.textContent='Data last refreshed '+m.updated}).catch(function(){});
})();
