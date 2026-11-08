# BiRefNet architecture

`model.py` and `BiRefNet_config.py` originate from ZhengPeng7/BiRefNet’s model implementation, reused from the existing local BiRefNet HR installation (recorded revision `5d6b6f8adcb5b417c871b1d84ceaae9871355b7f`). The original MIT license is included.

Sources: https://huggingface.co/ZhengPeng7/BiRefNet_HR and https://github.com/ZhengPeng7/BiRefNet.

The studio imports this fixed vendored architecture directly, constructs the model with backbone downloading disabled, and loads local safetensors weights with strict key/shape checks. It does not enable `trust_remote_code` or import Python files supplied alongside model weights at inference time. Internal architecture-selection expressions use the fixed built-in configuration, not user input.
