// Visionneuse plein écran avec zoom (molette, pincement, double-clic, clavier).
(function(){
var dlg=document.getElementById('lb');if(!dlg||!dlg.showModal)return;
var stage=dlg.querySelector('.lb-stage'),img=stage.querySelector('img'),
    cap=dlg.querySelector('.lb-cap'),pct=dlg.querySelector('[data-lb=reset]');
var list=[],idx=0,s=1,x=0,y=0,pts=new Map(),start=null,moved=false,last=null,token=0;
function en(){return document.documentElement.lang==='en'}
// capture web -> version pleine résolution
function full(src){return src.replace('assets/screenshot/web/','assets/screenshot/web/full/')}
function maxScale(){return img.offsetWidth?Math.max(4,2*img.naturalWidth/img.offsetWidth):4}
function apply(){
  // garde l'image dans le cadre
  var mx=Math.max(0,(img.offsetWidth*s-stage.clientWidth)/2),my=Math.max(0,(img.offsetHeight*s-stage.clientHeight)/2);
  x=Math.min(mx,Math.max(-mx,x));y=Math.min(my,Math.max(-my,y));
  img.style.transform='translate('+x+'px,'+y+'px) scale('+s+')';
  pct.textContent=Math.round(s*100)+' %';
  stage.classList.toggle('zoomed',s>1);
}
function reset(){s=1;x=y=0;apply()}
// zoom en gardant fixe le point (cx,cy) de l'écran
function zoom(n,cx,cy){
  var r=stage.getBoundingClientRect();
  var px=cx===undefined?0:cx-r.left-r.width/2,py=cy===undefined?0:cy-r.top-r.height/2;
  n=Math.min(maxScale(),Math.max(1,n));
  x=px-(px-x)*n/s;y=py-(py-y)*n/s;s=n;apply();
}
function show(n){
  idx=(n+list.length)%list.length;
  var it=list[idx],mine=++token,big=new Image();
  img.src=it.src;img.alt=it.label;reset();
  big.onload=function(){if(mine===token)img.src=big.src};
  big.src=full(it.src);
  cap.textContent=it.label+(list.length>1?' ('+(idx+1)+'/'+list.length+')':'');
}
function open(items,n){
  list=items;
  dlg.querySelectorAll('.lb-nav').forEach(function(b){b.hidden=list.length<2});
  var names={prev:['Précédent','Previous'],next:['Suivant','Next'],close:['Fermer','Close'],
    'in':['Zoomer','Zoom in'],out:['Dézoomer','Zoom out'],reset:['Taille d’origine','Reset zoom']};
  dlg.querySelectorAll('[data-lb]').forEach(function(b){var t=names[b.dataset.lb][en()?1:0];b.setAttribute('aria-label',t);b.title=t});
  dlg.showModal();show(n);
}
window.RoudixLightbox={open:open,get isOpen(){return dlg.open}};

img.addEventListener('load',apply);
window.addEventListener('resize',function(){if(dlg.open)apply()});
dlg.addEventListener('click',function(e){
  var b=e.target.closest('[data-lb]');if(!b)return;
  var a=b.dataset.lb;
  if(a==='close')dlg.close();else if(a==='prev')show(idx-1);else if(a==='next')show(idx+1);
  else if(a==='in')zoom(s*1.5);else if(a==='out')zoom(s/1.5);else reset();
});
dlg.addEventListener('keydown',function(e){
  if(e.ctrlKey||e.metaKey||e.altKey)return;
  if(e.key==='+'||e.key==='=')zoom(s*1.5);
  else if(e.key==='-')zoom(s/1.5);
  else if(e.key==='0')reset();
  else if(e.key==='ArrowLeft'){if(s>1){x+=80;apply()}else if(list.length>1)show(idx-1)}
  else if(e.key==='ArrowRight'){if(s>1){x-=80;apply()}else if(list.length>1)show(idx+1)}
  else if(e.key==='ArrowUp'){y+=80;apply()}
  else if(e.key==='ArrowDown'){y-=80;apply()}
  else return;
  e.preventDefault();
});
stage.addEventListener('wheel',function(e){
  e.preventDefault();
  zoom(s*Math.exp(-e.deltaY*(e.deltaMode?.05:.0018)),e.clientX,e.clientY);
},{passive:false});
function two(){var p=Array.from(pts.values());return{d:Math.hypot(p[0].x-p[1].x,p[0].y-p[1].y),x:(p[0].x+p[1].x)/2,y:(p[0].y+p[1].y)/2}}
stage.addEventListener('pointerdown',function(e){
  if(e.button)return;
  stage.setPointerCapture(e.pointerId);
  pts.set(e.pointerId,{x:e.clientX,y:e.clientY});
  if(pts.size===1){start={x:e.clientX,y:e.clientY,onImg:e.target===img};moved=false}
  else moved=true;
  last=pts.size===2?two():null;
});
stage.addEventListener('pointermove',function(e){
  var p=pts.get(e.pointerId);if(!p)return;
  var dx=e.clientX-p.x,dy=e.clientY-p.y;p.x=e.clientX;p.y=e.clientY;
  if(Math.hypot(e.clientX-start.x,e.clientY-start.y)>6)moved=true;
  if(pts.size===2){var t=two();x+=t.x-last.x;y+=t.y-last.y;zoom(s*t.d/(last.d||t.d),t.x,t.y);last=t}
  else if(s>1){x+=dx;y+=dy;apply()}
});
var tap=0;
function up(e){
  if(!pts.delete(e.pointerId))return;
  last=null;
  if(pts.size||e.type==='pointercancel')return;
  var dx=e.clientX-start.x;
  if(moved){if(s===1&&list.length>1&&e.pointerType==='touch'&&Math.abs(dx)>60)show(idx+(dx<0?1:-1));return}
  if(!start.onImg){dlg.close();return}
  // double-clic / double-tap : zoom <-> vue entière
  var now=Date.now();
  if(now-tap<350){if(s>1)reset();else zoom(2.5,e.clientX,e.clientY);tap=0}else tap=now;
}
stage.addEventListener('pointerup',up);
stage.addEventListener('pointercancel',up);
dlg.addEventListener('close',function(){pts.clear();token++});

// --- images cliquables ---
function clickable(el,fn){
  el.classList.add('zoomable');el.tabIndex=0;el.setAttribute('role','button');
  el.addEventListener('click',fn);
  el.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();fn()}});
}
var gal=Array.from(document.querySelectorAll('.gal img'));
gal.forEach(function(el,k){clickable(el,function(){
  open(gal.map(function(g){return{src:g.getAttribute('src'),label:g.parentNode.querySelector('figcaption').textContent}}),k);
})});
var slides=Array.from(document.querySelectorAll('#slideshow .slide'));
function openSlides(){
  var k=slides.findIndex(function(e){return e.classList.contains('on')});
  open(slides.map(function(e){return{src:e.getAttribute('src'),label:e.dataset.label}}),Math.max(0,k));
}
slides.forEach(function(e){e.classList.add('zoomable');e.addEventListener('click',openSlides)});
var z=document.querySelector('#slideshow .zoom');if(z)z.addEventListener('click',openSlides);
})();
