#!/usr/bin/env python3
"""《山海之间 · 青岛篇：向海而书》— camera choreography for the Qingdao campus film.

Timeline: 45.0 s @24fps = 1080 frames.
  intro   0..119  (120 f)  motion graphics (separate)
  q01     120..209 ( 90 f)  PROLOGUE · 全景
  q02     210..299 ( 90 f)  西门 · 山海之门
  q03     300..419 (120 f)  图书馆 · 红瓦上的光
  q04     420..509 ( 90 f)  博物馆 · 鼎承古今
  q05     510..599 ( 90 f)  综合体育馆 · 碧波帆影
  q06     600..689 ( 90 f)  会文广场 · 双楼对置
  q07     690..779 ( 90 f)  华岗苑·振声苑 · 红瓦院落
  q08     780..869 ( 90 f)  凤凰居 · 红瓦生活区
  q09     870..989 (120 f)  终章 · 山海之间
  endcard 990..1079 ( 90 f)  motion graphics (separate)
"""
import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
ROOT=os.path.dirname(HERE)
COMMON=os.path.join(HERE,'common')
OUT=os.path.join(HERE,'qingdao')
if COMMON not in sys.path: sys.path.insert(0,COMMON)
from film_lib import *

def q01_prologue(p):
    e=sm(p)
    T=(54,-262,0)
    return S(orbit(T,lerp(1430,1290,e),lerp(22,30,e),lerp(32.8,28.5,e)),T,lerp(29.0,30.5,e),roll=lerp(-0.8,0.0,e))

def q02_westgate(p):
    e=sm(p)
    loc=lerp3((-330,64.5,22),(-220,64.5,8.5),e)
    T=lerp3((-174,64.5,7.0),(-70,64.5,24.0),e)
    return S(loc,T,lerp(28.5,26.0,e),roll=lerp(-0.8,0.0,e))

def q03_library(p):
    e=sm(p)
    T=(180,64,42)
    return S(orbit(T,lerp(300,235,e),lerp(-70,-25,e),lerp(8,4,e)),T,lerp(38.0,36.0,e),roll=lerp(1.0,0.0,e))

def q04_museum(p):
    e=sm(p)
    T=(72,-523,15)
    return S(orbit(T,lerp(150,118,e),lerp(-44,-10,e),lerp(8,13,e)),T,lerp(32.0,31.0,e),roll=lerp(-1.0,0.0,e))

def q05_sports(p):
    e=sm(p)
    T=(-111,-734,16)
    return S(orbit(T,lerp(102,150,e),lerp(-54,-12,e),lerp(1.6,10.5,e)),T,lerp(28.0,30.0,e),roll=lerp(1.0,0.0,e))

def q06_huiwen(p):
    e=sm(p)
    loc=lerp3((282,61.0,20.5),(358,62.0,11.5),e)
    T=lerp3((438,61,8.5),(438,61,8.0),e)
    return S(loc,T,lerp(29.0,28.0,e),roll=lerp(0.6,0.0,e))

def q07_courts(p):
    e=sm(p)
    T=(-25,-225,12)
    return S(orbit(T,lerp(240,195,e),lerp(-150,-122,e),lerp(15,22,e)),T,lerp(35.0,33.0,e),roll=lerp(0.8,0.0,e))

def q08_dorm(p):
    e=sm(p)
    T=(320,-820,12)
    return S(orbit(T,lerp(360,292,e),lerp(-148,-118,e),lerp(10,17,e)),T,lerp(33.0,31.0,e),roll=lerp(-0.8,0.0,e))

def q09_finale(p):
    e=sm(p)
    loc=lerp3((-40,-20,92),(525,-1290,720),e)
    T=lerp3((180,64,40),(60,-250,20),e)
    return S(loc,T,lerp(35.0,31.0,e),roll=lerp(0.4,0.0,e))

SHOTS=[
 dict(key='q01_prologue', start=120,dur=90, fn=q01_prologue, name='PROLOGUE · 全景'),
 dict(key='q02_westgate', start=210,dur=90, fn=q02_westgate, name='西门 · 山海之门'),
 dict(key='q03_library', start=300,dur=120,fn=q03_library, name='图书馆 · 红瓦上的光'),
 dict(key='q04_museum', start=420,dur=90, fn=q04_museum, name='博物馆 · 鼎承古今'),
 dict(key='q05_sports', start=510,dur=90, fn=q05_sports, name='综合体育馆 · 碧波帆影'),
 dict(key='q06_huiwen', start=600,dur=90, fn=q06_huiwen, name='会文广场 · 双楼对置'),
 dict(key='q07_courts', start=690,dur=90, fn=q07_courts, name='华岗苑·振声苑 · 红瓦院落'),
 dict(key='q08_dorm', start=780,dur=90, fn=q08_dorm, name='凤凰居 · 红瓦生活区'),
 dict(key='q09_finale', start=870,dur=120,fn=q09_finale, name='终章 · 山海之间'),
]
make_shots(SHOTS)

if __name__=='__main__':
    blend=os.path.join(ROOT,'Qingdao','Shandong_University_Qingdao_Campus.blend')
    run(SHOTS, blend, OUT)
