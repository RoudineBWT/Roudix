(function(){
  var btns=document.querySelectorAll('.lang button');
  function set(l){
    document.documentElement.lang=l;
    document.querySelectorAll('[data-'+l+']').forEach(function(e){e.textContent=e.getAttribute('data-'+l)});
    document.querySelectorAll('a[href*="docs/"][href$=".fr.md"]').forEach(function(a){
      a.href=a.href.replace(/\.(fr|en)\.md$/,'.fr.md');
      if(l==='en')a.href=a.href.replace('.fr.md','.md');
    });
    btns.forEach(function(b){b.setAttribute('aria-pressed',b.dataset.l===l)});
    try{localStorage.setItem('roudix-lang',l)}catch(e){}
  }
  btns.forEach(function(b){b.addEventListener('click',function(){set(b.dataset.l)})});
  var s=null;try{s=localStorage.getItem('roudix-lang')}catch(e){}
  var l=s||((navigator.language||'fr').slice(0,2)==='fr'?'fr':'en');
  if(l!=='fr')set(l);
})();
