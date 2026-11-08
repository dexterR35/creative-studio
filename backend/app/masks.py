from PIL import Image,ImageOps,ImageFilter
from .assets import asset_path,save_image

def refine_mask(store,payload):
    with Image.open(asset_path(store,payload.asset_id)) as im:mask=im.convert('L')
    if payload.operation=='invert':mask=ImageOps.invert(mask)
    elif payload.operation=='feather':mask=mask.filter(ImageFilter.GaussianBlur(payload.amount))
    elif payload.operation in {'expand','contract'} and payload.amount:
        # Odd kernel; white is visible/selected in all saved masks.
        mask=mask.filter((ImageFilter.MaxFilter if payload.operation=='expand' else ImageFilter.MinFilter)(payload.amount*2+1))
    elif payload.operation=='threshold':mask=mask.point(lambda p:255 if p>=128 else 0)
    return save_image(store,mask,name='Refined mask')
