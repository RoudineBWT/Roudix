(function(){
var box=document.getElementById('slideshow');if(!box)return;
var sl=box.querySelectorAll('.slide'),lbl=box.querySelector('.lbl'),dots=box.querySelector('.dots'),i=0,t;
var reduce=window.matchMedia('(prefers-reduced-motion:reduce)').matches;
sl.forEach(function(_,k){var b=document.createElement('button');b.setAttribute('aria-label',(k+1)+'/'+sl.length);b.onclick=function(){go(k,true)};dots.appendChild(b)});
function tick(){if(!(window.RoudixLightbox&&window.RoudixLightbox.isOpen))go(i+1)}
function go(n,user){i=(n+sl.length)%sl.length;sl.forEach(function(e,k){e.classList.toggle('on',k===i)});
 dots.childNodes.forEach(function(b,k){b.setAttribute('aria-current',k===i)});lbl.textContent=sl[i].dataset.label;
 clearInterval(t);if(!reduce)t=setInterval(tick,user?8000:4500)}
box.querySelector('.prev').onclick=function(){go(i-1,true)};
box.querySelector('.next').onclick=function(){go(i+1,true)};
box.addEventListener('mouseenter',function(){clearInterval(t)});
box.addEventListener('mouseleave',function(){if(!reduce){clearInterval(t);t=setInterval(tick,4500)}});
go(0);
})();
