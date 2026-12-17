#!/usr/bin/env python3
"""《山海之间 · 济南篇：钟鸣泉城》— camera choreography for Jinan Central Campus.

Timeline: 45.0 s @24fps = 1080 frames.
  intro   0..119  (120 f)  motion graphics
  j01     120..209 ( 90 f)  PROLOGUE · 全景
  j02     210..299 ( 90 f)  正南门 · 怀抱
  j03     300..419 (120 f)  大成广场 · 水木清华
  j04     420..509 ( 90 f)  文理图书馆 · 大城之书
  j05     510..599 ( 90 f)  知新楼 · 钟鸣
  j06     600..689 ( 90 f)  文渊林 · 法桐隧道
  j07     690..779 ( 90 f)  体育场 · 刀片体育馆
  j08     780..869 ( 90 f)  稷下广场 · 智泉叠水
  j09     870..989 (120 f)  终章 · 山高水长
  endcard 990..1079 ( 90 f)  motion graphics
"""
import os,sys
HERE=os.path.dirname(os.path.abspath(__file__))
ROOT=os.path.dirname(HERE)
COMMON=os.path.join(HERE,'common')
OUT=os.path.join(HERE,'jinan')
if COMMON not in sys.path: sys.path.insert(0,COMMON)
from film_lib import *

def j01_prologue(p):
    e=sm(p); T=(-4,-38,0)
    return S(orbit(T,lerp(1300,1150,e),lerp(30.4,25,e),lerp(33.7,30.5,e)),T,36.0,roll=lerp(-0.8,0.0,e))

def j02_southgate(p):
    e=sm(p); T=(-21,-455,8)
    loc=lerp3((-30,-555,32.0),(-21,-526,20.5),e)
    return S(loc,T,lerp(27.0,29.0,e),roll=lerp(-0.4,0.0,e))

def j03_dacheng(p):
    e=sm(p)
    loc=lerp3((-21,-425,3.0),(-21,-370,7.4),e)
    T=lerp3((-20,-310,14),(-20,-190,47),e)
    return S(loc,T,lerp(23.0,26.0,e),roll=lerp(-0.4,0.0,e))

def j04_library(p):
    e=sm(p); T=(-20,-266,14)
    return S(orbit(T,lerp(170,128,e),lerp(-55,-15,e),lerp(17,13,e)),T,lerp(38.0,36.0,e),roll=lerp(0.7,0.0,e))

def j05_zhixin(p):
    e=sm(p); T=(-15,32,70)
    return S(orbit(T,lerp(300,260,e),lerp(12,-12,e),lerp(-3.4,8.0,e)),T,lerp(30.0,29.5,e),roll=lerp(-0.6,0.0,e))

def j06_wenyuan(p):
    e=sm(p)
    loc=lerp3((-128,-150,3.2),(-128,-195,4.0),e)
    T=lerp3((-128,-265,8.0),(-128,-270,10.0),e)
    return S(loc,T,21.0,roll=lerp(0.4,0.0,e))

def j07_sports(p):
    e=sm(p); T=(-50,130,22)
    return S(orbit(T,lerp(205,175,e),lerp(78,62,e),lerp(27,24,e)),T,lerp(32.0,31.5,e),roll=lerp(0.9,0.0,e))

def j08_jixia(p):
    e=sm(p); T=(-236,260,4)
    return S(orbit(T,lerp(92,68,e),lerp(136,110,e),lerp(30,20,e)),T,lerp(30.0,28.5,e),roll=lerp(-0.6,0.0,e))

def j09_finale(p):
    e=sm(p)
    loc=lerp3((125,-445,200),(520,-920,620),e)
    T=lerp3((-15,25,62),(-4,-38,10),e)
    return S(loc,T,lerp(30.0,35.0,e),roll=lerp(0.3,0.0,e))

SHOTS=[
 dict(key='j01_prologue', start=120,dur=90, fn=j01_prologue, name='PROLOGUE · 全景'),
 dict(key='j02_southgate', start=210,dur=90, fn=j02_southgate, name='正南门 · 怀抱'),
 dict(key='j03_dacheng', start=300,dur=120,fn=j03_dacheng, name='大成广场 · 水木清华'),
 dict(key='j04_library', start=420,dur=90, fn=j04_library, name='文理图书馆 · 大城之书'),
 dict(key='j05_zhixin', start=510,dur=90, fn=j05_zhixin, name='知新楼 · 钟鸣'),
 dict(key='j06_wenyuan', start=600,dur=90, fn=j06_wenyuan, name='文渊林 · 法桐隧道'),
 dict(key='j07_sports', start=690,dur=90, fn=j07_sports, name='体育场 · 刀片体育馆'),
 dict(key='j08_jixia', start=780,dur=90, fn=j08_jixia, name='稷下广场 · 智泉叠水'),
 dict(key='j09_finale', start=870,dur=120,fn=j09_finale, name='终章 · 山高水长'),
]
make_shots(SHOTS)

if __name__=='__main__':
    blend=os.path.join(ROOT,'Jinan','Shandong_University_Jinan_Center_Campus.blend')
    run(SHOTS, blend, OUT)
