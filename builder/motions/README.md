# Movements of real bodies

Each file is one movement for the cartoon people: the joints of the body fifteen times a second, as whole thousandths. `builder/recorded.py` says what each one is for,
`lifelike()` in `builder/blender_worker.py` plays it.

- `way` where the feet go (x, y), `up` how high the body is, for four belly sizes, `turns` how every joint is turned, `ends` the middle of the body at the end,
  `loop` the two rows that look alike, for a movement that goes on.

## Where they come from

Made with NVIDIA's Kimodo (model Kimodo-SOMA-RP v1.1) from one sentence each, run with [kimodo.cpp](https://github.com/localai-org/kimodo.cpp) away from Connor's computers. Then fitted to the
round bodies here, trimmed, and looked at one by one. No model and no part of Kimodo is in this repository.

The SOMA models are under the [NVIDIA Open Model License](https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/): they may be used commercially, and NVIDIA claims no
ownership of what they make. Never use the SMPLX version of Kimodo here: it is for research only.

## What they can't do

Kimodo knows one body and nothing around it. So a movement never touches a thing or a person; `recorded.instead()` gives the plain gesture for that.
