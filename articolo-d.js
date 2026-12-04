/* Alma Finanza — comportamenti del layout articolo "D": tema chiaro/scuro, barra di avanzamento, indice, copia link. */
(function(){
  var r=document.documentElement;
  function icone(d){var b=document.querySelector('.tgl');if(b)b.textContent=d?'☀️':'🌙'}
  window.toggleTheme=function(){var d=r.classList.toggle('dark');try{localStorage.setItem('alma-theme',d?'dark':'light')}catch(e){}icone(d)};
  icone(r.classList.contains('dark'));
  var bar=document.querySelector('.bar'),art=document.querySelector('.prose');
  if(bar&&art)addEventListener('scroll',function(){var a=art.getBoundingClientRect(),h=a.height-innerHeight*.6;bar.style.width=(Math.min(1,Math.max(0,(-a.top+innerHeight*.2)/h))*100)+'%'},{passive:true});
  var L=document.querySelectorAll('.toc a');
  if(L.length&&'IntersectionObserver'in window){
    var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting)L.forEach(function(x){x.classList.toggle('on',x.getAttribute('href')==='#'+e.target.id)})})},{rootMargin:'-20% 0px -70% 0px'});
    document.querySelectorAll('.prose h2').forEach(function(h){io.observe(h)});
  }
  var c=document.getElementById('copia');
  if(c)c.addEventListener('click',function(){var u=location.href.split('#')[0];(navigator.clipboard?navigator.clipboard.writeText(u):Promise.reject()).then(function(){c.textContent='Link copiato'}).catch(function(){prompt('Copia il link',u)});setTimeout(function(){c.textContent='Copia link'},2200)});
})();
/* Grafici tecnici (svg.ch con data-serie): linea verticale e riquadro con i valori del giorno, col mouse e col dito */
(function(){
  var MESI=['gen','feb','mar','apr','mag','giu','lug','ago','set','ott','nov','dic'];
  function num(v,d){if(v==null)return '—';return v.toLocaleString('it-IT',{minimumFractionDigits:d,maximumFractionDigits:d}).replace('-','−')}
  document.querySelectorAll('svg.ch').forEach(function(svg){
    var s=JSON.parse(svg.getAttribute('data-serie')),g=s.geo,W=g[0],H=g[1],PL=g[2],PR=g[3],PT=g[4],PB=g[5],n=s.v.length;
    var tt=svg.parentNode.querySelector('.tt'),cur=svg.querySelector('.cur');
    function mostra(ev){
      var r=svg.getBoundingClientRect(),cx=(ev.touches?ev.touches[0].clientX:ev.clientX);
      var x=(cx-r.left)/r.width*W,i=Math.round((x-PL)/(W-PL-PR)*(n-1));
      if(i<0||i>=n){nascondi();return}
      var X=PL+(W-PL-PR)*i/(n-1);cur.setAttribute('x1',X);cur.setAttribute('x2',X);svg.classList.add('on');
      var d=s.d[i].split('-');
      tt.innerHTML='<b>'+(+d[2])+' '+MESI[+d[1]-1]+' '+d[0]+'</b><i style="background:var(--c-p)"></i>Prezzo '+num(s.v[i],s.dec)+'<br><i style="background:var(--c-a)"></i>Media 50 '+num(s.a[i],s.dec)+'<br><i style="background:var(--c-b)"></i>Media 200 '+num(s.b[i],s.dec);
      tt.hidden=false;var px=X/W*r.width,w=tt.offsetWidth;tt.style.left=Math.max(0,Math.min(r.width-w,px>r.width/2?px-w-12:px+12))+'px';
    }
    function nascondi(){tt.hidden=true;svg.classList.remove('on')}
    svg.addEventListener('mousemove',mostra);svg.addEventListener('mouseleave',nascondi);
    svg.addEventListener('touchstart',mostra,{passive:true});svg.addEventListener('touchmove',mostra,{passive:true});svg.addEventListener('touchend',nascondi);
  });
})();
