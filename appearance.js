const arMark='<svg role="img" aria-label="AutoRef" viewBox="0 0 1000 618"><path fill="currentColor" d="M0 618 359 24Q374 0 385 0H797C920 0 1000 88 1000 207Q1000 353 866 405L996 618H827L663 303H766C885 303 885 126 766 126H526L724 618H581L527 487H280L340 379H491L406 157 150 618Z"/></svg>'
const pinkDefault='#ff66aa'
const systemDark=matchMedia('(prefers-color-scheme: dark)')
function themeInk(hex,dark){
 // Keep arbitrary user colours readable on both the canvas and raised panels.
 const rgb=hex.match(/../g).slice(-3).map(v=>parseInt(v,16))
 const lum=a=>a.reduce((sum,n,i)=>sum+[.2126,.7152,.0722][i]*(n<=10?n/3294.6:((n/255+.055)/1.055)**2.4),0)
 const contrast=lum(rgb)>.22?'#1d1320':'#ffffff'
 let ink=rgb.slice()
 while(dark?lum(ink)<.38:lum(ink)>.145)ink=ink.map(n=>Math.round(.93*n+(dark?17.85:0)))
 // Preserve the selected hue unless it blends into the header or login card.
 let logo=rgb.slice()
 while(dark?lum(logo)<.17:lum(logo)>.29)logo=logo.map(n=>Math.round(.93*n+(dark?17.85:0)))
 return {ink:'rgb('+ink.join(',')+')',contrast,logo:'rgb('+logo.join(',')+')'}
}
function applyAppearance(){
 const root=document.documentElement
 const dark=prefs.appearance==='dark'||(prefs.appearance==='system'&&systemDark.matches)
 const accent=/^#[0-9a-f]{6}$/i.test(prefs.accent)?prefs.accent:pinkDefault
 const {ink,contrast,logo}=themeInk(accent.slice(1),dark)
 root.dataset.theme=dark?'dark':'light'
 root.dataset.size=prefs.textSize||'normal'
 root.style.setProperty('--accent',accent)
 root.style.setProperty('--logo-color',accent.toLowerCase()===pinkDefault?pinkDefault:logo)
 root.style.setProperty('--on-accent',contrast)
 root.style.setProperty('--ink-accent',accent===pinkDefault?(dark?'#ff8dc2':'#be2469'):ink)
 window.refreshPreviewControls?.()
}
systemDark.addEventListener('change',()=>{if(prefs?.appearance==='system')applyAppearance()})
function appearanceRows(){
 function setting(key,options,def){
  const local={[key]:prefs[key]||def}
  return choice(local,key,options,()=>{preference(local);refresh()})
 }
 const color=/^#[0-9a-f]{6}$/i.test(prefs.accent)?prefs.accent:pinkDefault
 const picker='<input type="color" aria-label="'+t('主题色','Accent')+'" value="'+color+'" oninput="prefs.accent=this.value;applyAppearance()" onchange="preference({accent:this.value})">'
 return line(t('外观','Appearance'),setting('appearance',{light:t('浅色','Light'),dark:t('深色','Dark'),system:t('跟随系统','System')},'light'))+
 line(t('主题色','Accent'),'<div class="accentControl">'+picker+B(t('恢复默认','Reset'),()=>{preference({accent:pinkDefault});refresh()},'plain small resetAccent')+'</div>')+
 line(t('字号','Text size'),setting('textSize',{small:t('小','Small'),normal:t('标准','Default'),large:t('大','Large')},'normal'))
}
