/* Vales e impresión de tickets de Rebelión.
   El vale se dibuja como imagen (384 px = 48 mm de la POS-58): la tipografía y el tamaño que se
   eligen en Ajustes salen tal cual en el papel y la vista previa es idéntica. */
(function(){
const W=384;

function partir(ctx,texto,maxAncho){
  const lineas=[];
  texto.split('\n').forEach(parrafo=>{
    let actual='';
    parrafo.split(/\s+/).filter(Boolean).forEach(pal=>{
      const prueba=actual?actual+' '+pal:pal;
      if(ctx.measureText(prueba).width<=maxAncho||!actual)actual=prueba;
      else{lineas.push(actual);actual=pal}
    });
    if(actual)lineas.push(actual);
  });
  return lineas.length?lineas:[''];
}

function fuente(cfg,px,negrita){return `${negrita?'bold ':''}${px}px ${cfg.fuente}`}

/* Achica la letra si una sola palabra no entra en el ancho disponible. */
function ajustar(ctx,cfg,texto,px,negrita,maxAncho){
  let t=px;
  for(;t>12;t-=2){
    ctx.font=fuente(cfg,t,negrita);
    if(texto.split(/\s+/).every(p=>ctx.measureText(p).width<=maxAncho))break;
  }
  return t;
}

function dibujarVale(vale,cfg,logoImg){
  const pad=14,ancho=W-pad*2;
  const c=document.createElement('canvas');c.width=W;c.height=10;
  const ctx=c.getContext('2d');
  const mayus=s=>cfg.mayusculas?String(s).toLocaleUpperCase('es'):String(s);
  const bloques=[];  // {lineas,px,negrita,alto}
  let y=14;
  let logoAlto=0,logoAncho=0;
  if(cfg.logo&&logoImg&&logoImg.naturalWidth){
    logoAncho=Math.min(W,Math.round(cfg.logo_mm*8));
    logoAlto=Math.round(logoImg.naturalHeight*logoAncho/logoImg.naturalWidth);
    y+=logoAlto+12;
  }
  const linea=(texto,px,negrita)=>{
    const t=ajustar(ctx,cfg,texto,px,negrita,ancho);
    ctx.font=fuente(cfg,t,negrita);
    const lineas=partir(ctx,texto,ancho),h=Math.round(t*1.18);
    bloques.push({lineas,px:t,negrita,y:y,h});
    y+=h*lineas.length+10;
  };
  if(cfg.evento&&vale.evento){linea(mayus(vale.evento),cfg.tamano_evento,true);y+=4}
  const yRaya1=y-6;
  y+=6;
  linea(mayus(vale.item),cfg.tamano,cfg.negrita);
  if(cfg.pie)linea(cfg.pie,Math.max(16,Math.round(cfg.tamano_evento*0.8)),false);
  const yRaya2=y;
  y+=26;
  c.height=Math.max(60,Math.round(y));
  const g=c.getContext('2d');
  g.fillStyle='#fff';g.fillRect(0,0,W,c.height);
  g.fillStyle='#000';g.textAlign='center';g.textBaseline='top';
  if(logoAlto)g.drawImage(logoImg,Math.round((W-logoAncho)/2),14,logoAncho,logoAlto);
  bloques.forEach(b=>{
    g.font=fuente(cfg,b.px,b.negrita);
    b.lineas.forEach((l,i)=>g.fillText(l,W/2,b.y+i*b.h));
  });
  g.lineWidth=3;g.setLineDash([10,7]);
  [yRaya1,yRaya2].forEach((yy,i)=>{if(i===0&&!(cfg.evento&&vale.evento))return;g.beginPath();g.moveTo(pad,yy);g.lineTo(W-pad,yy);g.stroke()});
  return c;
}

/* Vale como texto grande para impresoras que no soportan imágenes: partes {texto, escala, negrita}. */
function envolver(texto,cols){
  const out=[];let act='';
  String(texto).split(/\s+/).filter(Boolean).forEach(p=>{
    while(p.length>cols){if(act){out.push(act);act=''}out.push(p.slice(0,cols));p=p.slice(cols)}
    const t=act?act+' '+p:p;
    if(t.length<=cols)act=t;else{out.push(act);act=p}
  });
  if(act)out.push(act);return out.join('\n');
}
function valeTexto(v,cfg){
  const esc=Math.max(1,Math.min(6,Math.round(cfg.tamano/20)));
  const mayus=s=>cfg.mayusculas?String(s).toLocaleUpperCase('es'):String(s);
  const partes=[];
  if(cfg.evento&&v.evento)partes.push({texto:envolver(mayus(v.evento),32),escala:1,negrita:true});
  partes.push({texto:envolver(mayus(v.item),Math.floor(32/esc)),escala:esc,negrita:!!cfg.negrita});
  if(cfg.pie)partes.push({texto:envolver(cfg.pie,32),escala:1,negrita:false});
  return partes;
}

function cargarLogo(url){
  return new Promise(res=>{const i=new Image();i.onload=()=>res(i);i.onerror=()=>res(null);i.src=url});
}

function logoParaTexto(img,mm){
  if(!img||!img.naturalWidth)return null;
  try{
    const w=Math.max(80,Math.min(384,Math.round(mm*8)));
    const c=document.createElement('canvas');c.width=w;c.height=Math.max(1,Math.round(img.naturalHeight*w/img.naturalWidth));
    const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height);x.drawImage(img,0,0,c.width,c.height);
    return c.toDataURL('image/png');
  }catch(e){return null}
}

/* Impresión desde el navegador (PC): iframe oculto con @page de 57 mm. */
function imprimirIframe(cuerpo,extraCss){
  return new Promise(res=>{
    const f=document.createElement('iframe');
    f.style.cssText='position:fixed;right:0;bottom:0;width:0;height:0;border:0;visibility:hidden';
    f.srcdoc='<!doctype html><html><head><meta charset="utf-8"><style>@page{size:57mm auto;margin:0}*{box-sizing:border-box}body{margin:0;background:#fff}'+(extraCss||'')+'</style></head><body>'+cuerpo+'</body></html>';
    f.onload=()=>{setTimeout(()=>{try{f.contentWindow.focus();f.contentWindow.print()}catch(e){}
      setTimeout(()=>{f.remove();res()},1500)},200)};
    document.body.appendChild(f);
  });
}

async function imprimirVales(vales,cfg){
  const ap=window.AndroidPrinter;
  const modo=ap&&typeof ap.imageMode==='function'?ap.imageMode():'gsv0';
  if(ap&&modo==='texto'&&typeof ap.printValesTexto==='function'){
    ap.printValesTexto(JSON.stringify(vales.map(v=>valeTexto(v,cfg))));
    return vales.length;
  }
  const logo=cfg.logo?await cargarLogo(cfg.logo_url):null;
  const imgs=vales.map(v=>dibujarVale(v,cfg,logo).toDataURL('image/png'));
  if(ap){
    if(typeof ap.printImages==='function')ap.printImages(JSON.stringify(imgs));
    else imgs.forEach(d=>ap.printTicket(' ',d));   // APK anterior: un vale por vez
    return imgs.length;
  }
  const cuerpo=imgs.map(d=>'<img src="'+d+'" style="display:block;width:48mm;margin:0 auto;page-break-after:always">').join('');
  await imprimirIframe(cuerpo,'');
  return imgs.length;
}

async function imprimirComprobante(texto,fs,cfg){
  const ap=window.AndroidPrinter;
  if(ap){
    const logo=cfg.logo?logoParaTexto(await cargarLogo(cfg.logo_url),cfg.logo_mm):null;
    ap.printTicket(texto,logo);return 1;
  }
  const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
  await imprimirIframe('<pre style="font-family:\'Courier New\',monospace;white-space:pre;margin:0;padding:2mm 4.5mm;line-height:1.25;color:#000;font-size:'+fs+'px">'+esc(texto)+'</pre>','');
  return 1;
}

/* data = respuesta de /ventas/<id>/imprimir.json */
async function imprimirVenta(data){
  data.vale.logo_url=data.logo_url;
  if(data.modo==='vale')return imprimirVales(data.vales,data.vale);
  return imprimirComprobante(data.texto,data.fs,data.vale);
}

window.RebelionVale={dibujarVale,cargarLogo,imprimirVales,imprimirComprobante,imprimirVenta};
})();
