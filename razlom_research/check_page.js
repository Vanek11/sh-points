
var MODE='full';
(function(){var q=location.search||'';if(q.indexOf('mode=mini')>=0)MODE='mini';else if(q.indexOf('mode=board')>=0)MODE='board';
 if(MODE=='mini')document.body.className='mini';
 if(MODE=='board')document.body.className='board';})();
var ws=null,data={};
function fmt(n){if(n==null)return '-';return Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,' ');}
function signed(n){return (n>0?'+':'')+fmt(n);}
function myLineup(){var l=null;(data.lineups||[]).forEach(function(x){if(x.name===data.my_commander)l=x;});return l;}
function spark(vals){
 if(!vals||!vals.length)return '';
 var w=150,h=30,bw=Math.max(2,Math.floor(w/vals.length)-2);
 var max=1;vals.forEach(function(v){if(Math.abs(v)>max)max=Math.abs(v);});
 var svg='<svg width="'+w+'" height="'+h+'">';
 vals.forEach(function(v,i){
  var bh=Math.max(1,Math.round(Math.abs(v)/max*(h/2-2)));
  var x=i*(bw+2),y=v>=0?(h/2-bh):h/2;
  svg+='<rect x="'+x+'" y="'+y+'" width="'+bw+'" height="'+bh+'" fill="'+(v>=0?'#4fc3f7':'#ef5350')+'"/>';
 });
 return svg+'</svg>';
}
function render(){
 if(MODE=='mini'){renderMini();return;}
 if(MODE=='board'){renderBoard();return;}
 renderFull();
}
window.addEventListener('resize',function(){if(MODE=='mini')render();});
window.addEventListener('load',function(){if(MODE=='mini')render();});
function renderMini(){
 var el=document.getElementById('root');
 var me=myLineup();
 var lastKey=data.keys&&data.keys.length?data.keys[data.keys.length-1].key:null;
 var lp=(me&&lastKey&&me.fame_by_key)?(me.fame_by_key[lastKey]||0):null;
 var h='<div class="mini">';
 h+='<div class="mrow"><span class="ml">МОЙ СОСТАВ</span><span class="ml">клан '+fmt(data.my_clan_fame)+(data.clan_place?' · #'+data.clan_place:'')+'</span></div>';
 h+='<div class="mname">'+(me?me.name:(data.my_commander||'не задан'))+'</div>';
 h+='<div class="mrow"><span><span class="mval">'+(me?fmt(me.fame):'-')+'</span> <span class="ml">за спринт</span></span>';
 h+='<span><span class="mval2">'+(lp==null?'-':signed(lp))+'</span> <span class="ml">посл. прайм</span></span></div>';
 h+='</div>';
 el.innerHTML=h;
 var k=window.innerWidth/193;
 if(isFinite(k)&&k>0){el.style.transform='scale('+k+')';}
 send({cmd:'ping',tag:'mini viewport '+window.innerWidth+'x'+window.innerHeight+' k='+k.toFixed(2)});
}
window.addEventListener('resize',function(){if(MODE=='mini')render();});
window.addEventListener('load',function(){if(MODE=='mini')render();});
var _lastDims='';
setInterval(function(){
 var d=window.innerWidth+'x'+window.innerHeight;
 if(d!=_lastDims){_lastDims=d;send({cmd:'ping',tag:'mini RESIZE '+d});}
},1000);
function renderBoard(){
 var el=document.getElementById('root');
 var sp=data.sprint||{};
 var h='<div class="sprint">Спринт #'+(sp.sprint_number||'?')+' ('+(sp.sprint_type||'')+') '+
  (sp.sprint_start_date?new Date(sp.sprint_start_date*1000).toLocaleDateString():'')+' - '+
  (sp.sprint_end_date?new Date(sp.sprint_end_date*1000).toLocaleDateString():'')+'</div>';
 var me=myLineup();
 var lastKey=data.keys&&data.keys.length?data.keys[data.keys.length-1].key:null;
 var lp=(me&&lastKey&&me.fame_by_key)?(me.fame_by_key[lastKey]||0):null;
 h+='<div class="cards">';
 h+='<div class="card"><div class="v">'+fmt(data.my_clan_fame)+'</div><div class="l">Очки клана'+(data.clan_place?' · #'+data.clan_place:'')+'</div></div>';
 h+='<div class="card"><div class="v">'+(me?fmt(me.fame):'-')+'</div><div class="l">'+(me?me.name:'Мой состав')+'</div></div>';
 h+='<div class="card"><div class="v">'+(lp==null?'-':signed(lp))+'</div><div class="l">последний прайм</div></div>';
 h+='<div class="card"><div class="v">'+fmt(data.my_fame)+'</div><div class="l">личные очки</div></div>';
 h+='</div>';
 if(data.lineups&&data.lineups.length){
  h+='<div class="sect">Составы</div><table><thead><tr><th>Командир</th><th>Боёв</th><th>%</th><th>Очки</th><th>Доля</th><th>Посл. прайм</th></tr></thead><tbody>';
  data.lineups.forEach(function(l){
   h+='<tr'+(l.name===data.my_commander?' class="me"':'')+'><td>'+(l.name===data.my_commander?'&#9733; ':'')+l.name+'</td>';
   h+='<td>'+l.battles+'</td><td>'+(l.winrate!=null?l.winrate+'%':'-')+'</td>';
   h+='<td class="'+(l.fame>=0?'pos':'neg')+'">'+fmt(l.fame)+'</td>';
   h+='<td>'+(l.share!=null?l.share+'%':'-')+'</td>';
   h+='<td>'+(l.last_fame!=null?signed(l.last_fame):'-')+'</td></tr>';
  });
  h+='</tbody></table>';
 }
 if(data.players&&data.players.length){
  h+='<div class="sect">Игроки клана (топ-10)</div><table><thead><tr><th>#</th><th>Игрок</th><th>Очки</th><th>Место</th></tr></thead><tbody>';
  var pls=data.players.slice(0,10);
  pls.forEach(function(pl,i){
   h+='<tr'+(data.my_spa_id&&pl.spa_id==data.my_spa_id?' class="me"':'')+'><td>'+(i+1)+'</td><td>'+(pl.nickname||'?')+'</td>';
   h+='<td class="'+((pl.fame||0)>=0?'pos':'neg')+'">'+fmt(pl.fame)+'</td><td>'+(pl.place!=null?fmt(pl.place):'-')+'</td></tr>';
  });
  h+='</tbody></table>';
 }
 if(data.battles&&data.battles.length){
  h+='<div class="sect">Последние бои</div><table><thead><tr><th>Время</th><th>Состав</th><th>Противник</th><th>Результат</th><th>Очки</th><th>Карта</th></tr></thead><tbody>';
  var bts=data.battles.slice(0,6);
  bts.forEach(function(b){
   var rc=b.result=='win'?'res-win':(b.result=='loss'?'res-loss':'res-draw');
   var rn=b.result=='win'?'победа':(b.result=='loss'?'поражение':'ничья');
   h+='<tr><td>'+(b.time?new Date(b.time*1000).toLocaleString():'-')+'</td><td>'+b.commander+'</td><td>'+b.enemy+'</td>';
   h+='<td class="'+rc+'">'+rn+'</td><td class="'+(b.fame>=0?'pos':'neg')+'">'+signed(b.fame)+'</td><td>'+(b.map||'-')+'</td></tr>';
  });
  h+='</tbody></table>';
 }
 el.innerHTML=h;
}
function renderFull(){
 var root=document.getElementById('root');
 if(!document.getElementById('cards')){
  root.innerHTML='<div><button class="rf" id="btnRefresh">&#8635; Обновить</button>'+
   '<h2>&#9876; Очки составов</h2><div class="sprint" id="sprint"></div></div>'+
   '<div class="cards" id="cards"></div>'+
   '<div class="tabs"><span class="tab on" id="tab0" onclick="showTab(0)">Составы</span>'+
   '<span class="tab" id="tab1" onclick="showTab(1)">Игроки клана</span>'+
   '<span class="tab" id="tab2" onclick="showTab(2)">Последние бои</span></div>'+
   '<div class="pane on" id="pane0"></div><div class="pane" id="pane1"></div><div class="pane" id="pane2"></div>'+
   '<div class="hint">Клик по составу — назначить «моим составом» (звёздочка).</div>'+
   '<div class="status" id="status"></div>';
  var b=document.getElementById('btnRefresh');
  if(b){b.onclick=function(){send({cmd:'refresh'});};}
 }
 var sp=data.sprint||{};
 document.getElementById('sprint').textContent='Спринт #'+(sp.sprint_number||'?')+' ('+(sp.sprint_type||'')+') '+
  (sp.sprint_start_date?new Date(sp.sprint_start_date*1000).toLocaleDateString():'')+' - '+
  (sp.sprint_end_date?new Date(sp.sprint_end_date*1000).toLocaleDateString():'');
 var me=myLineup();
 var lastKey=data.keys&&data.keys.length?data.keys[data.keys.length-1].key:null;
 var mePrime=(me&&lastKey&&me.fame_by_key)?(me.fame_by_key[lastKey]||0):null;
 var myVals=[];
 if(me&&me.fame_by_key)(data.keys||[]).forEach(function(k){myVals.push(me.fame_by_key[k.key]||0);});
 var place=data.clan_place?('место '+data.clan_place+(data.clans_total?' из '+fmt(data.clans_total):'')):'';
 var html='';
 html+='<div class="card"><div class="v">'+fmt(data.my_clan_fame)+'</div><div class="l">Очки клана'+(place?' · '+place:'')+'</div></div>';
 html+='<div class="card"><div class="v">'+(me?fmt(me.fame):'-')+'</div><div class="l">Мой состав: за спринт</div></div>';
 html+='<div class="card"><div class="v">'+(mePrime==null?'-':signed(mePrime))+'</div><div class="l">Мой состав: последний прайм</div></div>';
 html+='<div class="card"><div class="v">'+fmt(data.my_fame)+'</div><div class="l">Мои личные очки</div></div>';
 html+='<div class="card"><div class="v" style="padding-top:2px">'+(me?spark(myVals):'')+'</div><div class="l">Мой состав по праймам</div></div>';
 document.getElementById('cards').innerHTML=html;
 var p0=document.getElementById('pane0');
 if(!data.lineups||!data.lineups.length){p0.innerHTML='<div class="hint">Нет данных. Нажми «Обновить».</div>';}
 else{
  var h='<table><thead><tr><th>Состав (командир)</th><th>Боёв</th><th>Побед</th><th>%</th><th>Очки</th><th>Ср/бой</th><th>Доля</th><th>Посл. прайм</th>';
  (data.keys||[]).forEach(function(k){h+='<th>'+k.label+'</th>';});
  h+='</tr></thead><tbody>';
  data.lineups.forEach(function(l,i){
   var cls=l.name===data.my_commander?' class="me"':'';
   h+='<tr'+cls+' onclick="selLineup('+i+')">';
   h+='<td>'+(l.name===data.my_commander?'&#9733; ':'')+l.name+'</td>';
   h+='<td>'+l.battles+'</td><td>'+l.wins+'</td><td>'+(l.winrate!=null?l.winrate+'%':'-')+'</td>';
   h+='<td class="'+(l.fame>=0?'pos':'neg')+'"><b>'+fmt(l.fame)+'</b></td>';
   h+='<td>'+signed(l.avg)+'</td><td>'+(l.share!=null?l.share+'%':'-')+'</td>';
   h+='<td>'+(l.last_fame!=null?signed(l.last_fame):'-')+'</td>';
   (data.keys||[]).forEach(function(k){
    var v=l.fame_by_key?l.fame_by_key[k.key]:null;
    h+='<td>'+(v==null?'-':'<span class="'+(v>=0?'pos':'neg')+'">'+signed(v)+'</span>')+'</td>';
   });
   h+='</tr>';
  });
  h+='</tbody></table>';
  p0.innerHTML=h;
 }
 var p1=document.getElementById('pane1');
 if(!data.players||!data.players.length){p1.innerHTML='<div class="hint">Нет данных об игроках.</div>';}
 else{
  var h2='<table><thead><tr><th>#</th><th>Игрок</th><th>Очки славы</th><th>Место в событии</th></tr></thead><tbody>';
  data.players.forEach(function(pl,i){
   var isMe=data.my_spa_id&&pl.spa_id==data.my_spa_id;
   h2+='<tr'+(isMe?' class="me"':'')+'><td>'+(i+1)+'</td><td>'+(pl.nickname||'?')+'</td>';
   h2+='<td class="'+((pl.fame||0)>=0?'pos':'neg')+'">'+fmt(pl.fame)+'</td>';
   h2+='<td>'+(pl.place!=null?fmt(pl.place):'-')+'</td></tr>';
  });
  h2+='</tbody></table>';
  p1.innerHTML=h2;
 }
 var p2=document.getElementById('pane2');
 if(!data.battles||!data.battles.length){p2.innerHTML='<div class="hint">Нет боёв.</div>';}
 else{
  var h3='<table><thead><tr><th>Время</th><th>Состав</th><th>Противник</th><th>Результат</th><th>Очки</th><th>Карта</th><th>Промресурс</th></tr></thead><tbody>';
  data.battles.forEach(function(b){
   var rc=b.result=='win'?'res-win':(b.result=='loss'?'res-loss':'res-draw');
   var rn=b.result=='win'?'победа':(b.result=='loss'?'поражение':'ничья');
   h3+='<tr><td>'+(b.time?new Date(b.time*1000).toLocaleString():'-')+'</td>';
   h3+='<td>'+b.commander+'</td><td>'+b.enemy+'</td>';
   h3+='<td class="'+rc+'">'+rn+'</td>';
   h3+='<td class="'+(b.fame>=0?'pos':'neg')+'">'+signed(b.fame)+'</td>';
   h3+='<td>'+(b.map||'-')+'</td><td>'+(b.ir!=null?b.ir:'-')+'</td></tr>';
  });
  h3+='</tbody></table>';
  p2.innerHTML=h3;
 }
 document.getElementById('status').textContent='Обновлено: '+(data.generated_at?new Date(data.generated_at*1000).toLocaleTimeString():'-')+' · статус: '+data.status+(data.error?(' · '+data.error):'');
}
function selLineup(i){var l=(data.lineups||[])[i];if(l)send({cmd:'set_commander',name:l.name});}
document.addEventListener('click',function(ev){send({cmd:'ping',tag:(ev.target&&ev.target.tagName)||'?'});},true);
function httpGet(url){
 try{var x=new XMLHttpRequest();x.open('GET',url,true);x.send();}catch(e){}
}
function send(o){
 if(ws&&ws.readyState==1){ws.send(JSON.stringify(o));return;}
 var cmd=o.cmd||'';
 if(cmd=='ping'){httpGet('/ping?tag='+(o.tag||'x'));return;}
 if(cmd=='refresh'){httpGet('/refresh');return;}
 if(cmd=='set_commander'&&o.name){httpGet('/cmd/set_commander?name='+encodeURIComponent(o.name));}
}
function pollData(){
 var x=new XMLHttpRequest();
 x.open('GET','/data.json?'+(new Date()).getTime(),true);
 x.onload=function(){try{var m=JSON.parse(x.responseText);data=m.data;render();}catch(e){}};
 x.send();
}
var wsDead=false;
function connect(){
 ws=new WebSocket('ws://127.0.0.1:__WS_PORT__/');
 ws.onmessage=function(e){var m=JSON.parse(e.data);if(m.type=='data'){data=m.data;render();}};
 ws.onopen=function(){console.log('SH_POINTS WS_OPEN');send({cmd:'get_data'});};
 ws.onerror=function(){console.log('SH_POINTS WS_ERROR');};
 ws.onclose=function(ev){console.log('SH_POINTS WS_CLOSE '+ev.code);
  if(!wsDead){wsDead=true;setInterval(pollData,2000);pollData();}
  if(MODE!='mini'){var s=document.getElementById('status');if(s)s.textContent='Соединение потеряно - данные обновляются опросом';}};
}
connect();
setTimeout(function(){if(!ws||ws.readyState!=1){wsDead=true;setInterval(pollData,2000);pollData();}},2500);
