"""Local BiRefNet inference using reviewed vendored architecture, without remote model code."""
import json
import os
from pathlib import Path
import sys

os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRANSFORMERS_OFFLINE']='1'
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
request=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import torch
import numpy as np
from PIL import Image
from torchvision import transforms
from safetensors.torch import load_file
from app.vendor.birefnet.model import BiRefNet
from app.vendor.birefnet.BiRefNet_config import BiRefNetConfig

torch.set_grad_enabled(False)
model=BiRefNet(config=BiRefNetConfig(bb_pretrained=False))
model.load_state_dict(load_file(request['weights']),strict=True)
device='cuda' if torch.cuda.is_available() else 'cpu'
model=model.eval().to(device)
image=Image.open(request['input']).convert('RGB')
size=request['resolution']
transform=transforms.Compose([transforms.Resize((size,size)),transforms.ToTensor(),transforms.Normalize([.485,.456,.406],[.229,.224,.225])])
inputs=transform(image).unsqueeze(0).to(device)
# The verified installed runtime uses CUDA 12.8 and supports the RTX 5060 Ti.
with torch.autocast(device_type=device,enabled=device=='cuda',dtype=torch.float16):
    mask=model(inputs)[-1].sigmoid().float().cpu()[0,0]
Image.fromarray((mask.clamp(0,1).numpy()*255).round().astype(np.uint8)).resize(image.size,Image.Resampling.LANCZOS).save(request['output'])
