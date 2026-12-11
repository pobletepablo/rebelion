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

/* La impresora térmica solo imprime negro o blanco: las fotos se pasan a puntos (tramado Floyd–Steinberg)
   y así la vista previa es idéntica al papel. contraste: 100 = sin cambios · claridad: 0..100 (aclara hacia el blanco). */
function tramar(canvas,contraste,claridad){
  const w=canvas.width,h=canvas.height,x=canvas.getContext('2d');
  const id=x.getImageData(0,0,w,h),d=id.data,g=new Float32Array(w*h);
  const k=(contraste||100)/100,cl=Math.max(0,Math.min(100,claridad||0))/100;
  for(let i=0;i<w*h;i++){
    const a=d[i*4+3]/255;
    let v=(0.299*d[i*4]+0.587*d[i*4+1]+0.114*d[i*4+2])*a+255*(1-a);
    v=(v-128)*k+128;v=v+(255-v)*cl;
    g[i]=v<0?0:(v>255?255:v);
  }
  for(let yy=0;yy<h;yy++)for(let xx=0;xx<w;xx++){
    const i=yy*w+xx,viejo=g[i],nuevo=viejo<128?0:255,err=viejo-nuevo;
    if(xx+1<w)g[i+1]+=err*7/16;
    if(yy+1<h){if(xx>0)g[i+w-1]+=err*3/16;g[i+w]+=err*5/16;if(xx+1<w)g[i+w+1]+=err*1/16}
    d[i*4]=d[i*4+1]=d[i*4+2]=nuevo;d[i*4+3]=255;
  }
  x.putImageData(id,0,0);return canvas;
}

/* Imagen escalada a un ancho (con alto proporcional), sobre blanco y tramada. */
function logoTramado(img,anchoPx){
  const alto=Math.max(1,Math.round(img.naturalHeight*anchoPx/img.naturalWidth));
  const c=document.createElement('canvas');c.width=anchoPx;c.height=alto;
  const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,anchoPx,alto);x.drawImage(img,0,0,anchoPx,alto);
  return tramar(c,110,0);
}

/* La misma imagen como fondo: recortada para llenar todo el ticket, aclarada y tramada. */
function pintarFondo(g,img,w,h,cfg){
  const c=document.createElement('canvas');c.width=w;c.height=h;
  const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,w,h);
  const s=Math.max(w/img.naturalWidth,h/img.naturalHeight),dw=img.naturalWidth*s,dh=img.naturalHeight*s;
  x.drawImage(img,(w-dw)/2,(h-dh)/2,dw,dh);
  tramar(c,cfg.fondo_contraste||130,cfg.fondo_claridad==null?55:cfg.fondo_claridad);
  g.drawImage(c,0,0);
}

/* Con fondo, cada texto lleva un borde blanco para que se lea sobre los puntos. */
function textoSobreFondo(g,cfg,texto,x,y,px){
  if(cfg.fondo){
    g.save();g.lineJoin='round';g.strokeStyle='#fff';g.lineWidth=Math.max(5,Math.round(px*0.3));
    g.strokeText(texto,x,y);g.restore();
  }
  g.fillText(texto,x,y);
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
  let logoCv=null;
  if(cfg.logo&&logoImg&&logoImg.naturalWidth){
    logoAncho=Math.min(W,Math.round(cfg.logo_mm*8));
    logoCv=logoTramado(logoImg,logoAncho);
    logoAlto=logoCv.height;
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
  if(vale.items){
    /* Vale único de la venta: una línea por producto ("2 x Fernet con coca"), alineadas a la izquierda. */
    const px=cfg.tamano_lista||30;
    vale.items.forEach(it=>{
      const texto=mayus(it.n+' x '+it.nombre);
      const t=ajustar(ctx,cfg,texto,px,cfg.negrita,ancho);
      ctx.font=fuente(cfg,t,cfg.negrita);
      const lineas=partir(ctx,texto,ancho),h=Math.round(t*1.18);
      bloques.push({lineas,px:t,negrita:cfg.negrita,y:y,h,izq:true});
      y+=h*lineas.length+8;
    });
    y+=2;
  }else linea(mayus(vale.item),cfg.tamano,cfg.negrita);
  if(cfg.pie)linea(cfg.pie,Math.max(16,Math.round(cfg.tamano_evento*0.8)),false);
  const yRaya2=y;
  y+=26;
  c.height=Math.max(60,Math.round(y));
  const g=c.getContext('2d');
  g.fillStyle='#fff';g.fillRect(0,0,W,c.height);
  if(cfg.fondo&&logoImg&&logoImg.naturalWidth)pintarFondo(g,logoImg,W,c.height,cfg);
  g.fillStyle='#000';g.textAlign='center';g.textBaseline='top';
  if(logoCv){
    const lx=Math.round((W-logoAncho)/2);
    if(cfg.fondo){g.fillStyle='#fff';g.fillRect(lx-6,8,logoAncho+12,logoAlto+12);g.fillStyle='#000'}
    g.drawImage(logoCv,lx,14);
  }
  bloques.forEach(b=>{
    g.font=fuente(cfg,b.px,b.negrita);
    g.textAlign=b.izq?'left':'center';
    b.lineas.forEach((l,i)=>textoSobreFondo(g,cfg,l,b.izq?pad:W/2,b.y+i*b.h,b.px));
  });
  g.setLineDash([10,7]);
  [yRaya1,yRaya2].forEach((yy,i)=>{
    if(i===0&&!(cfg.evento&&vale.evento))return;
    if(cfg.fondo){g.strokeStyle='#fff';g.lineWidth=9;g.beginPath();g.moveTo(pad,yy);g.lineTo(W-pad,yy);g.stroke()}
    g.strokeStyle='#000';g.lineWidth=3;g.beginPath();g.moveTo(pad,yy);g.lineTo(W-pad,yy);g.stroke();
  });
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
  if(v.items){
    const e2=(cfg.tamano_lista||30)>=44?2:1;
    partes.push({texto:v.items.map(it=>envolver(mayus(it.n+' x '+it.nombre),Math.floor(32/e2))).join('\n'),escala:e2,negrita:!!cfg.negrita});
  }else partes.push({texto:envolver(mayus(v.item),Math.floor(32/esc)),escala:esc,negrita:!!cfg.negrita});
  if(cfg.pie)partes.push({texto:envolver(cfg.pie,32),escala:1,negrita:false});
  return partes;
}

/* Comprobante dibujado como imagen (se usa cuando hay fondo): mismo texto del comprobante, en letra monoespaciada. */
function dibujarComprobante(texto,cfg,img,cols){
  const pad=8,lineas=String(texto).replace(/\r/g,'').split('\n');
  const c=document.createElement('canvas');c.width=W;c.height=10;
  const ctx=c.getContext('2d');
  const maxCols=Math.max(cols||32,...lineas.map(l=>l.length));
  const pila='"Courier New",Courier,"Liberation Mono",monospace';
  let px=Math.max(10,Math.min(28,Math.floor((W-pad*2)/(0.6*maxCols))));
  for(;px>8;px--){ctx.font=px+'px '+pila;if(ctx.measureText('M').width*maxCols<=W-pad*2)break}
  const lh=Math.round(px*1.3);
  let y=12,logoCv=null;
  if(cfg.logo&&img&&img.naturalWidth){
    const lw=Math.min(W,Math.round(cfg.logo_mm*8));
    logoCv=logoTramado(img,lw);y+=logoCv.height+12;
  }
  const y0=y;
  c.height=Math.round(y0+lineas.length*lh+28);
  const g=c.getContext('2d');
  g.fillStyle='#fff';g.fillRect(0,0,W,c.height);
  if(cfg.fondo&&img&&img.naturalWidth)pintarFondo(g,img,W,c.height,cfg);
  if(logoCv){
    const lx=Math.round((W-logoCv.width)/2);
    if(cfg.fondo){g.fillStyle='#fff';g.fillRect(lx-6,6,logoCv.width+12,logoCv.height+12)}
    g.drawImage(logoCv,lx,12);
  }
  g.fillStyle='#000';g.textAlign='left';g.textBaseline='top';g.font=px+'px '+pila;
  lineas.forEach((l,i)=>{if(l.trim())textoSobreFondo(g,cfg,l,pad,y0+i*lh,px)});
  return c;
}

function cargarLogo(url){
  return new Promise(res=>{const i=new Image();i.onload=()=>res(i);i.onerror=()=>res(null);i.src=url});
}

function logoParaTexto(img,mm){
  if(!img||!img.naturalWidth)return null;
  try{
    const w=Math.max(80,Math.min(384,Math.round(mm*8)));
    return logoTramado(img,w).toDataURL('image/png');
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
  if(!vales||!vales.length)return 0;
  const ap=window.AndroidPrinter;
  const modo=ap&&typeof ap.imageMode==='function'?ap.imageMode():'gsv0';
  if(ap&&modo==='texto'&&typeof ap.printValesTexto==='function'){
    ap.printValesTexto(JSON.stringify(vales.map(v=>valeTexto(v,cfg))));
    return vales.length;
  }
  const logo=(cfg.logo||cfg.fondo)?await cargarLogo(cfg.logo_url):null;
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

async function imprimirComprobante(texto,fs,cfg,cols){
  const ap=window.AndroidPrinter;
  if(cfg.fondo){   // con fondo, el comprobante se imprime como imagen
    const img=await cargarLogo(cfg.logo_url);
    const url=dibujarComprobante(texto,cfg,img,cols).toDataURL('image/png');
    if(ap){
      if(typeof ap.printImages==='function')ap.printImages(JSON.stringify([url]));else ap.printTicket(' ',url);
      return 1;
    }
    await imprimirIframe('<img src="'+url+'" style="display:block;width:48mm;margin:0 auto">','');
    return 1;
  }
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
  if(data.imprimir===false)return 0;      // todos los productos de la venta están marcados "No se imprime"
  if(data.modo==='vale')return imprimirVales(data.vales,data.vale);
  return imprimirComprobante(data.texto,data.fs,data.vale,data.cols);
}

window.RebelionVale={dibujarVale,dibujarComprobante,cargarLogo,imprimirVales,imprimirComprobante,imprimirVenta};
})();
