import os, json
from unittest import mock
os.environ["GEMINI_API_KEY"]="x"
import ia
of=[{"titulo":f"Practica {t}","url":f"u{i}","detalle":""} for i,t in enumerate(["Informatica","Enfermeria","Soporte TI","Kinesiologia","Desarrollo web"])]
def resp(txt, ok=True, code=200):
    m=mock.Mock(ok=ok,status_code=code); m.json.return_value={"candidates":[{"content":{"parts":[{"text":txt}]}}]}; return m
with mock.patch("ia.requests.post",return_value=resp("[2, 4]")) as post:
    si,no=ia.filtrar_carrera("Informatica",of)
    assert [o["url"] for o in si]==["u0","u2","u4"] and [o["url"] for o in no]==["u1","u3"]
    ia.filtrar_carrera("informatica",of); assert post.call_count==1  # usa la memoria
    print(post.call_args.kwargs["json"]["contents"][0]["parts"][0]["text"])
ia.VEREDICTOS.clear()
for malo in [resp("",False,404), resp("no sé"), resp("[9]"), resp("[1,2,3,4,5]"), resp('{"a":1}')]:
    with mock.patch("ia.requests.post",return_value=malo):
        si,no=ia.filtrar_carrera("informatica",of); assert len(si)==5 and no==[], malo
del os.environ["GEMINI_API_KEY"]
assert ia.filtrar_carrera("informatica",of)==(of,[])
os.environ["GEMINI_API_KEY"]="x"
with mock.patch("ia.requests.post",return_value=resp("Requisitos **clave**")):
    assert ia.resumir("u","t",{},"d")=="Requisitos clave"
print("OK")
