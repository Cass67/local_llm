# local-llm-runner-maya
# mw00/project-maya: a Strata fork with its own engine for GLM-5.3-Flash (Maya-S24 here), the experts
# tiered across VRAM, pinned RAM and the GGUF on NVMe. Serves a layer split over the 4x 7900 XT. Also builds
# maya-ds4, the engine for DeepSeek-V4.1-Flash (Maya-XS here); maya-runner.py picks one from the profile's args.
#
# Same toolchain as runner/strata: TheRock's ROCm 10.0.0 tarball, whose hipBLASLt 1.4.1 (100401) is
# what tools/hip/gfx1100-glm-hipblaslt-100401.txt was tuned on (#292, in v1.1.19 with #290: the NextN
# split's drafting backup taken at setup - a low MAYA_GLM_RESERVE_MB failed without it).
#
# Not llama-server: the container runs maya-runner.py, which turns mgmt's argv into the JSON config
# serve/server.py reads. See build_maya_args in container/backend/runtime.py.
FROM ubuntu:24.04

ARG MAYA_REPO=https://github.com/mw00/project-maya.git
# v1.1.93: GLM-5.3 Intel Arc, token-usage page, GLM decode/verify PRs, v1.1.92 fixes (#1466 startup 500s);
# 0018 rebased over the Windows IK2_SPLIT_EARLY guards (#1320).
# v1.1.91: Inkling 2 AMD RDNA 3+ HIP kernels (ik2_rdna_iq/pf/rg/at + Q8_0 drafter), confidence-based drafting,
# CPU-lane auto-tuning, and thinking-off streaming fix (0018-0021 rebased on top for 3-GPU HIP mailbox,
# parallel/super-chunk prefill, Wave32 IQ GEMV, peer look-ahead, and multi-GPU KV lending/streaming).
# v1.1.78 (full GLM-5.3 FFN-width fix upstream as 3f63499 = our 0016/PR #1191; GLM CPU-lane pinning default on 2-socket hosts;
# #1182 shard mappings dropped after load). v1.1.75: GLM same-answers default - we set MAYA_GLM_SAME_ANSWERS=0.
ARG MAYA_REF=4c85ea5bbf54067dc843367c353196f130d0de7c
ARG ROCM_TARBALL=https://rocm.nightlies.amd.com/tarball-multi-arch/therock-dist-linux-gfx110X-all-10.0.0a20260730.tar.gz
# the ggml maya.py's setup pins (third_party/llama.cpp)
ARG LLAMA_CPP_COMMIT=3cf03257f219afbe7334045ff7c6a06ac68c627d
ARG GPU_TARGETS=gfx1100
# hipcc peaks several GB per TU; -j$(nproc) OOM-kills the clang backend on this 60 GB box.
ARG BUILD_JOBS=8
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential ca-certificates cmake curl git ninja-build python3 python3-venv \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /opt/rocm && curl -fsSL "$ROCM_TARBALL" | tar -xzf - -C /opt/rocm \
    && test -x /opt/rocm/llvm/bin/clang++

# setup's Python packages (step 3), in a venv the server runs from
RUN git init -q /opt/maya/src && cd /opt/maya/src \
    && git fetch -q --depth 1 "$MAYA_REPO" "$MAYA_REF" && git checkout -q FETCH_HEAD \
    && python3 -m venv /opt/maya/venv \
    && /opt/maya/venv/bin/pip install --quiet --disable-pip-version-check \
       numpy jinja2 regex pyyaml tqdm requests pillow psutil jsonschema

RUN set -e; git init -q /opt/maya/src/third_party/llama.cpp; cd /opt/maya/src/third_party/llama.cpp; \
    git fetch -q --depth 1 https://github.com/ggml-org/llama.cpp.git "$LLAMA_CPP_COMMIT"; git checkout -q FETCH_HEAD

# 0012 (full GLM-5.3 glm-dsa + Mistral Large 4) dropped at v1.1.58: upstream's own glm-dsa port (v1.1.57) conflicts
# with it in 19 files. Full GLM-5.3 is upstream now; ML4 families stay on image :v1.1.56-ra906 (patch in git history).
# 0013: DS4 CPU-lane read-ahead (DS4_AHEAD_RAM=1: the next layer's picks guessed for RAM-held experts too;
# DS4_LANE_PF=N: the lane's workers read the first N guesses into the caches while the GPU runs; DS4_LANE_TRACE),
# branch ds4-decode-graph a08d45e on Cass67/project-maya. +3.5-5% warm decode on the T7910 (runner/maya/diagnostics).
# 0014 (PR #906) dropped at v1.1.67: upstream as c89ebef.
# 0016 (glm-dsa Ly.ff/ffd/f0) dropped at v1.1.78: upstream as 3f63499 (#1200, our PR #1191).
# 0017: MAYA_GLM_ROW_HALVES on HIP - the 7900 XT reports no CanUseHostPointerForRegisteredMem, yet maps registered
# memory at the host address; numa_pinned now checks that mapping instead of refusing. +3% GLM-5.3 decode on the T7910.
# 0018: maya-ik2 HIP multi-GPU perf - coherent host-mapped mailbox (IK2_PEER_DIRECT_SIGNAL=1), parallel + super-chunk
# prefill (IK2_PFX=1, W.T_sup=4096 on 20 GiB cards, RDNA MoE prompt guard), split CPU lane opt-in, and IK2_SKIP (off by default).
# 0019: maya-ik2 Wave32-native RDNA 3 (gfx1100) IQ expert GEMV kernels (IQ2_XXS/IQ2_XS/IQ3_XXS gate+up; IQ1_S/IQ1_M/IQ2_XXS/
# IQ2_XS/IQ3_XXS down using LDS grid tables + v_dot2_f32_f16) + __HIP_DEVICE_COMPILE__ fix on IQ grid/__popc helpers; 2.0-3.1x
# kernel speedup, -5.4 ms/tok on 3x RX 7900 XT (lossless, IK2_IQ_FAST=0 disables).
# 0020: maya-ik2 single-stream peer look-ahead on T.s (HIP coherent host-mapped g_ahead.top broadcast, default IK2_PEER_AHEAD_CAP=2)
# + GPU 0 look-ahead grid cap (default IK2_AHEAD_BLOCKS=24) to avoid CU starvation on RDNA 3; deadlock-free, bit-identical (+2.2% on 3x 7900 XT).
# 0021: maya-ik2 multi-GPU KV lending (IK2_LEND lends GPU 0's unused KV tail to GPU 0's own uncached misses; +526 experts at 256K, +5.6%)
# + multi-GPU --kv-streaming unlock (enables 512K-1M ctx on 3x 20 GiB cards by streaming 7/8 full-attention visits from host RAM).
# 0015 (maya-hy4 on HIP) dropped at v1.1.70: upstream since v1.1.68 (device code, CMake HIP target).
# The ds4 NUMA (MPOL_LOCAL, needs CapAdd SYS_NICE - runtime.py) and down-act-copy patches landed in v1.1.36 (#562, #561);
# --experts N (old 0006) in v1.1.41 (#564), DS4_IQ1S_ROWS + the HIP wall_clock64 pull clock (old 0007) in v1.1.41 (#563).
COPY patches /opt/maya/patches
RUN cd /opt/maya/src && for p in /opt/maya/patches/*.patch; do git apply "$p"; done

# maya.py's build_engine for HIP (one architecture, no tests): GLM's engine, Hy4-flash's (maya-hy4), Inkling 2's (maya-ik2) and
# DeepSeek-V4.1-Flash's (maya-ds4;
# v1.1.23 at least - v1.1.22's stops past 32K tokens on AMD)
RUN set -e; cd /opt/maya/src; root=/opt/rocm; \
    export PATH="$root/bin:$root/llvm/bin:$PATH" ROCM_PATH="$root" HIP_PATH="$root" HIP_PLATFORM=amd \
           LD_LIBRARY_PATH="$root/lib"; \
    cmake -S . -B build-hip -G Ninja -DCMAKE_BUILD_TYPE=Release \
      -DMAYA_ENABLE_HIP=ON -DMAYA_ENABLE_CUDA=OFF -DMAYA_PREFILL_MMQ=ON \
      -DMAYA_NATIVE_EXPERTS=ON -DMAYA_BUILD_TESTS=OFF -DCMAKE_HIP_ARCHITECTURES="$GPU_TARGETS" \
      -DCMAKE_HIP_COMPILER="$root/llvm/bin/clang++" -DCMAKE_PREFIX_PATH="$root" \
      -DMAYA_GGML_DIR=/opt/maya/src/third_party/llama.cpp \
      "-DCMAKE_HIP_FLAGS=--rocm-path=$root --rocm-device-lib-path=$root/lib/llvm/amdgcn/bitcode"; \
    cmake --build build-hip --target maya maya-ds4 maya-mm3 maya-hy4 maya-ik2 ds4_index_score_tc -j"$BUILD_JOBS"; \
    mkdir -p engine && cp build-hip/maya build-hip/maya-ds4 build-hip/maya-mm3 build-hip/maya-hy4 build-hip/maya-ik2 build-hip/ds4_index_score_tc engine/ && rm -rf build-hip

# The GLM CPU image encoder (docs/AMD_MAYA.md): llama.cpp mtmd. DeepSeek uses its native GPU tower.
# with Maya's GLM-5.3-Flash patch, CPU only, static. Patched after the engine build so the engine's MMQ sources stay
# stock. Images are on when the profile sets mmproj (+ maya_vision_model, the vocab GGUF).
RUN set -e; cd /opt/maya/src; \
    /opt/maya/venv/bin/python tools/vision/glm5next_patch.py third_party/llama.cpp; \
    /opt/maya/venv/bin/python tools/vision/inkling2v_patch.py third_party/llama.cpp; \
    cmake -S tools/vision -B build-vision-cpu -G Ninja -DCMAKE_BUILD_TYPE=Release \
      -DLLAMA_DIR=/opt/maya/src/third_party/llama.cpp -DMAYA_VISION_CUDA=OFF; \
    cmake --build build-vision-cpu --target maya-vision -j"$BUILD_JOBS"; \
    cp build-vision-cpu/bin/maya-vision engine/maya-vision && rm -rf build-vision-cpu

COPY maya-runner.py /opt/maya/maya-runner.py

# The dashboard (http://ubt26:<port>/) defaults its API key to the runner's fixed dummy one, so the chat
# works without entering it under About > Settings; a key entered there still wins.
RUN grep -q 'store.get("apikey", "")' /opt/maya/src/serve/web/lib.js \
    && sed -i 's/store.get("apikey", "")/store.get("apikey", "local-llm")/' /opt/maya/src/serve/web/lib.js /opt/maya/src/serve/web/settings.js

# runs as root for /dev/kfd, /dev/dri and CAP_SYS_NICE (mbind)
# nosemgrep
ENTRYPOINT []
# nosemgrep
CMD ["/opt/maya/venv/bin/python", "/opt/maya/maya-runner.py", "--help"]
