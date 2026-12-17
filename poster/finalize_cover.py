#!/usr/bin/env python3
"""Finalize the 2400x1800 (4:3) SDU Qingdao × Jinan Bilibili cover.
Source: master_2400x1800_raw.png rendered from cover.html by render_cover.js.
Outputs: top-level 4:3 upload JPEG + lossless PNG, optional 16:9 safe crop, 1200x900 preview.
"""
from pathlib import Path
from PIL import Image, ImageCms
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
raw=Image.open(HERE/'master_2400x1800_raw.png').convert('RGB')
assert raw.size==(2400,1800)
# very subtle monochrome film grain (sigma 0.8 / 255): adds texture without hurting title crispness
arr=np.asarray(raw).astype(np.float32)
rng=np.random.default_rng(20261217)
noise=rng.normal(0.0,0.8,(1800,2400,1)).astype(np.float32)
arr=np.clip(arr+noise,0,255).astype(np.uint8)
final=Image.fromarray(arr,'RGB')
icc=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
# master / upload files
png=ROOT/'SDU_Qingdao_Jinan_Cover_4x3_2400x1800.png'
final.save(png,format='PNG',optimize=True,icc_profile=icc)
jpg=ROOT/'SDU_Qingdao_Jinan_Cover_4x3_2400x1800.jpg'
final.save(jpg,format='JPEG',quality=95,subsampling=0,optimize=True,progressive=True,icc_profile=icc)
# Bilibili also uses a 16:9 rendition on playback pages; exact central safe crop (y225..1575) of the same design
safe=final.crop((0,225,2400,1575))
jpg169=ROOT/'SDU_Qingdao_Jinan_Cover_16x9_2400x1350.jpg'
safe.save(jpg169,format='JPEG',quality=95,subsampling=0,optimize=True,progressive=True,icc_profile=icc)
png169=ROOT/'SDU_Qingdao_Jinan_Cover_16x9_2400x1350.png'
safe.save(png169,format='PNG',optimize=True,icc_profile=icc)
# feed / proof thumbnails
final.resize((1200,900),Image.Resampling.LANCZOS).save(HERE/'cover_preview_1200x900.jpg',format='JPEG',quality=93,subsampling=0,optimize=True,icc_profile=icc)
final.resize((480,360),Image.Resampling.LANCZOS).save(HERE/'cover_preview_480x360.jpg',format='JPEG',quality=93,optimize=True,icc_profile=icc)
print('4x3',final.size,'mode',final.mode,'grain_sigma 0.8')
for p in [jpg,png,jpg169,png169]: print(p.name,p.stat().st_size,'bytes')
