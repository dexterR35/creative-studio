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

class MossRegion(StrictModel):
    x: float = Field(ge=0, lt=1)
    y: float = Field(ge=0, lt=1)
    w: float = Field(gt=0, le=1)
    h: float = Field(gt=0, le=1)
    type: Literal['object', 'character', 'text'] = 'object'
    desc: str = Field(default='', max_length=800)
    text: str = Field(default='', max_length=160)
    strict: float = Field(default=0, ge=0, le=1)

    @model_validator(mode='after')
    def validate_region(self):
        if self.x + self.w > 1.000001 or self.y + self.h > 1.000001:
            raise ValueError('Keep each region inside the canvas.')
        if self.type == 'text' and not self.text.strip():
            raise ValueError('Enter the exact words for a text region.')
        if self.type != 'text' and not self.desc.strip():
            raise ValueError('Describe each object or character region.')
        return self


class MossGeneration(StrictModel):
    boxes: list[MossRegion] = Field(default_factory=list, max_length=12)
    turbo: bool = True
    lora_strength: float = Field(default=.7, ge=0, le=1)
    slg: bool = True
    enhance: bool = False
    creativity: float = Field(default=.25, ge=0, le=1)
    denoise: float = Field(default=.85, ge=0, le=1)


class Generation(JobInput):
    prompt: str = Field(min_length=1, max_length=4000)
    negative_prompt: str = Field(default='', max_length=4000)
    model: Literal['sdxl', 'diagnostic', 'qwen21', 'qwen21-full', 'flux2-klein-4b', 'flux3-klein', 'flux3-klein-base', 'z-image-turbo', 'moss-image'] = 'sdxl'
    width: int = Field(default=1024, ge=256, le=2048)
    height: int = Field(default=1024, ge=256, le=2048)
    steps: int = Field(default=25, ge=1, le=80)
    guidance: float = Field(default=7, ge=0, le=20)
    seed: int = Field(default=-1, ge=-1, le=4294967295)
    reference_ids: list[Annotated[str, Field(pattern=r'^[a-f0-9]{32}$')]] = Field(default_factory=list, max_length=4)
    moss: MossGeneration | None = None

    @model_validator(mode='after')
    def dimensions(self):
        if self.model == 'moss-image':
            self.moss = self.moss or MossGeneration()
            if len(self.reference_ids) > 1:
                raise ValueError('MOSS accepts one source image.')
            if self.moss.turbo:
                self.steps, self.guidance = 8, 1
                self.negative_prompt = ''
            else:
                if 'steps' not in self.model_fields_set:
                    self.steps = 25
                if 'guidance' not in self.model_fields_set:
                    self.guidance = 3
                if not 1 <= self.guidance <= 10:
                    raise ValueError('MOSS guidance must be between 1 and 10.')
            if self.width % 16 or self.height % 16 or self.width * self.height > 1572864:
                raise ValueError('Use multiples of 16, with at most 1,572,864 pixels.')
            return self
        if self.moss is not None:
            raise ValueError('MOSS layout settings require MOSS-Image.')
        if self.reference_ids and self.model not in {'qwen21', 'qwen21-full', 'flux3-klein', 'flux3-klein-base'}:
            raise ValueError('Reference images are supported by Qwen Image, FLUX 3, and MOSS-Image.')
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
        if max(self.width, self.height) > 1536 or self.width % 64 or self.height % 64 or self.width * self.height > 1572864:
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

KandinskyTimestep = Literal['auto', '0.005', '0.01', '0.015', '0.02', '0.025', '0.035', '0.05',
                            '0.07', '0.086', '0.1', '0.118', '0.134', '0.15', '0.17', '0.18', '0.1885',
                            '0.207', '0.21', '0.2255', '0.244', '0.27', '0.278', '0.3', '0.312', '0.346', '0.38']


class KandinskyUpscale(StrictModel):
    creativity: int = Field(default=4, ge=0, le=8)
    protection_mask_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}$')
    creativity_protect: int = Field(default=2, ge=0, le=8)
    feather: int = Field(default=24, ge=0, le=128)
    overlap: float = Field(default=.25, ge=0, le=.75)
    tile_batch_size: int = Field(default=1, ge=1, le=8)
    decode: Literal['fast_pixel_blend', 'fast_latent_blend', 'bf16_fused_pixel_blend',
                    'exact_stock_pixel_blend'] = 'bf16_fused_pixel_blend'
    precision: Literal['auto', 'bfloat16', 'float16'] = 'bfloat16'
    attention: Literal['default', 'pytorch attention', 'comfy kitchen attention'] = 'default'
    timestep: KandinskyTimestep = 'auto'
    mask_timestep: KandinskyTimestep = 'auto'
    exact_mode: bool = False


class Upscaling(JobInput):
    model: Literal['realesrgan-x4','ultrasharp-v2','nomos8k-dat','seedvr2-3b','seedvr2-7b','kandinsky-imagesr'] = 'realesrgan-x4'
    asset_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    factor: Literal[1,2,4] = 2
    prompt: str = Field(default='Enhanced image', min_length=1, max_length=4000)
    seed: int = Field(default=42,ge=0,le=4294967295)
    color_correction: Literal['lab','wavelet','adain','none'] = 'lab'
    kandinsky: KandinskyUpscale | None = None

    @model_validator(mode='after')
    def validate_model_options(self):
        if self.model != 'kandinsky-imagesr' and (self.factor == 1 or self.kandinsky is not None):
            raise ValueError('Same-size enhancement and Kandinsky settings require Kandinsky ImageSR.')
        return self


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
    model: Literal['h3', 'fasth3', 'wan22-5b', 'wan22-i2v-lightning', 'ltx25', 'ltx25-uncensored'] = 'h3'
    prompt: str = Field(min_length=1, max_length=4000)
    width: int = Field(default=768, ge=256, le=1280)
    height: int = Field(default=512, ge=256, le=1280)
    duration: float = Field(default=1, ge=.2, le=20)
    fps: Literal[16, 24, 25] = 24
    generate_audio: bool = True
    seed: int = Field(default=-1, ge=-1, le=4294967295)
    asset_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}$')
    last_frame_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}$')
    steps: int = Field(default=8, ge=4, le=16)
    guidance: float = Field(default=1, ge=1, le=10)
    negative_prompt: str = Field(default='', max_length=4000)
    # Wan 2.2 I2V Lightning: low-noise expert guidance, flow shift and sampler (Space defaults 1 / 3 / UniPC).
    guidance_2: float = Field(default=1, ge=1, le=10)
    flow_shift: float = Field(default=3, ge=1, le=15)
    sampler: Literal['uni_pc', 'euler', 'dpmpp_2m', 'deis', 'res_multistep'] = 'uni_pc'

    @model_validator(mode='after')
    def validate_video(self):
        if self.guidance > 4 and self.model != 'wan22-i2v-lightning':
            raise ValueError('Guidance above 4 is only available for Wan 2.2 I2V Lightning.')
        if self.model == 'wan22-i2v-lightning':
            if not self.asset_id:
                raise ValueError('Wan 2.2 I2V Lightning needs a start image.')
            if self.width % 16 or self.height % 16 or not 256 <= min(self.width, self.height) or max(self.width, self.height) > 832                     or self.width * self.height > 519168:
                raise ValueError('Wan I2V dimensions must be multiples of 16, at most 832 per side and 832 × 624 pixels.')
            if self.duration < .5 or self.duration > 20.1:
                raise ValueError('Wan 2.2 I2V Lightning supports 0.5 to 20 seconds.')
            if self.steps > 12:
                raise ValueError('Wan 2.2 I2V Lightning uses 4 to 12 steps.')
            self.fps = 16
            self.generate_audio = False
        elif self.fps == 16:
            raise ValueError('16 fps is only available for Wan 2.2 I2V Lightning.')
        elif self.model == 'ltx25-uncensored':
            if self.width % 32 or self.height % 32 or self.width*self.height > 921600:
                raise ValueError('LTX Turbo dimensions must be multiples of 32 and at most 1280 × 720 pixels.')
            if self.last_frame_id:
                raise ValueError('LTX Turbo supports a start image; end-frame conditioning is not enabled.')
            if self.asset_id and self.steps < 8:
                raise ValueError('Use at least 8 steps when starting LTX Turbo from an image.')
        elif self.model == 'ltx25':
            # Rendered at half size first, then upscaled 2x.
            if self.width % 64 or self.height % 64 or self.width*self.height > 921600:
                raise ValueError('LTX-2.5 dimensions must be multiples of 64 and at most 1280 × 720.')
            if self.asset_id or self.last_frame_id:
                raise ValueError('LTX-2.5 currently makes videos from a prompt only. Choose a model that supports a start image.')
        elif self.model == 'wan22-5b':
            if self.duration > 5 or self.fps != 24:
                raise ValueError('Wan 2.2 5B supports clips up to five seconds at 24 fps in Studio.')
            if self.width % 32 or self.height % 32 or self.width*self.height > 921600:
                raise ValueError('Wan dimensions must be multiples of 32 and at most 921,600 pixels.')
            if self.last_frame_id:
                raise ValueError('Wan 2.2 5B supports a start image only.')
            self.generate_audio = False
        else:
            if self.duration > 15:
                raise ValueError('H3 supports clips up to 15 seconds.')
            if self.fps != 24:
                raise ValueError('H3 generates video at 24 fps.')
            if self.width % 32 or self.height % 32 or self.width*self.height > 786432 or max(self.width,self.height) > 1024:
                raise ValueError('H3 dimensions must be multiples of 32, at most 1024 per side and 786,432 pixels.')
            if self.model == 'fasth3' and self.last_frame_id:
                raise ValueError('FastH3 V2 supports a start image only.')
        if not self.prompt.strip():
            raise ValueError('Enter a video prompt.')
        return self
