from typing import Annotated, Literal
from uuid import uuid4
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

def uid():
    return uuid4().hex

class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)

    @field_validator('*', mode='before')
    @classmethod
    def safe_text(cls, value):
        if isinstance(value, str) and any((ord(c) < 32 and c not in '\n\r\t') or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
            raise ValueError('Text contains unsupported control characters.')
        return value

    @field_validator('name', 'prompt', check_fields=False)
    @classmethod
    def nonblank_text(cls, value):
        if not value.strip():
            raise ValueError('Enter text with at least one visible character.')
        return value

class JobInput(StrictModel):
    @field_validator('width', 'height', 'steps', 'seed', 'factor', 'resolution', 'fps', 'feather', 'variations', check_fields=False, mode='before')
    @classmethod
    def integer_parameters(cls, value):
        if value is not None and type(value) is not int:
            raise ValueError('Use a whole number.')
        return value

    @field_validator('guidance', 'strength', 'duration', check_fields=False, mode='before')
    @classmethod
    def numeric_parameters(cls, value):
        if type(value) not in (int, float):
            raise ValueError('Use a number.')
        return value

class Generation(JobInput):
    prompt: str = Field(min_length=1, max_length=4000)
    negative_prompt: str = Field(default='', max_length=4000)
    model: Literal['sdxl', 'diagnostic', 'qwen21', 'qwen21-full', 'flux2-klein-4b', 'flux3-klein', 'flux3-klein-base', 'z-image-turbo'] = 'sdxl'
    width: int = Field(default=1024, ge=256, le=1536)
    height: int = Field(default=1024, ge=256, le=1536)
    steps: int = Field(default=25, ge=1, le=80)
    guidance: float = Field(default=7, ge=0, le=20)
    seed: int = Field(default=-1, ge=-1, le=4294967295)
    reference_ids: list[Annotated[str, Field(pattern=r'^[a-f0-9]{32}$')]] = Field(default_factory=list, max_length=4)

    @model_validator(mode='after')
    def dimensions(self):
        if self.reference_ids and self.model not in {'qwen21', 'qwen21-full', 'flux3-klein', 'flux3-klein-base'}:
            raise ValueError('Reference images are supported by Qwen Image and FLUX 3.')
        if len(set(self.reference_ids)) != len(self.reference_ids):
            raise ValueError('Choose each reference image only once.')
        if self.model in {'qwen21','flux2-klein-4b'}:
            self.steps = 4 if self.model=='flux2-klein-4b' else 8
            self.guidance = 1
            self.negative_prompt = ''
        elif self.model == 'flux3-klein':
            # Step-distilled: guidance is fixed; steps stay adjustable around the official 16.
            self.guidance = 1
            self.negative_prompt = ''
            if 'steps' not in self.model_fields_set:
                self.steps = 16
        elif self.model == 'z-image-turbo':
            # Turbo is distilled for guidance 1; steps stay adjustable around the official 8.
            self.guidance = 1
            self.negative_prompt = ''
            if 'steps' not in self.model_fields_set:
                self.steps = 8
        elif self.model == 'flux3-klein-base':
            if 'steps' not in self.model_fields_set:
                self.steps = 50
            if 'guidance' not in self.model_fields_set:
                self.guidance = 3.5
        elif self.model == 'qwen21-full':
            if 'steps' not in self.model_fields_set:
                self.steps = 40
            if 'guidance' not in self.model_fields_set:
                self.guidance = 1
        if self.width % 64 or self.height % 64 or self.width * self.height > 1572864:
            raise ValueError('Use multiples of 64, with at most 1,572,864 pixels.')
        if not self.prompt.strip():
            raise ValueError('Enter a prompt.')
        return self

class Transform(StrictModel):
    x: float = 0
    y: float = 0
    scale_x: float = Field(default=1, ge=-100, le=100)
    scale_y: float = Field(default=1, ge=-100, le=100)
    rotation: float = 0

class Layer(StrictModel):
    id: str = Field(default_factory=uid, pattern=r'^[a-zA-Z0-9_-]{1,80}$')
    type: Literal['image', 'text', 'shape']
    name: str = Field(default='Layer', max_length=150)
    asset_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}$')
    mask_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}$')
    mask_enabled: bool = True
    mask_feather: float = Field(default=0,ge=0,le=64)
    artboard_id: str | None = Field(default=None,pattern=r'^[a-f0-9]{32}$')
    brightness: float = Field(default=0,ge=-1,le=1)
    contrast: float = Field(default=0,ge=-100,le=100)
    saturation: float = Field(default=0,ge=-2,le=2)
    blur: float = Field(default=0,ge=0,le=50)
    visible: bool = True
    locked: bool = False
    opacity: float = Field(default=1, ge=0, le=1)
    blend_mode: Literal['source-over', 'multiply', 'screen', 'overlay', 'darken', 'lighten', 'difference', 'soft-light', 'hard-light', 'color-dodge', 'color-burn', 'lighter'] = 'source-over'
    transform: Transform = Field(default_factory=Transform)
    width: float = Field(default=400, gt=0, le=16384)
    height: float = Field(default=150, gt=0, le=16384)
    text: str = Field(default='Your headline', max_length=10000)
    fill: str = Field(default='#ead7a1', pattern=r'^#[0-9a-fA-F]{6}$')
    font_size: int = Field(default=80, ge=4, le=1000)
    font_family: Literal['Arial', 'Georgia', 'Verdana', 'Impact', 'Courier New'] = 'Arial'

class Artboard(StrictModel):
    id: str = Field(default_factory=uid,pattern=r'^[a-f0-9]{32}$')
    name: str = Field(default='Artboard',min_length=1,max_length=150)
    x: int = Field(default=0,ge=0,le=8192)
    y: int = Field(default=0,ge=0,le=8192)
    width: int = Field(default=1024,ge=64,le=8192)
    height: int = Field(default=1024,ge=64,le=8192)
    background: str | None = Field(default=None,pattern=r'^#[0-9a-fA-F]{6}$')

class Document(StrictModel):
    schema_version: Literal[1] = 1
    id: str = Field(default_factory=uid, pattern=r'^[a-f0-9]{32}$')
    name: str = Field(default='Untitled composition', min_length=1, max_length=150)
    width: int = Field(default=1024, ge=64, le=8192)
    height: int = Field(default=1024, ge=64, le=8192)
    layers: list[Layer] = Field(default_factory=list, max_length=200)
    generation_id: str | None = None
    artboards: list[Artboard] = Field(default_factory=list,max_length=30)

    @model_validator(mode='after')
    def unique_layers(self):
        if len({x.id for x in self.layers}) != len(self.layers):
            raise ValueError('Layer IDs must be unique.')
        ids={a.id for a in self.artboards}
        if len(ids)!=len(self.artboards):
            raise ValueError('Artboard IDs must be unique.')
        if any(l.artboard_id is not None and l.artboard_id not in ids for l in self.layers):
            raise ValueError('Layer references an unknown artboard.')
        if any(a.x+a.width>self.width or a.y+a.height>self.height for a in self.artboards):
            raise ValueError('Artboards must fit inside the document canvas.')
        if self.width*self.height>40_000_000:
            raise ValueError('Canvas is limited to 40 megapixels.')
        return self

class Campaign(StrictModel):
    id: str = Field(default_factory=uid, pattern=r'^[a-f0-9]{32}$')
    name: str = Field(min_length=1, max_length=150)
    description: str = Field(default='', max_length=2000)
    document_ids: list[str] = Field(default_factory=list, max_length=100)

class Preset(StrictModel):
    id: str = Field(default_factory=uid, pattern=r'^[a-f0-9]{32}$')
    name: str = Field(min_length=1, max_length=150)
    kind: Literal['style', 'character'] = 'style'
    prompt: str = Field(default='', max_length=4000)
    notes: str = Field(default='', max_length=4000)

class Editing(Generation):
    model: Literal['sdxl', 'diagnostic', 'qwen21', 'qwen21-full', 'flux3-klein', 'flux3-klein-base'] = 'sdxl'
    asset_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    mask_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}$')
    operation: Literal['inpaint', 'image-to-image', 'upscale'] = 'inpaint'
    strength: float = Field(default=.85, ge=.1, le=1)
    feather: int = Field(default=8, ge=0, le=64)
    factor: Literal[2, 4] = 2

class EditingVariations(Editing):
    model: Literal['qwen21', 'qwen21-full', 'flux3-klein', 'flux3-klein-base'] = 'qwen21-full'
    operation: Literal['inpaint', 'image-to-image'] = 'inpaint'
    variations: Literal[1, 3] = 1

    @model_validator(mode='after')
    def require_selection(self):
        if self.operation == 'inpaint' and not self.mask_id:
            raise ValueError('Select an area before generating a fill.')
        return self

class BackgroundRemoval(JobInput):
    asset_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    variant: Literal['birefnet-hr','birefnet-matting'] = 'birefnet-hr'
    resolution: Literal[512,1024,2048] = 1024

class Upscaling(JobInput):
    model: Literal['realesrgan-x4','ultrasharp-v2','nomos8k-dat','seedvr2-3b','seedvr2-7b'] = 'realesrgan-x4'
    asset_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    factor: Literal[2,4] = 2
    prompt: str = Field(default='Enhanced image', min_length=1, max_length=4000)
    seed: int = Field(default=42,ge=0,le=4294967295)
    color_correction: Literal['lab','wavelet','adain','none'] = 'lab'

class MaskRefine(StrictModel):
    asset_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    operation: Literal['invert','feather','expand','contract','threshold']
    amount: int = Field(default=5,ge=0,le=64)

class PromptExpansion(JobInput):
    prompt: str = Field(min_length=1, max_length=4000)
    width: int | None = Field(default=None, ge=64, le=4096)
    height: int | None = Field(default=None, ge=64, le=4096)
    expected_provider: Literal['flux3'] | None = None

class VideoGeneration(JobInput):
    model: Literal['h3', 'ltx25'] = 'h3'
    prompt: str = Field(min_length=1, max_length=4000)
    width: int = Field(default=768, ge=256, le=1280)
    height: int = Field(default=512, ge=256, le=1280)
    duration: float = Field(default=1, ge=.2, le=20)
    fps: Literal[24, 25] = 24
    generate_audio: bool = True
    seed: int = Field(default=-1, ge=-1, le=4294967295)
    asset_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}$')
    last_frame_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}$')

    @model_validator(mode='after')
    def validate_video(self):
        if self.model == 'ltx25':
            # Rendered at half size first, then upscaled 2x.
            if self.width % 64 or self.height % 64 or self.width*self.height > 921600:
                raise ValueError('LTX-2.5 dimensions must be multiples of 64 and at most 1280 × 720.')
            if self.asset_id or self.last_frame_id:
                raise ValueError('LTX-2.5 currently makes videos from a prompt only. Use H3 to start from an image.')
        else:
            if self.duration > 15:
                raise ValueError('H3 supports clips up to 15 seconds.')
            if self.fps != 24:
                raise ValueError('H3 generates video at 24 fps.')
            if self.width % 32 or self.height % 32 or self.width*self.height > 786432 or max(self.width,self.height) > 1024:
                raise ValueError('H3 dimensions must be multiples of 32, at most 1024 per side and 786,432 pixels.')
        if not self.prompt.strip():
            raise ValueError('Enter a video prompt.')
        return self
