# local-llm-runner-maya
# mw00/project-maya: a Strata fork with its own engine for GLM-5.3-Flash (Maya-S24 here), the experts
# tiered across VRAM, pinned RAM and the GGUF on NVMe. Serves a layer split over the 4x 7900 XT. Also builds
# maya-ds4, the engine for DeepSeek-V4.1-Flash (Maya-XS here); maya-runner.py picks one from the profile's args.
#
# TheRock's ROCm 10.4.0a20261217 nightly tarball (nightly.repo.amd.com; the old rocm.nightlies.amd.com index stops at
# 10.1.0a20260822). Was 10.0.0a20260730, whose hipBLASLt 1.4.1 (100401) is what
# tools/hip/gfx1100-glm-hipblaslt-100401.txt was tuned on (#292, in v1.1.19 with #290: the NextN
# split's drafting backup taken at setup - a low MAYA_GLM_RESERVE_MB failed without it). runner/strata stays on 10.0.0.
#
# Not llama-server: the container runs maya-runner.py, which turns mgmt's argv into the JSON config
# serve/server.py reads. See build_maya_args in container/backend/runtime.py.
FROM ubuntu:24.04

ARG MAYA_REPO=https://github.com/mw00/project-maya.git
# v1.2.21: AMD RDNA 3 maya-ds4 speed release (faster default prompt read/write on HIP, opt-in DS4_PROMPT_FAST=1),
# plus v1.2.20 fixes (literal deepseek_image tag no longer HTTP 400, DS4_IQ_AVX2 getenv hoisted out of the CPU lane).
# v1.2.17 added DeepSeek-V4.1-Flash-1214 support (drafter_from_gguf.py, ENGRAM_READS check + --engram override)
# and upstreamed ik2 HIP multi-GPU perf (0018-0021 dropped: IK2_PEER_DIRECT_SIGNAL, IK2_PFX, IK2_IQ_FAST, IK2_LEND).
# 0013 and 0017 apply unchanged to v1.2.21.
# 0022: TP-aware in-place DMA from NUMA-split ram_part (gate/up row slice + 2D-sliced down columns) when DS4_FLOW_COPY_DMA=1.
# 0023 (TP-sharded prefill indexer) dropped at v1.2.35: superseded by upstream DS4_INDEX_SHARD (v1.2.34, default ON).
# 0024 (PR #1999) dropped at v1.2.38: upstreamed as 03c866a4.
# 0025 (PR #1877): ROCm persistent pinned host staging for vision I/O, checkpoints, slots, and logits.
# 0026 (PR #1974) dropped at v1.2.38: upstreamed as 5b8515d2.
# 0027 (PR #1764): hoist MXFP4 E2M1 dequantization across windows + reuse DS4_HC_FUSE pre-quantized Q8_0 activations.
# 0028 (PR #2014) dropped at v1.2.41: upstreamed as 3cb511ab.
# 0029 (PR #1975): opt-in HIP TP-4 P2P AR (MAYA_DS4_AR_P2P_HIP), BF16 AR wire (DS4_AR_BF16_PREFILL/DECODE), HIP Q8_0 reg GEMV (MAYA_IQ_MV_REG_HIP) (rebased on v1.2.41).
# 0030 (PR #1932): opt-in DS4_ENGRAM_INTERLEAVE=1 for 2-socket NUMA-balanced locked Engram.
# 0031 (PR #1962): opt-in DS4_PREFILL_CPU_MAX for overlapped CPU lane on cold prefill experts (rebased on v1.2.45).
# 0032 (Strata ds4_attn_split.cuh): opt-in MAYA_DS4_ATTN_SPLIT=1 portable Split-KV sparse decode attention (CUDA + HIP Wave32).
# 0033 (Strata PR #5877): opt-in MAYA_DS4_LEARN_STARTS=1 learned starts for coding-agent prefixes.
# 0033b, 0034, 0035 dropped at v1.2.39: upstreamed (Wave 1/2a/2b NemoChonk + PR #2120).
# 0036: per-layer routed expert width (hp.n_ff_exp[il]) in maya-nemochonk for dead-neuron width-pruned Flash GGUFs (rebased on v1.2.39).
# 0037: opt-in MAYA_NC_TP_CPU=1 (TP across discrete GPUs + whole VRAM experts + CPU-RAM overflow via mxfp4_moe_cpu_batch, rebased on v1.2.43).
# 0038: opt-in MAYA_NC_RAM_SKIP_W (lossy decode CPU-lane tail-skip, DS4 parity) + tp_cpu_ expert-hit profiling (rebased on v1.2.43).
# 0039: unlock MAYA_NC_BATCH_MAX=4096, 4-GPU zero-copy prefill staging (3x8), profile save, pause-spin (rebased on v1.2.43).
# 0040 (PR #2169 CPU-lane prefetch) dropped at v1.2.43: upstreamed as f52dc2e4 (+ 235a8593).
# 0041 (PR #2184) dropped at v1.2.41: upstreamed in v1.2.40 as 480fc4b0.
# 0042 (PR #2285): opt-in HY4_TP_PSTREAM_PIPE=<N> 2-bank async DMA/compute ping-pong overlap in experts_streamed (rebased on v1.2.45 #2302 ps_async_state()).
# 0044 (PR #2348): opt-in HY4_RAM_SKIP_W=<float> (+ FROM/TO) lossy decode CPU-lane tail-skip in hy4_model.cu.
# (0043 HY4_LANE_PF=1 dropped after A/B showed slight Xeon slowdown vs hardware stream prefetcher.)
# 0045 (PR #2189 cherry-picks), 0043-old (TP DFly2), 0044-old (PR #2186 DFly2.1) dropped at v1.2.41: upstreamed in v1.2.40/v1.2.41.
# 0046 (PR #2227) dropped at v1.2.42: upstreamed as 5c060172 (+ ceb3ab77).
# PR #2284 (TP prompt-route chunk guard off-by-one) merged upstream in v1.2.44.
ARG MAYA_REF=db0d0a23bd89298e04249e95fef00c9a44aa09bc
ARG ROCM_TARBALL=https://nightly.repo.amd.com/rocm/core/tarball/therock-dist-linux-gfx110X-all-10.4.0a20261217.tar.gz
# the ggml maya.py's setup pins (third_party/llama.cpp)
ARG LLAMA_CPP_COMMIT=3cf03257f219afbe7334045ff7c6a06ac68c627d
ARG GPU_TARGETS=gfx1100
# ubt26 has 44C/88T and 1 TiB RAM; override with --build-arg BUILD_JOBS=8 on smaller hosts.
ARG BUILD_JOBS=44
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
# 0018-0021 (ik2 HIP perf/IQ/peer-ahead/KV-lend) dropped at v1.2.17: upstreamed (IK2_PEER_DIRECT_SIGNAL, IK2_PFX, IK2_IQ_FAST, IK2_LEND).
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
    cmake --build build-hip --target maya maya-ds4 maya-mm3 maya-hy4 maya-ik2 maya-nemochonk ds4_index_score_tc -j"$BUILD_JOBS"; \
    mkdir -p engine && cp build-hip/maya build-hip/maya-ds4 build-hip/maya-mm3 build-hip/maya-hy4 build-hip/maya-ik2 build-hip/maya-nemochonk build-hip/ds4_index_score_tc engine/ && rm -rf build-hip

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
