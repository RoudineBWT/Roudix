(function(){
var T=window.ROUDIX_TOOLS||{};
var dlg=document.getElementById('tool');if(!dlg||!dlg.showModal)return;
var $=function(i){return document.getElementById(i)};
var cur=null,idx=0,opener=null;
function L(){return document.documentElement.lang==='en'?'en':'fr'}
function put(el,pair){el.setAttribute('data-fr',pair[0]);el.setAttribute('data-en',pair[1]);el.innerHTML=pair[L()==='en'?1:0]}
function shot(n){
  var t=T[cur],s=t.s;if(!s.length)return;idx=(n+s.length)%s.length;
  $('td-img').src=s[idx][0];$('td-img').alt=s[idx][L()==='en'?2:1];
  put($('td-cap'),[s[idx][1],s[idx][2]]);
  $('td-img').setAttribute('aria-label',(L()==='en'?'Enlarge: ':'Agrandir : ')+s[idx][L()==='en'?2:1]);
  $('td-thumbs').childNodes.forEach(function(b,k){b.setAttribute('aria-current',k===idx)});
}
function render(){
  var t=T[cur],many=t.s.length>1;
  $('td-icon').src=t.i;$('td-title').textContent=t.t;
  put($('td-desc'),t.d);
  var ul=$('td-list');ul.textContent='';
  t.p.forEach(function(p){var li=document.createElement('li');put(li,p);ul.appendChild(li)});
  var a=$('td-readme');a.href=t.r;put(a,['Lire le README','Read the README']);
  var has=t.s.length>0;
  dlg.querySelector('.td-gal').style.display=has?'':'none';
  dlg.classList.toggle('td-nogal',!has);
  dlg.querySelectorAll('.nav').forEach(function(b){b.style.display=many?'':'none'});
  var th=$('td-thumbs');th.textContent='';th.style.display=many?'':'none';
  t.s.forEach(function(s,k){var b=document.createElement('button');b.type='button';
    b.setAttribute('aria-label',s[L()==='en'?2:1]);var im=document.createElement('img');im.src=s[0];im.alt='';im.loading='lazy';
    b.appendChild(im);b.onclick=function(){shot(k)};th.appendChild(b)});
  if(has)shot(0);
}
function open(id,el){cur=id;opener=el;render();dlg.showModal();dlg.scrollTop=0}
document.querySelectorAll('.app[data-tool]').forEach(function(el){
  el.addEventListener('click',function(){open(el.dataset.tool,el)});
  el.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();open(el.dataset.tool,el)}});
});
// clic sur la capture : visionneuse plein écran
function enlarge(){
  if(!window.RoudixLightbox)return;
  var t=T[cur];
  window.RoudixLightbox.open(t.s.map(function(s){return{src:s[0],label:t.t+' : '+s[L()==='en'?2:1]}}),idx);
}
var big=$('td-img');big.classList.add('zoomable');big.tabIndex=0;big.setAttribute('role','button');
big.addEventListener('click',enlarge);
big.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();enlarge()}});
dlg.querySelector('.td-x').addEventListener('click',function(){dlg.close()});
dlg.addEventListener('click',function(e){if(e.target===dlg)dlg.close()});
dlg.addEventListener('close',function(){if(opener)opener.focus()});
dlg.querySelector('.nav.prev').addEventListener('click',function(){shot(idx-1)});
dlg.querySelector('.nav.next').addEventListener('click',function(){shot(idx+1)});
dlg.addEventListener('keydown',function(e){
  if(!T[cur]||T[cur].s.length<2)return;
  if(e.key==='ArrowLeft')shot(idx-1);else if(e.key==='ArrowRight')shot(idx+1);
});
document.querySelectorAll('.lang button').forEach(function(b){b.addEventListener('click',function(){if(dlg.open){var k=idx;render();shot(k)}})});
})();
