"""Estilo compartido por las tres pantallas."""

HEAD = """<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700&family=Instrument+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{color-scheme:dark;--fondo:#0f1513;--tinta:#e9efec;--suave:#93a19b;--linea:#26302c;--campo:#18201d;--acento:#9dacff;--marca:#d6ee4f}
*{box-sizing:border-box}
body{margin:0 auto;max-width:780px;padding:3rem 1.25rem 4rem;background:var(--fondo);color:var(--tinta);
 font:400 1rem/1.6 "Instrument Sans",system-ui,sans-serif}
h1,h2{font-family:"Bricolage Grotesque",system-ui,sans-serif;line-height:1.12;letter-spacing:-.02em}
h1{font-size:clamp(1.9rem,5vw,2.7rem);margin:1.5rem 0 .4rem} h2{font-size:1.25rem;margin:2.5rem 0 .75rem}
a{color:var(--acento);text-underline-offset:3px}
:focus-visible{outline:2px solid var(--acento);outline-offset:2px}
input,select,button{font:inherit;color:inherit}
input{width:100%;padding:.75rem 1.1rem;border:1px solid transparent;border-radius:999px;background:var(--campo)}
button{cursor:pointer}
.buscar{display:flex;gap:.5rem}
.buscar input{flex:1;min-width:0;border-color:var(--linea)}
.buscar button,.boton{border:0;border-radius:999px;background:var(--marca);color:#0f1513;padding:.75rem 1.5rem;
 font-weight:600;text-decoration:none;display:inline-block}
.inicio{padding-top:22vh} .inicio h1{font-size:clamp(2.4rem,8vw,4.2rem);margin:0 0 1.5rem}
mark{background:var(--marca);color:#0f1513;padding:0 .25em;border-radius:3px}
.suave{color:var(--suave);margin:0 0 1.5rem}
.filtros{display:flex;flex-wrap:wrap;gap:.75rem;margin:.9rem 0 1.5rem;align-items:flex-end}
.filtros label{font-size:.8rem;color:var(--suave)}
.filtros select{display:block;max-width:13rem;margin-top:.2rem;padding:.4rem .8rem;border:1px solid var(--linea);
 border-radius:999px;background:var(--fondo);color:var(--tinta);font-size:.9rem}
.filtros button{border:0;background:none;color:var(--acento);padding:.45rem 0;font-size:.9rem}
ul{list-style:none;padding:0;margin:0;border-top:1px solid var(--linea)}
li{position:relative;padding:1.15rem 0;border-bottom:1px solid var(--linea)}
li[hidden]{display:none}
li a{display:block;color:var(--tinta);font-weight:600;font-size:1.1rem;line-height:1.35;text-decoration:none}
li a::after{content:"";position:absolute;inset:0}
li:hover a{color:var(--acento)}
.meta{display:flex;flex-wrap:wrap;gap:.15rem 1.1rem;margin-top:.35rem;color:var(--suave);font-size:.9rem}
.meta mark{color:#0f1513}
dl{display:grid;grid-template-columns:9rem 1fr;margin:1.5rem 0;border-top:1px solid var(--linea)}
dt,dd{margin:0;padding:.65rem 0;border-bottom:1px solid var(--linea)}
dt{color:var(--suave)} dd{white-space:pre-line;overflow-wrap:anywhere}
.texto{white-space:pre-line;max-width:68ch;overflow-wrap:anywhere}
footer{margin-top:2rem;color:var(--suave);font-size:.9rem}
footer a{margin-right:.9rem}
@media (max-width:520px){body{padding-top:1.5rem}.inicio{padding-top:14vh}.buscar{flex-direction:column}
 .filtros label,.filtros select{width:100%;max-width:none}.filtros label{width:calc(50% - .4rem)}dl{grid-template-columns:7rem 1fr}}
</style>"""
