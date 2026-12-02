"""Project-owned runtime adapter primitives.

This module is intentionally pure for now: it builds llama-server args and a Docker
container spec from accepted metadata without touching Docker or live services.
"""

import http.client
import json
import os
import socket
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

RUNNER_SECCOMP = json.dumps(
    json.loads((Path(__file__).with_name("seccomp-runner.json")).read_text())
)


@dataclass(frozen=True)
class DockerRunnerConfig:
    image: str = "local-llm-runner-rocm:latest"
    name: str = "local-llm-runner"
    port: int = 8080
    render_group: str = "991"
    shm_size: int = 1024 * 1024 * 1024
    socket_path: Path = Path("/var/run/docker.sock")


@dataclass(frozen=True)
class DockerContainerSpec:
    name: str
    image: str
    command: list[str]
    ports: dict[str, int]
    devices: list[str] = field(default_factory=list)
    device_requests: list[dict[str, Any]] = field(default_factory=list)
    group_add: list[str] = field(default_factory=list)
    environment: dict[str, str] = field(default_factory=dict)
    binds: list[str] = field(default_factory=list)


def _config(metadata: dict[str, Any]) -> dict[str, Any]:
    value = metadata.get("config")
    return value if isinstance(value, dict) else {}


def _model_path(metadata: dict[str, Any], models_dir: Path | None = None) -> str:
    path = metadata.get("model_path") or metadata.get("path")
    if path:
        return str(path)
    repo = metadata.get("hf_repo") or metadata.get("repo")
    filename = metadata.get("hf_file")
    if repo and filename and models_dir:
        repo_dir = f"models--{str(repo).replace('/', '--')}"
        matches = sorted((models_dir / repo_dir / "snapshots").glob(f"*/{filename}"))
        if matches:
            return str(matches[-1])
    if repo and filename:
        raise ValueError(f"model file not downloaded: {filename} (from {repo})")
    raise ValueError("accepted metadata missing model_path")


def _draft_path(metadata: dict[str, Any], models_dir: Path | None = None) -> str:
    cfg = _config(metadata)
    path = cfg.get("mtp_draft_model")
    if path:
        return str(path)
    repo = cfg.get("mtp_draft_hf_repo")
    filename = cfg.get("mtp_draft_hf_file")
    if repo and filename and models_dir:
        repo_dir = f"models--{str(repo).replace('/', '--')}"
        matches = sorted((models_dir / repo_dir / "snapshots").glob(f"*/{filename}"))
        if matches:
            return str(matches[-1])
    return ""


def _bool_flag(value: Any) -> str:
    return "on" if bool(value) else "off"


def build_llama_server_args(metadata: dict[str, Any], port: int) -> list[str]:  # noqa: C901
    """Build llama-server argv for a single accepted model."""
    cfg = _config(metadata)
    alias = str(metadata.get("alias") or metadata.get("family") or "local-llm-model")
    args = [
        "llama-server",
        "--port",
        str(port),
        # The runner shares the host network namespace, and llama-server defaults to
        # binding loopback -- which leaves its own web UI (the only client that reports
        # per-message tok/s) unreachable from a browser on the LAN. A --host in the
        # profile flags still wins: raw flags are appended last.
        "--host",
        "0.0.0.0",  # noqa: S104  # nosec B104 - runner is LAN-facing by design
        # Live throughput for the Status page. latest-metrics.json only sees requests
        # that go through the mgmt chat proxy, so sweeps and anything aimed straight
        # at the runner port left the tok/s card frozen; /metrics counts every request.
        "--metrics",
        "-m",
        _model_path(metadata),
    ]
    if cfg.get("ngl") is not None:
        args.extend(["-ngl", str(cfg["ngl"])])

    if cfg.get("split_mode"):
        args.extend(["--split-mode", str(cfg["split_mode"])])
    if cfg.get("tensor_split"):
        args.extend(["--tensor-split", str(cfg["tensor_split"])])

    ctx = cfg.get("ctx") or metadata.get("context")
    if ctx:
        args.extend(["-c", str(ctx)])
    if cfg.get("batch") is not None:
        args.extend(["-b", str(cfg["batch"])])
    if cfg.get("ubatch") is not None:
        args.extend(["-ub", str(cfg["ubatch"])])
    args.extend(["--alias", alias])
    reasoning = cfg.get("reasoning")
    if reasoning is None:
        reasoning = metadata.get("reasoning")
    if reasoning is not None:
        args.extend(["--reasoning", _bool_flag(reasoning)])
    # Cap thinking tokens; without it the budget defaults to unrestricted and the
    # model can waffle until it exhausts the context window. -1 = unrestricted.
    if cfg.get("reasoning_budget") is not None:
        args.extend(["--reasoning-budget", str(cfg["reasoning_budget"])])
    # Injected before the end-of-thinking tag when the budget runs out, so the
    # model transitions into a final answer instead of getting cut mid-thought.
    if cfg.get("reasoning_budget_message"):
        args.extend(["--reasoning-budget-message", str(cfg["reasoning_budget_message"])])

    if cfg.get("context_shift"):
        args.append("--context-shift")
    # Always emit --cache-ram so the profile is authoritative; omitting it lets
    # llama-server fall back to its built-in RAM cache default, overriding "off".
    if cfg.get("cache_prompt"):
        args.append("--cache-prompt")
    args.extend(["--cache-ram", str(cfg.get("cache_ram") or 0)])
    # Always emit --ctx-checkpoints so the profile is authoritative; omitting it
    # lets llama-server fall back to its built-in default (32), overriding "off".
    ctx_chk = int(cfg.get("ctx_checkpoints") or 0)
    if ctx_chk > 0:
        args.extend(["--ctx-checkpoints", str(ctx_chk)])
        if cfg.get("checkpoint_min_step") is not None:
            args.extend(["--checkpoint-min-step", str(cfg["checkpoint_min_step"])])
    else:
        args.extend(["--ctx-checkpoints", "0"])
    # Cheap KV-shift reuse across small prefix mismatches (e.g. per-turn tail
    # re-render under MTP spec); recovers cache hits when cache-ram/checkpoints
    # are off for VRAM. 0 disables.
    if cfg.get("cache_reuse") is not None:
        args.extend(["--cache-reuse", str(cfg["cache_reuse"])])
    if cfg.get("repeat_penalty") is not None:
        args.extend(["--repeat-penalty", str(cfg["repeat_penalty"])])
    if cfg.get("presence_penalty") is not None:
        args.extend(["--presence-penalty", str(cfg["presence_penalty"])])
    if cfg.get("frequency_penalty") is not None:
        args.extend(["--frequency-penalty", str(cfg["frequency_penalty"])])

    if cfg.get("timeout") is not None:
        args.extend(["--timeout", str(cfg["timeout"])])
    if cfg.get("threads_http") is not None:
        args.extend(["--threads-http", str(cfg["threads_http"])])
    if cfg.get("parallel") is not None:
        args.extend(["--parallel", str(cfg["parallel"])])
    # With more than one slot llama-server splits -c evenly per slot unless the KV is
    # unified, which pools it so one long agent can borrow from an idle one.
    if cfg.get("kv_unified") is not None:
        args.append("--kv-unified" if cfg["kv_unified"] else "--no-kv-unified")
    if cfg.get("no_cont_batching"):
        args.append("--no-cont-batching")
    if cfg.get("prio") is not None:
        args.extend(["--prio", str(cfg["prio"])])
    if cfg.get("no_warmup"):
        args.append("--no-warmup")
    # Off by default upstream, so main-path sampling reads a full logits vector back
    # to the host every token — costly on a 262k-vocab model. The backend declines
    # ops it lacks (ROCm has no TOP_K) and falls back per sampler, so enabling it is
    # safe but only pays off for chains the device can actually run.
    if cfg.get("backend_sampling"):
        args.append("--backend-sampling")

    # spec_type is a comma-separated list: draft-mtp / draft-dflash (need -md and
    # --spec-draft-n-*) and/or ngram-mod (needs no draft model, works on any model).
    spec_type = str(cfg.get("spec_type") or "").strip()
    if cfg.get("mtp_enabled") and not spec_type:
        spec_type = "draft-mtp"
    if spec_type:
        kinds = {t.strip() for t in spec_type.split(",")}
        args.extend(["--spec-type", spec_type])
        if kinds & {"draft-mtp", "draft-dflash", "draft-simple", "draft-eagle3"}:
            draft_path = cfg.get("mtp_draft_model")
            if draft_path:
                args.extend(["-md", str(draft_path)])
            # The draft model gets its own layer count. llama.cpp defaults it to -1
            # ("use default"), which leaves a DFlash2 sidecar on the CPU -- that alone
            # costs more than speculation saves, so a profile must be able to say 999.
            if cfg.get("mtp_draft_ngl") is not None:
                args.extend(["-ngld", str(cfg["mtp_draft_ngl"])])
            if cfg.get("mtp_draft_n_max") is not None:
                args.extend(["--spec-draft-n-max", str(cfg["mtp_draft_n_max"])])
            if cfg.get("mtp_draft_n_min") is not None:
                args.extend(["--spec-draft-n-min", str(cfg["mtp_draft_n_min"])])
            if cfg.get("mtp_draft_p_min") is not None:
                args.extend(["--spec-draft-p-min", str(cfg["mtp_draft_p_min"])])
            # Sizes each draft from measured acceptance instead of always drafting n_max.
            # rocmmainmtp only -- plain upstream rejects the flag and the runner dies.
            if cfg.get("spec_draft_adaptive"):
                args.append("--spec-draft-adaptive")
        if "ngram-mod" in kinds:
            for key, flag in (
                ("ngram_mod_n_match", "--spec-ngram-mod-n-match"),
                ("ngram_mod_n_min", "--spec-ngram-mod-n-min"),
                ("ngram_mod_n_max", "--spec-ngram-mod-n-max"),
            ):
                if cfg.get(key) is not None:
                    args.extend([flag, str(cfg[key])])

    if cfg.get("temperature") is not None:
        args.extend(["--temp", str(cfg["temperature"])])
    if cfg.get("top_p") is not None:
        args.extend(["--top-p", str(cfg["top_p"])])
    if cfg.get("top_k") is not None:
        args.extend(["--top-k", str(cfg["top_k"])])
    if cfg.get("min_p") is not None:
        args.extend(["--min-p", str(cfg["min_p"])])
    if cfg.get("repetition_penalty") is not None:
        args.extend(["--repeat-penalty", str(cfg["repetition_penalty"])])
    # The penalty samplers only look at the last --repeat-last-n tokens (default 64).
    # A looping sentence fills that window in a few repeats, after which presence
    # penalty -- a flat one-shot nudge that does not escalate with count -- stops
    # discriminating. Widen the window, and use DRY for sequence-level loops.
    if cfg.get("penalty_last_n") is not None:
        args.extend(["--repeat-last-n", str(cfg["penalty_last_n"])])
    if cfg.get("dry_multiplier") is not None:
        args.extend(["--dry-multiplier", str(cfg["dry_multiplier"])])
    if cfg.get("dry_base") is not None:
        args.extend(["--dry-base", str(cfg["dry_base"])])
    if cfg.get("dry_allowed_length") is not None:
        args.extend(["--dry-allowed-length", str(cfg["dry_allowed_length"])])
    if cfg.get("dry_penalty_last_n") is not None:
        args.extend(["--dry-penalty-last-n", str(cfg["dry_penalty_last_n"])])

    if cfg.get("cache_type_k") is not None:
        args.extend(["--cache-type-k", str(cfg["cache_type_k"])])
    if cfg.get("cache_type_v") is not None:
        args.extend(["--cache-type-v", str(cfg["cache_type_v"])])

    if cfg.get("flash_attention"):
        args.extend(["-fa", "on"])
    if cfg.get("jinja"):
        args.append("--jinja")

    if cfg.get("mmproj"):
        args.extend(["--mmproj", str(cfg["mmproj"])])
    if cfg.get("no_mmap"):
        args.append("--no-mmap")
    if cfg.get("mlock"):
        args.append("--mlock")
    if cfg.get("no_kv_offload"):
        args.append("--no-kv-offload")
    if cfg.get("numa"):
        args.extend(["--numa", str(cfg["numa"])])
    if cfg.get("main_gpu") is not None:
        args.extend(["--main-gpu", str(cfg["main_gpu"])])
    if cfg.get("threads") is not None:
        args.extend(["-t", str(cfg["threads"])])
    if cfg.get("threads_batch") is not None:
        args.extend(["-tb", str(cfg["threads_batch"])])

    # Strip known-promoted flags from raw flags so they're not doubled
    _PROMOTED_FLAGS = {  # noqa: N806
        "-fa",
        "--flash-attn",
        "--jinja",
        "-md",
        "--model-draft",
        "--spec-type",
        "--spec-draft-n-max",
        "--spec-draft-n-min",
        "--spec-draft-p-min",
        "-ngld",
        "--spec-draft-ngl",
        "--gpu-layers-draft",
        "--n-gpu-layers-draft",
        "--spec-ngram-mod-n-match",
        "--spec-ngram-mod-n-min",
        "--spec-ngram-mod-n-max",
        "--parallel",
        "--cache-ram",
        "--cache-reuse",
        "--reasoning-budget",
        "--reasoning-budget-message",
        "--mmproj",
    }
    raw_tokens = str(cfg.get("flags") or "").split()
    filtered: list[str] = []
    skip_next = False
    for tok in raw_tokens:
        if skip_next:
            skip_next = False
            continue
        if tok in _PROMOTED_FLAGS:
            skip_next = True
            continue
        if tok in ("on", "off") and filtered and filtered[-1] in ("-fa", "--flash-attn"):
            filtered.pop()
            continue
        filtered.append(tok)
    args.extend(filtered)
    return args


def build_sglang_args(metadata: dict[str, Any], port: int) -> list[str]:  # noqa: C901
    """Build `python -m sglang.launch_server` argv.

    SGLang shares almost nothing with llama-server: it takes a *directory* of
    safetensors rather than a .gguf file, and its own flag vocabulary. Only the
    knobs that mean something here are mapped; anything else goes through
    `flags` verbatim, same as the llama.cpp path.

    Defaults are the ones measured on gfx1100 (see runner/sglang/README):
    triton attention, because the HIP default is AITER which is CDNA-only and
    hard-asserts on RDNA, and there is no env var for it.
    """
    cfg = _config(metadata)
    args = [
        "python",
        "-m",
        "sglang.launch_server",
        "--model-path",
        # Profiles carry the safetensors directory as a profile knob, so prefer
        # cfg; fall back to the accepted-model metadata like the llama.cpp path.
        str(cfg.get("model_path") or _model_path(metadata)),
        "--host",
        "0.0.0.0",  # noqa: S104  # nosec B104 - runner is LAN-facing by design
        "--port",
        str(port),
        # AITER is CDNA-only; on RDNA the default backend asserts at startup.
        "--attention-backend",
        str(cfg.get("attention_backend") or "triton"),
    ]
    if cfg.get("tp_size"):
        args += ["--tp-size", str(cfg["tp_size"])]
    if cfg.get("pp_size"):
        args += ["--pp-size", str(cfg["pp_size"])]
    if cfg.get("context_length"):
        args += ["--context-length", str(cfg["context_length"])]
    if cfg.get("mem_fraction_static"):
        # Speculative decoding needs headroom: 0.90 segfaults the scheduler at
        # init on a 30B/TP=4, 0.82 is fine.
        args += ["--mem-fraction-static", str(cfg["mem_fraction_static"])]
    if cfg.get("quantization"):
        args += ["--quantization", str(cfg["quantization"])]
    if cfg.get("load_format"):
        args += ["--load-format", str(cfg["load_format"])]
    if cfg.get("spec_algorithm"):
        args += ["--speculative-algorithm", str(cfg["spec_algorithm"])]
        if cfg.get("spec_num_draft_tokens"):
            args += ["--speculative-num-draft-tokens", str(cfg["spec_num_draft_tokens"])]
        # EAGLE (alias NEXTN) drives a checkpoint's in-file MTP head; the Qwen3.8
        # cookbook recipe is steps 3 / topk 1 / draft tokens 4.
        if cfg.get("spec_num_steps"):
            args += ["--speculative-num-steps", str(cfg["spec_num_steps"])]
        if cfg.get("spec_eagle_topk"):
            args += ["--speculative-eagle-topk", str(cfg["spec_eagle_topk"])]
        if cfg.get("spec_draft_model_path"):
            args += ["--speculative-draft-model-path", str(cfg["spec_draft_model_path"])]
    # Without --tool-call-parser a harness receives tool calls as raw text
    # instead of structured tool_calls; qwen3_coder decodes this checkpoint's
    # <function=..>/<parameter=..> block, hermes expects bare JSON and silently
    # fails to parse. Per the sglang cookbook for the Qwen3 family.
    if cfg.get("tool_call_parser"):
        args += ["--tool-call-parser", str(cfg["tool_call_parser"])]
    if cfg.get("reasoning_parser"):
        args += ["--reasoning-parser", str(cfg["reasoning_parser"])]
    # The model id a client must send defaults to the full --model-path; naming
    # it keeps router rules and harness configs short.
    if cfg.get("served_model_name"):
        args += ["--served-model-name", str(cfg["served_model_name"])]
    if cfg.get("max_mamba_cache_size"):
        args += ["--max-mamba-cache-size", str(cfg["max_mamba_cache_size"])]
    if cfg.get("mamba_ssm_dtype"):
        args += ["--mamba-ssm-dtype", str(cfg["mamba_ssm_dtype"])]
    if cfg.get("mamba_radix_cache_strategy"):
        args += ["--mamba-radix-cache-strategy", str(cfg["mamba_radix_cache_strategy"])]
    # llama-server exposes /metrics unconditionally; sglang needs the flag. The
    # Status page tok/s card and prom_export both read it, and lltop polls it.
    if cfg.get("enable_metrics", True):
        args.append("--enable-metrics")
    if cfg.get("disable_cuda_graph"):
        args.append("--disable-cuda-graph")
    flags = cfg.get("flags")
    if flags:
        args += [str(f) for f in flags] if isinstance(flags, list) else str(flags).split()
    return args


STRATA_MODELS_DIR = os.environ.get("STRATA_MODELS_DIR", "/mnt/hfcache")
STRATA_DATA_DIR = os.environ.get("STRATA_DATA_DIR", "/mnt/spare/build/strata-data")
# profile keys server.py's `sampling` block accepts (sampling_defaults_from_config), same names
_STRATA_SAMPLING = (
    "temperature",
    "top_p",
    "top_k",
    "min_p",
    "presence_penalty",
    "repetition_penalty",
    "frequency_penalty",
    "penalty_last_n",
)


def build_strata_args(metadata: dict[str, Any], port: int) -> list[str]:
    """Build the Strata runner's argv (runner/strata).

    Strata is not llama-server: its serve/server.py reads a JSON config, which the image's
    strata-runner.py writes from this argv. The engine flags are the profile's `strata_args`
    verbatim (host paths: STRATA_MODELS_DIR and STRATA_DATA_DIR mount as-is); the context
    comes from the profile's ctx, the same key /v1/models advertises, so the two cannot drift.
    """
    cfg = _config(metadata)
    engine = cfg.get("strata_args") or []
    engine = [str(f) for f in engine] if isinstance(engine, list) else str(engine).split()
    ctx = cfg.get("ctx") or cfg.get("context") or metadata.get("context")
    if ctx and "--max-context" not in engine:
        engine += ["--max-context", str(ctx)]
    # Overlapped verify windows on a layer split (+21-39% code, +8-14% prose decode on 2-4x 7900 XT,
    # greedy-identical). Upstream keeps it opt-in; the engine turns it off itself, with a log line,
    # where it cannot run (one GPU, --batch slots, no draft layer). A profile's own value wins.
    if "--pipeline-windows" not in engine:
        engine += ["--pipeline-windows", "2"]
    # The profile's sampling knobs become server.py's `sampling` defaults. Without them a request
    # that names no sampling runs GREEDY on Strata (llama-server would use the profile's), and the
    # agents send none: greedy agent loops re-issued the same tool call turn after turn.
    sampling = {k: cfg[k] for k in _STRATA_SAMPLING if cfg.get(k) is not None}
    return [
        "/opt/strata/venv/bin/python",
        "/opt/strata/strata-runner.py",
        "--port",
        str(port),
        "--model-name",
        str(cfg.get("served_model_name") or metadata.get("alias") or "strata"),
        "--layer-split",
        str(cfg.get("layer_split") or "auto"),
        "--sampling",
        json.dumps(sampling),
        # the profile's mmproj, as for llama-server: images on (Strata reads them on the CPU)
        *(["--vision-mmproj", str(cfg["mmproj"])] if cfg.get("mmproj") else []),
        # server.py's own run-config keys (reasoning_loop_recovery, repeat_stop_tokens, ...)
        *(["--server", json.dumps(cfg["strata_server"])] if cfg.get("strata_server") else []),
        "--",
        *engine,
    ]


MAYA_MODELS_DIR = os.environ.get("MAYA_MODELS_DIR", "/mnt/hfcache/maya")
# conversations Maya sets aside on the SSD (MAYA_GLM_SLOT_DIR): writable, unlike the read-only pack
MAYA_SLOTS_DIR = os.environ.get("MAYA_SLOTS_DIR", "/mnt/hfcache/maya-slots")
# DeepSeek's shards that do not fit beside the rest (Engram tables), symlinked from its folder
MAYA_SPILL_DIR = os.environ.get("MAYA_SPILL_DIR", "/mnt/spare/build/maya-dsv41")
# the T7910's weights disk (P3600): bigger DeepSeek quants and Engram tables
MAYA_WEIGHTS_DIR = os.environ.get("MAYA_WEIGHTS_DIR", "/mnt/models")


def build_maya_args(metadata: dict[str, Any], port: int) -> list[str]:
    """Build the Maya runner's argv (runner/maya).

    Maya is a Strata fork, so the same shape as build_strata_args: its serve/server.py reads a JSON
    config that the image's maya-runner.py writes from this argv. The engine flags are the profile's
    `maya_args` verbatim (pack paths under MAYA_MODELS_DIR, mounted as-is); the context comes from
    the profile's ctx. `maya_gpus` fixes the split's card order (KFD indices, the slow card first),
    which the cluster's device list cannot express. `mmproj` + `maya_vision_model` turn images on.
    """
    cfg = _config(metadata)
    engine = cfg.get("maya_args") or []
    engine = [str(f) for f in engine] if isinstance(engine, list) else str(engine).split()
    ctx = cfg.get("ctx") or cfg.get("context") or metadata.get("context")
    if ctx and "--max-context" not in engine:
        engine += ["--max-context", str(ctx)]
    sampling = {k: cfg[k] for k in _STRATA_SAMPLING if cfg.get(k) is not None}
    gpus = cfg.get("maya_gpus")
    return [
        "/opt/maya/venv/bin/python",
        "/opt/maya/maya-runner.py",
        "--port",
        str(port),
        "--model-name",
        str(cfg.get("served_model_name") or metadata.get("alias") or "maya"),
        "--sampling",
        json.dumps(sampling),
        *(["--gpus", ",".join(str(g) for g in gpus)] if gpus else []),
        *(["--server", json.dumps(cfg["maya_server"])] if cfg.get("maya_server") else []),
        # the profile's mmproj, as for llama-server: images on (Maya's CPU encoder + its vocab GGUF)
        *(
            [
                "--vision-mmproj",
                str(cfg["mmproj"]),
                "--vision-model",
                str(cfg.get("maya_vision_model") or ""),
            ]
            if cfg.get("mmproj")
            else []
        ),
        "--",
        *engine,
    ]


def build_runner_container_spec(  # noqa: C901
    metadata: dict[str, Any], config: DockerRunnerConfig, models_dir: Path | None = None
) -> DockerContainerSpec:
    """Build a Docker container spec for the project-owned runner."""
    if models_dir:
        # sglang carries its model dir as a profile knob and lives on its own
        # mount, so the GGUF-cache lookup neither applies nor resolves.
        _own_mount = str(_config(metadata).get("backend") or "") in ("sglang", "strata", "maya")
        if not _own_mount and not (metadata.get("model_path") or metadata.get("path")):
            metadata = {**metadata, "model_path": _model_path(metadata, models_dir)}
        cfg = _config(metadata)
        if cfg.get("mtp_enabled") and not cfg.get("mtp_draft_model"):
            draft_path = _draft_path(metadata, models_dir)
            if draft_path:
                merged_cfg = {**cfg, "mtp_draft_model": draft_path}
                metadata = {**metadata, "config": merged_cfg}
    cfg = _config(metadata)
    backend = str(cfg.get("backend") or "rocm")
    visible_devices = str(cfg.get("visible_devices") or "")
    environment: dict[str, str] = {}
    devices: list[str] = []
    device_requests: list[dict[str, Any]] = []
    group_add: list[str] = []
    binds: list[str] = []

    if backend == "cuda":
        device_requests = [{"Driver": "nvidia", "Count": -1, "Capabilities": [["gpu"]]}]
        if visible_devices:
            environment["CUDA_VISIBLE_DEVICES"] = visible_devices
    elif backend == "mixed_vulkan" or cfg.get("mixed_vulkan"):
        # backend "mixed_vulkan", or a cluster spanning both AMD+NVIDIA
        # (flagged via cfg["mixed_vulkan"] in _build_launch_metadata).
        # AMD + NVIDIA in one container: AMD devices + NVIDIA runtime.
        # Bind-mount host NVIDIA graphics libs so libEGL_nvidia.so.0 (headless Vulkan ICD)
        # can initialize — the container runtime doesn't inject them with gpu+graphics caps.
        devices = ["/dev/kfd", "/dev/dri", "/dev/nvidia-modeset"]
        group_add = [config.render_group]
        device_requests = [
            {"Driver": "nvidia", "Count": -1, "Capabilities": [["gpu", "graphics", "utility"]]}
        ]
        _nlib = "/host/nvidia-libs"  # host lib dir mounted read-only into mgmt container
        _glx_patterns = [
            "libGLX_nvidia.so.*",
            "libnvidia-glcore.so.*",
            "libnvidia-glsi.so.*",
            "libnvidia-gpucomp.so.*",
            "libnvidia-tls.so.*",
            "libnvidia-glvkspirv.so.*",
            "libnvidia-present.so.*",
        ]
        import glob as _glob

        _nvidia_libs = [
            f
            for pat in _glx_patterns
            for f in _glob.glob(f"{_nlib}/{pat}")
            if ".so." in f.split("/")[-1]
        ]
        binds = [
            *[
                f"/usr/lib/x86_64-linux-gnu/{name}:/usr/lib/x86_64-linux-gnu/{name}:ro"
                for lib in _nvidia_libs
                for name in (lib.split("/")[-1],)
            ],
        ]
        environment["VK_ICD_FILENAMES"] = (
            "/usr/share/vulkan/icd.d/nvidia_egl_icd.json:/usr/share/vulkan/icd.d/radeon_icd.json"
        )
        if visible_devices:
            environment["GGML_VK_VISIBLE_DEVICES"] = visible_devices
    elif cfg.get("nvidia_vulkan"):
        # NVIDIA GPU on Vulkan backend: inject via nvidia container runtime.
        # Use the headless EGL ICD baked into the image (libEGL_nvidia.so.0).
        # "compute" is required: without it the runtime omits libnvidia-gpucomp.so and
        # the Vulkan ICD fails to init ("no usable GPU"), silently falling back to CPU.
        device_requests = [
            {
                "Driver": "nvidia",
                "Count": -1,
                "Capabilities": [["gpu", "graphics", "compute", "utility"]],
            }
        ]
        environment["VK_ICD_FILENAMES"] = "/usr/share/vulkan/icd.d/nvidia_egl_icd.json"
        if visible_devices:
            environment["GGML_VK_VISIBLE_DEVICES"] = visible_devices
    else:
        devices = ["/dev/kfd", "/dev/dri"]
        group_add = [config.render_group]
        if backend == "vulkan":
            # AMD-only Vulkan: pin the radeon ICD so only Mesa RADV enumerates.
            # The image also ships the NVIDIA ICD (present but non-functional here — no
            # libs injected) and lavapipe (CPU software); either could otherwise perturb
            # GGML's Vulkan device order or add a phantom device. Set unconditionally —
            # independent of visible_devices, which is empty when the inventory has no
            # vulkan_index for these cards.
            environment["VK_ICD_FILENAMES"] = "/usr/share/vulkan/icd.d/radeon_icd.json"
            if visible_devices:
                environment["GGML_VK_VISIBLE_DEVICES"] = visible_devices
        elif visible_devices:
            environment["HIP_VISIBLE_DEVICES"] = visible_devices

    if backend == "sglang":
        # Our RCCL build, with device asserts compiled out. Stock librccl needs
        # hostcall, hostcall needs PCIe atomics, and the card on the PCH root
        # port has none -- so any collective kernel fails to dispatch there and
        # TP>1 including that card dies. See runner/sglang/README.
        rccl = str(_config(metadata).get("rccl_lib_path") or "/opt/rccl/build")
        environment["LD_LIBRARY_PATH"] = rccl
        # sglang serves safetensors directories, which are far too large to sit
        # alongside the GGUFs on the models cache volume, so they get their own
        # mount. Profiles reference them as /sglang-models/<dir>.
        sglang_models = os.environ.get("SGLANG_MODELS_DIR", "/mnt/spare/sglang-models")
        binds.append(f"{sglang_models}:/sglang-models:ro")
        # Persist the triton/JIT caches across restarts. Each start gets a fresh
        # container, and a cold cache means serving-time kernel compilation --
        # which blows the readiness probe (mgmt reports "failed to launch" while
        # the runner is in fact still compiling) and can trip sglang's watchdog.
        cache_dir = os.environ.get("SGLANG_CACHE_DIR", "/mnt/spare/sglang-cache")
        binds.append(f"{cache_dir}:/root/.cache:rw")
    elif backend == "strata":
        # The Unsloth GGUF shards (read in place: experts stream from them) and setup's
        # prepared data (the pack, the MTP draft layer). Neither fits the HF cache layout,
        # and both mount at their host paths: the pack records the shards' absolute paths.
        binds.append(f"{STRATA_MODELS_DIR}:{STRATA_MODELS_DIR}:ro")
        binds.append(f"{STRATA_DATA_DIR}:{STRATA_DATA_DIR}:ro")
        # Strata's own switches are environment variables (STRATA_SPLIT_OWN, STRATA_*_TIMING, ...)
        environment.update({str(k): str(v) for k, v in (cfg.get("strata_env") or {}).items()})
    elif backend == "maya":
        # the GGUF shards and the pack beside them (it records the shards' paths), mounted as-is
        binds.append(f"{MAYA_MODELS_DIR}:{MAYA_MODELS_DIR}:ro")
        # its default <pack>/slots sits on that read-only mount: every set-aside conversation failed
        binds.append(f"{MAYA_SLOTS_DIR}:{MAYA_SLOTS_DIR}:rw")
        environment["MAYA_GLM_SLOT_DIR"] = MAYA_SLOTS_DIR
        # the weights disk: DeepSeek's bigger quants and GLM-5.3's pack live there
        binds.append(f"{MAYA_WEIGHTS_DIR}:{MAYA_WEIGHTS_DIR}:ro")
        maya_args = cfg.get("maya_args") or []
        maya_args = (
            [str(f) for f in maya_args] if isinstance(maya_args, list) else maya_args.split()
        )
        if "--pack" in maya_args:
            # DeepSeek (maya-ds4): the Engram shards' real home, and its pack writable - the engine
            # keeps its learned expert profile, CPU-lane timings and hipBLASLt picks there
            binds.append(f"{MAYA_SPILL_DIR}:{MAYA_SPILL_DIR}:ro")
            pack = maya_args[maya_args.index("--pack") + 1]
            binds.append(f"{pack}:{pack}:rw")
        elif "--model" in maya_args:
            # Inkling 2 (maya-ik2): its maya-ik2/ folder beside the GGUF, writable (what it learns)
            ik2_dir = str(Path(maya_args[maya_args.index("--model") + 1]).parent / "maya-ik2")
            binds.append(f"{ik2_dir}:{ik2_dir}:rw")
        # Maya's switches are env vars (MAYA_GLM_*: server.py maps them to STRATA_GLM_*)
        environment.update({str(k): str(v) for k, v in (cfg.get("maya_env") or {}).items()})

    if backend == "sglang":
        command = build_sglang_args(metadata, port=config.port)
    elif backend == "strata":
        command = build_strata_args(metadata, port=config.port)
    elif backend == "maya":
        command = build_maya_args(metadata, port=config.port)
    else:
        command = build_llama_server_args(metadata, port=config.port)
    return DockerContainerSpec(
        name=config.name,
        image=config.image,
        command=command,
        ports={f"{config.port}/tcp": config.port},
        devices=devices,
        device_requests=device_requests,
        group_add=group_add,
        environment=environment,
        binds=binds,
    )


class _UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, socket_path: Path):
        super().__init__("localhost")
        self.socket_path = socket_path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect(str(self.socket_path))


def docker_api(
    method: str,
    path: str,
    body: str | None = None,
    socket_path: Path = Path("/var/run/docker.sock"),
) -> dict[str, Any]:
    conn = _UnixHTTPConnection(socket_path)
    headers = {"Content-Type": "application/json"} if body is not None else {}
    try:
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        data = response.read()
        if response.status == 404:
            return {}
        if response.status >= 400:
            raise RuntimeError(f"docker {method} {path} failed: HTTP {response.status}")
        if not data:
            return {}
        return json.loads(data.decode("utf-8"))
    finally:
        conn.close()


class DockerRunner:
    def __init__(
        self, config: DockerRunnerConfig, models_dir: Path, host_models_dir: Path | None = None
    ):
        self.config = config
        self.models_dir = models_dir
        self.host_models_dir = host_models_dir or models_dir

    def _docker_json(self, method: str, path: str, body: str | None = None) -> dict[str, Any]:
        return docker_api(method, path, body, self.config.socket_path)

    def stop(self) -> None:
        self._docker_json("POST", f"/containers/{self.config.name}/stop?t=30")
        self._docker_json("DELETE", f"/containers/{self.config.name}?force=true")

    def _port_free(self) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            try:
                s.connect(("127.0.0.1", self.config.port))
                return False
            except OSError:
                return True

    def launch(self, metadata: dict[str, Any]) -> None:
        self.stop()
        deadline = time.monotonic() + 8.0
        while not self._port_free():
            if time.monotonic() > deadline:
                raise RuntimeError(
                    f"port {self.config.port} is still occupied after stopping the runner container — "  # noqa: E501
                    "a native llama-server process is likely running on the host; "
                    f"stop it before switching models (kill $(lsof -ti :{self.config.port}))"
                )
            time.sleep(0.25)
        spec = build_runner_container_spec(metadata, self.config, self.models_dir)
        env = [f"{key}={value}" for key, value in spec.environment.items()]
        binds = [f"{self.host_models_dir}:/models:rw"] + spec.binds
        host_config: dict[str, Any] = {
            "NetworkMode": "host",
            # RCCL uses shared-memory transport when PCIe peer access is unavailable.
            # Docker's 64 MiB default is too small for three-GPU communicators and
            # makes llama.cpp silently fall back to its slow butterfly all-reduce.
            "ShmSize": self.config.shm_size,
            # Maya DS4_ENGRAM_RAM mlocks the ~110 GB Engram tables; Docker's 8 MiB default fails it.
            "Ulimits": [{"Name": "memlock", "Soft": -1, "Hard": -1}],
            # Docker's seccomp profile blocks mbind without SYS_NICE: Maya DS4's per-node CPU-lane
            # copies then land wherever first touch puts them and each socket reads half remote.
            "CapAdd": ["SYS_NICE"],
            # ... and has no rule for move_pages at all: maya-hy4's placer got EPERM and ~96% of its
            # CPU-lane expert pages stayed on node 0. Docker's default + move_pages (SYS_NICE).
            "SecurityOpt": [f"seccomp={RUNNER_SECCOMP}"],
            # Runners die on their own: the qwen4exp HIP backend takes a GPU page fault
            # ("Memory access fault by GPU node-N") every few hours at deep context and
            # exits 139, and nothing was bringing it back — one such fault cost an hour of
            # silent downtime. Bounded rather than unless-stopped on purpose: a genuinely
            # broken profile should stop retrying and surface, not loop on a 45 s model load
            # forever. stop() removes the container, so this never fights a deliberate stop.
            "RestartPolicy": {"Name": "on-failure", "MaximumRetryCount": 10},
            "Binds": binds,
            "Devices": [
                {"PathOnHost": device, "PathInContainer": device, "CgroupPermissions": "rwm"}
                for device in spec.devices
            ],
            "GroupAdd": spec.group_add,
        }
        if spec.device_requests:
            host_config["DeviceRequests"] = spec.device_requests
        payload = {
            "Image": spec.image,
            "Cmd": spec.command,
            "Env": env,
            "HostConfig": host_config,
        }
        self._docker_json(
            "POST", f"/containers/create?name={self.config.name}", json.dumps(payload)
        )
        self._docker_json("POST", f"/containers/{self.config.name}/start")

    def is_running(self) -> bool:
        data = self._docker_json("GET", f"/containers/{self.config.name}/json")
        state = data.get("State") if isinstance(data, dict) else None
        return bool(isinstance(state, dict) and state.get("Running"))

    def logs(self, lines: int = 80) -> list[str]:
        # Imported lazily to avoid a module cycle with log_stream.
        from .log_stream import _docker_logs_tail

        return _docker_logs_tail(lines, self.config.name)
