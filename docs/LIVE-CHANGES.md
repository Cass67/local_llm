# Live changes on ubt26

What runs on the GPU host, and every change made to it. Add an entry for each change to a live service, image,
profile, host setting or fan/power setting, newest first. Use the template at the bottom. The "Live now" section
always describes the current state, so update it in the same commit.

Speed figures are the bench of their day (old box, the 8-prompt set, then `pair.py` warm rounds). Read each entry's
before -> after as that change's gain. The figures do not chain into one number.

## Live now

**Model (2027-01-02, `navi3` `v1.0.6` / `ffecc35` distroless `1.03 GB`, `--parallel 1` TP 4-way):** `hy41-flash-angelslim` (`AngelSlim/Hy4.1-flash-GGUF` `Q4_K_M`, `157 GiB` + `peasantsmith` `mmproj-Hy4.1-Flash.gguf` `749 MiB` + `tencent/Hy4.1-flash` DFly2.1 drafter `Hy4.1-Flash-drafter.dfly2` `1.6 GiB`, packed at `/mnt/models/hy4.1-flash-angelslim/maya-hy4/`, `navi3-hy4`, 42 layers TP4 `0-42`, **`12,915 / 20,992` (62%) in VRAM**) profile `default` on cluster `0663b08f`, port 8088 (and router `:3200`, UI `/navi3`), ctx **`524288`**, `--tp auto --chunk 2048 --kv-resident 32768 --reserve-gb 0.25` (no `--parallel`). Image `navi3:v1.0.6` = `navi3:latest` = `local-llm-runner-maya:latest` (`e04ce79b8f8b`). Loaded in `68.99 s` (`pstream_gb=34.4 GB`); smoke test **`93.34 tok/s`** decode (`DFly2 70/88`).

**Previous live Hy4 reference (`maya-rdna3` `2373215` slim `1.23 GB`):** `maya-hy41-flash-angelslim`, image `:v1.2.45-maya-rdna3-slim` (`c300de143739`, `1.23 GB`, kept for rollback), cold startup `64.0 s`, `math-t0` `86.10`, `python-lru` `82.10`, `cpp-spsc` `83.20`, `16.2K` prefill `1,782.8 tok/s`.

**Previous live Hy4 reference (`v1.2.45` stock patched):** `maya-hy41-flash-angelslim`, image `:v1.2.45-rocm104-ds4prs-strata-nc-p45-hy4cpu` (`b06738a8f1c6`, `16.5 GB`, kept for rollback), cold startup `64.5 s`, `math-t0` `83.50`, `python-lru` `80.40`, `cpp-spsc` `81.30`, `16.2K` prefill `1,782.1 tok/s`.

**Previous live Hy4 reference (`v1.2.43`):** `maya-hy41-flash-angelslim`, image `:v1.2.43-rocm104-ds4prs-strata-nc-p43` (`7e3fb9a43b48`), 15 patches, cold startup `96 s`, `python-lru` `71.79`, `cpp-spsc` `70.65`, `14K` prefill `1,146.5 tok/s`.

## Log

### 2027-01-02 `ubt26-dell-fand`: raised idle thresholds (`CPU_LOW=66`/`CPU_HIGH=72`, `DIMM_LOW=48`/`DIMM_HIGH=55`)

- What: Updated `scripts/ubt26-dell-fand` and `ubt26:/usr/local/bin/ubt26-dell-fand` (backup: `/usr/local/bin/ubt26-dell-fand.bak-20270102-thresh`) from `CPU_LOW=60`/`CPU_HIGH=65`, `DIMM_LOW=45`/`DIMM_HIGH=50` to `CPU_LOW=66`/`CPU_HIGH=72`, `DIMM_LOW=48`/`DIMM_HIGH=55`, then restarted `ubt26-dell-fand.service`. Kept `GPU_LOW=55`/`GPU_HIGH=60` and `IOC_LOW=58`/`IOC_HIGH=62`.
- Why: CPU1 naturally idles at `61–62°C` (and one DIMM at `45–46°C`), so the old thresholds kept the case fans stuck in BIOS auto (`896/1106 RPM`) after a brief spike during a smoke test.
- Effect: `ubt26-dell-fand.service` active; `quiet mode engaged (cpu=64C gpu=40C ioc=47C dimm=46C)`; `Other Fan` dropped back to **`421 / 435 RPM`**; `Processor Fan` **`970 / 991 RPM`** (CPU0 `43°C`, CPU1 `61°C`, DIMM `23–46°C`).
- Rollback: `sudo cp -a /usr/local/bin/ubt26-dell-fand.bak-20270102-thresh /usr/local/bin/ubt26-dell-fand && sudo systemctl restart ubt26-dell-fand.service`

### 2027-01-02 CPU governor: reverted `schedutil` → `performance`

- What: Restored `scripts/cpu-governor`, `scripts/cpu-governor.service`, and `ubt26` (`/usr/local/bin/cpu-governor`, `/etc/systemd/system/cpu-governor.service` from `*.bak-20270102-perf`) back to `performance`, reloaded systemd, and restarted `cpu-governor.service`.
- Why: Dropping idle clocks to ~1.2 GHz did not lower CPU1 idle temp (`61–62°C` vs `43–44°C` on CPU0; Socket 1 draws `40.0 W` vs `27.2 W` on Socket 0 at idle in warmer downstream airflow, paste is fresh on both), so there is no thermal reason to give up `performance` governor speed.
- Effect: All 88 threads back on `performance`; `cpu-governor.service` active.
- Rollback: set `schedutil` in `scripts/cpu-governor` and `cpu-governor.service` and restart.

### 2027-01-02 CPU governor: `performance` → `schedutil`

- What: Updated `scripts/cpu-governor` and `scripts/cpu-governor.service` (and deployed to `ubt26:/usr/local/bin/cpu-governor` and `/etc/systemd/system/cpu-governor.service`, backups `*.bak-20270102-perf`) to set `schedutil` instead of `performance`, then ran `systemctl daemon-reload && systemctl restart cpu-governor.service`.
- Why: Reduce idle CPU clocks from 2.4 GHz (99%) down to 1.2 GHz to lower idle heat alongside the quiet chassis fan profile.
- Effect:
  - **Governor / clocks:** all 88 threads `schedutil`, idle `min=1197 avg=1231 max=2400 MHz`.
  - **Temps (25 s after switch, `ubt26-dell-fand` active at 419/432 RPM case, 1000/992 RPM CPU):** CPU0 `44°C`, CPU1 `62°C` (still below `65°C` BIOS-auto handback), DIMM `23–44°C` (below `50°C` handback).
  - **Smoke test (`:3200`, `model=router`, `temperature=0.0`, `max_tokens=128`):** `58.67 tok/s` decode (`predicted_ms=2181.7`, `DFly2 50/73`, `wall=3.19 s`).
- Rollback: `sudo cp -a /usr/local/bin/cpu-governor.bak-20270102-perf /usr/local/bin/cpu-governor && sudo cp -a /etc/systemd/system/cpu-governor.service.bak-20270102-perf /etc/systemd/system/cpu-governor.service && sudo systemctl daemon-reload && sudo systemctl restart cpu-governor.service`

### 2027-01-02 Idle acoustics: GPU zero-RPM (`MIN_PWM=25`) + Dell Precision 7910 quiet chassis fan daemon (`ubt26-dell-fand`)

- What:
  - Updated `scripts/gpu-fan-floor` and `ubt26:/usr/local/bin/gpu-fan-floor` (backup: `/usr/local/bin/gpu-fan-floor.bak-20270102-quiet`) from `MIN_PWM=60`, `ZERO_RPM=0`, curve `25:60/40:75/55:90/65:100/75:100%` to `MIN_PWM=25`, `ZERO_RPM=1`, curve `45:25/55:50/65:75/72:100/80:100%`. Kept `TARGET_TEMP=50`, `UV_MV=-50`, `ASROCK_UV_MV=-75`, and max `OD_RANGE` acoustic limits (`3000`/`3600` RPM).
  - Added `scripts/ubt26-dell-fand` + `scripts/ubt26-dell-fand.service` and installed/enabled them on `ubt26` (`/usr/local/bin/ubt26-dell-fand`, `/etc/systemd/system/ubt26-dell-fand.service`). In quiet mode (all of CPU `<60°C`, GPU junction `<55°C`, `mpt3sas` IOC `<58°C`, DIMM `<45°C`), holds `dell_smm` chassis fans (`pwm3`/`pwm4`) at `0` while keeping CPU fans (`pwm1`/`pwm2`) at `128` (~1000 RPM). Hands all fans back to Dell BIOS auto (`pwm*_enable=2`) when CPU `>=65°C`, GPU junction `>=60°C`, IOC `>=62°C`, or DIMM `>=50°C`, and on any daemon exit (`trap`).
- Why: All 4 GPUs were spinning at 2116–2329 RPM at idle (23–26°C edge), and Dell Precision 7910 BIOS held chassis fans at 745–1100 RPM with no option to stop them.
- Effect (verified 33s after start, `:3200/v1/models` `http=200`):
  - **GPUs:** `2116–2329 RPM` → **`0 RPM`** (`pwm1: 0%`) on all 4 cards (edge 24–28°C, junction 30–32°C, mem 26–44°C).
  - **Dell chassis fans (`Other Fan`):** `745 / 1100 RPM` → **`421 / 434 RPM`** (hardware minimum on Precision 7910; `dell_smm` `pwm=0` does not stop them completely).
  - **Dell CPU fans (`Processor Fan`):** **`994 / 991 RPM`** (CPU0 42°C, CPU1 59°C, IOC 46°C, DIMM 22–39°C).
  - **Services:** `gpu-fan-floor.timer` active (`retries=0` on all 4 cards), `ubt26-dell-fand.service` active (no restarts).
- Rollback:
  - GPUs: `sudo cp -a /usr/local/bin/gpu-fan-floor.bak-20270102-quiet /usr/local/bin/gpu-fan-floor && sudo systemctl start gpu-fan-floor.service`
  - Case fans: `sudo systemctl disable --now ubt26-dell-fand.service` (exit trap restores Dell BIOS auto `pwm*_enable=2`)

### 2027-01-02 `navi3` `v1.0.6` (`9dce4aa` + `ffecc35`): rolled live onto cluster `0663b08f` (`93.34 tok/s`)

- What: Deployed `navi3:v1.0.6` (`e04ce79b8f8b`, tagged `navi3:latest` and `local-llm-runner-maya:latest`) onto cluster `0663b08f` (`hy41-flash-angelslim`, profile `default`) via `local-llm-mgmt`. Includes `v1.0.5` (`9dce4aa`: engine exit `/health` `503` monitoring, hardened `/v1/responses` + `--request-timeout`, C++ CTest + CI, `build_id.cmake` `.git` guard, updated protocol/usage/build docs) and `v1.0.6` (`ffecc35`: dead CUDA/Metal cleanup, `rocm-smi` in `parallel_test.py`, updated `docs/IMPROVEMENTS.md`).
- Why: Promote the latest verified `navi3` release to live serving.
- Effect (`restarts=0`, `load_sec=68.99s`, `image=sha256:e04ce79b8f8b`):
  - **`/status.json`:** `ready: true`, `version: "1.0.6"`, `context: 524288`, `parallel: 1`.
  - **Memory & experts:** **`12,915 / 20,992` (62%)** in VRAM, `pstream_gb=34.4 GB`, `engram_gb=63.4 GB`, `kv_host_gb=4.58 GB`, `vision_gb=0.80 GB`, `VmRSS=200.3 GiB`, `VmLck=149.1 GiB`.
  - **Smoke test (`:3200`, `max_tokens=128`, `temperature=0.0`):** **`93.34 tok/s`** decode (`predicted_ms=1371.3`, `DFly2 70/88`, wall `2.55 s`).
- Rollback: re-tag `navi3:v1.0.4` (`dd5745ca1881`) as `local-llm-runner-maya:latest` and stop+start cluster `0663b08f`.

### 2027-01-02 `navi3` `v1.0.4`: restored `--parallel 1` TP 4-way (`12,915 / 20,992` experts, `86.73 tok/s`)

- What: Restored `ubt26:~/.local/share/local_llm/profiles.json` from `profiles.json.bak-20270102-parallel-4` (`--tp auto --chunk 2048 --kv-resident 32768 --reserve-gb 0.25`, no `--parallel`, `HY4_KV_GROW=1`, `MAYA_HY4_SLOT_KEEP=1`) and restarted cluster `0663b08f` via `local-llm-mgmt` (`backend.active_runners.stop` + `start`), keeping `navi3:v1.0.4` (`dd5745ca1881`).
- Why: `--parallel 4` squeezed VRAM-resident experts down to `33.6%` (TP4) / `50.8%` (layer split) and dropped throughput ~3× (`~29–32 tok/s`) vs `--parallel 1` TP 4-way.
- Effect (`restarts=0`, `load_sec=63.8s`, `image=sha256:dd5745ca1881`):
  - **VRAM experts:** **`12,915 / 20,992` (62%)**, `pstream_gb=34.4 GB`, `engram_gb=63.4 GB`, `kv_host_gb=4.58 GB`, `vision_gb=0.80 GB`, `VmRSS=200.3 GiB`, `VmLck=149.1 GiB`.
  - **`/status.json`:** `ready: true`, `version: "1.0.4"`, `context: 524288`, `parallel: 1`.
  - **Smoke test (`:3200`, `max_tokens=128`, `temperature=0.0`):** **`86.73 tok/s`** decode (`predicted_ms=1475.8`, `DFly2 70/88`).
- Rollback (if testing `--parallel 4` again): re-apply `--tp 4 --kv-resident 4096 --reserve-gb 4.0 --parallel 4` (or layer split with `HY4_HOST_STAGE=1`).

### 2027-01-02 `navi3` `v1.0.4`: `--tp 4 --parallel 4` verified live (3-way benchmark matrix)

- What: Passed explicit `--tp 4` (bypassing `--tp auto`'s 50% expert floor) with `--kv-resident 4096 --reserve-gb 4.0 --parallel 4` and removed `HY4_HOST_STAGE=1`. Recreated cluster `0663b08f`.
- Why: Test whether keeping 4-way TP + `HY4_TP_PSTREAM=1` beats layer split under `--parallel 4`.
- Effect (`restarts=0`, `load_sec=108.0s`, `7,052 / 20,992` experts = `33.6%`, `pstream_gb=59.4 GB`):
  - **Single-stream:** `29.19 tok/s` (`4.38 s` / `128` tok).
  - **4-way parallel:** `30.94 tok/s` aggregate (`16.55 s` / `512` tok; `7.74–8.42 tok/s` each).
  - **Prefix reuse:** `1527 / 1546` (**`98.8%`**).
  - **Conclusion:** 4× 512K session caches + `RDNA FP16` cache squeeze VRAM experts down to `33.6%` (`pstream_gb` jumps `34.4 → 59.4 GB`), saturating DDR4. `--parallel 1` TP 4-way (`89.7 tok/s`, `12,915 / 20,992` experts) is **~3× faster**.
- Rollback: `ssh ubt26 'cp -a ~/.local/share/local_llm/profiles.json.bak-20270102-parallel-4 ~/.local/share/local_llm/profiles.json'` and stop+start cluster `0663b08f`.

### 2027-01-02 `navi3` `v1.0.4` (`117fb5b` + `236848e`): `--parallel 4` + `NAVI3_HY4_SLOT_KEEP=1` prefix LRU + graceful `HY4_KV_GROW=1`

- What: Implemented `multi=N` rid multiplexing in Go (`go/internal/engine/engine.go`, `TestFakeEngineParallelMulti` race-tested, `117fb5b`). In C++ (`src/hy4/hy4_model.cu`, `src/hy4/hy4_main.cpp`, `236848e`), made `HY4_KV_GROW=1` gracefully log-and-disable under `--parallel N`, enabled `NAVI3_HY4_SLOT_KEEP=1` across all `N` slots with prefix-affinity LRU routing (plus dirty-slot flush on `QUIT`), added `backtrace()` to `hy4_crash_signal`, and added bounds/null checks in `session_alloc()`. Root-caused the prior `SIGSEGV (11)` to `hipMemcpyPeerAsync` inside `peer_setup()` when layer split was chosen. Rebuilt `navi3:v1.0.4` (`dd5745ca1881`) and deployed `--parallel 4 --kv-resident 16384 --reserve-gb 0.5` + `HY4_HOST_STAGE=1` on cluster `0663b08f`.
- Why: Run 4 concurrent requests with `HY4_KV_GROW=1` and `NAVI3_HY4_SLOT_KEEP=1` enabled together.
- Effect (`restarts=0`, `load_sec=50.6s`, `10,660 / 20,992` experts in VRAM, layer split + host-staged handoffs):
  - **Single-stream:** `30.06 tok/s` (`4.26 s` for `128` tok).
  - **4-way parallel:** **`31.99 tok/s` aggregate** (`16.01 s` wall for `512` tok; `8.00–9.56 tok/s` per request).
  - **Prefix reuse (`--parallel 4`):** `turn2` reused **`1527 / 1546` (`98.8%`)**.
- Rollback (back to ~90 tok/s TP `--parallel 1`): `ssh ubt26 'cp -a ~/.local/share/local_llm/profiles.json.bak-20270102-parallel-4 ~/.local/share/local_llm/profiles.json'` and stop+start cluster `0663b08f`.

### 2027-01-02 `navi3` `v1.0.2` (`0ca7973` + `ac39bf5`): single-source `VERSION` + full `maya` rename purge across 263 files

- What: Wired `VERSION` as the single source of truth across `CMakeLists.txt` (scoped to `hy4_model.cu`/`ds4_model.cu` so future bumps don't invalidate the C++ cache), `go/internal/engine/engine.go`, `navi3-serve --version`, `Dockerfile` (`-ldflags -X`), and `docker/build.sh` (auto-tags `navi3:v<VERSION>`). Replaced all remaining `maya`/`MAYA`/`Maya` references with `navi3`/`NAVI3`/`Navi3` across **263 files** (keeping MIT credit in `README.md`/`LICENSE` and external HF URLs in `tools/*/download*.json`); simplified `include/navi3/platform/env_alias.hpp` to a no-op. Bumped `VERSION` to `1.0.2`, rebuilt `navi3:v1.0.2` (`d6364b78a419`), and recreated cluster `0663b08f`.
- Why: Single version string that increments cleanly per change and complete removal of inherited `maya` naming from code.
- Effect (`restarts=0`, `load_sec=68.7s`, `experts=12,915/20,992`): `navi3-serve --version` prints `navi3-serve 1.0.2`; `/health` and `/status.json` report `"version":"1.0.2"`; `NAVI3_HY4_SLOT_KEEP: 1` active (`hy4 slots: on`); `:3200` smoke test `200`.
- Rollback: revert `ac39bf5` / `0ca7973` in `Cass67/navi3`, rebuild via `./docker/build.sh --tag local-llm-runner-maya:latest`, and stop+start cluster `0663b08f`.

### 2027-01-02 `navi3` (`b15c41d`): P0/P1/P2/P3 fixes from `IMPROVEMENTS.md` review

- What: Fixed streaming SSE errors (defer headers until first event; emit SSE error + `[DONE]` on mid-stream errors), handled engine `ERR` lines with drain-until-`DONE`, synchronized `STOP` cancellation + `stdinMu`, fixed queue off-by-one + cancelled-while-queued error + 5 s `Close()` timeout, rejected DS4 images & ignored Hy4 `logprobs`, released `e.mu.RLock` before reading `/proc/<pid>/status`, preserved existing `LD_LIBRARY_PATH`, added `ReadHeaderTimeout`/`IdleTimeout`/graceful `Shutdown` + `s.mon.Close()` + `http.MaxBytesReader`, hardened `vision.loadBytes` (32 MiB cap, dimension/pixel guard, SSRF-blocking `http.Client`), added fake-engine integration tests (`go test -race ./...`), aligned `VERSION` to `1.0.0-navi3`, tightened `.dockerignore`, ran `go mod tidy`, and removed dangling `maya_names` import in `tools/_paths.py`. Rebuilt `navi3:latest` (`095ebeef1be4`) and recreated cluster `0663b08f`.
- Why: Address P0–P3 findings from Hy4's static code review (`docs/IMPROVEMENTS.md`).
- Effect: `go test -race -v ./internal/engine` & `go vet ./...` clean; cluster `0663b08f` `READY` (`restarts=0`), non-streaming and streaming SSE smoke tests pass.
- Rollback: revert `b15c41d` in `Cass67/navi3`, rebuild via `./docker/build.sh --tag local-llm-runner-maya:latest`, and stop+start cluster `0663b08f`.

### 2027-01-01 `hy41-flash-angelslim`: `--chunk 4096` → `--chunk 2048` (**+1,599 experts in VRAM**, `61.5%` resident, `2,006.6 tok/s` prefill)

- What: Backed up `profiles.json` (`profiles.json.bak-20270101-chunk-2048`) and changed `--chunk` from `4096` to `2048` in `families.hy41-flash-angelslim.profiles.default.maya_args`, then recreated cluster `0663b08f`.
- Why: Shrink prompt/scratch buffers (~`3.0 GB` saved across 4 GPUs) to fit more routed experts in VRAM without touching hot KV rings.
- Effect (`restarts=0`, `load_sec=68.8s`):
  - **VRAM experts:** `11,316 / 20,992` (53.9%) → **`12,915 / 20,992` (61.5%)** (**+1,599 experts**; **+2,050** vs original `10,865` baseline).
  - **Per-GPU pool / prompt / free:** head `11.54 GB` (`2,706` slots) / `1.58 GB` / `0.99 GB`; GPUs 1–3 `14.51 GB` (`3,403` slots) / `0.90 GB` / `0.87 GB`.
  - **RAM:** `pstream_gb` `41.3 GB` → **`34.4 GB`** (`-6.9 GB` CPU-lane experts), `engram_gb` `63.4 GB`, `kv_host_gb` `4.58 GB`, `vision_gb` `0.80 GB`, `VmRSS` `200.3 GiB`, `VmLck` `149.1 GiB`.
  - **Smoke tests (`:3200`):** `math-t0` **`89.65 tok/s`** (`DFly2 71/94`), `prefill-2k` **`2,006.6 tok/s`** prefill (`67.34 tok/s` decode, `DFly2 47/68`).
- Rollback: `ssh ubt26 'cp -a ~/.local/share/local_llm/profiles.json.bak-20270101-chunk-2048 ~/.local/share/local_llm/profiles.json'` and stop+start cluster `0663b08f`.

### 2027-01-01 `navi3`: per-GPU VRAM & host RAM breakdown UI + `--reserve-gb 0.25` (**+451 experts in VRAM**, `91.28 tok/s`)

- What: Parsed engine `VRAM` plan lines and RAM startup notes (`Engram`, `HY4_TP_PSTREAM`, `kv_host_gb`, `vision tower`, expert counts) plus `/proc/<pid>/status` (`VmRSS`/`VmLck`) in `go/internal/engine/engine.go` (`telemetry_test.go`), and rendered stacked color bars + legends on each GPU card and the Memory card in `go/internal/api/status.html`. Backed up `profiles.json` (`profiles.json.bak-20270101-reserve-gb`) and added `--reserve-gb 0.25` to `hy41-flash-angelslim` `default`. Rebuilt `navi3:latest` (`4a1842cc3222`, `14 s`) and recreated cluster `0663b08f`.
- Why: Show exact VRAM and RAM consumers in the Status UI and reclaim unused reserve headroom for more VRAM-resident experts.
- Effect (`restarts=0`, `load_sec=70.5s`):
  - **VRAM experts:** `10,865 / 20,992` (51.8%) → **`11,316 / 20,992` (53.9%)** (**+451 experts**; `3,034` slots × 3 GPUs + `2,214` on head GPU).
  - **RAM:** `pstream_gb` `43.2 GB` → **`41.3 GB`**, `engram_gb` `63.4 GB`, `kv_host_gb` `4.58 GB`, `vision_gb` `0.80 GB`, `VmRSS` `207.1 GiB`, `VmLck` `149.1 GiB`.
  - **Free VRAM:** `1.82–1.93 GB` per card; smoke test **`91.28 tok/s`** (`DFly2 72/88`).
- Rollback: `ssh ubt26 'cp -a ~/.local/share/local_llm/profiles.json.bak-20270101-reserve-gb ~/.local/share/local_llm/profiles.json'` and stop+start cluster `0663b08f`.

### 2027-01-01 `navi3` (`d41832c`): pure-Go `lltop` hardware/system telemetry + live log streaming in Status UI

- What: Added `go/internal/sysmon` (`sysmon.go` + `sysmon_test.go`) reading AMD GPU stats (`/sys/class/drm`), CPU/load/mem/diskstats (`/proc`), and CPU/NVMe/chassis fan thermals (`/sys/class/hwmon`) every 1 s with zero external binaries. Captured live engine stderr + startup stdout lines in a 100-line ring buffer (`RecentLogs` in `go/internal/engine/engine.go`). Exposed `host` in `/status.json`, added `Cache-Control: no-store` on `/status` (`go/internal/api/server.go`), and upgraded `go/internal/api/status.html` with `lltop` panels (4-GPU grid with Core/Mem/VRAM bars + temps/power/fan/clocks, CPU load/heatmap/thermals/fans, RAM/Swap, responsive Disk I/O table, Live Logs vs Startup Info toggle, Live/Paused + Refresh controls). Rebuilt `navi3:latest` (`cdaf964eca14`, `15 s`) and recreated cluster `0663b08f`.
- Why: Bring `lltop` monitoring directly into the Navi3 Status page with live GPU VRAM/RAM/log updates even while `LOADING`.
- Effect: Verified inside distroless container (4 GPUs with Gigabyte/ASRock/Sapphire labels, 88 CPU cores, `1002.7 GiB` RAM, 7 block devices, 2 CPU + 2 NVMe temps, 5 fans, 100 live log lines).
- Rollback: revert `d41832c` in `Cass67/navi3`, rebuild via `./docker/build.sh --tag local-llm-runner-maya:latest`, and stop+start cluster `0663b08f`.

### 2027-01-01 `navi3` (`0e51c22`): skip redundant slot saves on small tail rewinds + cache Go BPE segments/pieces

- What: Separated `slot_save` from `slot_take` in `src/hy4/hy4_main.cpp` so small resumable tail rewinds (`<= HY4_SLOT_REWIND_MAX`, default `8192`, `>= 75%` prefix match, e.g. client `<think>`-stripping) skip the synchronous 1.5 GB KV snapshot (`dirty` stays `true` so real conversation switches still save). Added bounded `segCache` (2,048 entries / 32 MiB) and `pieceCache` (65,536 entries) plus `strings.Contains` special-token fast-skip in `go/internal/tokenizer/bpe.go`, with `TestHy4EncodeCacheConsistency` in `bpe_test.go`. Rebuilt `navi3:latest` (`0fa263ac13f9`, `31 s`) and recreated cluster `0663b08f` via `local-llm-mgmt`.
- Why: Every Forge turn at 150K context paid ~2.1–2.4 s for a redundant `hy4 slots: saved` snapshot before prefill and ~0.8–1.0 s re-tokenizing the unchanged 150K prompt through `regexp2`.
- Effect (`restarts=0`, `load_sec=72.02s`, `image=sha256:0fa263ac13f9`):
  - **Live 2-turn tail-rewind check (`:3200`):** Forge's 170K conversation resumed from disk and was saved on the real switch; Turn 2 of the tail-rewind test (`prompt 1646 = 1627 reused + 19 read in 694 ms`, `cached=1627`, `48 gen in 715 ms`, **`1.67 s` total**) logged **zero** `hy4 slots: saved`.
  - **Unit tests:** `go test -v ./...` passes (including `TestHy4EncodeCacheConsistency`).
- Rollback: revert `0e51c22` in `Cass67/navi3`, rebuild via `./docker/build.sh --tag local-llm-runner-maya:latest`, and stop+start cluster `0663b08f`.

### 2027-01-01 `navi3` (`0a4236b` + `2b3ec66`): fix multi-turn KV prefix-cache thrashing (`98.4%` reuse) + rename `navi3-hy4`/`navi3-ds4` log prefixes

- What: Replaced **263** `maya-hy4`/`maya hy4`/`maya-ds4`/`maya ds4` log and comment strings across 45 files in `src/hy4/` and `src/ds4/` (`0a4236b`). Fixed severe prefix-cache thrashing caused by randomized Go map iteration (`for k, v := range args`) in `RenderHy4` (`hy4.go`) and `RenderDS4` (`ds4.go`) by adding `orderedJSONArgs()`/`marshalOrderedArgs()` and switching `OutputParser.curArgs` (`parser.go`) to `[]kvPair` (`2b3ec66`). Rebuilt `navi3:latest` (`fb3ea8c10663`) and restarted cluster `0663b08f`.
- Why: Randomized tool-call arg key order diverged rendered prompts at the first multi-arg tool call in 100K+ histories (forcing 45K–70K token re-prefills every turn), and engine logs still printed `maya hy4 serve:`.
- Effect (`CLUSTER_RESTARTS=0`, `ENGINE_READY after 75s`):
  - **Live 3-turn multi-arg tool-call KV cache test:** `turn=1` `0/1290` (`0.0%`), `turn=2` **`1290/1311` (`98.4%`)**, `turn=3` **`1311/1332` (`98.4%`)**.
  - **Logs:** clean `navi3-hy4:` and `navi3 hy4 serve:` prefixes (remaining `maya-hy4` text is only the on-disk pack path `/mnt/models/hy4.1-flash-angelslim/maya-hy4`).
- Rollback: revert `2b3ec66` / `0a4236b` in `Cass67/navi3`, rebuild via `./docker/build.sh --tag local-llm-runner-maya:latest`, and restart `0663b08f`.

### 2027-01-01 `hy41-flash-angelslim` (`navi3` `iq_avx2.cpp`): `HY4_PROF=1` + precomputed `Q8_K` `bs16` + NTA prefetches (`cpp-spsc` **+4.5%**, warm `90.61 tok/s` post-prefill decode)

- What: Profiled live `navi3-hy4` with `HY4_PROF=1` (`738` lane calls, `38,177` entries: CPU-lane `0.716 s` = `67.7%` of decode [`gate/up` `0.443 s` / `41.9%`, `down` `0.223 s` / `21.1%`]; GPU attention `0.307 s` = `29.0%`). In `src/kernels/cpu/iq_avx2.cpp`, precomputed `Q8_K` `bs16` (`_mm_hadd_epi16`) once per `(r0..r1)` chunk in `q4k_gu_split<NT>` and added NTA (`__builtin_prefetch(..., 0, 0)`) streaming prefetches for `Q4_K` `gate`/`up` rows & blocks and `Q6_K` `down` blocks. Rebuilt `navi3:latest` (`478d9bcea2a3`, export `2.2 s`) and restarted cluster `0663b08f`.
- Why: Target the #1 decode bottleneck (`63%` of total decode time) without evicting hot `Q8_K` activations from L1/L2.
- Effect (`GGML_DIFF=0`, `CLUSTER_RESTARTS=0`, `ENGINE_READY after 75s`):
  - **Matched Run 1 (identical `dfly` counts vs prior):** `math-t0` `79.48` (`100283`, `109/143`), `python-lru` `66.10` (`276/338`), `cpp-spsc` **`67.71 tok/s`** (`259/406`, **`+4.5%`** vs `64.82`), `prefill-14k` `1,801.5 tok/s` (`66.82` dec).
  - **Warm Run 2:** `warmup` `84.03`, `math-t0` **`84.12`** (`100283`), `python-lru` **`76.23`**, `cpp-spsc` **`72.37`**, `prefill-14k` `1,793.8 tok/s` (**`90.61 tok/s`** decode).
- Rollback: revert `src/kernels/cpu/iq_avx2.cpp` in `Cass67/navi3`, rebuild via `./docker/build.sh --tag local-llm-runner-maya:latest`, and restart `0663b08f`.

### 2027-01-01 `navi3` (`b1a47ef`): Grafana `navi3` panels, `-6,497` dead HIP lines, live `navi3-ds4` verify, rename models without `maya-` prefix

- What: Added **navi3 Engine** row and 4 panels (`id` `200`–`204`: decode/prefill TPS, draft acceptance %, active requests & loop aborts, status stats) to `monitoring/grafana/dashboards/local-llm.json` and restarted `local-llm-grafana`. Folded **300 dead CUDA/Wave64/non-`gfx1100` preprocessor blocks** (`-6,497` lines) across `exl3.cu`, `ds4_kernels.cu`, `glm_batch.cu`, and `glm_fast.cu` (pushed `Cass67/navi3` `b1a47ef`, rebuilt `9c22954f620d`). Verified `navi3-ds4` live with zero manual `-e` env vars (numeric `--group-add 991`). Backed up `profiles.json` (`profiles.json.bak-20270101-rename-navi3`) and renamed `maya-hy41-flash-angelslim` → **`hy41-flash-angelslim`** and `maya-dsv41-1214-heabsy` → **`dsv41-1214-heabsy`** (plus `runs/accepted/`).
- Why: Complete monitoring visibility, finish stripping dead non-`gfx1100` branches, confirm plug-and-play DS4 defaults + `logprobs` live, and drop `maya-` from active model names.
- Effect:
  - **Grafana:** `25` panels loaded, `GRAFANA_STATUS=running RESTARTS=0`.
  - **Live `navi3-ds4` (`dsv41-1214-heabsy`, zero manual `-e` env vars):** `DS4_READY after 156s`, `ctx=32768`, `applied_defaults_count=31`, `math-t0` **`100283`** exact (`finish=stop`), `logprobs_len=72` (w/ `top_logprobs`), **DSpark `53/65` (`81.5%`)**, `37.45 tok/s`.
  - **Restored Hy4 (`hy41-flash-angelslim`):** `8088_HEALTH={"model":"hy41-flash-angelslim","status":"ok","version":"1.0.0-navi3"}`, `3200_MODELS=200`, `3001_STATUS_MODEL=hy41-flash-angelslim`, `CLUSTER_RESTARTS=0`.
- Rollback: `ssh ubt26 'cp -a ~/.local/share/local_llm/profiles.json.bak-20270101-rename-navi3 ~/.local/share/local_llm/profiles.json'` and stop+start cluster `0663b08f` with `maya-hy41-flash-angelslim`.

### 2027-01-01 `navi3` (`3e8bd28`) + Prometheus: `/v1/tokenize`, `/v1/detokenize`, queue limits, `response_format`, `logprobs`, UI extras, `device.cu` `gfx1100`

- What: Added `POST /v1/tokenize` and `/v1/detokenize`, bounded request queue (`--max-queue 4` → `429`, `--queue-timeout 120s` → `503`), `response_format` (`json_object` / `json_schema` with fence-stripping), `LP` logprobs wire support (`navi3-ds4`), `applied_defaults` in `/status.json`, Chat UI context bar + `Cmd/Ctrl+K`/`Esc` shortcuts + Active `gfx1100` Defaults card, and stripped CUDA/Wave64 branches from `src/core/device.cu`. Added `navi3-runner` scrape job (`127.0.0.1:8088/metrics`) to `monitoring/prometheus.yml`. Pushed `Cass67/navi3` `3e8bd28`. Rebuilt `navi3:latest` (`93df22452644`, incremental HIP recompile `6.2 s`), restarted `local-llm-prometheus` and cluster `0663b08f`.
- Why: Finish Go API/observability parity, wire Prometheus metrics, and tighten `gfx1100`-only C++ core.
- Effect: `TOKENIZE`/`DETOKENIZE` round-trip `"hello navi3 gfx1100"` (8 tokens), `response_format:{"type":"json_object"}` returns valid `{"engine":"navi3","arch":"gfx1100"}`, `/status.json` reports `applied_defaults_count=16`, `CLUSTER_RESTARTS=0`, `PROM_RESTARTS=0`.
- Rollback: `ssh ubt26 'docker tag local-llm-runner-maya:v1.2.45-maya-rdna3-slim local-llm-runner-maya:latest'` and stop+start cluster `0663b08f`.

### 2027-01-01 `navi3` (`0acf258`): add `cached_tokens`, custom `stop` sequences, repetition loop guard, and Prometheus `/metrics`

- What: Added `go/internal/api/guards.go` (`StopSequences`, stream-safe `StopMatcher`, sliding-window `LoopGuard`), `GET /metrics` Prometheus exposition endpoint, `usage.prompt_tokens_details.cached_tokens`, and unit tests in `go/internal/api/guards_test.go`. Updated `docs/USAGE.md`. Pushed `Cass67/navi3` `0acf258`. Rebuilt `navi3:latest` (`24d9caf63f0b`, `15 s`) and restarted cluster `0663b08f`.
- Why: Close the remaining high-value OpenAI/observability gaps in `navi3-serve` after removing the Python server.
- Effect: `GET /metrics` returns `200` with `navi3_ready 1` and full counters/gauges; `POST /v1/chat/completions` with `"stop":["3"]` stops cleanly at `"1, 2, "` with `finish_reason:"stop"` and `usage.prompt_tokens_details.cached_tokens`; `CLUSTER_RESTARTS=0`.
- Rollback: `ssh ubt26 'docker tag local-llm-runner-maya:v1.2.45-maya-rdna3-slim local-llm-runner-maya:latest'` and stop+start cluster `0663b08f`.

### 2027-01-01 `navi3` (`04bf25d`) + `local_llm`: drop `/opt/maya` & Python compat, direct `navi3-serve` launch, embedded Chat + Status UI

- What: Removed `/opt/maya/venv/bin/python` symlink, `python3` from `Dockerfile.rocm-base`, `python`/`.py` arg-skipping from `navi3-serve`, and `--local-llm` from `docker/build.sh` (replaced with generic repeatable `--tag`). Confirmed zero `ubt26`, `local_llm`, `maya-runner`, or `/opt/maya` refs in `navi3`. Built embedded zero-CDN dark-mode **Chat + Status** web UI in `go/internal/api/status.html` with `POST /ui/chat` SSE streaming. Expanded `README.md`, `ARCHITECTURE.md`, `BUILD.md`, `USAGE.md`, and `NEW-MODEL-GUIDE.md`. Updated `container/backend/runtime.py` (`build_maya_args`) and `container/tests/test_runtime.py` to pass flags directly to the image's `ENTRYPOINT ["/usr/local/bin/navi3-serve"]` (fixing a duplicate `/usr/local/bin/navi3-serve` positional arg caught during verification). Rebuilt `navi3:latest` and `local-llm-mgmt` (`6db683a7444e`), restarted cluster `0663b08f`.
- Why: Eliminate remaining Maya/Python/host-specific references from `navi3`, beef up docs, and provide a featureful built-in Chat + Status interface at `/` (and `/navi3`).
- Effect: `8088_ROOT=200` (`<title>navi3</title>`), `3001_NAVI3=200`, `3001_STATUS_JSON` returns `"model":"maya-hy41-flash-angelslim","engine":"navi3-hy4","version":"1.0.0-navi3","ready":true,"context":524288`, `POST /navi3-proxy/ui/chat` streams live SSE `reasoning_content` chunks, `CLUSTER_RESTARTS=0`, `MGMT_RESTARTS=0`, `CADDY_RESTARTS=0`.
- Rollback: `ssh ubt26 'docker tag local-llm-runner-maya:v1.2.45-maya-rdna3-slim local-llm-runner-maya:latest'` and revert `build_maya_args` in `runtime.py`, then rebuild `local-llm-mgmt` and stop+start cluster `0663b08f`.

### 2027-01-01 `local_llm` UI + `navi3-serve`: fix broken Maya UI link (`Navi3 Status` at `/navi3`)

- What: Updated `navi3` (`3a1182a`) so `navi3-serve` serves the embedded status page on `GET /{$}` as well as `GET /status` and uses relative `fetch('status.json')`. Updated `ui/src/components/Header.svelte` (rebuilt `container/ui-dist/`) so `maya` backend links to **`Navi3 Status`** (`/navi3`) instead of `/strata` (which previously iframed `:8088/` and hit `404`). Added `handle_path /navi3-proxy/*` → `127.0.0.1:8088` and `handle /navi3*` iframe shell to `scripts/Caddyfile.local-llm`. Rebuilt `navi3:latest` (`c6242cdb522b`, `15 s`), rebuilt `local-llm-mgmt` (`e16a0e2c4b69`), restarted `local-llm-caddy` (bind-mount inode changed after `rsync`), and restarted cluster `0663b08f`.
- Why: Clicking "Maya UI" in `local_llm` connected to nothing (`:8088/` returned `404`, and direct port iframes failed over Cloudflare Tunnel).
- Effect: `8088_ROOT=200`, `8088_STATUS=200`, `3001_NAVI3=200` (`<title>local_llm Navi3</title>`), `3001_NAVI3_PROXY=200` (`<title>navi3 status</title>`), `3001_STATUS_JSON` returns `"ready":true`, `MGMT_RESTARTS=0`, `CADDY_RESTARTS=0`, `CLUSTER_RESTARTS=0`.
- Rollback: `ssh ubt26 'cp -a ~/git/local_llm/scripts/Caddyfile.local-llm.bak-20270101-navi3 ~/git/local_llm/scripts/Caddyfile.local-llm && docker restart local-llm-caddy'`.

### 2027-01-01 `maya-hy41-flash-angelslim`: migrate to distroless `navi3` (`976e07b`, **`925 MB`**) + Go `navi3-serve` + frozen `navi3-rocm-base:10.4`

- What: Replaced Python `serve/` + `docker/maya-runner.py` with static Go `navi3-serve` (with embedded dark-mode `/status` page, exact Python-parity Hy4/DS4 tokenizer, streaming `OutputParser`, pure-Go vision resize/`MMI1`, `/health`, `/status`, `/status.json`, `/v1/models`, `/v1/chat/completions`, `/v1/responses`). Moved runtime to 3-stage `ubuntu:24.04` (GCC 13.3) + `golang:1.26-bookworm` + **`gcr.io/distroless/cc-debian13`** (`GLIBC 2.41` / `GLIBCXX 3.4.33`). Added frozen `docker/Dockerfile.rocm-base` (`navi3-rocm-base:10.4`, `b66a170f5219`, `15.7 GB`), BuildKit Ninja cache mount (`--mount=type=cache,id=navi3-build-hip,target=/src/build-hip`), and `docker/build.sh` using `--output type=image,...,compression=uncompressed` to skip single-threaded gzip on local containerd exports. Deleted dead upstream `docker/Dockerfile` and `cmake/maya_old_names.cmake`, renamed `include/maya/` → `include/navi3/` (117 files, 0 remaining `maya/` include refs) and CMake internal libs `maya_*` → `navi3_*`, and deleted unused `tools/*.py`. Committed & pushed `Cass67/navi3` `976e07b` (`248 files changed, 3148 insertions(+), 45343 deletions(-)`).
- Why: Cut runtime bloat to zero Python / zero shell / zero apt, avoid re-downloading TheRock ROCm `10.4`, make incremental rebuilds take seconds (`CACHED_REBUILD_SECONDS=1`, `BUILD_SH_SECONDS=2`), and eliminate remaining internal `maya` naming.
- Effect (`21389271fe85`, **`925 MB`** vs `1.23 GB` slim / `16.5 GB` stock = **`-94.4%`** vs stock, `CTR_RESTARTS=0`, `HTTP_3200=200`, `HTTP_HEALTH=200` `{"model":"maya-hy41-flash-angelslim","status":"ok","version":"1.0.0-navi3"}`, `HTTP_STATUS=200`, `DFly2.1` active, zero `differ from ggml` warnings, `ENGINE_READY after 75s`):
  - **Live `21389271fe85` (`976e07b`):** `warmup` `79.72 tok/s`, `math-t0` **`82.23 tok/s`** (`100283` exact, `DFly2 109/143 = 76.2%`), `python-lru` `66.28 tok/s` (`DFly2 276/338 = 81.7%`), `cpp-spsc` `64.82 tok/s` (`DFly2 259/406 = 63.8%`), `prefill-14k` (`16,204` tok) **`1,803.9 tok/s`** (dec `70.06`, `DFly2 38/45 = 84.4%`).
  - **Pre-rename `942887dfc8f5` (same GCC 13.3 + `cc-debian13`):** repeat run hit `warmup` `86.67`, `math-t0` `81.87` (`100283`), `python-lru` **`82.37`** (`82.5%`), `cpp-spsc` `71.52` (`66.3%`), `prefill-14k` `1,673.0` (first run `1,806.1`); tool-call test returned exact `finish_reason: "tool_calls"` with `read_file` + `{"path":"/etc/hostname"}`.
- Rollback: `ssh ubt26 'docker tag local-llm-runner-maya:v1.2.45-maya-rdna3-slim local-llm-runner-maya:latest'` (or `:v1.2.45-rocm104-ds4prs-strata-nc-p45-hy4cpu`) and stop+start cluster `0663b08f` via `http://127.0.0.1:3100/api/clusters/0663b08f/{stop,start}`.

### 2027-01-01 `maya-hy41-flash-angelslim`: fused `Q4_K` `gate`+`up` AVX2 + `hy4_kernels.cu` `__CUDA_ARCH__` strip (`2373215`, **86.10 / 82.10 / 83.20 tok/s** decode records)

- What: Added fused `Q4_K` `gate`+`up` AVX2 kernel (`row_dot_q4k_gu<NT>`, `NT<=4`) in `include/maya/kernels/cpu/iq_avx2.hpp`, `src/kernels/cpu/iq_avx2.cpp`, and wired into `native_gu_rows_split()` in `src/kernels/cpu/native_expert.cpp` (loads each token's `Q8_K` `qs`/`bsums` once while hot in L1 and writes SiLU(g)*u directly without temp buffers). Folded away dead `!MAYA_USE_HIP && __CUDA_ARCH__` branches in `src/hy4/hy4_kernels.cu` (0 remaining). Committed `2373215` and pushed to private GitHub repo `Cass67/maya-rdna3`. Rebuilt clean standalone **`1.23 GB`** slim image (`sha256:c300de143739bde92523d5d23e3c79dd13b47ef59f3f44671060a276fb5f9724`), deployed on cluster `0663b08f` (also restored tuned `lt-picks.txt` from `lt-picks.txt.bak-20270101`).
- Why: Target `Q4_K` `gate`/`up` (104 routed expert tensors, 63% of CPU-lane time) with bit-exact L1 activation reuse, strip remaining CUDA guards from `hy4_kernels.cu`, and keep `Cass67/maya-rdna3` backed up remotely.
- Effect (`c300de143739`, **`1.23 GB`**, `ldd ALL_SO_OK`, `SERVER_PY_OK`, `Restarts=0`, `:3200=200`, `:8088=401`, `DFly2.1` `1.14 GB` on GPU 0, cold start **`64.0 s`**, zero `differ from ggml` warnings, `HY4_RAM_SKIP_W=0.12` skipped `13,065 / 157,807` = `8.3%`):
  - **Bench (with `lt-picks.txt`):** `math-t0` **`85.20 tok/s`** (`100283`, `78.5%`), `python-lru` **`81.70`** (`78.2%`), `cpp-spsc` **`81.50`** (`71.9%`), `prefill-14k` (`16,204` tok) **`1,793.0 tok/s`** (dec `84.40`, `DFly2 23/23 = 100.0%`).
  - **Live `c300de143739` (fresh startup):** `math-t0` **`86.10 tok/s`** (`100283`, `78.5%`, **`+2.6`** vs stock `83.50`), `python-lru` **`82.10 tok/s`** (`78.2%`, **`+1.7`** vs stock `80.40`), `cpp-spsc` **`83.20 tok/s`** (`72.2%`, **`+1.9`** vs stock `81.30`), `prefill-14k` **`1,782.8 tok/s`** (`+0.7` vs stock `1,782.1`).
- Rollback: `ssh ubt26 'docker tag local-llm-runner-maya:v1.2.45-rocm104-ds4prs-strata-nc-p45-hy4cpu local-llm-runner-maya:latest'` and stop+start cluster `0663b08f` via `http://127.0.0.1:3100/api/clusters/0663b08f/{stop,start}`.

### 2027-01-01 `maya-hy41-flash-angelslim`: standalone **`1.23 GB`** slim `maya-rdna3` (`8a0fdf6`) + exact AVX2 `Q6_K` multi-token (**−92.5% image size**)

- What: Fixed `block_q6_K::d` offset (`208`) in `src/kernels/cpu/native_expert.cpp:rows_match_ggml()`, added bit-exact multi-token AVX2 `row_dot_q6k<NT>` in `src/kernels/cpu/iq_avx2.cpp` (kept `NT <= 4` after `NT=8` regressed `rc64` decode by `~2.3 tok/s`). Stripped AVX-512/AVX1 from `native_expert.cpp` and `CMakeLists.txt`, trimmed `maya_kernels` to the minimal Hy4/DS4 set (retaining `glm_fast.cu` + its 4 transitive deps for `maya-ds4`), and deleted **224** uncompiled/unreferenced files from `src/core/`, `src/program/`, and `src/kernels/` (`8a0fdf6`: `218 files changed, 288 insertions(+), 108499 deletions(-)`). Added 2-stage standalone `Dockerfile` (keeping only `ldd` deps + `gfx1100`-only rocBLAS/hipBLASLt libraries, no compiler/headers/static libs), minimal `docker/maya-runner.py`, `.dockerignore`, and optional `try/except ImportError` guards for `ik2_fit`/`ling_fit` in `serve/models.py`. Deployed `local-llm-runner-maya:v1.2.45-maya-rdna3-slim` (`436f01bcd00b`, **`1.23 GB`**) as `:v1.2.45-maya-rdna3` and `:latest` on cluster `0663b08f`.
- Why: Finish stripping `maya-rdna3` for Linux x86-64 + ROCm `gfx1100` (Wave32) + Dual-Xeon Broadwell-EP AVX2, enable bit-exact multi-token `Q6_K` on CPU `down` experts, and replace the `16.5 GB` dev-toolchain image with a minimal standalone runtime package.
- Effect (`436f01bcd00b`, **`1.23 GB`** vs `16.5 GB` = **−92.5%**, `ldd ALL_SO_OK`, `SERVER_PY_OK`, `Restarts=0`, `:3200=200`, `:8088=401`, `DFly2.1` `1.14 GB` on GPU 0, zero `differ from ggml` warnings, zero missing `.so`/Tensile warnings, cold start **`65.5 s`**, `HY4_RAM_SKIP_W=0.12` skipped `13,073 / 157,909` = `8.3%`):
  - **Live `v1.2.45-maya-rdna3-slim` (`8a0fdf6`, `Q6_K` mt + `RC=64` + `NT<=4`):** `math-t0` **`84.70 tok/s`** (`100283` exact, `DFly2 73/93 = 78.5%`, `+1.2` vs stock `83.50`), `python-lru` **`79.50 tok/s`** (`DFly2 365/467 = 78.2%`), `cpp-spsc` **`82.20 tok/s`** (`DFly2 348/484 = 71.9%`, `+0.9` vs stock `81.30`), `prefill-14k` (`16,204` tok) **`1,793.9 tok/s`** (dec `78.40`, `DFly2 25/28 = 89.3%`, `+11.8` vs stock `1,782.1`).
  - **Note on `NT=8` A/B (reverted):** `rc64-q6k-nt8` regressed decode (`78.60 / 78.60 / 78.50`, prefill `1,804.7`); `rc32-q6k-nt8` hit `76.50 / 81.00 / 81.90` (prefill `1,785.3`). Kept `NT<=4` and `RC=64`.
- Rollback: `ssh ubt26 'docker tag local-llm-runner-maya:v1.2.45-rocm104-ds4prs-strata-nc-p45-hy4cpu local-llm-runner-maya:latest'` and stop+start cluster `0663b08f` via `http://127.0.0.1:3100/api/clusters/0663b08f/{stop,start}`.

### 2027-01-01 `maya-hy41-flash-angelslim`: switch live `maya-hy4` to stripped `maya-rdna3` (`7fef154`) with default `HY4_LANE_RC=64`

- What: Created stripped pure-MIT Linux x86-64 + ROCm HIP `gfx1100` (RDNA3 Wave32) + Dual-Xeon AVX2 repo `/Users/cass/git/maya-rdna3` (from `v1.2.45` `db0d0a23` + our Hy4/DS4 RDNA3 patch stack). Stripped CUDA/SYCL/Metal/Windows/unused engines (`qwen4moe`, `nemochonk`, `ik2`, `ling`, `metal`, `mm3`, `ref`, `sycl_compat`) and folded dead `_WIN32`/`_MSC_VER`/`MAYA_USE_SYCL`/non-HIP guards in `src/hy4/` and `src/ds4/` plus unused docs/tests/tools (`7fef154`, `-54,994` lines across 201 files in the final strip+tune commit). Added `HY4_LANE_RC` override to `src/hy4/hy4_lane.cpp` with default `64` (tuned for Dual Xeon E5-2699C v4 AVX2) and guarded `part()`'s `cudaStreamSynchronize` during HIP stream capture in `src/hy4/hy4_model.cu` for `HY4_PROF=1`. Reverted an experimental `row_dot_q6k` in `src/kernels/cpu/iq_avx2.cpp` after `rows_match_ggml()` bit-exactness check rejected it. Rebuilt `maya-hy4` incrementally via Ninja on `ubt26`, packaged `local-llm-runner-maya:v1.2.45-maya-rdna3` (`sha256:e2616a43a8e58fa0326201090881788d54b489a0ad6528a6853f01b2656d822f`), tagged `:latest`, and deployed on cluster `0663b08f`.
- Why: Move off upstream Maya v2 direction onto a minimal, maintainable pure-MIT RDNA3 + Dual-Xeon engine while preserving full v1.2.45 + DFly2.1 speed and tuning CPU-lane chunking for Broadwell-EP AVX2.
- Effect (`e2616a43a8e5`, `Restarts=0`, `:3200=200`, `:8088=401`, `DFly2.1` `1.14 GB` on GPU 1, zero `differ from ggml` warnings, cold start **`64.1 s`**, `HY4_RAM_SKIP_W=0.12` skipped `13,073 / 157,909` = `8.3%`):
  - **Row-chunk A/B (`rc128` vs `rc64`):** `rc64` beat `rc128` across every metric (`math-t0` `85.00` vs `82.60`, `python-lru` `81.30` vs `80.30`, `cpp-spsc` `81.30` vs `80.50`, `prefill-14k` `1,777.9` vs `1,772.0`; `HY4_PROF` CPU-lane `gate/up` `0.507 s` vs `0.541 s`, `down` `0.251 s` vs `0.267 s`).
  - **Live `v1.2.45-maya-rdna3` (`HY4_LANE_RC=64` default):** `math-t0` **`82.40 tok/s`** (`100283` exact, `DFly2 73/93 = 78.5%`), `python-lru` **`80.90 tok/s`** (`DFly2 365/467 = 78.2%`, `+0.5` vs stock `80.40`), `cpp-spsc` **`80.90 tok/s`** (`DFly2 348/484 = 71.9%`, `-0.4` vs stock `81.30`), `prefill-14k` (`16,204` tok) **`1,784.7 tok/s`** (dec `84.80`, `DFly2 24/26 = 92.3%`, `+2.6` vs stock `1,782.1`).
- Rollback: `ssh ubt26 'docker tag local-llm-runner-maya:v1.2.45-rocm104-ds4prs-strata-nc-p45-hy4cpu local-llm-runner-maya:latest'` and stop+start cluster `0663b08f` via `http://127.0.0.1:3100/api/clusters/0663b08f/{stop,start}`.

### 2026-12-28 `maya-hy41-flash-angelslim`: upgrade to Maya `v1.2.45` (`db0d0a23`) + `0043`/`0044` Hy4 CPU-lane patches + `HY4_RAM_SKIP_W=0.12` (**startup 96 s → 64.5 s**, **80.4 / 81.3 / 83.5 tok/s decode**, **1,782.1 tok/s 16K prefill**)

- What: Upgraded Maya from `v1.2.43` (`a47693db`) to **`v1.2.45`** (`db0d0a23bd89298e04249e95fef00c9a44aa09bc`). `#2284` (`pr/hy4-route-guard-tp-measure`) merged upstream in `v1.2.44`. Rebased all 6 remaining open Cass67 PRs onto `v1.2.45` and force-pushed to `fork` (all 6 `MERGEABLE`): `#1831` `716c88d4`, `#2170` `01e32a9e`, `#2168` `57740296`, `#2171` `1837c87a`, `#2172` `873ca16c`, `#2285` `e1a19939` (updated for `#2302`'s `gp.ps_async_state()`). Rebased `0031` and `0042` (from `#2285`), added **`0044-hy4-ram-skip-w.patch`** (PR **`#2348`**, `a0cd12ce`, opt-in lossy `HY4_RAM_SKIP_W=<float>` + `FROM`/`TO` decode CPU-lane tail-skip with live skip-rate telemetry in `hy4_model.cu`). Also trialed `0043-hy4-lane-prefetch.patch` (`HY4_LANE_PF=1`), then dropped it from the repo after A/B showed slight Xeon slowdown (`16` patches kept in repo). Clean-room verified all 17 patches (`0013`–`0044`). Backed up `ubt26:~/git/local_llm/runner/maya` → `maya.bak-20261228-pre-v1245` and `profiles.json` → `profiles.json.bak-20261228-pre-v1245`. Built clean `v1.2.45-...-p45` (`1d6834128e7f`) and `v1.2.45-rocm104-ds4prs-strata-nc-p45-hy4cpu` (`b06738a8f1c6`, `BUILD_JOBS=44`, 17 patches), tagged `:latest`, deployed on cluster `0663b08f`, and A/B tested `HY4_LANE_WAVE=1` (`#2289`), `HY4_LANE_PF=1` (`0043`), and `HY4_RAM_SKIP_W` (`0.04` / `0.12` / `0.16`, `0044`).
- Why: Pick up `v1.2.45` `#2302` (`HY4_TP_PSTREAM_ASYNC=1` stream/event leak fix & prefill speedup), `#2252` (parallel multi-GPU host reduction), `#2312` (RDNA prompt chunk attention layout), `#2303`/`#2319` (`slot_load` DFly2 shadow KV + HIP graph keying), and port NC-style CPU-lane prefetch & tail-skip to `maya-hy4`.
- Effect (`b06738a8f1c6`, `Restarts=0`, `10,865/20,992` experts VRAM, `DFly2.1` `1.14 GB` on GPU 3, `0` stale slots, `3200=200`, `8088=401` key-protected, cold start **`64.5 s`** vs `96 s` on `v1.2.43`):
  - **A (`v1.2.45` baseline):** `math-t0` `83.00 tok/s` (`100283`, `DFly2 74.5%`), `python-lru` `75.40` (`75.9%`), `cpp-spsc` `76.00` (`69.4%`), `16.2K` uncached prefill **`1,780.3 tok/s`** (+55% vs `v1.2.43`'s `1,146.5`).
  - **B (`+ HY4_LANE_WAVE=1`):** bit-exact, slightly slower (`76.40` / `74.30` / `75.90`, `1,786.6` prefill) — dropped.
  - **C (`+ HY4_LANE_PF=1`):** bit-exact, slightly slower (`79.60` / `73.50` / `75.10`, `1,643.4` prefill; 16-row sub-band call overhead outweighed prefetch on Xeon) — dropped.
  - **D (`+ HY4_RAM_SKIP_W=0.04`):** skipped only `3 / 175,584` (`0.0%`).
  - **E (`+ HY4_RAM_SKIP_W=0.16`):** skipped `23.3%`; `math-t0` `90.00` (`100283`, `75.3%`), `python-lru` `93.10` (`82.3%`), `cpp-spsc` `68.70` (`58.1%`, regression on C++), `16.2K` prefill `1,789.4`.
  - **F (`+ HY4_RAM_SKIP_W=0.12`, KEPT LIVE):** skipped **`8.3%`**; `math-t0` **`83.50 tok/s`** (`100283`, `78.5%`), `python-lru` **`80.40 tok/s`** (`78.2%`, **+6.6%** vs base), `cpp-spsc` **`81.30 tok/s`** (`72.2%`, **+7.0%** vs base), `16.2K` prefill **`1,782.1 tok/s`** (decode `86.20`, `96.0%`).
- Rollback: `ssh ubt26 'docker tag local-llm-runner-maya:v1.2.43-rocm104-ds4prs-strata-nc-p43 local-llm-runner-maya:latest && cp -a ~/.local/share/local_llm/profiles.json.bak-20261228-pre-v1245 ~/.local/share/local_llm/profiles.json'` and stop+start cluster `0663b08f` via `http://127.0.0.1:3100/api/clusters/0663b08f/{stop,start}`. For lossless `v1.2.45` only, remove `HY4_RAM_SKIP_W` from `profiles.json` and stop+start `0663b08f`.

**Previous live NemoChonk reference (`maya-nemochonk-flash-bspar`, stopped):** `bspar` Flash-422B-A24B abliterated, shrunk to `192.58 GiB` at `/mnt/models/nemochonk-flash-bspar-pruned-q8/`, `maya-nemochonk`, profile `default`, ctx 524288, TP=4 + `MAYA_NC_TP_CPU=1` + `MAYA_NC_BATCH_MAX=4096` + `room=3200` + `STAGE_PCT=75` + `MAYA_NC_RAM_SKIP_W=0.16`, `3,618` VRAM / `14,814` RAM / `0` NVMe, `v1.2.38` bench: `warmup-fib` `69.8`, `python-lru` `64.6`, `cpp-spsc` `57.7`, `14.4K` prefill **`521.8 tok/s`**, `math-check` `100283` exact (`68.2 tok/s`). Fallback profile `layersplit` keeps `14,16,11,11`.

**Previous live DS4 reference (`maya-dsv41-1214-heabsy`, stopped):** `heabsy/DeepSeek-V4.1-Flash-1214-Uncensored-GGUF` `MXFP4` shards 1–7 + `unsloth` `engram-IQ4_NL` + `heabsy` `dspark-BF16` + `peasantsmith` 1214 `vision`, `maya-ds4`, ctx 524288 (`--tp 4`, `--reserve-mib 1024`, `--dspark on`, `--vision on`, `--experts 6`, `--prefill-chunk 24576`), `2905 / 2936 / 2936 / 2936` VRAM experts, `12,746` CPU-lane experts (`239.6 GB`, 2 NUMA parts, `44T`). `v1.2.38` A/B (`seed=42`, `temp=1.0`): `warmup-fib` `42.47`, `python-lru` `57.67`, `cpp-spsc` **`80.25 tok/s`** decode (`91.3%` hit), uncached prefill **`1,339.4 tok/s`** (`17.4K`) / **`1,753.1 tok/s`** (`34.1K`, up from `1,533.7` at `30.4K` on `v1.2.35`), `math-check` `100283` exact (`53.26 tok/s`). Opt-in `MAYA_DS4_FAT_MXFP4=1` (`#2137`) tested and reverted (`1,320.9` / `1,708.3 tok/s`, `-1.4%` / `-2.6%` prefill).

**Previous live DS4 reference (`maya-dsv41-1214-heabsy`, stopped):** `heabsy/DeepSeek-V4.1-Flash-1214-Uncensored-GGUF` `MXFP4` shards 1–7 + `unsloth/DeepSeek-V4.1-Flash-1214-GGUF` `engram-IQ4_NL` + `heabsy` `dspark-BF16` + `peasantsmith` 1214 `vision`, `maya-ds4`, ctx 524288 (`--tp 4`, `--reserve-mib 1024`, `--dspark on`, `--vision on`, `--experts 6`, `--prefill-chunk 24576`), `2907 / 2938 / 2938 / 2938` experts in VRAM, 12,744 CPU-lane experts (`239.6 GB`), matched A/B: 3-prompt coding decode mean **69.13 tok/s**, uncached prefill **1,109.2 tok/s** (12.3K) / **1,533.7 tok/s** (30.4K) / **1,759.0 tok/s** (43.9K), learned starts `-53.8%` TTFT. Both NVMe drives mounted: Intel P3600 (00:01.1, Gen3 x4, `/mnt/models`, 85 GB free) and Sabrent (00:1c.4, Gen2 x4, `/mnt/hfcache` 38 GB free + `/mnt/spare` 128 GB free); host RAM `1.0 TiB`.

**Hy4-Flash Maya-L args:** `--pack /mnt/models/hy4-flash-maya-l/maya-hy4 --max-context 524288 --kv q8 --tp auto --mtp --vision on --chunk 2048 --profile-out /mnt/models/hy4-flash-maya-l/maya-hy4/expert-profile.bin` (`3card`: `maya_gpus: [1, 2, 0]`; `default` 4-card ready: `maya_gpus: [0, 1, 2, 3]`); temp 0.9 / top_p 1.0, effort high.

**Inkling-2-Small args/env:** `--model /mnt/models/Inkling-2-Small/Inkling-2-Small-IQ2_XXS-mix-00001-of-00004.gguf --max-context 262144 --gpus 3 --drafting off`; vision: CPU `maya-vision` (`inkling2v_patch.py`) + `/mnt/models/Inkling-2-Small/mmproj-Inkling-2-Small-F16.gguf` (no `"model"` key in `vision` config);
env `IK2_KV=fp8`, `IK2_WARM=/opt/maya/src/data/expert-profile-ik2small.bin`,
`IK2_HOT_FILE=/mnt/models/Inkling-2-Small/maya-ik2/expert-hot.bin`,
`IK2_LT_STORE=/mnt/models/Inkling-2-Small/maya-ik2/lt-picks.txt`, `IK2_UNSUPPORTED=1`,
`IK2_ROOM_MB=768`, `IK2_ROOM1_MB=512`, `IK2_ATTN_RDNA=1`, `IK2_PFX=1`, `IK2_SUP=4096`, `IK2_PEER_DIRECT_SIGNAL=1`, `IK2_AHEAD=8`;
temp 1.0 / top_p 0.95, effort high. All 8 full-attention FP8 KV visits stay resident in GPU 0 VRAM (`~4.55 GiB`) with `IK2_LEND` lending unused KV tail to hot experts (eliminating PCIe KV streaming at deep context); VRAM `19.78 / 19.93 / 19.93 GiB` × 3, `0 ms` KFD evictions.

**Image:** `local-llm-runner-maya:latest` = `:v1.2.38-rocm104-ds4prs-strata-nc-p40` (`404941d478ba`): Maya v1.2.38 (`ea1ad0c3`) + TheRock ROCm `10.4.0a20261217` (hipBLASLt `1.5.1`) + `inkling2v_patch.py` in `maya-vision` + `maya-nemochonk` engine + 19 patches in
`runner/maya/patches` (clean-room applied to `v1.2.38`):
- 0040: deepen `tp_cpu` zero-copy staging (`3 banks × 8 experts/GPU`, `267.8 MiB/GPU`), unlock `MAYA_NC_BATCH_MAX=8192`, and bounds-clamped `__builtin_prefetch` on next-band MXFP4 weight rows in `nc_cpu_moe.cpp` (`0013`-style read-ahead).
- 0039: unlock `MAYA_NC_BATCH_MAX=4096`, save `tp_cpu_` expert profile on exit in `~cuda_backend()`, and `_mm_pause()` spin before yielding in `tp_cpu_worker_fn()` (rebased for `v1.2.38` `MAYA_NC_PROFILE_READONLY`).
- 0038: opt-in `MAYA_NC_RAM_SKIP_W` (+ `FROM`/`TO`, lossy decode CPU-lane tail-skip with DS4 parity) + `tp_cpu_` expert-hit profiling (`MAYA_NC_EXPERT_PROFILE` / `MAYA_NC_EXPERT_PROFILE_OUT`).
- 0037: opt-in `MAYA_NC_TP_CPU=1` v4 (real TP-4 across discrete GPUs + whole VRAM experts + 2-socket NUMA row-split `CPU 44T/2N` RAM overflow with per-layer odd-256 fallback, persistent background CPU worker thread polling `cudaEventQuery`, double-buffered H2D events for race-free late-join `T <= 8`, and 4-GPU zero-copy PCIe-to-WMMA prefill staging via `cudaHostRegister` for `T >= 256` with `MAYA_NC_TP_CPU_STAGE_PCT=75`). Promoted to live `default` profile on `0663b08f` (previous `14,16,11,11` kept as `layersplit` fallback).
- 0036: per-layer routed expert width (`hp.n_ff_exp[il]`) in `maya-nemochonk` (`nc_model.cpp` + `nc_gpu_backend.cu`) for dead-neuron width-pruned Flash GGUFs while keeping shared experts at `7168`.
- 0034–0035: NemoChonk RDNA3 Flash stack (`0034`: PR `#2126` covering `#1979`–`#1987`, `#2013`, `#2075`–`#2077`, `#2084`, `#2125`, `#2126` — WMMA decode indexer, Q4/Q8 indexer keys, `MAYA_NC_KV_RING_TAPER`, `MAYA_NC_KV_MIRROR`, shared host KV, `MAYA_NC_LIVE_FILE`, EXL3 Flash; rebased onto `v1.2.38` keeping `#2052`; `0035`: PR `#2120` opt-in `MAYA_NC_VISION_GPU`).
- 0033b: revert `v1.2.38` `3f853fb6` (`#2149` Mistral 5 Nano asymmetric KVarN KV) so `0034` (`#2126`) rebases cleanly.
- 0032–0033: Strata `dsv41` ports (`0032` opt-in `MAYA_DS4_ATTN_SPLIT` portable Split-KV sparse decode attention — kept OFF live after A/B showed regression on 4× RX 7900 XT due to losing `DS4_FIN_FOLD`; `0033` opt-in `MAYA_DS4_LEARN_STARTS=1` learned starts for coding-agent prefixes from Strata `#5877`, ON live, rebased).
- 0025, 0027–0031: stacked DS4 PRs (`#1877` ROCm pinned staging, `#1764` MXFP4 E2M1 dequant hoist + `ffn_q8` reuse, `#2014` DSpark sampled parallel launch + 2-block chain + coarse top-k sampler [rebased], `#1975` HIP BF16 AR wire + Q8_0 reg GEMV + opt-in HIP P2P AR [rebased], `#1932` `DS4_ENGRAM_INTERLEAVE` [rebased], `#1962` `DS4_PREFILL_CPU_MAX`).
- 0024 (`#1999` `03c866a4`) and 0026 (`#1974` `5b8515d2`) dropped at v1.2.38: upstreamed.
- 0023 dropped at v1.2.35: superseded by upstream `DS4_INDEX_SHARD` (v1.2.34, default ON).
- 0022: TP-aware in-place DMA from NUMA-split `ram_part` (`flow_copy_parts` for `l.nm > 1` `MXFP4`, `DS4_FLOW_COPY_DMA=1`).
- 0013: DS4 CPU-lane read-ahead.
- 0017: `MAYA_GLM_ROW_HALVES` on HIP (the 7900 XT reports no `CanUseHostPointerForRegisteredMem`; the patch checks the mapping instead).
- 0018–0021 dropped at `v1.2.17`: upstreamed (`IK2_PEER_DIRECT_SIGNAL`, `IK2_PFX`, `IK2_IQ_FAST`, `IK2_LEND`).
- 0016 dropped at v1.1.78, 0015 dropped at v1.1.70, 0014 dropped at v1.1.67.

**DS4 args (`maya-dsv41-1214-heabsy`):** `--pack /mnt/models/heabsy-dsv41-1214/MXFP4/maya-ds4 --tp 4 --reserve-mib 1024 --vision on --dspark on --mmap-experts off --experts 6 --prefill-chunk 24576` (temp 1.0 / top_p 1.0, effort high, shared max_tokens 262144).

**DS4 env** (profile `default`, live state `~/.local/share/local_llm/profiles.json` on ubt26):

| Group | Settings |
|---|---|
| Memory | `DS4_REQUIRE_ALL_RAM=1`, `DS4_ENGRAM_RAM=1`, `DS4_ENGRAM_INTERLEAVE=1`, `MAYA_DS4_ARENA_THP=1` |
| Prompt path | `DS4_FLOW_TP=1`, `DS4_INDEX_TC=1`, `MAYA_DS4_TP_BORROW=1`, `MAYA_DS4_YOCO_TP=1`, `MAYA_DS4_PROMPT_FAST=1`, `DS4_FLOW_COPY_DMA=1` |
| Tensor-parallel layout | `DS4_TP_SHARES=off`, `MAYA_DS4_TP_GGUF_UNEVEN=1` |
| Fusion and trimming | `MAYA_DS4_HC_FUSE=2`, `MAYA_DS4_HC_MSN=0`, `MAYA_DS4_X_EARLY=1`, `MAYA_DS4_ROUTE_FUSE=2`, `MAYA_DS4_DECODE_TRIM=15`, `MAYA_DS4_Q8_BATCH=1`, `MAYA_DS4_EXPERT_MMQ=1`, `MAYA_IQ_MV_REG_HIP=1` |
| All-reduce | `MAYA_DS4_AR2_DECODE=1`, `MAYA_DS4_FLOW_AR_DMA=1`, `DS4_AR_BF16_PREFILL=1`, `DS4_AR_BF16_DECODE=1` |
| Router | `MAYA_DS4_ROUTER_BF16=1`, `MAYA_DS4_ROUTER_CHECK=1` |
| Drafter (DSpark) | `MAYA_DS4_DRAFT_DEV=1,2,3`, `MAYA_DS4_DRAFT_VRAM=32,32,32`, `DS4_DSPARK_CHAIN=1` |
| Slots | `MAYA_DS4_SLOT_KEEP=1`, `MAYA_DS4_LEARN_STARTS=1` |
| CPU lane | `MAYA_DS4_RAM_SKIP_W=0.16` (lossy), `MAYA_DS4_AHEAD_RAM=1`, `MAYA_DS4_LANE_PF=2` |

**Host:** kernel `7.4.0-ubt26` (clean upstream `v7.4` `87b69755cfd3`) + OpenZFS kmod `2.4.99-1` (`openzfs/zfs@879cb38`). Runner containers get `CAP_SYS_NICE` and the seccomp profile `container/backend/seccomp-runner.json`
(Docker's default + `move_pages`) (`container/backend/runtime.py`). Sysctl `/etc/sysctl.d/99-local-llm-rocm.conf`
sets `kernel.numa_balancing=0` and `vm.compaction_proactiveness=0` to prevent AutoNUMA PTE invalidations from
triggering `amdgpu_amdkfd_evict_userptr` stalls on pinned host expert arenas. GPU fans: `scripts/gpu-fan-floor`
(target 50 C, min pwm 25, zero-rpm on, max BIOS `acoustic_target`/`acoustic_limit` 3000–3600 RPM, curve `45:25/55:50/65:75/72:100/80:100%`; undervolt `OD_VDDGFX_OFFSET=-75mV` on ASRock `08:00.0`, `-50mV` on `05/a3/a6`, clocks untouched), re-applied every 10 min by `gpu-fan-floor.timer`. Chassis fans: `scripts/ubt26-dell-fand` (`ubt26-dell-fand.service`) holds Dell `dell_smm` case fans at `pwm=0` (~421–434 RPM hardware min; CPU fans held at `pwm=128` ~990 RPM) when idle and returns all fans to BIOS auto when CPU `>=72 C`, GPU junction `>=60 C`, IOC `>=62 C`, or DIMM `>=55 C`. GPU board power: `scripts/gpu-power-cap` at boot,
05/a3 253 W, 08/a6 238 W (BIOS floors); `amdgpu-powercap.service` (raise to 333 W) disabled.
All 4 GPUs sit on native PCIe Gen3 x16 CPU root ports (CPU0: `00:02.0` -> `05:00.0`, `00:03.0` -> `08:00.0`; CPU1: `a0:02.0` -> `a3:00.0`, `a0:03.0` -> `a6:00.0`). CPU governor: `performance` at boot via `scripts/cpu-governor` + `cpu-governor.service`.

**64K speed reference:** GLM-5.3 Maya-XS, matched uncached code and prose prompts at 10.6–10.8K: prefill 231.7 and 239.5 tok/s.
The previous auto-chunk reference at 18.9K was 292 tok/s prefill and 11.3 cold / 12.7 cached decode (75% VRAM hit).
DS4 (stopped) prefill ~375 tok/s at 40K warm, ~525 -> ~440 tok/s per chunk across a 456K read (x4 CUDA0 link,
3.2 GB/s vs 13.6). Warm decode 55.6 tok/s on v1.1.65 with the 238/253 W caps. Hy4 (stopped): decode 25-30 tok/s.

**Rollback tags:** `before-v1.2.21-20261217` (v1.2.17 + 0013/0017, `44ff1ea602c0`), `before-v1.2.17-20261215` (v1.1.93 + 0013/0017–0021, `a5342270`), `before-v1.1.91-20261202` (v1.1.89 + 0013/0017–0021 + `inkling2v`, `7cad91f6`), `before-ik2-vision-20261202` (v1.1.89 + 0013/0017–0021, no `inkling2v`, `d3ea14d5`), `before-0021-mgpu-kv-20261202` (v1.1.89 + 0013/0017–0020, `2294d39b`), `before-0020-peer-ahead-20261202` (v1.1.89 + 0013/0017/0018/0019, `7d9d6c58`), `before-0019-rdna3-iq-20261201` (v1.1.89 + 0013/0017/0018, `58dfd06e`), `before-v1.1.89-ik2-20261201` (v1.1.78 + 0013/0017, `bf7e2dd2`), `before-v1.1.78-20261124` (v1.1.75 + 0013/0016/0017, `81186e2e`), `before-0017-20261124` (v1.1.75 + 0013/0016, `a957a466`), `before-v1.1.75-20261123` (v1.1.72 + 0013), `before-v1.1.70-20261120` (v1.1.67 + #1040 + 0013/0015), `before-hy4b-20261118` (first 0015), `before-v1.1.67-20261118` (v1.1.65 + 0013/0014), `before-v1.1.65-20261117` (v1.1.58 + 0013/0014), `before-v1.1.58-20261111` (v1.1.56 + 0012-0014), `before-906-20261107` (read-ahead without 0014), `before-v1.1.56-20261107` (v1.1.55).

**GLM-5.3 KV streaming:** All four GPUs cache 32,768 positions per DSA layer in VRAM. The full latent cache is
backed by 13.9 GB of pinned RAM. Indexer keys remain in VRAM. The GPU expert pools total 55.5 GiB.

## Log

### 2027-01-02 `ubt26-dell-fand`: raised idle thresholds (`CPU_LOW=66`/`CPU_HIGH=72`, `DIMM_LOW=48`/`DIMM_HIGH=55`)

- What: Updated `scripts/ubt26-dell-fand` and `ubt26:/usr/local/bin/ubt26-dell-fand` (backup: `/usr/local/bin/ubt26-dell-fand.bak-20270102-thresh`) from `CPU_LOW=60`/`CPU_HIGH=65`, `DIMM_LOW=45`/`DIMM_HIGH=50` to `CPU_LOW=66`/`CPU_HIGH=72`, `DIMM_LOW=48`/`DIMM_HIGH=55`, then restarted `ubt26-dell-fand.service`. Kept `GPU_LOW=55`/`GPU_HIGH=60` and `IOC_LOW=58`/`IOC_HIGH=62`.
- Why: CPU1 naturally idles at `61–62°C` (and one DIMM at `45–46°C`), so the old thresholds kept the case fans stuck in BIOS auto (`896/1106 RPM`) after a brief spike during a smoke test.
- Effect: `ubt26-dell-fand.service` active; `quiet mode engaged (cpu=64C gpu=40C ioc=47C dimm=46C)`; `Other Fan` dropped back to **`421 / 435 RPM`**; `Processor Fan` **`970 / 991 RPM`** (CPU0 `43°C`, CPU1 `61°C`, DIMM `23–46°C`).
- Rollback: `sudo cp -a /usr/local/bin/ubt26-dell-fand.bak-20270102-thresh /usr/local/bin/ubt26-dell-fand && sudo systemctl restart ubt26-dell-fand.service`

### 2027-01-02 CPU governor: reverted `schedutil` → `performance`

- What: Restored `scripts/cpu-governor`, `scripts/cpu-governor.service`, and `ubt26` (`/usr/local/bin/cpu-governor`, `/etc/systemd/system/cpu-governor.service` from `*.bak-20270102-perf`) back to `performance`, reloaded systemd, and restarted `cpu-governor.service`.
- Why: Dropping idle clocks to ~1.2 GHz did not lower CPU1 idle temp (`61–62°C` vs `43–44°C` on CPU0; Socket 1 draws `40.0 W` vs `27.2 W` on Socket 0 at idle in warmer downstream airflow, paste is fresh on both), so there is no thermal reason to give up `performance` governor speed.
- Effect: All 88 threads back on `performance`; `cpu-governor.service` active.
- Rollback: set `schedutil` in `scripts/cpu-governor` and `cpu-governor.service` and restart.

### 2027-01-02 CPU governor: `performance` → `schedutil`

- What: Updated `scripts/cpu-governor` and `scripts/cpu-governor.service` (and deployed to `ubt26:/usr/local/bin/cpu-governor` and `/etc/systemd/system/cpu-governor.service`, backups `*.bak-20270102-perf`) to set `schedutil` instead of `performance`, then ran `systemctl daemon-reload && systemctl restart cpu-governor.service`.
- Why: Reduce idle CPU clocks from 2.4 GHz (99%) down to 1.2 GHz to lower idle heat alongside the quiet chassis fan profile.
- Effect:
  - **Governor / clocks:** all 88 threads `schedutil`, idle `min=1197 avg=1231 max=2400 MHz`.
  - **Temps (25 s after switch, `ubt26-dell-fand` active at 419/432 RPM case, 1000/992 RPM CPU):** CPU0 `44°C`, CPU1 `62°C` (still below `65°C` BIOS-auto handback), DIMM `23–44°C` (below `50°C` handback).
  - **Smoke test (`:3200`, `model=router`, `temperature=0.0`, `max_tokens=128`):** `58.67 tok/s` decode (`predicted_ms=2181.7`, `DFly2 50/73`, `wall=3.19 s`).
- Rollback: `sudo cp -a /usr/local/bin/cpu-governor.bak-20270102-perf /usr/local/bin/cpu-governor && sudo cp -a /etc/systemd/system/cpu-governor.service.bak-20270102-perf /etc/systemd/system/cpu-governor.service && sudo systemctl daemon-reload && sudo systemctl restart cpu-governor.service`

### 2027-01-02 Idle acoustics: GPU zero-RPM (`MIN_PWM=25`) + Dell Precision 7910 quiet chassis fan daemon (`ubt26-dell-fand`)

- What:
  - Updated `scripts/gpu-fan-floor` and `ubt26:/usr/local/bin/gpu-fan-floor` (backup: `/usr/local/bin/gpu-fan-floor.bak-20270102-quiet`) from `MIN_PWM=60`, `ZERO_RPM=0`, curve `25:60/40:75/55:90/65:100/75:100%` to `MIN_PWM=25`, `ZERO_RPM=1`, curve `45:25/55:50/65:75/72:100/80:100%`. Kept `TARGET_TEMP=50`, `UV_MV=-50`, `ASROCK_UV_MV=-75`, and max `OD_RANGE` acoustic limits (`3000`/`3600` RPM).
  - Added `scripts/ubt26-dell-fand` + `scripts/ubt26-dell-fand.service` and installed/enabled them on `ubt26` (`/usr/local/bin/ubt26-dell-fand`, `/etc/systemd/system/ubt26-dell-fand.service`). In quiet mode (all of CPU `<60°C`, GPU junction `<55°C`, `mpt3sas` IOC `<58°C`, DIMM `<45°C`), holds `dell_smm` chassis fans (`pwm3`/`pwm4`) at `0` while keeping CPU fans (`pwm1`/`pwm2`) at `128` (~1000 RPM). Hands all fans back to Dell BIOS auto (`pwm*_enable=2`) when CPU `>=65°C`, GPU junction `>=60°C`, IOC `>=62°C`, or DIMM `>=50°C`, and on any daemon exit (`trap`).
- Why: All 4 GPUs were spinning at 2116–2329 RPM at idle (23–26°C edge), and Dell Precision 7910 BIOS held chassis fans at 745–1100 RPM with no option to stop them.
- Effect (verified 33s after start, `:3200/v1/models` `http=200`):
  - **GPUs:** `2116–2329 RPM` → **`0 RPM`** (`pwm1: 0%`) on all 4 cards (edge 24–28°C, junction 30–32°C, mem 26–44°C).
  - **Dell chassis fans (`Other Fan`):** `745 / 1100 RPM` → **`421 / 434 RPM`** (hardware minimum on Precision 7910; `dell_smm` `pwm=0` does not stop them completely).
  - **Dell CPU fans (`Processor Fan`):** **`994 / 991 RPM`** (CPU0 42°C, CPU1 59°C, IOC 46°C, DIMM 22–39°C).
  - **Services:** `gpu-fan-floor.timer` active (`retries=0` on all 4 cards), `ubt26-dell-fand.service` active (no restarts).
- Rollback:
  - GPUs: `sudo cp -a /usr/local/bin/gpu-fan-floor.bak-20270102-quiet /usr/local/bin/gpu-fan-floor && sudo systemctl start gpu-fan-floor.service`
  - Case fans: `sudo systemctl disable --now ubt26-dell-fand.service` (exit trap restores Dell BIOS auto `pwm*_enable=2`)

### 2026-12-26 `maya-hy41-flash-angelslim`: root-caused OpenCode token-salad to poisoned disk slot (`7,558` tok) — cleared `slots/`, back on `v1.2.43-p43` + `HY4_ROUTE=stream`

- What: Briefly rolled back `v1.2.43-p43` → `v1.2.42-p42` (`7ab1301b35ff`), then isolated the exact reproducer on `v1.2.43-p43`: OpenCode's live turn at `23:54:00` restored a pre-existing `7,558`-token disk slot (`took back a 7558-token conversation at token 6150 from the folder`), immediately dropping `DFly2.1` acceptance to **`1/13` (7.7%)** and **`4/26` (15.4%)** with instant multilingual token-salad. Controlled tests on `v1.2.43-p43` (12 prompt sweeps, `13.5K` `T=103` no-slot, and a freshly saved+evicted `8,025`-token disk slot restored at token `6,294` → `DFly2 88/113 = 77.9%`) all stayed 100% clean.
- Fix: Moved `/mnt/models/hy4.1-flash-angelslim/maya-hy4/slots` → `slots.bak-poisoned-20261226`, recreated an empty `slots/` dir, and restarted `0663b08f` cleanly on `v1.2.43-p43` (`7e3fb9a43b48`, `HY4_ROUTE=stream`).
- Rollback: `ssh ubt26 'docker tag local-llm-runner-maya:v1.2.42-rocm104-ds4prs-strata-nc-p42 local-llm-runner-maya:latest && cp -a ~/.local/share/local_llm/profiles.json.bak-20261226-pre-hy4-route ~/.local/share/local_llm/profiles.json'` + restart `0663b08f`.

### 2026-12-26 `maya-hy41-flash-angelslim`: upgrade to Maya `v1.2.43` (`a47693db`) — `#2169` merged, drop `0040`, add `HY4_ROUTE=stream` (**startup 235 s → 96 s**, **71.79 / 70.65 tok/s decode**, **1,146.5 tok/s prefill**)

- What: Upgraded Maya from `v1.2.42` (`88ece2c4`) to **`v1.2.43`** (`a47693dba72018486d0ead05cc4243b8ca73ea85`). Dropped `runner/maya/patches/0040-nc-bm8k-stage8x3-cpupf.patch` (upstreamed as `f52dc2e4` + `235a8593`, our PR **`#2169`** merged!). Regenerated `0037`/`0038`, rebased `0042` (`src/hy4/hy4_model.cu`), clean-room verified all 15 remaining patches (`0013`–`0042`) apply cleanly. Backed up `ubt26:~/git/local_llm/runner/maya` → `maya.bak-20261226-pre-v1243` and `profiles.json` → `profiles.json.bak-20261226-pre-hy4-route`. Built `local-llm-runner-maya:v1.2.43-rocm104-ds4prs-strata-nc-p43` (`7e3fb9a43b48`, `BUILD_JOBS=44`, 15 patches), tagged `:latest`, added **`HY4_ROUTE=stream`** to `ubt26:~/.local/share/local_llm/profiles.json` (`maya-hy41-flash-angelslim`/`default`), restarted cluster `0663b08f`. Also rebased all 5 remaining open Cass67 PRs onto `v1.2.43` (`#1831` `09e5ab97`, `#2168` `ce422880`, `#2170` `5faa417a`, `#2171` `67c9b174`, `#2172` `b83fe622`), pushed to `fork`, updated stacked PR descriptions, and verified all 5 `MERGEABLE`.
- Why: Pick up `v1.2.43` HIP RDNA3 defaults (`HY4_RDNA_ATTN_SKIP`, `HY4_RDNA_F16_WCACHE`, cooperative LDS GEMV, compact active-expert light kernels, `gemv4a` 4-step load-ahead, `#1328` route guards) and merged `#2169`. Diagnosed why initial `v1.2.43` uncached `13–15K` prefill regressed to `806–831 tok/s`: `#1328`'s `route_persist_ctx_safe()` refuses to save `hy4-prompt-route.txt` under `--kv-streaming on` / `--max-context >= 128K`, leaving `route.mode == 0` (alternating CPU lane vs GPU streaming). Setting `HY4_ROUTE=stream` pinned GPU streaming via `HY4_TP_PSTREAM_PIPE=16`.
- Effect (`running`, `Restarts=0`, `8088=200`, `3200=200`, `10,988/20,992` experts in VRAM, `DFly2.1` `1.54 GB` on GPU 0, `1822–2132 MiB` free VRAM/GPU):
  - **Cold startup:** `235 s` → **`96 s`** (**`-59%`**, skipped 126 s unsettled `measure_pc`).
  - **Without `HY4_ROUTE=stream` (`route.mode == 0`):** `python-lru` `73.17 tok/s`, `cpp-spsc` `62.84 tok/s`, `math-t0` `100283` exact (`DFly2 90/114`), uncached `12.6–15.1K` prefill `708.1 / 812.9 / 806.4 / 830.8 / 818.9 tok/s`.
  - **With `HY4_ROUTE=stream` (kept live):** `python-lru` **`71.79 tok/s`** (`DFly2 573/729 = 78.6%`, `+1.55` vs `v1.2.42`), `cpp-spsc` **`70.65 tok/s`** (`DFly2 491/677 = 72.5%`, `+0.24` vs `v1.2.42`), `math-check` `60.34 tok/s`, `math-t0` **`100283` exact** (`DFly2 96/117 = 82.1%`), uncached `13.5–14.2K` prefill **`1,014.3` / `1,146.5 tok/s`** (`+40.0%` vs unsettled `v1.2.43`, matching `v1.2.42`'s `1,142.9–1,157.0 tok/s`).
- Rollback: `ssh ubt26 'docker tag local-llm-runner-maya:v1.2.42-rocm104-ds4prs-strata-nc-p42 local-llm-runner-maya:latest && cp -a ~/.local/share/local_llm/profiles.json.bak-20261226-pre-hy4-route ~/.local/share/local_llm/profiles.json'` and restart cluster `0663b08f`.

### 2026-12-26 web app cleanup, backend consolidation & dual web coding (`local-llm-mgmt`, `opencode-web`, `local-llm-caddy`)

- What: Audited and modernized the `local_llm` web app. Consolidated backends to `maya`, `strata`, `rocm`, `cuda` (removing `vulkan`, `mixed_vulkan`, `rocmmain`, `rocmmainmtp`, `rocmunsloth`, `rocmunslothsrc`, `sglang` and their `runner/` dirs). Deleted orphaned Playground UI, `benchmarks.old/`, `llama-swap-config.yaml`, root screenshots, `ui/bun.lock`, `routes/pi.py`, `Tuning.svelte`/`sweep.py`, `SpeedBenchPanel.svelte`/`speed_bench.py`, `BakeoffPanel.svelte`, and unsloth endpoints in `routes/update.py`/`UpdatePanel.svelte`. Added Maya/Strata structured editor in `Profiles.svelte`, slimmed `Benchmarks.svelte`, modernized `Header.svelte` (7 primary tabs with `Code ↗` opening OpenCode Web directly + active model pill + Tools menu) and `app.css`. Replaced the 3 `ttyd` containers (`pi-web`, `opencode`, `opencode2`) with native `opencode-web` (`127.0.0.1:3002`, behind Caddy `http://{$OPENCODE_WEB_HOST:code.hehaw.net}:3001` and Cloudflare Access). Briefly trialed and then retired the built-in CodeMirror 6 IDE (`/ui/#/code`, `routes/workspace.py`) after side-by-side comparison — OpenCode Web won. Kept `open-webui` and `searxng` intact. Removed deleted `speed-bench/status` and `sweep` checks from `deploy.sh`.
- Why: Align the web app with Maya as the primary engine, keep single `rocm`/`cuda` llama.cpp fallbacks and Open WebUI, retire `ttyd`-wrapped CLI agents, and offer both native OpenCode Web and a built-in Web IDE side-by-side.
- Effect: Live Maya runner container (`local-llm-runner-cluster-7900s-maya-0663b08f`) and `configs/` untouched. `local-llm-mgmt` (`:3100`), `opencode-web` (`127.0.0.1:3002`, upgraded to **OpenCode v2.6.7** `opencode serve` standalone binary with `opencode.version` label, `anomalyco/opencode` GitHub Dashboard updater, and fixed internal `OPENCODE_SERVER_PASSWORD` injected by Caddy `header_up Authorization` so the browser never prompts for OpenCode's password), and `local-llm-caddy` (`:3001`) rebuilt/recreated. `pi-web`, `opencode`, `opencode2` removed. Configured Cloudflare Access app `code` (`8ce594bb-009c-4323-8f29-202370e5f8dd`, `730h`, mirroring `llama.hehaw.net`'s reusable policy `01554723-3ca3-4f02-8149-8cc8a3bd2cca`) FIRST, then added `code.hehaw.net -> http://127.0.0.1:3001` to tunnel `llama-prod` (`1bfefd5d-7ead-4639-b4e0-38ca0b6fc988`, v12), proxied DNS CNAME (`ecfcde3548690530d684ec2ed4a0ad2c`), and set `AGENT_OPENCODE_URL=https://code.hehaw.net/` in `ubt26:~/git/local_llm/.env`. Verified `curl -sI https://code.hehaw.net/` returns `HTTP/2 302` to `cass.cloudflareaccess.com` and Caddy-proxied `/session` returns `200 OK` (no `401`). Aligned `agents/opencode.json` and `ubt26:~/.config/local_llm/agents/opencode/opencode.json` with Mac's config (`localllm/auto`, 516,096 ctx / 262,144 output replacing stale 63,488 / 32,768, `compaction: {auto: true, prune: false, reserved: 154828}`, `reasoningEffort` variants, `modalities`, and `fed` provider; macOS MCP servers & secret keys excluded).
- Rollback: Restore backed-up files from `~/local-llm-web-bak-20261226/` into `~/git/local_llm/` on `ubt26`, then `docker compose up -d --build local-llm-mgmt && docker compose up -d --force-recreate local-llm-caddy` (and `docker compose up -d pi-web opencode opencode2` if desired).
- Commit: `0a286f4` (plus follow-up uncommitted `agents/Dockerfile`, `docker-compose.yml`, `.env.example` adding `openssh-client`, `rsync`, `jq`, `cf` v1.4.0, and read-only `rocky_deploy` SSH key inside `local-llm-opencode-web`, verified `ssh rocky hostname -> rocky` and `cf --version -> 1.4.0`).

### 2026-12-26 `maya-hy41-flash-angelslim`: upgrade to Maya `v1.2.42` (`88ece2c4`) — drop `0046` (`#2227`), rebase `0037`–`0039`, `HY4_RDNA_GEMM` A/B

- What: Upgraded Maya from `v1.2.41` (`16fe937b`) to **`v1.2.42`** (`88ece2c496c36576945dcedd6d1932503efe0dab`). Dropped `runner/maya/patches/0046-hy4-reset-helper-only-on-plan.patch` (upstreamed in `v1.2.42` as `5c060172` + `ceb3ab77`, PR `#2227`), regenerated `0037-nc-tp-cpu-offload.patch` and `0038-nc-ram-skip-w.patch` (`src/` diffs), and verified all 16 remaining patches (`0013`–`0042`) apply cleanly. `tools/hy4/pack_gguf.py` had zero diff between `v1.2.41` and `v1.2.42` (no repack needed). Backed up `ubt26:~/git/local_llm/runner/maya` to `maya.bak-20261226-pre-v1242`, synced `patches/` + `Dockerfile`, built `local-llm-runner-maya:v1.2.42-rocm104-ds4prs-strata-nc-p42` (`7ab1301b35ff`, `BUILD_JOBS=44`, 16 patches), tagged `:latest`, and restarted cluster `0663b08f`. Also rebased all 6 open Cass67 PRs on `mw00/project-maya` (`#1831` `97edea96`, `#2168` `45cf718e`, `#2169` `7e3380eb`, `#2170` `559300a5`, `#2171` `e37b14eb`, `#2172` `045ea740`) onto `v1.2.42`, added `## Why merge this` sections + updated stacked SHAs/refs, and verified all 6 `MERGEABLE`.
- Why: Adopt upstreamed `#2227` and `v1.2.42` AMD HIP RDNA3 (`gfx1100`) defaults (`hip_blas_ok()` off → native `hy4_rdna.inc` WMMA GEMM, FP16 prompt attention `HY4_ATTN_F16`, `F32` router/indexer WMMA, `opt=6` adaptive BM tiering, tuned `HY4_HYBRID_PF`).
- Effect (`running`, `Restarts=0`, `8088=200`, `3200=200`, `10,865/20,992` experts in VRAM, `DFly2.1` `1.54 GB` on GPU 1, `1832–2232 MiB` free VRAM/GPU):
  - Default `v1.2.42` (`HY4_RDNA_GEMM` unset = native `hy4_rdna` WMMA): `python-lru` **`70.24 tok/s`** (`DFly2 578/860`, cache `87.1%`), `cpp-spsc` **`70.41 tok/s`** (cache `87.7%`, `+0.9` vs `v1.2.41`'s `69.51`), `math-check` **`65.28 tok/s`** (`math_ok=True`), `math-t0` **`64.13 tok/s`** (`100283` exact, `DFly2 95/118 = 80.5%`), uncached `13.9–14.4K` prefill **`1,157.0 / 1,142.9 tok/s`** (avg **`1,150.0 tok/s`** vs `v1.2.41-p46`'s `1,276.9 tok/s`), `24.6K` **`1,028.4 tok/s`**.
  - A/B tested `HY4_RDNA_GEMM=0` (`hipBLAS`): `python-lru` `67.19 tok/s` (`-4.3%`), `cpp-spsc` `70.24 tok/s`, `math-check` `64.77 tok/s` (`math_ok=False`), `math-t0` `100283` exact, uncached `15.6K` prefill `1,211.1 / 1,038.7 tok/s` (avg `1,124.9 tok/s`). Restored `profiles.json` backup so **default `v1.2.42` stays live**.
- Rollback: `ssh ubt26 'docker tag local-llm-runner-maya:v1.2.41-rocm104-ds4prs-strata-nc-p46 local-llm-runner-maya:latest'` and restart cluster `0663b08f` (`profiles.json` unchanged).

### 2026-12-25 `maya-hy41-flash-angelslim`: upgrade to Maya `v1.2.41` (`16fe937b`) + fix upstream `helper_only` bug (`0046`, `p46`) -> **68.97 / 67.39 tok/s decode, 1,225.1 tok/s prefill**

- What: Rebased Maya patch stack onto `v1.2.41` (`16fe937b778e9bc738459ed70fff1044a1d58ba7`), dropped 5 upstreamed patches (`0028` `#2014`, `0041` `#2184`, `0043` TP DFly2, `0044` `#2186`, `0045` `#2189`), rebased `0029` (preserving `v1.2.41`'s `mv_q8_lpr16_kernel`/`mv_reg_short_kernel` and `sm80_ok` guard) and `0042` (`HY4_TP_PSTREAM_PIPE`). Repacked `/mnt/models/hy4.1-flash-angelslim/maya-hy4` with `v1.2.41`'s `pack_gguf.py` (`dfly_lc 1`, `dfly_sample_from_anchor 1`; backed up `hy4.txt.bak-pre-v1241` and `tensors.txt.bak-pre-v1241`). Added **`0046-hy4-reset-helper-only-on-plan.patch`** resetting `Gpu::{sH,sFF,sFFE,helper_only}` at the start of `tensor_split()` and both existing fallback reset sites. Built `local-llm-runner-maya:v1.2.41-rocm104-ds4prs-strata-nc-p46` (`34ae738df25f`, tagged `:latest`, `7m 37s` cached at `BUILD_JOBS=44`, 17 patches). Also rebased all 6 open Cass67 PRs (`#1831`, `#2168`–`#2172`) onto `v1.2.41` and force-pushed to `fork` (all `MERGEABLE`).
- Why: Pick up `v1.2.40`/`v1.2.41` upstream `gfx1100` RDNA3 WGP-to-CU fix, 16-lane Q8_0 GEMV, default `HY4_HYBRID_PF`, and `#2189` multi-GPU/DFly2.1 speedups. Diagnosed and fixed upstream `58d9f7ba` bug where `--tp auto` probed TP=3 (`head_gpu != mem[0]`), set `G[head_gpu].helper_only = true`, failed VRAM, fell back to TP=4 (`head_gpu == mem[0]`), and never reset `helper_only`/`sFFE` — leaving `head_gpu` with `1024`-element `sS`/`sP`/`dmask`/`kbuf` buffers (causing both `Memory access fault` inside `attn_prompt -> lt::gemm_loose` and `12/74` DFly2.1 acceptance).
- Effect (`running`, `Restarts=0`, `8088:200`, `3200:200`, `10,988/20,992` experts, DFly2.1 `1.54 GB` on GPU 0, prompt buffers `2483 MB`, full 127 s startup prompt-route measurement passed cleanly):
  - **`python-lru`:** **`68.97 tok/s`** (`+2.6%` vs `v1.2.39-p45`'s `67.25`, `DFly2 552/748 = 73.8%`)
  - **`cpp-spsc`:** **`67.39 tok/s`** (`+2.1%` vs `65.99`, `DFly2 520/725 = 71.7%`)
  - **Uncached `14.4K` prefill (`14,423` new):** **`1,225.1 tok/s`** (`11.77 s`, **`+7.6%`** vs `1,139.0`)
  - **Uncached `12.6K` prefill (first chunk):** `1,037.8 tok/s` (`12.16 s`) / `30.17 tok/s` post-14K decode
  - **`math-check` (`347 × 289`):** **`63.9 tok/s`** (`100283` exact, `DFly2 108/142 = 76.1%`)
  - `HY4_HYBRID_PF=1` verified default ON for HIP in `v1.2.41` (no extra `profiles.json` env needed).
  - **Opt-in tune A/B sweep (warm slot cache, unique-nonce uncached `14.4K` prefill):**
    - `HY4_ROUTER_WARP=1` (`pipe=8`, reverted): `python-lru` `67.71`, `cpp-spsc` `69.43`, uncached `14.4K` prefill `1,246.9 tok/s` (`+1.8%`), `math-t0` `72.5 tok/s` (`100283` exact).
    - **`HY4_TP_PSTREAM_PIPE=16` (bitonic router, KEPT LIVE):** `python-lru` **`71.45 tok/s`**, `cpp-spsc` **`69.51 tok/s`**, uncached `14.4K` prefill **`1,276.9 tok/s`** (`11.30 s`, **`+4.2%`** vs `pipe=8`), `math-check` **`65.76 tok/s`** / `math-t0` **`78.1 tok/s`** (`100283` exact, `DFly2 100/119 = 84.0%`).
- Rollback: `docker tag local-llm-runner-maya:v1.2.39-rocm104-ds4prs-strata-nc-p45 local-llm-runner-maya:latest`, restore `hy4.txt.bak-pre-v1241` & `tensors.txt.bak-pre-v1241` in `/mnt/models/hy4.1-flash-angelslim/maya-hy4/`, restart `0663b08f` (remote source backup at `~/git/local_llm/runner/maya.bak-20261225-pre-v1241`).
- Commit: uncommitted (pending).

### 2026-12-24 `maya-hy41-flash-angelslim`: patch `0045` (PR `#2189` portable cherry-picks, `p45`) -> **67.25 tok/s coding / 75.6–84.5 tok/s math-t0**

- What: Added `runner/maya/patches/0045-hy4-pr2189-cherrypicks.patch` (`+435/-29` from `mw00/project-maya#2189`: lock-free atomic `gen_act_` + `sleeping_` `Summer` with `kSpinS=0.025`, `kPerThread=3072`, AVX2 BF16 `stream_bf16` in `hy4_tp.{hpp,cpp}`; deterministic `ix_all` fast-path for `pos < ix_top_k` in `hy4_model.cu`; short-K Q8_0 `mv_reg_short_kernel` / `mv_heads_reg_short_kernel` in `ds4_iq.cu`). Built `local-llm-runner-maya:v1.2.39-rocm104-ds4prs-strata-nc-p45` (`4f0040309089`, tagged `:latest`, **`7m 44s`** with `BUILD_JOBS=44` vs `14m 35s` at `-j 8`). A/B tested default (`MAYA_IQ_MV_REG_HIP` unset) vs `MAYA_IQ_MV_REG_HIP=1`.
- Why: cherry-pick the HIP-clean decode/TP-summer speedups from `#2189` without pulling its 5,200-line CUDA-only changes or conflicting with `0043`/`0044` DFly2.1.
- Effect (`running`, `Restarts=0`, `8088:200`, `3200:200`, `11,234/20,992` experts, DFly2.1 `1.14 GB`):
  - **`p45` default (`MAYA_IQ_MV_REG_HIP` OFF, LIVE):** `python-lru` **`67.25`** (`+1.5%` vs `p44`), `cpp-spsc` **`65.99`**, post-14K decode **`59.82–61.37`** (`+4.1%` vs `p44`), `math-check` **`62.40`**, `math-t0` **`75.64` / `84.48`** (`100283` exact, **`+13–26%`** vs `p44`). Fresh uncached 12.0K prefill: `1,139.0 tok/s` (`10.56 s`).
  - `p45` + `MAYA_IQ_MV_REG_HIP=1` (reverted): `python-lru` `65.76` (`-2.2%`), `cpp-spsc` `62.84` (`-4.8%`), post-14K `49.74` (`-16.9%`), `math-check` `58.25`, `math-t0` `70.00` (`-7.5%`).
- Rollback: `docker tag local-llm-runner-maya:v1.2.39-rocm104-ds4prs-strata-nc-p44 local-llm-runner-maya:latest`, restart `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-24 `maya-hy41-flash-angelslim`: patches `0043` (TP=4 DFly2) + `0044` (PR `#2186` DFly2.1, `p44`) -> **1,291.6–1,535.1 tok/s prefill / 66.2 tok/s decode**

- What: Added `runner/maya/patches/0043-hy4-dfly2-tp.patch` (unlock `--dfly2` under TP: `lane_layers()` in `dfly_load()`/`ext_rebind()`, guard `dfly_snap()` to `l.gpu == head_gpu`, add `head_tp` safety check) and `runner/maya/patches/0044-hy4-dfly21-pr2186.patch` (upstream PR `#2186`: DFly2.1 `fuse012`, `sample_from_anchor`, rank-128 `logit_correction`). Bumped `ARG BUILD_JOBS=44` in `runner/maya/Dockerfile`. Built `p43` (`90495975ab61`) and `p44` (`793081015910`, tagged `:latest`). Downloaded `tencent/Hy4.1-flash` shard 132 (`1.6G`, all 91 DFly2.1 tensors), converted to `/mnt/models/hy4.1-flash-angelslim/Hy4.1-Flash-drafter.dfly2` (backed up `Hy4-Flash-Maya-L-drafter.dfly2` to `bak-drafter/`), verified with `dfly2_port.py --check`, repacked `/mnt/models/hy4.1-flash-angelslim/maya-hy4/` with `p44`'s `pack_gguf.py` (`dfly_fusion fuse012`, `dfly_sample_anchor 1`, `dfly_lc_rank 128`, `dfly_lc_slots 7`, `dfly_tokens 7`, `dfly_conf_head 1`, `dfly_conf_lc 1`, vision, `n_mtp 1`), and switched `0663b08f` from `--mtp` to `--dfly2`.
- Why: DFly2/DFly2.1 uses `~1.14 GB` vs MTP's `~4 GB` (+738 VRAM experts on GPU 0/3) and DFly2.1 is trained specifically for `Hy4.1-flash` (up to 7 drafts/pass with rank-128 logit correction).
- Effect (`running`, `Restarts=0`, `8088:200`, `3200:200`, `11,234/20,992` experts in VRAM vs `10,496`):
  - `p43` (`Hy4-flash` DFly2, `1.13 GB`): `python-lru` `66.96`, `cpp-spsc` `57.55`, `prefill-14k` `1,286.6` (`9.81 s`) / `56.46` post-14K decode, `math-check` `57.1` (`100283` exact). Acceptance `67.9–77.1%`.
  - **`p44` (`Hy4.1-flash` DFly2.1, `1.14 GB`, LIVE):** `python-lru` **`66.23`**, `cpp-spsc` **`66.00`**, `prefill-14k` **`1,291.6`** (`9.77 s`) / `prefill-14k-2` **`1,535.1`** (`7.83 s`), post-14K decode **`57.46–58.08`**, `math-check` **`62.56`** / `math-t0` **`66.83`** (`100283` exact). Acceptance `69.9–84.2%`.
- Rollback: `docker tag local-llm-runner-maya:v1.2.39-rocm104-ds4prs-strata-nc-p42 local-llm-runner-maya:latest`, restore `~/.local/share/local_llm/profiles.json.bak-20261224-pre-p43-dfly2` (reverts to `--mtp`), restore `bak-drafter/Hy4-Flash-Maya-L-drafter.dfly2` if needed, restart `0663b08f`.
- Commit: `82e611c`.

### 2026-12-24 `maya-hy41-flash-angelslim`: Stage 1 flag sweep + patch `0042` (`HY4_TP_PSTREAM_PIPE`, `p42`) -> **1,254 tok/s prefill / 64.1 tok/s decode**

- What: A/B tested `HY4_TP_FFN0_FAST=1`, `HY4_LANE_SMALL_FAST=1`, and `HY4_Q4X=1` on `p41`; then added `runner/maya/patches/0042-hy4-tp-pstream-pingpong.patch` (opt-in `HY4_TP_PSTREAM_PIPE=<N>` 2-bank async DMA/compute ping-pong overlap in `experts_streamed`), built `local-llm-runner-maya:v1.2.39-rocm104-ds4prs-strata-nc-p42` (`0b721e455d5d`, tagged `:latest`), dropped no-op `HY4_Q4X`, and swept `HY4_TP_PSTREAM_PIPE=16` vs `8`.
- Why: push past `1,200 tok/s` prefill and shave CPU-lane dispatch overhead on high-hit decode windows.
- Effect (`running`, `Restarts=0`, `8088:200`, `3200:200`):
  - **Stage 1 (`HY4_TP_FFN0_FAST=1` + `HY4_LANE_SMALL_FAST=1`):** coding decode `62.54 / 63.14 tok/s`, `prefill-14k` `1,161.4 tok/s`; also sustained **`977.6 tok/s`** on a real **357K** prompt at 237K depth. `HY4_Q4X=1` was a no-op for `Q4_K_M` (dropped).
  - **`p42` `HY4_TP_PSTREAM_PIPE=16`:** `python-lru` `61.00`, `cpp-spsc` `61.96`, `prefill-14k` `1,215.1 →` **`1,254.3 tok/s`** (`10.07 s`!), `math-t0` `67.1` (`100283` exact).
  - **`p42` `HY4_TP_PSTREAM_PIPE=8` (LIVE):** `python-lru` `60.53`, `cpp-spsc` **`64.13 tok/s`**, `prefill-14k` **`1,224.1 → 1,239.2 tok/s`** / **`50.84 tok/s`** post-14K decode, `math-check` `48.7` / `math-t0` `68.6` (`100283` exact).
- Rollback: `docker tag local-llm-runner-maya:v1.2.39-rocm104-ds4prs-strata-nc-p41 local-llm-runner-maya:latest`, restore `~/.local/share/local_llm/profiles.json.bak-20261224-pre-p42`, restart `0663b08f`.
- Commit: `73aba1d`.

### 2026-12-24 `maya-hy41-flash-angelslim`: patch `0041` (`HY4_TP_HOT` + `HY4_TP_PSTREAM` sync, `p41`) -> **1,202+ tok/s uncached prefill + 61–70 tok/s MTP decode**

- What: added `runner/maya/patches/0041-hy4-tp-hot-pstream-sync.patch` (`+8/-0` in `hy4_model.cu` to update `lk.ps_of`/`lk.ps_ex`/`lk.ps_mem` via `ps_swap` inside `HY4_TP_HOT`, plus `&& err.empty()` on 3 fallback FFN error assignments so upstream errors aren't masked), built `local-llm-runner-maya:v1.2.39-rocm104-ds4prs-strata-nc-p41` (`c20c54050631`, tagged `:latest`), removed `HY4_TP_STAGE_REUSE`, enabled `HY4_TP_PSTREAM=1` + `HY4_TP_PSTREAM_ASYNC=1` with `HY4_TP_HOT=1` ON, and restarted cluster `0663b08f`.
- Why: `HY4_TP_HOT=1` previously swapped experts between TP ranks without updating `lk.ps_of`, causing `coalesce_pinned_runs` to fail on subsequent uncached prefills (masked as `layer 1: an FFN kernel did not take its shapes`).
- Effect: `running`, `Restarts=0`, `8088:200` (`context_length: 524288`, `input_modalities: ["text", "image"]`), `3200:200`, `44.7 GB` NUMA-local pinned pool (`18.6 s` copy + `1.6 s` pin), load `69.4 s` + warmup `4.9 s`, MTP Q8_0 active. 7-request verification (including two uncached 12.6K prefills after `HY4_TP_HOT` swaps):
  - `python-lru`: **`60.58 tok/s`** (`86.1%` hit)
  - `cpp-spsc`: **`62.74 tok/s`** (`MTP 443/560`, `87.6%` hit)
  - `prefill-14k-1` (`12,628` uncached): **`1,202.1 tok/s`** (`10.5 s`, **4.1× bare `294.0` baseline!**) / **`48.64 tok/s`** decode
  - `math-check`: **`50.16 tok/s`** (`MTP 99/144`, **`100283`** exact); `math-t0`: **`69.80 tok/s`** (`100283` exact)
  - `prefill-14k-2` (post-swap): **`1,244.5 tok/s`** (`10.15 s`, **`4.2×` bare `294.0` baseline!**) / `46.82 tok/s` decode, `Restarts=0`, zero errors.
  - DFly2 A/B note: packed official `peasantsmith/Hy4-Flash-Maya-GGUF` `Hy4-Flash-Maya-L-drafter.dfly2` (`857 MiB`, `hy_v4_flash_dfly`, 5 layers / 5 drafts) into `maya-hy4/`, but `--dfly2` restart-looped under TP=4 (`Restarts=4`; `hy4_main.cpp` limits DFly2 to single-GPU layout). Restored `--mtp` (drafter file kept packed for future multi-GPU DFly2 support).
- Rollback: `docker tag local-llm-runner-maya:v1.2.39-rocm104-ds4prs-strata-nc-p40 local-llm-runner-maya:latest`, restore `~/.local/share/local_llm/profiles.json.bak-20261224-pre-1k`, restart `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-24 `maya-hy41-flash-angelslim`: remove `--reserve-gb` to restore MTP alongside `--chunk 4096 --kv-resident 32768`

- What: tried `--reserve-gb 0.7,0.85,0.85,0.85` (still skipped MTP), then removed `--reserve-gb` completely and restarted cluster `0663b08f`.
- Why: user requested MTP back on; `--reserve-gb 1.0` and `0.7,0.85,0.85,0.85` both prevented the MTP block from loading (`the MTP block is not loaded...`).
- Effect: `running`, `Restarts=0`, `8088:200`, `3200:200`, **MTP Q8_0 loaded (`6.5 s`)**, `10,496 / 20,992` VRAM experts (`50%`), `47.6 s` load + `5.1 s` warmup, restoring **`67.66 / 61.03 / 60.25 tok/s` coding decode** + **`725.4 tok/s` uncached 12.6K prefill**.
- Rollback: add `"--reserve-gb", "1.0"` back to `maya_args` and restart `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-24 `maya-hy41-flash-angelslim`: add `--reserve-gb 1.0` for safe VRAM headroom (`749–844 MiB` free/card)

- What: added `--reserve-gb 1.0` to `maya-hy41-flash-angelslim` (keeping `--chunk 4096 --kv-resident 32768 --kv-streaming on --kv q8 --vision on --mtp` and `HY4_FUSED_MIN_T=32`).
- Why: default `715 MiB` reserve left only `21–44 MiB` OS-level free VRAM on GPUs 0/2/3 (`rocm-smi`) with MTP loaded.
- Effect: `running`, `Restarts=0`, `8088:200`, `3200:200`, load `40.7 s` + warmup `5.0 s`, `11,029 / 20,992` VRAM experts (`53%`), `77.3 GB` VRAM, **`749–844 MiB` free/card on `rocm-smi`** (`846 MiB` engine free above `953 MiB` reserve). Note: `--reserve-gb 1.0` pushed the MTP block off GPU 0. Matched bench (`seed=42`, `temp=0.9`, uncached 12.6K):
  - `warmup-fib`: `48.00 tok/s` (`84.7%` hit)
  - `python-lru`: `45.91 tok/s` (`87.9%` hit)
  - `cpp-spsc`: `47.31 tok/s` (`88.9%` hit)
  - `prefill-14k` (`12,626` uncached): **`762.0 tok/s`** (`16.6 s`) / `39.69 tok/s` decode (`81.0%` hit)
  - `math-check`: `39.5 tok/s` (`100283` exact, `76.8%` hit)
- Rollback: remove `--reserve-gb 1.0` from `maya_args` and restart `0663b08f` (restores MTP `67.7 / 61.0 / 60.3 tok/s` decode and `725.4 tok/s` prefill).
- Commit: uncommitted (pending).

### 2026-12-24 `maya-hy41-flash-angelslim`: `--kv-resident 32768` unlocks MTP alongside `--chunk 4096` (**725.4 tok/s prefill + 60–68 tok/s decode**)

- What: lowered `--kv-resident` from `65536` to `32768` on `maya-hy41-flash-angelslim` (keeping `--chunk 4096`, `HY4_FUSED_MIN_T=32`, `524288` ctx, `--vision on`, `--mtp`, `--kv q8 --kv-streaming on`).
- Why: fit the MTP block (`BF16 -> Q8_0`) alongside `--chunk 4096`'s `4586 MB` prompt buffers so we get both fast prefill and speculative decode.
- Effect: `running`, `Restarts=0`, `8088:200`, `3200:200`, load `47.6 s` + warmup `5.1 s`, `10,496 / 20,992` VRAM experts (`50%`), `4.58 GB` pinned host KV, **MTP Q8_0 loaded (`6.5 s`)**, engine free VRAM `80 / 846 / 152 / 152 MiB` (above `715 MiB` reserve; `rocm-smi` OS-level free `44 / 751 / 23 / 21 MiB`). Matched bench (`seed=42`, `temp=0.9`, `top_p=1.0`, uncached 12.6K nonce):
  - `warmup-fib`: **`67.66 tok/s`**
  - `python-lru`: **`61.03 tok/s`** (`MTP 503/648` = `78%`, `86.4%` hit)
  - `cpp-spsc`: **`60.25 tok/s`** (`MTP 458/587` = `78%`, `87.5%` hit)
  - `prefill-14k` (`12,626` uncached): **`725.4 tok/s`** (`17.4 s`, **`+46%`** vs `chunk=2048`) / **`46.90 tok/s`** decode (`MTP 27/39`)
  - `math-check`: **`50.3 tok/s`** (`MTP 102/138`, **`100283`** exact, `77.2%` hit)
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261224-pre-hy4-prefill` (for `--chunk 2048 --kv-resident 65536 + MTP`) or set `--kv-resident 65536` and restart `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-24 `maya-hy41-flash-angelslim`: prefill sweep (`--chunk 4096` + `HY4_FUSED_MIN_T=32` -> **785.7 tok/s**, +58%)

- What: swept `--chunk 4096`, `--chunk 8192`, `HY4_FUSED_MIN_T=32`, and `HY4_TP_PSTREAM=1` + `HY4_TP_PSTREAM_ASYNC=1` on `v1.2.39` (`524288` ctx, `--vision on`, `--kv q8 --kv-streaming on --kv-resident 65536`). Backed up `ubt26:~/.local/share/local_llm/profiles.json` to `profiles.json.bak-20261224-pre-hy4-prefill`.
- Why: `--chunk 2048` re-streamed ~43 GB of cold experts over PCIe every 2,048 tokens (`~500 tok/s` ceiling), and `HY4_FUSED_MIN_T=256` kept `HY4_RDNA_FUSED` idle at `chunk=2048`.
- Effect:
  - **2048 baseline (`MTP ON`):** `11,603` VRAM, prefill **`497.9 tok/s`** (`25.3 s`), decode `68.30 / 64.65 / 56.30 tok/s`.
  - **Round A (`--chunk 4096`, `HY4_FUSED_MIN_T=32` — LIVE):** `running`, `Restarts=0`, `8088:200`, `3200:200`, load `41.3 s`, `11,357` VRAM (`54%`), prompt buffers `4586 MB` (MTP not loaded), **`prefill-14k` `785.7 tok/s` (`16.1 s`, +58%)** / decode `38.42 tok/s`, coding decode `43.96 / 44.29 / 46.50 tok/s`, `math-check` `100283` exact (`40.4 tok/s`).
  - **Round B (`--chunk 8192`, dropped):** exceeded VRAM (`Restarts=3`).
  - **Round C (`--chunk 4096` + `HY4_TP_PSTREAM=1`, `HY4_TP_PSTREAM_ASYNC=1`, dropped):** loaded cleanly (`41.1 GB` NUMA-local pinned) and decoded `47.51–49.41 tok/s`, but uncached prefill hit `GPU 1: layer 1: an FFN kernel did not take its shapes` (HTTP 400).
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261224-pre-hy4-prefill` and restart `0663b08f` (restores `--chunk 2048` with MTP `68.3 / 64.7 / 56.3 tok/s` decode and `497.9 tok/s` prefill).
- Commit: uncommitted (pending).

### 2026-12-24 `maya-hy41-flash-angelslim`: enable vision (`peasantsmith` `mmproj-Hy4.1-Flash.gguf`)

- What: downloaded `peasantsmith/Hy4.1-Flash-Maya-GGUF` `vision/mmproj-Hy4.1-Flash.gguf` (`749 MiB`) to `/mnt/models/hy4.1-flash-angelslim/mmproj-Hy4.1-Flash.gguf`, repacked `/mnt/models/hy4.1-flash-angelslim/maya-hy4/` via `tools/hy4/pack_gguf.py --mmproj ...` (`1857` tensors, `expert-hot.bin` / `expert-profile.bin` preserved), backed up `ubt26:~/.local/share/local_llm/profiles.json` to `profiles.json.bak-20261224-pre-hy4-vision`, switched `--vision off` -> `--vision on`, and restarted cluster `0663b08f`.
- Why: `AngelSlim/Hy4.1-flash-GGUF` shipped text-only GGUFs, causing HTTP 400 on image requests.
- Effect: `running`, `Restarts=0`, `8088:200` (`context_length: 524288`, `input_modalities: ["text", "image"]`), `3200:200`, loaded in **`47.5 s`** + warmed up in **`4.3 s`** (including a picture), **`11,603 / 20,992` VRAM experts (`55%`, unchanged)**, **MTP active (`BF16 -> Q8_0`)**, vision tower `815 MB` in host RAM (borrows `~828 MiB` from prompt buffers while encoding; 0 permanent VRAM cost, up to 4194304 px / 4162 image tokens). Verified: 32×32 solid red PNG probe returned **`'Red'`** in **`1.75 s`** (`55.54 tok/s`, `MTP 17/22`, `78.8%` hit); `math-check` ran at **`67.1 tok/s`** (`MTP 104/166`, `92.0%` hit).
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261224-pre-hy4-vision` and restart `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-24 `maya-hy41-flash-angelslim`: enable `524288` ctx via `--kv-streaming on --kv-resident 65536` (also unlocks MTP -> **68.3 tok/s**)

- What: switched `maya-hy41-flash-angelslim` from `--max-context 262144` to `--max-context 524288 --kv-streaming on --kv-resident 65536` (keeping `--kv q8` and all `v1.2.39` R4 flags). Backed up `ubt26:~/.local/share/local_llm/profiles.json` to `profiles.json.bak-20261224-pre-hy4-512k`, restarted cluster `0663b08f`, and synced both local and remote `configs/`.
- Why: full 512K context requested; streaming the indexed layers beyond 65K to pinned host RAM (`4.58 GB`) avoids the unstreamed `524288` segfault and frees VRAM on GPU 0.
- Effect: `running`, `Restarts=0`, `8088:200` (`context_length: 524288`), `3200:200`, loaded in **`48.0 s`**, warmed up in `3.5 s`, **`11,603 / 20,992` VRAM experts (`55%`, +164 vs 262K)**, `4.58 GB` pinned host KV, **MTP block loaded (`BF16 -> Q8_0`, 6.5 s) and drafted at `71–76%` acceptance**! Matched bench (`seed=42`, `temp=0.9`, `top_p=1.0`):
  - `warmup-fib`: **`68.30 tok/s`** (`MTP 107/141`, `88.2%` hit; up from `50.13` at 262K / `28.60` bare = **`+139%`**)
  - `python-lru`: **`64.65 tok/s`** (`MTP 474/641`, `89.5%` hit; **`+124%`** vs bare)
  - `cpp-spsc`: **`56.30 tok/s`** (`MTP 411/554`, `90.3%` hit; **`+93%`** vs bare)
  - `prefill-14k` (`12,618` new): **`497.9 tok/s`** prefill / **`50.46 tok/s`** post-14K decode (`MTP 31/46`, `84.9%` hit)
  - `math-check`: **`51.4 tok/s`** (`MTP 104/147`, **`100283`** exact, `82.7%` hit)
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261224-pre-hy4-512k` and restart `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-24 `maya-hy41-flash-angelslim`: upgrade to Maya `v1.2.39` (`cc01646f`, `18ad6b197124`) and tune Hy4.1-Flash (+75% decode, +70% prefill)

- What: rebased Maya patch stack onto `v1.2.39` (`cc01646f2ce1cc27e4587415f3d645723b469714`), dropped upstreamed `0033b`/`0034`/`0035`, regenerated `0036`–`0040` (`src/` only, all 16 patches clean-room verified), backed up `ubt26:~/git/local_llm/runner/maya` -> `maya.bak-20261224-pre-v1239`, built `local-llm-runner-maya:v1.2.39-rocm104-ds4prs-strata-nc-p40` (`18ad6b197124`, `16.5 GB`, tagged `:latest`), and ran a 5-round matched A/B sweep (`seed=42`, `temp=0.9`, `top_p=1.0`, `ctx=262144`) on `maya-hy41-flash-angelslim`. Backed up `~/.local/share/local_llm/profiles.json` to `profiles.json.bak-20261224-pre-hy4-tune`.
- Why: maximize `Hy4.1-flash` decode and prefill speed on 4× RX 7900 XT using live `v1.2.38` knobs and new `v1.2.39` RDNA3 kernels (`#1805` `HY4_RDNA_FUSED`, `#1806` `HY4_ATTN_WIN_WMMA`, `#1432` `HY4_LEND`, `#2028` `--kv rq4`, `#1565` `streamed_pipe` fix).
- Effect (`running`, `Restarts=0`, `8088:200`, `3200:200`):
  - **Baseline (`v1.2.38` bare):** load `24.0 s`, `warmup-fib` `28.60`, `python-lru` `28.82`, `cpp-spsc` `29.21`, `prefill-14k` `294.0` / `28.98`, `math-check` `29.69` (`100283`), hit `55.1–55.9%`.
  - **R1 (`--mtp --pin-experts --pin-engram`):** load `40.4 s`, `python-lru` `28.78`, `cpp-spsc` `29.05`, `prefill-14k` `296.9` / `28.67`, `math-check` `29.70` (`100283`), hit `54.1–55.1%` (`11,439` VRAM).
  - **R2 (+ `--profile`, `HY4_HOT=1`, `HY4_TP_HOT=1`, `HY4_KV_GROW=1`, `MAYA_HY4_SLOT_KEEP=1`):** load `40.2 s`, `warmup-fib` `43.85`, `python-lru` `40.04`, `cpp-spsc` `43.44`, `prefill-14k` `303.0` / `37.41`, `math-check` `32.3` (`100283` on re-check), hit `79.6–85.9%`.
  - **R3 (+ `HY4_TP_STAGE_REUSE=1`, `HY4_ATTN_WMMA=1`):** load `40.6 s`, `warmup-fib` `46.65`, `python-lru` `45.27`, `cpp-spsc` `45.79`, `prefill-14k` `491.5` / `41.10`, `math-check` `40.8` (`100283`), hit `86.9–90.0%`.
  - **R3b (+ `HY4_TP_PSTREAM=1`, `HY4_TP_PSTREAM_ASYNC=1`, removed `--profile-out`, dropped):** `prefill-14k` failed HTTP 400 (`GPU 1: layer 1: an FFN kernel did not take its shapes`).
  - **R4 (`v1.2.39` + `HY4_RDNA_FUSED=1`, `HY4_ATTN_WIN_WMMA=1`, `HY4_STREAM_PIPE=1` — LIVE; `HY4_LEND` is off under TP):** load `39.1 s`, `warmup-fib` **`50.13`** (**`+75%`**), `python-lru` **`47.06`** (**`+63%`**), `cpp-spsc` **`49.13`** (**`+68%`**), `prefill-14k` **`500.7`** (**`+70%`**) / `38.89`, `math-check` **`41.0`** (`100283`), hit **`88.6–89.3%`**.
  - **R5 (`--kv rq4`, dropped `--mtp`, reverted):** `12,259` VRAM (`58%`), hit `89.3–91.2%`, but slower everywhere (`46.01`, `45.87`, `47.76`, `495.5`, `40.1` `math_ok=False`).
- Rollback: `docker tag local-llm-runner-maya:v1.2.38-rocm104-ds4prs-strata-nc-p40 local-llm-runner-maya:latest`, restore `~/.local/share/local_llm/profiles.json.bak-20261224-pre-hy4-tune`, restart `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-24 `maya-hy41-flash-angelslim`: download, pack, switch to `ctx=262144`, and bring live

- What: downloaded `AngelSlim/Hy4.1-flash-GGUF` `Q4_K_M` (`157 GiB`, 2 shards) to `/mnt/models/hy4.1-flash-angelslim/`, packed via `tools/hy4/pack_gguf.py --mmproj none` into `/mnt/models/hy4.1-flash-angelslim/maya-hy4/` (`1416` tensors, 42 layers + 1 MTP, 4 Engram layers, text only), added `maya-hy41-flash-angelslim` profile locally and on `ubt26` (backed up `~/.local/share/local_llm/profiles.json` to `profiles.json.bak-20261224-pre-hy41`), lowered `--max-context` from `524288` (which segfaulted `EXIT=139`) to `262144` (without `--mtp`), and started cluster `0663b08f` via management API.
- Why: run `Hy4.1-flash` (`hy_v4_flash` architecture) live on `ubt26` using existing `maya-hy4` in `v1.2.38`.
- Effect: `running`, `Restarts=0`, `8088:200`, `3200:200`, loaded in **`24.0 s`**, warmed up in **`3.9 s`**, **`11,603 / 20,992` routed experts in VRAM (`55%`)**, rest on `44` CPU threads, `80.1 GB` VRAM (`212 / 212 / 304 / 212 MiB` free), prompt route measured once in `24 s` (CPU lane `15.83 us`/expert-token, GPU 2 streams `119 us`/MB). Matched benchmark (`seed=42`, `temp=0.9`, `top_p=1.0`, server-side timings):
  - `warmup-fib`: `216` tok, **`28.60 tok/s`** (`55.1%` hit, `8.05 s` wall)
  - `python-lru`: `1024` tok, **`28.82 tok/s`** (`55.5%` hit, `35.97 s` wall)
  - `cpp-spsc`: `1024` tok, **`29.21 tok/s`** (`55.1%` hit, `35.44 s` wall)
  - `prefill-14k` (`12,633` pt = `15` reused + `12,618` read): **`294.0 tok/s`** prefill (`42.92 s`), **`28.98 tok/s`** decode (`64` tok, `55.9%` hit)
  - `math-check` (`347 × 289`): **`100283`** exact, **`29.69 tok/s`** (`186` tok, `55.6%` hit)
- Rollback: `POST http://127.0.0.1:3100/api/clusters/0663b08f/start` with `{"family":"maya-nemochonk-flash-bspar","profile":"default"}` (or restore `~/.local/share/local_llm/profiles.json.bak-20261224-pre-hy41`).
- Commit: uncommitted (pending).

### 2026-12-24 `maya-dsv41-1214-heabsy`: test `v1.2.38` DS4 speedups (`#2139`, `#2137` `MAYA_DS4_FAT_MXFP4=1`)

- What: switched cluster `0663b08f` to `maya-dsv41-1214-heabsy` (`default`) on `local-llm-runner-maya:v1.2.38-rocm104-ds4prs-strata-nc-p40` (`404941d478ba`) and A/B tested `v1.2.38` baseline (automatic `#2139` `mx_down_rows2_kernel` + parallel Engram prefetch + upstreamed `#1999`/`#1974`) vs opt-in `MAYA_DS4_FAT_MXFP4=1` (`#2137`).
- Why: measure real-world prefill/decode impact of `v1.2.38` DS4 speedups on 4× RX 7900 XT.
- Effect: `Restarts=0`, `8088:200`, `3200:200`, `2905 / 2936 / 2936 / 2936` VRAM experts, `12,746` CPU experts (`239.6 GB`, `44T`).
  - **Baseline (`v1.2.38`, kept LIVE):** `warmup-fib` `42.47`, `python-lru` `57.67`, `cpp-spsc` **`80.25 tok/s`** (`91.3%` hit), uncached `17.4K` prefill **`1,339.4 tok/s`** (`13.02 s`, `'OK'`), uncached `34.1K` prefill **`1,753.1 tok/s`** (`19.47 s`, `'OK'`), `math-check` `100283` exact (`53.26 tok/s`).
  - **`MAYA_DS4_FAT_MXFP4=1` (`#2137`, reverted):** `warmup-fib` `41.29`, `python-lru` `60.92`, `cpp-spsc` `61.99`, uncached `17.4K` prefill **`1,320.9 tok/s`** (`13.20 s`, **`-1.4%`**), uncached `34.1K` prefill **`1,708.3 tok/s`** (`19.98 s`, **`-2.6%`**), `math-check` `100283` exact (`47.49 tok/s`). Reverted `profiles.json` from `profiles.json.bak-20261224-pre-fatmxfp4`.
- Rollback: switch cluster `0663b08f` back to `maya-nemochonk-flash-bspar` (`default`) or `docker tag local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-p40 local-llm-runner-maya:latest`.
- Commit: uncommitted (pending).

### 2026-12-24 `maya-nemochonk-flash-bspar`: rebase patch stack onto Maya `v1.2.38` (`ea1ad0c3`, `404941d478ba`)

- What: rebased Maya patch stack onto `v1.2.38` (`ea1ad0c38782ab3852cd30e4df2e78b42cb4165d`). Dropped upstreamed `0024` (`#1999`, `03c866a4`) and `0026` (`#1974`, `5b8515d2`); added `0033b-nc-revert-pr2149-for-pr2126.patch` reverting `3f853fb6` (`#2149` Mistral 5 Nano asymmetric KVarN KV); rebased and regenerated `0028`, `0029`, `0030`, `0033`, `0034` (preserving `#2052`), and `0039` (preserving `MAYA_NC_PROFILE_READONLY`). Clean-room verified all 19 patches apply cleanly on detached `v1.2.38`. Updated `runner/maya/Dockerfile`, backed up `ubt26:~/git/local_llm/runner/maya` to `runner/maya.bak-20261224-pre-v1238`, synced Dockerfile + patches, built `local-llm-runner-maya:v1.2.38-rocm104-ds4prs-strata-nc-p40` (`404941d478ba`, `16.5 GB`, tagged `:latest`), and restarted cluster `0663b08f`.
- Why: pick up Maya `v1.2.38` upstream improvements (`#1999`, `#1974`, `#2052` concurrent drafting, `#2096` MTP graphs, `v1.2.37` `EngramPinWindow`, `MAYA_NC_PROFILE_READONLY`) without dropping our NemoChonk Flash/TP-CPU stack.
- Effect: loaded in **`53.32 s`**, `running`, `Restarts=0`, `8088:200`, `3200:200`, **`3,618` VRAM / `14,814` RAM / `0` NVMe**, VRAM `17.74 / 17.82 / 17.82 / 17.82 GiB`, `MAYA_NC_RAM_SKIP_W=0.160`, `3 banks × 8 experts/GPU`. Matched benchmark (`seed=42`, `temp=1.0`, `top_p=1.0`):
  - `warmup-fib`: `256` tok, **`69.8 tok/s`** decode (`mtp 174/223`)
  - `python-lru`: `1024` tok, **`64.6 tok/s`** decode / **`62.01 tok/s`** wall (`mtp 648/859`)
  - `cpp-spsc`: `1024` tok, **`57.7 tok/s`** decode / **`54.79 tok/s`** wall (`mtp 580/794`)
  - `prefill-16k` (`14,420` pt): **`521.8 tok/s`** uncached prefill (`27.61 s` server-side; up from `510.3 tok/s` on `v1.2.35`), post-14.4K decode `57.4 tok/s` (`max_tokens=64` hit length while echoing prompt sentence)
  - `math-check` (`347 × 289`): **`100283`** exact, **`68.2 tok/s`** decode (`mtp 89/131`)
- Rollback: `docker tag local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-p40 local-llm-runner-maya:latest` and restart `0663b08f` (remote source backup at `~/git/local_llm/runner/maya.bak-20261224-pre-v1238`).
- Commit: uncommitted (pending).

### 2026-12-23 `maya-nemochonk-flash-bspar`: `0040` (deeper `3×8` staging + CPU-lane prefetch + `bm=8192` test, `505612e9`)

- What: added `runner/maya/patches/0040-nc-bm8k-stage8x3-cpupf.patch` (`+22/-4` LOC across `nc_gpu_backend.cu` and `nc_cpu_moe.cpp`: `kTpStageBatch` `4 -> 8`, `kTpStageBanks` `2 -> 3`, `max_batch_max` `4096 -> 8192`, bounds-clamped `__builtin_prefetch` on next-band MXFP4 weight rows in `up_fns`/`dn_fns`), built `local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-p40` (`505612e9`, tagged `:latest`), and A/B tested `bm=4096`/`room=3200` vs `bm=8192`/`room=1200`.
- Why: keep all 4 PCIe Gen3 ×16 SDMA engines deeply pipelined ahead of WMMA during prefill and hide DDR4 latency on CPU-lane decode (`0013`-style read-ahead).
- Effect: `Restarts=0`, `:8088/v1/models` and `:3200/v1/models` healthy.
  - **`bm=4096`, `room=3200` (`3,618` VRAM, `2.16 GiB` free — LIVE):** load `54.03 s`, thinking **`50.2 / 54.8 tok/s`**, answer **`83.6 / 74.7 / 67.2 tok/s`**, wall **`39.65 / 50.85 tok/s`**, post-16.9K **`57.3 / 58.1 tok/s`**, 16.9K prefill **`510.3 tok/s`** (`33.13 s`, reply `'OK'`).
  - `bm=8192`, `room=1200` (`454` VRAM): over-reserved workspace margin and halved batch size (`315.9 tok/s` prefill); kept `bm=4096`, `room=3200`.
- Rollback: `docker tag local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-bm4k local-llm-runner-maya:latest` and restart `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-23 `maya-nemochonk-flash-bspar`: `0039` (`MAYA_NC_BATCH_MAX=4096` + `room=3200` + profile save + pause-spin, `bc85413b`)

- What: added `runner/maya/patches/0039-nc-bm4096-profile-spin.patch` (`+12/-4` LOC in `nc_gpu_backend.cu`: raises `mixed_bcfg.max_batch_max` / `target_batch_cap` to `4096`, saves `tp_cpu_` expert profile in `~cuda_backend()`, pause-spins `tp_cpu_ev_route_` before yielding), built `local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-bm4k` (`bc85413b`, tagged `:latest`), warm-tested `MAYA_NC_PREFILL_AR_I8=1` (`440.1` vs `441.1` flat, left OFF) and `STAGE_PCT=85%` (`425.0` vs `441.1`, kept `75%`), and swept `MAYA_NC_TP_MIXED_ROOM_MIB` at `MAYA_NC_BATCH_MAX=4096`.
- Why: cut PCIe expert reloads in half again on long prefills and retain safe VRAM headroom for lazy `kv.idx_k`.
- Effect: `Restarts=0`, `:8088/v1/models` and `:3200/v1/models` healthy. Matched A/B (`seed=42`, `temp=1.0`, `MAYA_NC_RAM_SKIP_W=0.16`, `stage=75%`):
  - `room=1800`, `bm=4096` (`2,903` VRAM, `3.63 GiB` free): prefill **`501.8 tok/s`** (`33.7 s`).
  - **`room=3200`, `bm=4096` (`3,618` VRAM, `2.33 GiB` free — LIVE):** load **`52.99 s`**, thinking **`51.4 / 51.4 tok/s`**, answer **`85.3 / 73.2 / 66.2 tok/s`**, wall **`39.99 / 48.89 tok/s`**, post-16.9K **`75.4 tok/s`**, MTP draft **`285–294 ms`**, 16.9K prefill **`503.1 tok/s`** (`33.6 s`, reply `'OK'`).
  - `room=4000`, `bm=4096` (`4,025` VRAM): batch halved -> prefill dropped to `287.5 tok/s`; kept `room=3200`.
- Rollback: set `MAYA_NC_BATCH_MAX=2048` and `MAYA_NC_TP_MIXED_ROOM_MIB=2800,2800,2800,2800` in `profiles.json` and restart `0663b08f`; or `docker tag local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-skipw local-llm-runner-maya:latest`.
- Commit: uncommitted (pending).

### 2026-12-23 `maya-nemochonk-flash-bspar`: `MAYA_NC_BATCH_MAX=2048` + `0038` (`MAYA_NC_RAM_SKIP_W=0.16` + `tp_cpu_` profiling, `f0e41b3a`)

- What: ported DS4's top transferable speedups to `maya-nemochonk`:
  - Config: tested `MAYA_NC_PREFILL_AR_I8=1` (regressed `349.5 -> 237.7 tok/s` cold, removed) and `MAYA_NC_BATCH_MAX=2048` with `room=2800` MiB (**`425.8 tok/s`** warm uncached 18.9K prefill).
  - Patch `runner/maya/patches/0038-nc-ram-skip-w.patch` (`+57/-11` LOC in `nc_gpu_backend.cu`): opt-in `MAYA_NC_RAM_SKIP_W` (+ `FROM`/`TO`) skipping low-weight CPU-RAM picks during decode (`T <= 8`, never prefill or VRAM experts, exact DS4 semantics), plus enabling `init_profile_path()`/`load_expert_profile()`/`hot_order_` fallback and `exp_counts_` tracking in `tp_cpu_`.
  - Built `local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-skipw` (`f0e41b3a`, tagged `:latest`) and swept `MAYA_NC_RAM_SKIP_W` (`0.00`, `0.10`, `0.16`, `0.20`).
- Why: close the decode/prefill gap between NemoChonk Flash-422B and DeepSeek V4.1-Flash on `4× RX 7900 XT + dual-Xeon`.
- Effect: `Restarts=0`, `:8088/v1/models` and `:3200/v1/models` healthy. Matched A/B (`seed=42`, `temp=1.0`, `top_p=1.0`):
  - **`skip=0.00` (`bm=2048`, `room=2800`):** 18.9K warm prefill **`425.8 tok/s`** (`44.3 s`).
  - **`skip=0.10`:** thinking `41.7 / 41.5`, answer `60.5 / 49.5 / 52.0`, wall `32.55 / 40.29`, 16.9K prefill **`439.5 tok/s`** (`38.5 s`), MTP draft `284–300 ms`. All coherent.
  - **`skip=0.16` (LIVE):** thinking **`46.0 / 55.3`**, answer **`92.1 / 67.4 / 56.9`**, wall **`37.21 / 47.87`**, 16.9K prefill **`441.1 tok/s`** (`38.3 s`), MTP draft **`259–289 ms`**. Quality check exact: `347 × 289 = 100283` (`70.3 / 83.0 tok/s`), syllogism exact, `is_palindrome` exact (`71.4 / 95.4 tok/s`, MTP `33/33`).
  - **`skip=0.20`:** thinking `55.8 / 54.9`, answer `72.9 / 57.2` — barely faster, and made arithmetic error (`289 × 40 = 11,540` instead of `11,560`). Reverted to `0.16`.
- Rollback: set `MAYA_NC_RAM_SKIP_W=0` (or remove it) in `configs/profiles.json` + `ubt26:~/.local/share/local_llm/profiles.json` and restart `0663b08f`; or `docker tag local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-tpcpu4 local-llm-runner-maya:latest`.
- Commit: uncommitted (pending).

### 2026-12-23 `maya-nemochonk-flash-bspar`: `0037` v2–v4 (`MAYA_NC_TP_CPU=1` + 2-socket NUMA + shortcut overlap + zero-copy 4-GPU prefill staging, `705eb69f`) promoted to `default`

- What: iterated `runner/maya/patches/0037-nc-tp-cpu-offload.patch` (`+818/-29` LOC in `nc_gpu_backend.cu`):
  - **v2 (`4e45aa8b`):** 2-socket NUMA row-split (`CPU 44T/2N`, first-touch allocation, per-layer odd-256 fallback to `1N`), persistent background CPU MoE worker thread polling `tp_cpu_ev_route_` via `cudaEventQuery` (overlaps CPU MoE with mixer + AR1 + shared/VRAM experts + pair AR), double-buffered `tp_cpu_routed_buf_[2]` with per-device H2D events for race-free late-join (`T <= 8`), pre-allocated grouping buffers.
  - **v3 (`1acde18d`):** 4-GPU parallel PCIe-to-WMMA prefill staging (`2` banks × `4` experts/GPU) using single-threaded `std::memcpy` bounce buffers — regressed prefill to `~55 tok/s` due to ~111 GiB/chunk cross-NUMA `memcpy`.
  - **v4 (`705eb69f`):** replaced bounce `memcpy` with zero-copy direct PCIe DMA via `cudaHostRegister(l.up_ram_parts[X]/dn_ram_parts[X], cudaHostRegisterPortable | cudaHostRegisterReadOnly)` on all 13,580 RAM experts (~140 GiB) + raised staging threshold to `T >= 256` (`MAYA_NC_TP_CPU_STAGE_MIN_T`).
  - Promoted `tpcpu` (`MAYA_NC_TP_CPU=1`, `MAYA_NC_TP_MIXED_ROOM_MIB=3300,3300,3300,3300`, `MAYA_NC_TP_CPU_STAGE_PCT=75`, `MAYA_NC_SETDEV_CACHE=1`, `MAYA_NC_DECODE_NOSYNC=1`) to `default` in `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json`, keeping `14,16,11,11` as `layersplit` fallback.
- Why: beat layer split on load time, decode, and long prefill using real `TP=4` across 4× RX 7900 XT + dual-Xeon CPU-RAM offload.
- Effect: `Restarts=0`, `:8088/v1/models` and `:3200/v1/models` healthy, all 4 prompts coherent (`'OK.'` after 16.9K prefill). Matched A/B (`seed=42`, `temp=1.0`, `top_p=1.0`):
  - **v2 @ `2800` MiB** (`4,599` VRAM, `batch_max=1024`): load `41.16 s`, thinking `22.3 / 24.1`, answer `37.0 / 26.9 / 24.9`, wall `20.03 / 20.15`, prefill `117.8 tok/s` (16.9K).
  - **v2 @ `4000` MiB** (`5,210` VRAM, `batch_max=128`): load `42.88 s`, thinking `23.7 / 24.1`, answer `38.7 / 28.6 / 27.1`, wall `23.89 / 23.57`, prefill `85.2 tok/s` (16.9K).
  - **v4 @ `3300` MiB, `stage=75%`** (`4,852` VRAM, `batch_max=1024`): load **`53.01 s`** (`-54%` vs `115.2 s` layer split), thinking **`22.1 / 24.1`**, answer **`32.0 / 26.1 / 30.0`**, post-16.9K **`35.5 / 30.8`**, wall **`22.22 / 21.70`**, MTP draft **`353–377 ms`** (`2.1×` faster than `765–826 ms`), prefill **`349.5 tok/s`** (16.9K in `48.4 s`, **`+60%` vs `218.8 tok/s` layer split**).
  - **v4 @ `3300` MiB, `stage=90%`**: prefill `225.9 tok/s` (`74.9 s`) — overloaded PCIe links; kept `75%`.
- Rollback: switch cluster `0663b08f` to profile `layersplit` (`curl -X POST http://127.0.0.1:3100/api/clusters/0663b08f/start -H 'Content-Type: application/json' -d '{"family":"maya-nemochonk-flash-bspar","profile":"layersplit"}'`), or restore `ubt26:~/.local/share/local_llm/profiles.json.bak-20261223-pre-tpcpu2` and `docker tag local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-varfx local-llm-runner-maya:latest`.
- Commit: uncommitted (pending).

### 2026-12-23 `maya-nemochonk-flash-bspar`: add opt-in `0037` `MAYA_NC_TP_CPU=1` (`c7c88eaf`), A/B bench, keep OFF live

- What: added `runner/maya/patches/0037-nc-tp-cpu-offload.patch` (`+226/-29` LOC in `nc_gpu_backend.cu`: opt-in `MAYA_NC_TP_CPU=1` reusing `tp_mixed_` across all discrete GPUs with host CPU-RAM overflow via `mxfp4_moe_cpu_batch`), updated `runner/maya/Dockerfile`, backed up `ubt26:/home/cass/git/local_llm/runner/maya` (`runner/maya.bak-20261223-pre-tpcpu`), built `local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-tpcpu` (`c7c88eaf`, tagged `:latest`), A/B tested `MAYA_NC_TP_CPU=1` on `0663b08f`, then rolled `profiles.json` back to `14,16,11,11` layer split (`profiles.json.bak-20261223-pre-tpcpu`).
- Why: enable real `TP=4` on Flash-422B without a helper GPU and measure against layer split.
- Effect: `MAYA_NC_TP_CPU=1` booted cleanly (`TP=4 25%/25%/25%/25%, host-AR-f16`, `ready in 156.8 s`, `Restarts=0`, coherent Fibonacci / LRU / C++20 ring buffer / `'OK'`). **MTP draft latency dropped 2×** (`354–368 ms` vs `765–826 ms`, `-55%`), **but** overall speed regressed vs `14,16,11,11` layer split:
  - VRAM experts: `4,246 -> 3,172` (`~15 GiB` VRAM left unused across 4 cards: `16.16–16.33 / 19.98 GiB`).
  - Decode: thinking `22.7–22.8 -> 11.3–11.8 tok/s`, answer `27.5–34.2 -> 17.4–18.5 tok/s` (wall `22.32/20.82 -> 13.15/12.08 tok/s`).
  - Prefill (13.1K uncached): `218.8 -> 113.9 tok/s`.
  - Cause: v1 used a single-NUMA CPU pool (`1N` instead of 2-socket `CPU 44T/2N`), left `1,074` fewer experts in VRAM, and copied `h_moe_routed_` synchronously per layer. Left opt-in OFF in live profile; restored `14,16,11,11` layer split (`Restarts=0`, `:8088` and `:3200` healthy).
- Rollback: `docker tag local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-varfx local-llm-runner-maya:latest`, restore `ubt26:/home/cass/git/local_llm/runner/maya.bak-20261223-pre-tpcpu`, revert `runner/maya/patches/0037-nc-tp-cpu-offload.patch` and `runner/maya/Dockerfile`.
- Commit: uncommitted (pending).

### 2026-12-23 `maya-nemochonk-flash-bspar`: tune `--layer-split 14,16,11,11`, enable opt-in `MAYA_NC_*` env vars, remove unpruned copy

- What: removed unpruned `/mnt/hfcache/maya/nemochonk-flash-422b-bspar/` (`241 GiB`, freeing `/mnt/hfcache` to `278 GiB` avail), backed up `ubt26:~/.local/share/local_llm/profiles.json` (`profiles.json.bak-20261223-pre-split-env`), added `--layer-split 14,16,11,11` and opt-in env vars (`MAYA_NC_HOST_EMBD=1`, `MAYA_NC_IDX_WMMA8_DECODE=1`, `MAYA_NC_HIP_WMMA_MQA_Q8=1`, `MAYA_NC_KV_MIRROR=1`, `MAYA_NC_ROUTE_WMMA=1`, `MAYA_NC_SLOT_KEEP=1`) to `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json`, and restarted cluster `0663b08f`.
- Why: balance dense/expert VRAM across GPUs 0–3 (`14L/16L/11L/11L` instead of `9L/15L/15L/13L`), enable RDNA3 WMMA decode/indexer/router and host-embedding speedups, and reclaim `/mnt/hfcache` space.
- Effect: `Restarts=0`, `:8088/v1/models` and `:3200/v1/models` healthy. Matched A/B (`seed=42`, `temp=1.0`, `top_p=1.0`) vs. pruned `9,15,15,13`:
  - Load time: `119.4 -> 115.2 s` (`-3.5%`).
  - VRAM experts: `4,197 -> 4,246` (`+49`, GPUs `17.97 / 16.93 / 19.05 / 19.07 GiB`).
  - Decode: thinking `22.1–23.1 -> 22.7–22.8 tok/s`, answer `26.6–35.4 -> 27.5–34.2 tok/s` (MTP 79–87% acc), wall decode `20.96/22.26 -> 22.32/20.82 tok/s`.
  - Prefill (13.1K uncached): `215.5 -> 218.8 tok/s` (`+1.5%`, reply `'OK'`).
- Rollback: restore `ubt26:~/.local/share/local_llm/profiles.json.bak-20261223-pre-split-env`, revert `configs/profiles.json`, and restart `0663b08f`. (Unpruned `/mnt/hfcache/maya/nemochonk-flash-422b-bspar/` was deleted.)
- Commit: uncommitted (pending).

### 2026-12-23 `maya-nemochonk-flash-bspar`: `Q8_0` dense + 15-block dead-neuron pruning (`192.6 GiB`) + `0036` per-layer `n_ff_exp` (`133fa7f7`)

- What: wrote `scripts/nemochonk-shrink-gguf.py` to quantize 409 eligible BF16 dense linears to `Q8_0` (`-11.74 GiB`) and apply TTGAI-style data-free ReLU² dead-neuron width pruning (`256`-aligned, direct MXFP4 row gather on `W1`, exact OCP MXFP4 repack on sliced `W2`) across `blk.3..blk.21` (`-33.28 GiB`), producing `192.58 GiB` in `/mnt/models/nemochonk-flash-bspar-pruned-q8/`; added `runner/maya/patches/0036-nc-per-layer-ff-exp.patch` (`nc_model.cpp` + `nc_gpu_backend.cu`), synced to `ubt26` (backup: `runner/maya.bak-20261223-pre-varfx`), built `local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc-varfx` (`133fa7f7`, tagged `:latest`), updated `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261223-pre-prunedq8`), cleared old stopped models on `/mnt/models` (`unsloth-dsv41/UD-Q4_K_XL`, `huihui-glm53-flash`, `hy4-flash-maya-l`, `Inkling-2-Small`), and restarted cluster `0663b08f`.
- Why: remove dead ReLU² neurons (`66–77%` dead in early layers) and shrink the BF16 dense trunk to fit more experts in VRAM and accelerate early-layer CPU/GPU MoE compute.
- Effect: `Restarts=0`, `:8088/v1/models` and `:3200/v1/models` healthy. Matched A/B (`seed=42`, `temp=1.0`, `top_p=1.0`) vs. stock `bspar` (`237.6 GiB`):
  - Size: `237.59 -> 192.58 GiB` (`-45.01 GiB`, `-18.9%`); load time `200.3 -> 119.4 s` (`-40.4%`).
  - VRAM experts: `3,189 -> 4,197` (`+1,008`, `+31.6%`; GPUs `15.68 / 17.15 / 19.20 / 19.12 GiB`, leaving ~7 GiB headroom on GPU 0/1 for future `--layer-split` tuning).
  - Decode: thinking `17.7–18.8 -> 22.1–23.1 tok/s` (**`+24%`**), answer `19.7–27.1 -> 26.6–35.4 tok/s` (**`+29%`**, MTP `74–89%` acc), wall decode `17.63/15.93 -> 20.96/22.26 tok/s` (**`+18.9% / +39.7%`**).
  - Prefill (13.1K uncached): `208.7 -> 215.5 tok/s` (`+3.3%`, reply `'OK'`).
- Rollback: `docker tag local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc local-llm-runner-maya:latest`, restore `ubt26:~/.local/share/local_llm/profiles.json.bak-20261223-pre-prunedq8` (points back to unpruned `/mnt/hfcache/maya/nemochonk-flash-422b-bspar`), and restart `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-23 `maya-nemochonk-flash-bspar`: download `bspar` Flash-422B GGUF, swap live on `0663b08f`, baseline bench

- What: downloaded `bspar/NemoChonk-Flash-422B-A24B-Preview-abliterated-GGUF` (6 shards, `237.588 GiB` + `3.2 GiB` `mmproj` + `LICENSE.md`) to `ubt26:/mnt/hfcache/maya/nemochonk-flash-422b-bspar/`, extracted tokenizer (`262,144` tokens, `532,391` merges) to `maya-nemochonk/tokenizer/` via `tools/nemochonk_extract_tokenizer.py`, registered `configs/accepted/maya-nemochonk-flash-bspar.json` (+ `ubt26:~/.local/share/local_llm/runs/accepted/`), added the `maya-nemochonk-flash-bspar` profile (`--backend hip`, `ctx 524288`, `--kv auto --kv-streaming on --kv-resident 32768 --drafting mtp --reserve-gb 2.0`, `MAYA_NC_VISION_GPU=0`, `MAYA_NC_KV_RING_TAPER=1`, `MAYA_NC_IDX_Q8=1`, `temp 1.0 / top_p 1.0 / min_p 0.005`) to `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261223-pre-nc`), stopped `maya-dsv41-1214-heabsy` on cluster `0663b08f`, and started `maya-nemochonk-flash-bspar` on `local-llm-runner-maya:latest` (`1a1b738f`).
- Why: run and baseline abliterated Mistral 5 Flash (422B-A24B) under `maya-nemochonk` before testing `Q8_0` dense trunk and dead-neuron width pruning.
- Effect: `Restarts=0`, `:8088/v1/models` and `:3200/v1/models` healthy (`context_length: 524288`). Loaded in `201.9 s` across 4× RX 7900 XT (layer split `8L / 15L / 15L / 14L +MTP`, `3,189` VRAM experts at `18.98–19.20 / 19.98 GiB`, `15,243` RAM experts on `CPU 44T/2N avx2-i8`, 0 SSD). Baseline (`seed=42`, `temp=1.0`, `top_p=1.0`): coding decode **17.4–18.7 tok/s** (thinking, MTP ~65–72%) / **21.1–27.0 tok/s** (answer, MTP 76–89%), uncached 13.1K prefill **201.1 tok/s** (`13,079` tok in `64.98 s`, reply `'OK'`). Note: `bspar`'s `mmproj` (`projector_type=pixtral`) is rejected by `maya-nemochonk` (expects `nemochonk`/`patch_merge`), so omitted from `maya_args`.
- Rollback: `curl -X POST http://127.0.0.1:3100/api/clusters/0663b08f/stop && curl -X POST http://127.0.0.1:3100/api/clusters/0663b08f/start -H 'Content-Type: application/json' -d '{"family":"maya-dsv41-1214-heabsy","profile":"default"}'`.
- Commit: uncommitted (pending).

### 2026-12-23 `local-llm-runner-maya`: build `maya-nemochonk` + PR `#2126` (RDNA3 Flash stack) & `#2120` (`1a1b738f`)

- What: added `runner/maya/patches/0034-nc-flash-rdna3-stack-pr2126.patch` (`pepuscz` PR `#2126`, covering `#1979`–`#1987`, `#2013`, `#2075`–`#2077`, `#2084`, `#2125`, `#2126`) and `0035-nc-vision-gpu-pr2120.patch` (PR `#2120`, `MAYA_NC_VISION_GPU`), added `maya-nemochonk` to the `cmake --build --target` list in `runner/maya/Dockerfile`, wired `--model` NemoChonk dispatch into `runner/maya/maya-runner.py`, backed up `ubt26:~/git/local_llm/runner/maya` (`runner/maya.bak-20261223-pre-nc`), synced, built `local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata-nc` (`1a1b738f`), and tagged `:latest`.
- Why: enable `maya-nemochonk` with RDNA3 WMMA decode indexer, Q4/Q8 indexer keys, `KV_RING_TAPER`, `KV_MIRROR`, shared host KV, `LIVE_FILE`, `MAYA_NC_VISION_GPU`, and EXL3 Flash support on `ubt26` (`4× RX 7900 XT`, `1 TiB` RAM).
- Effect: build succeeded cleanly (`14m35s`); `maya-nemochonk` (`14M`) runs cleanly against ROCm 10.4 libs inside `local-llm-runner-maya:latest` with all `#2126`/`#2120` env vars verified in binary. Live DS4 container (`6ffa78dd`) and router (`:3200/v1/models`) remained up and healthy without interruption.
- Rollback: `docker tag local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata local-llm-runner-maya:latest`, restore `ubt26:/home/cass/git/local_llm/runner/maya.bak-20261223-pre-nc`, and revert `runner/maya/Dockerfile`, `runner/maya/maya-runner.py`, and `runner/maya/patches/0034..0035-*.patch`.
- Commit: uncommitted (pending).

### 2026-12-23 `maya-dsv41-1214-heabsy`: port Strata `dsv41` Split-KV (`0032`) & learned starts (`0033`), A/B verify (`6ffa78dd`)

- What: ported two opt-in Strata `dsv41` patches onto `v1.2.35` + `0013–0031` (`runner/maya/patches/0032-ds4-attn-split-hip.patch` and `0033-ds4-learned-starts.patch`), synced `runner/maya/` to `ubt26` (backup: `/home/cass/git/local_llm/runner/maya.bak-20261223-pre-strata`), built `local-llm-runner-maya:v1.2.35-rocm104-ds4prs-strata` (`6ffa78dd`, tagged `:latest`), ran `ds4_marks_test` inside the container (`ok`), backed up `ubt26:~/.local/share/local_llm/profiles.json` (`profiles.json.bak-20261223-pre-strata`), A/B tested `MAYA_DS4_ATTN_SPLIT=1` + `MAYA_DS4_LEARN_STARTS=1`, then left `MAYA_DS4_ATTN_SPLIT` OFF and enabled `MAYA_DS4_LEARN_STARTS=1` live in `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json`.
- Why: evaluate Strata's portable Split-KV decode attention (`ds4_attn_split.cuh`) and coding-agent learned starts (`#5877`) on `4× RX 7900 XT --tp 4`.
- Effect: `RestartCount=0`, `:8088/v1/models` and `:3200/v1/models` healthy (`context_length: 524288`, VRAM `89/94/94/94%`).
  - `MAYA_DS4_ATTN_SPLIT=1` **regressed** on `4× RX 7900 XT --tp 4`: short coding decode `63.50 -> 56.90 tok/s` (`-10.4%`) and 18K-context decode `55.00 -> 41.90 tok/s` (`-23.8%`) because it bypasses `DS4_FIN_FOLD` (extra `Finish` + `attn_merge` launches + FP32 partial roundtrip × 40 layers) and shares decoded FP4 rows across only `G=2` heads instead of all 16 via `unpack_sel_kernel` in L2. Left OFF in live profiles (`0032` remains opt-in in image).
  - `MAYA_DS4_LEARN_STARTS=1` **verified end-to-end**: across 3 fresh sessions sharing a 1.2K system prompt + 5.2K user preamble + 2.9K unique task (`learn_s1` cold `9,412` tok in `20.03 s` -> `learn_s2` `8,145` tok in `13.99 s`, logged `keeping a start at 6471` in `0.02 s` / `0.02 GB` -> `learn_s3` reused `6,471` tok, read `2,941` tok in `6.47 s`, **`-63.9%` prompt tokens / `-53.8%` TTFT**).
- Rollback: `docker tag local-llm-runner-maya:v1.2.35-rocm104-ds4prs local-llm-runner-maya:latest`, restore `ubt26:~/.local/share/local_llm/profiles.json.bak-20261223-pre-strata`, revert `configs/profiles.json` + `runner/maya/patches/0032..0033-*.patch` + `runner/maya/Dockerfile`, and restart cluster `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-21 `maya-dsv41-1214-heabsy`: pull 8 open DS4 PRs (`0024`–`0031`) + opt-in speed env vars (`c6a306d2`)

- What: rebased and stacked 8 open `mw00/project-maya` PRs onto `v1.2.35` + `0013/0017/0022` in `runner/maya/patches/0024..0031-*.patch` (`#1999`, `#1877`, `#1974`, `#1764`, `#2014`, `#1975`, `#1932`, `#1962`), synced `runner/maya/` to `ubt26` (backup: `/home/cass/git/local_llm/runner/maya.bak-20261221-pre-ds4prs`), built `local-llm-runner-maya:v1.2.35-rocm104-ds4prs` (`c6a306d2`, tagged `:latest`), added `DS4_ENGRAM_INTERLEAVE=1`, `DS4_AR_BF16_PREFILL=1`, `DS4_AR_BF16_DECODE=1`, `MAYA_IQ_MV_REG_HIP=1`, and `DS4_DSPARK_CHAIN=1` to `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261221-pre-ds4prs`), and restarted cluster `0663b08f`.
- Why: pull in DS4 decode/prefill/NUMA speedups (MXFP4 dequant hoist + `ffn_q8` reuse, `float4` `mx_combine`, DSpark sampled parallel launch + 2-block chaining + coarse top-k sampler, BF16 TP-4 AR wire + HIP Q8_0 register GEMV, 2-socket Engram NUMA interleaving) plus ROCm pinned staging and uneven-TP/YOCO-THP fixes.
- Effect: `RestartCount=0`, `:8088/v1/models` and `:3200/v1/models` healthy (`context_length: 524288`, `1956 / 1014 / 1014 / 1014 MiB` free VRAM). Engram interleaved 50/50 across both NUMA nodes (`27.59 GB × 2` rebalanced). Matched A/B (`seed=42`, `temp=1.0`, `top_p=1.0`, 2 warmup prompts) vs stock `v1.2.35` (`c190dc45`): coding decode (3×256 tok) `69.60 / 64.90 / 53.70` (mean `62.73`) -> **`71.40 / 68.10 / 67.90`** (mean **`69.13 tok/s`**, **`+10.2%`**); uncached prefill ~12K `1,040.0 -> 1,109.2 tok/s` (**`+6.7%`**), ~30K `1,533.1 -> 1,533.7 tok/s` (flat), ~43K `1,735.4 -> 1,759.0 tok/s` (**`+1.4%`**). `MAYA_DS4_AR_P2P_HIP` (Broadwell P2P is 0.96 GB/s) and `DS4_PREFILL_CPU_MAX` left off.
- Rollback: `docker tag local-llm-runner-maya:v1.2.35-rocm104 local-llm-runner-maya:latest`, restore `ubt26:~/.local/share/local_llm/profiles.json.bak-20261221-pre-ds4prs`, revert `configs/profiles.json` + `runner/maya/patches/0024..0031-*.patch`, and restart cluster `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-21 Backups retargeted to ZFS mirror `/spinner`

- What: pointed all scheduled backups on `ubt26` to `/spinner`:
  - `scripts/backup-full.sh` and `scripts/local-llm-backup.service` (plus live `/home/cass/git/local_llm/scripts/backup-full.sh` and `/etc/systemd/system/local-llm-backup.service`, backups `*.bak-20261221-pre-spinner`): `BACKUP_DEST=/spinner/local_llm-backups`, `RequiresMountsFor=/spinner`.
  - `/etc/systemd/system/actualpal-backup.service` and `/home/cass/actualpal-fetch-backup.sh` (backups `*.bak-20261221-pre-spinner`): `DEST=/spinner/actualpal-backups`, `RequiresMountsFor=/spinner`.
  - `cass` user crontab (backup `/home/cass/.crontab.bak-20261221-pre-spinner`): `DEST=/spinner/actualpal-backups`.
- Why: land all automated backups on the new 450 GB mirrored ZFS pool `/spinner` (`lz4` compression, disk redundancy).
- Effect: `systemctl daemon-reload` succeeded; `local-llm-backup.timer` (next `03:37`), `actualpal-backup.timer` (next `03:27`), and `cass` crontab (`02:00`) all target `/spinner/*`. Historical archives in `/mnt/backup/local_llm-backups` (44 GB) and `/mnt/spare/actualpal-backups` (1.1 MB) left intact.
- Rollback: restore `*.bak-20261221-pre-spinner` on `ubt26`, `crontab ~/.crontab.bak-20261221-pre-spinner`, `sudo systemctl daemon-reload`, and revert `scripts/backup-full.sh` + `scripts/local-llm-backup.service`.
- Commit: uncommitted (pending).

### 2026-12-21 Host kernel upgrade: `7.2.13-ubt26 -> 7.4.0-ubt26` (clean upstream `v7.4`) + OpenZFS kmod `2.4.99-1`

- What: verified upstream Linux `v7.4` (`87b69755cfd3`) already includes `svm-fix.patch` (`drm/amdkfd` SVM split alignment fix, `a60ea1580712`); intentionally omitted `0001-p2pdma-broadwell-ep.patch` (`0x6f01`/`0x6f04`). Built clean `7.4.0-ubt26` (`7.4.0-ubt26.1`) in `/mnt/scratch/kernel-7.4/linux-7.4` from `/boot/config-7.2.13-ubt26` (`olddefconfig`), installed `linux-image-7.4.0-ubt26` + `linux-headers-7.4.0-ubt26`, built and installed signed OpenZFS `spl.ko` + `zfs.ko` from `openzfs/zfs` `master` (`879cb38`, with PR `#19507` Linux 7.4 compat and `META` `Linux-Maximum: 7.4`), regenerated `/boot/initrd.img-7.4.0-ubt26`, smoke-tested boot + `spl.ko`/`zfs.ko` load in QEMU (`2.9 s`, zero errors), backed up `/boot/grub/grubenv` (`/boot/grub/grubenv.bak-20261221-pre-74`), booted via one-shot `grub-reboot`, and persisted `7.4.0-ubt26` as GRUB `saved_entry`.
- Why: move to upstream Linux `7.4` final with ZFS kernel support enabled (`zfs` was unavailable on `7.2.13-ubt26`).
- Effect: `ubt26` booted cleanly on `7.4.0-ubt26 #ubt26.1` with zero kernel errors in `dmesg`; `zfs-kmod-2.4.99-1` + `spl` loaded automatically (`zfs-load-module.service` active). Wiped old `Spinner500g` + nested `Data` pools and created fresh mirror pool `spinner` (`scsi-350014ee0034f68b3` + `scsi-350014ee003514047`, `ashift=12`, `lz4`, `atime=off`, `xattr=sa`, `450G` avail) mounted at `/spinner` with `cachefile=/etc/zfs/zpool.cache`. `gpu-fan-floor.timer`, `gpu-power-cap.service`, `cpu-governor.service` (`performance`), `99-local-llm-rocm.conf` sysctls (`kernel.numa_balancing=0`, `vm.compaction_proactiveness=0`), and cluster `0663b08f` (`maya-dsv41-1214-heabsy`, `Restarts=0`, `:8088` ready, `:3200/v1/models` healthy, `2214 / 1272 / 1272 / 1272 MiB` free VRAM) all came up cleanly.
- Rollback: `sudo cp -a /boot/grub/grubenv.bak-20261221-pre-74 /boot/grub/grubenv` (or `sudo grub-set-default 'gnulinux-advanced-df43f2ae-01ef-40d2-a8fe-98a9f104a619>gnulinux-7.2.13-ubt26-advanced-df43f2ae-01ef-40d2-a8fe-98a9f104a619'`) and reboot.
- Commit: uncommitted (pending).

### 2026-12-18 `maya-dsv41-1214-heabsy`: `top_p 0.95 -> 1.0` and `shared.max_tokens 32768 -> 262144`

- What: updated `top_p` (`0.95 -> 1.0`) and `maya_server.shared.max_tokens` (`32768 -> 262144`) in `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261218-opencode`) and restarted cluster `0663b08f`.
- Why: align server defaults with DeepSeek-V4.1-Flash-1214 official sampling (`top_p=1.0`, `temperature=1.0`) and 256K output token ceiling for clients that omit `max_tokens`.
- Effect: `RestartCount=0`, `:8088/v1/models` and `:3200/v1/models` healthy; verified with live tool-call and reasoning probe.
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261218-opencode`, revert `configs/profiles.json`, and restart cluster `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-21 `maya-dsv41-1214-heabsy`: upgrade Maya `v1.2.30 -> v1.2.35` (`c190dc45`)

- What: `runner/maya/Dockerfile` `MAYA_REF` updated to `v1.2.35` (`48e7fc22`), dropped `0023-ds4-tp-indexer.patch` (superseded by upstream `DS4_INDEX_SHARD` in `v1.2.34`, default ON), rebased `0013` (`0017` and `0022` clean), started `local-llm-runner-maya:v1.2.35-rocm104` (`c190dc45`, `:latest`) on cluster `0663b08f`. Rebased PR `#1831` (`pr/ds4-flow-copy-parts-tp`) onto `upstream/main` (`51748ca0`) with `tools/intel_src_pass.py` reconciled (all 5 CI checks green).
- Why: track upstream `v1.2.35` (including `DS4_INDEX_SHARD` and `#1970` per-device indexer scratch sizing).
- Effect: `RestartCount=0`, `:8088/v1/models` healthy (`context_length: 524288`). Cold coding smoke returned clean Python (`49` tok at `56.77 tok/s`); ~22.4K uncached prefill ran `22,442` tokens in `19,330 ms` (**`1,161.0 tok/s`**, reply `'OK'`, `1.7 / 0.8 / 0.8 / 0.8 GB` free).
- Rollback: `docker tag local-llm-runner-maya:v1.2.30-rocm104 local-llm-runner-maya:latest` and restart cluster `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-19 `maya-dsv41-1214-heabsy`: upgrade Maya `v1.2.28 -> v1.2.30` (`586be2c5`)

- What: updated `runner/maya/Dockerfile` `MAYA_REF` to `v1.2.30` (`7faecada4bf671c8ca103f5b5733cbdd631b56d1`), built `local-llm-runner-maya:v1.2.30-rocm104` (`586be2c5`, all 4 patches `0013`/`0017`/`0022`/`0023` applied cleanly), tagged `:latest`, and restarted cluster `0663b08f`.
- Why: track upstream `v1.2.30` and keep PR #1831 rebased onto latest.
- Effect: `RestartCount=0`, `:8088/v1/models` healthy (`context_length: 524288`). Cold coding smoke returned clean Python (`49` tok at `50.86 tok/s`); ~22.4K uncached prefill ran `22,442` tokens in `17,191 ms` (**`1,305.5 tok/s`**, reply `'OK'`, `1.7 / 0.8 / 0.8 / 0.8 GB` free).
- Rollback: `docker tag local-llm-runner-maya:v1.2.28-rocm104 local-llm-runner-maya:latest`, revert `runner/maya/Dockerfile`, and restart cluster `0663b08f`.
- Commit: this commit.

### 2026-12-18 `maya-dsv41-1214-heabsy`: upgrade Maya `v1.2.21 -> v1.2.28` (`c7e1fac3`)

- What: updated `runner/maya/Dockerfile` `MAYA_REF` to `v1.2.28` (`63f431a8664a8fedef13a0ab019d4e4aaea67c7f`), rebased `0013-ds4-lane-read-ahead.patch` (`0017`, `0022`, `0023` applied cleanly), built `local-llm-runner-maya:v1.2.28-rocm104` (`c7e1fac3`), tagged `:latest`, and restarted cluster `0663b08f`.
- Why: pick up Maya `v1.2.28` fixes (including `#1803` exact-path fallback) and verify no `gfx1100` NaN regression (`#1851` is `IQ1_S`/HSA `1.21`).
- Effect: `RestartCount=0`, `:8088/v1/models` healthy (`context_length: 524288`). Cold coding smoke prompt returned clean Python (`49` tok at `46.84 tok/s`); ~22.4K uncached prefill ran `22,442` tokens in `17,192 ms` (**`1,305.4 tok/s`**, reply `'OK'`, `1.6 / 0.8 / 0.8 / 0.8 GB` free).
- Rollback: `docker tag local-llm-runner-maya:v1.2.21-rocm104-tpidx local-llm-runner-maya:latest`, revert `runner/maya/Dockerfile` and `runner/maya/patches/0013-ds4-lane-read-ahead.patch`, and restart cluster `0663b08f`.
- Commit: this commit.

### 2026-12-18 `maya-dsv41-1214-heabsy`: `--prefill-chunk 16384 -> 24576`

- What: A/B tested `--prefill-chunk 24576` and `32768` vs. `16384`; set `--prefill-chunk 24576` in `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261218-chunk`) and restarted cluster `0663b08f`.
- Why: reduce two-chunk streaming overhead on 17K–24K uncached prompts without hurting 32K+ throughput or VRAM headroom.
- Effect: `RestartCount=0`, `:8088/v1/models` healthy (`1.7 / 0.8 / 0.8 / 0.8 GB` free after run). At ~22.4K uncached: `1,160.2 tok/s` (`16384`, 2 chunks) -> **`1,349.9 tok/s`** (`24576`, 1 chunk, **+16.4%**, reply `'OK'`); at ~32.2K: **`1,926.3 tok/s`** (tied with `16384`'s `1,926.6 tok/s`, whereas `32768` regressed to `975.5 tok/s`).
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261218-chunk`, revert `configs/profiles.json`, and restart cluster `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-18 `maya-dsv41-1214-heabsy`: enable `MAYA_DS4_ARENA_THP=1`

- What: added `"MAYA_DS4_ARENA_THP": "1"` to `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261218-thp`) and restarted cluster `0663b08f`.
- Why: use 2 MB transparent huge pages for the `241.2 GB` pinned CPU-expert copy arena.
- Effect: `RestartCount=0`, `:8088/v1/models` healthy. `242.0 GB` pin time dropped `24.3 s -> 5.7 s` (**4.3× faster**) and RAM copy `130.0 s -> 106.6 s`. Prefill throughput stayed flat (`1,089.0 tok/s` at 9.1K, `1,926.6 tok/s` at 32.2K, reply `'OK'`).
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261218-thp`, revert `configs/profiles.json`, and restart cluster `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-18 `maya-dsv41-1214-heabsy`: TP token-sharded prefill indexer (`0023`)

- What: added `runner/maya/patches/0023-ds4-tp-indexer.patch` (adds `IxGather` host-mapped buffer + barrier on `Group` to shard `i_wq_b`, `index_score`, `cand_blocks`, and `topk` across TP ranks in `src/ds4/ds4_model.cu` when `DS4_INDEX_TP` is unset/1), rebuilt `local-llm-runner-maya:v1.2.21-rocm104-tpidx` (`fbdeccaa`) -> `:latest`, and restarted cluster `0663b08f`.
- Why: all 4 TP ranks redundantly computed `index_score` + `topk` over every token in the slab.
- Effect: `RestartCount=0`, `:8088/v1/models` healthy. Matched `temp=0`, `max_tokens=16` uncached 32.2K prompt: `32,243` tokens in `17,135 ms` (`1,881.7 tok/s`) -> `32,242` tokens in `16,667 ms` (**`1,934.5 tok/s`**, **+2.8%**, reply `'OK'`); 9.1K prompt: `9,142` tokens in `8,323 ms` (`1,098.4 tok/s`, reply `'OK'`).
- Rollback: `docker tag local-llm-runner-maya:v1.2.21-rocm104-flowdma local-llm-runner-maya:latest`, revert `runner/maya/Dockerfile` and `runner/maya/patches/0023-ds4-tp-indexer.patch`, and restart cluster `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-18 `maya-dsv41-1214-heabsy`: TP-aware in-place DMA (`0022` + `DS4_FLOW_COPY_DMA=1`)

- What: added `runner/maya/patches/0022-ds4-flow-copy-parts-tp.patch` (extends `flow_copy_parts`, `flow_push`, and `pm_in_place` in `src/ds4/ds4_model.cu` to support `l.nm > 1` `MXFP4` layers when `NH > 1`, DMAing each TP member's `gate`/`up` row slices and 2D-sliced `down` columns directly from pinned `ram_part`), rebuilt `local-llm-runner-maya:v1.2.21-rocm104-flowdma` (`3d03f592`) -> `:latest`, added `"DS4_FLOW_COPY_DMA": "1"` to `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261218-flowdma`), and restarted cluster `0663b08f`.
- Why: on `ubt26` (`NH=2` NUMA + `TP=4`), `flow_push` only supported in-place DMA for `NH == 1` or `l.nm == 1`, falling back to CPU `memcpy` staging (~`2.7 GB/s` per GPU) plus 4× redundant `down` DMA.
- Effect: `RestartCount=0`, `:8088/v1/models` healthy (`context_length: 524288`). Matched `temp=0`, `max_tokens=16` uncached 9.1K prompt: `9,140` tokens in `16,299 ms` (**`560.8 tok/s`**, wall `16.53 s`) -> `9,141` tokens in `8,281 ms` (**`1,103.8 tok/s`**, wall `8.83 s`, **+96.8%**, reply `'OK'`). Uncached 32.2K prompt: `32,243` tokens in `17,135 ms` (**`1,881.7 tok/s`**, wall `17.47 s`, reply `'OK'`).
- Rollback: `docker tag local-llm-runner-maya:v1.2.21-rocm104 local-llm-runner-maya:latest`, restore `~/.local/share/local_llm/profiles.json.bak-20261218-flowdma`, revert `configs/profiles.json`, `runner/maya/Dockerfile`, and `runner/maya/patches/0022-ds4-flow-copy-parts-tp.patch`, and restart cluster `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-17 `maya-dsv41-1214-heabsy`: enable `MAYA_DS4_PROMPT_FAST=1` and `MAYA_DS4_X_EARLY=1`

- What: added `MAYA_DS4_PROMPT_FAST=1` and `MAYA_DS4_X_EARLY=1` to `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261217-pfast`), and restarted cluster `0663b08f`.
- Why: user requested testing `v1.2.21` RDNA 3 prompt-fast and `X_EARLY` decode knobs.
- Effect: `RestartCount=0`, `:8088/v1/models` healthy. On a `3,468`-token uncached prompt (`temp=0`, `max_tokens=16`): wall time improved `18.93 s -> 17.89 s` (`199.8 tok/s` prefill, reply `'OK'`, **+5.8%**). Short decode (`256` tokens) ran `59.65 tok/s` at `80.8%` cache hit (vs `62.75 tok/s` at `75.4%` before).
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261217-pfast`, revert `configs/profiles.json`, and restart cluster `0663b08f`.
- Commit: this commit.

### 2026-12-17 Maya `v1.2.21` (`e625ac9a`) + ROCm `10.4.0a20261217` (`95ad45de05cf`), `MAYA_DS4_HC_MSN=0`, CPU governor `performance`

- What: updated `runner/maya/Dockerfile` to `MAYA_REF=e625ac9a3438a1bc647d616028f574f738eb926e` (`v1.2.21`, AMD RDNA 3 `maya-ds4` speed release) and `ROCM_TARBALL=https://nightly.repo.amd.com/rocm/core/tarball/therock-dist-linux-gfx110X-all-10.4.0a20261217.tar.gz` (hipBLASLt `1.5.1`). Both `0013` and `0017` applied cleanly. Built `local-llm-runner-maya:v1.2.21-rocm104` (`95ad45de05cf`, 2.66 GB), tagged `before-v1.2.21-20261217` (`44ff1ea602c0`), retagged `:v1.2.21` and `:latest`. Initial start failed `hc_msn_check` (`CUDA0 HC msn check (1 rows) FAILED: the mixes differs (layer 0 attention, inputs random, byte 4)`) because `v1.2.21` enables `DS4_HC_MSN=1` by default on HIP when `MAYA_DS4_HC_FUSE=2`. Added `"MAYA_DS4_HC_MSN": "0"` to DS4 profiles in `configs/profiles.json` and `ubt26:~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261217-hcmsn`) and restarted cluster `0663b08f`. Also added `scripts/cpu-governor` + `scripts/cpu-governor.service` and enabled `cpu-governor.service` on `ubt26` (`/usr/local/bin/cpu-governor`, `/etc/systemd/system/cpu-governor.service`) to set `performance` governor on boot.
- Why: user requested Maya `v1.2.21`, newer ROCm tarball (`10.4.0a20261217`), and CPU governor A/B.
- Effect: `RestartCount=0`, `2885 / 2916 / 2916 / 2916` experts in VRAM (`1874 / 962 / 962 / 962 MiB` free), 12,766 CPU experts in 2-socket RAM (`240.0 GB`), `:8088/v1/models` and `:3200/v1/models` healthy (`context_length: 524288`, `["text", "image"]`). On the deterministic `temperature=0`, `max_tokens=256` short code prompt: `v1.2.17` warm `65.90 tok/s` (`82.8%` hit); `v1.2.21-rocm104` warmed from `61.77 tok/s` (`78.9%` hit) -> `75.43 tok/s` (`85.5%` hit) -> matched warm `schedutil` **108.35 tok/s** (`94.0%` hit, `2.43s`) vs `performance` **117.27 tok/s** (`94.8%` hit, `2.23s`, **+8.2%**).
- Rollback: `docker tag local-llm-runner-maya:before-v1.2.21-20261217 local-llm-runner-maya:latest`, restore `~/.local/share/local_llm/profiles.json.bak-20261217-hcmsn`, revert `configs/profiles.json` and `runner/maya/Dockerfile`, restart cluster `0663b08f`; for governor: `sudo systemctl disable --now cpu-governor.service && sudo rm -f /etc/systemd/system/cpu-governor.service /usr/local/bin/cpu-governor && echo schedutil | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor`.
- Commit: this commit.

### 2026-12-15 All 4 GPUs (`05/08/a3/a6`): undervolt (`-75 mV` ASRock, `-50 mV` others; no clock cap)

- What: added `UV_MV=-50` for `05/a3/a6` and `ASROCK_UV_MV=-75` for ASRock (`0x1849`, `08:00.0`) (`echo "vo <mV>" > pp_od_clk_voltage && echo c > pp_od_clk_voltage`) in `scripts/gpu-fan-floor` and `ubt26:/usr/local/bin/gpu-fan-floor` (backup: `/usr/local/bin/gpu-fan-floor.bak-20261215-pre-uv`), then ran `gpu-fan-floor.service`. Clocks untouched on all cards.
- Why: reduce die heat across the whole 4-card rack (especially the ASRock `08:00.0` 33 °C edge-to-junction hotspot delta, pending PTM7950 repaste) without capping boost clocks.
- Effect: `gpu-fan-floor.service` succeeded (`retries=0`), `08:00.0` reads `OD_VDDGFX_OFFSET: -75mV`, `05/a3/a6` read `-50mV`, `:8088/v1/models` healthy.
- Rollback: write `vo 0` + `c` to `/sys/bus/pci/devices/*/pp_od_clk_voltage`, restore `/usr/local/bin/gpu-fan-floor.bak-20261215-pre-uv`, and revert `scripts/gpu-fan-floor`.
- Commit: uncommitted (pending).

### 2026-12-15 GPU fans (`scripts/gpu-fan-floor`): aggressive max-RPM cooling (`target 50 C`, `min_pwm 60`, `zero_rpm 0`)

- What: updated `scripts/gpu-fan-floor` and `ubt26:/usr/local/bin/gpu-fan-floor` (backup: `/usr/local/bin/gpu-fan-floor.bak-20261215-asrock`) from quiet mode (`target 85 C`, `min_pwm 35`, `zero_rpm 1`, `acoustic_target 2000`, stock `acoustic_limit 2300`) to aggressive cooling (`target 50 C`, `min_pwm 60`, `zero_rpm 0`, curve `60/75/90/100/100%` hitting 100% by 65 C, and `acoustic_target`/`acoustic_limit` dynamically set to each card's max `OD_RANGE` — `3000` RPM on `05/08/a3`, `3600` RPM on `a6`), then ran `gpu-fan-floor.service`.
- Why: ASRock (`0000:08:00.0`) hit 97–100 °C junction at 203 W while capped at ~2200 RPM (`acoustic_limit=2300`, `target=85 C`), and an intermediate `target 65 C` still let the SMU PID back off to `1842 RPM` (92 °C junction) because edge temp sat at 60 °C; server is now in a separate room so acoustics are no longer a constraint.
- Effect: `gpu-fan-floor.service` succeeded (`retries=0` on all 4 cards). All 4 cards immediately ramped to `2234–2568 rpm` (`pwm 173–178`) and dropped to **69–77 °C junction** (ASRock `08:00.0` at **77 °C**, down from 97–100 °C).
- Rollback: `sudo cp -a /usr/local/bin/gpu-fan-floor.bak-20261215-asrock /usr/local/bin/gpu-fan-floor && sudo systemctl start gpu-fan-floor.service` and revert `scripts/gpu-fan-floor`.
- Commit: uncommitted (pending).

### 2026-12-15 `maya-dsv41-1214-heabsy`: `--reserve-mib 512 -> 1024` + `MAYA_DS4_DRAFT_DEV=1,2,3`

- What: updated `maya-dsv41-1214-heabsy` `default` in `configs/profiles.json` and `ubt26` `~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261215-dsv41-reserve`) to `--reserve-mib 1024` and `MAYA_DS4_DRAFT_DEV=1,2,3`, then restarted cluster `0663b08f`.
- Why: with `--reserve-mib 512` and `MAYA_DS4_DRAFT_DEV=0,1,2`, `rocm-smi` showed only `36 / 57 / 57 MiB` free on GPUs 0–2 while GPU 3 had `1,105 MiB` free — risking deep-context scratch `hipMalloc` OOM.
- Effect: `Restarts=0`, balanced VRAM across all 4 cards (`CUDA0–3` free: `1998 / 1086 / 1086 / 1086 MiB` in `maya-ds4`, `1204 / 291 / 291 / 291 MiB` in `rocm-smi`), `2855 / 2886 / 2886 / 2886` experts in VRAM, all 12,796 CPU-lane experts in 2-socket RAM (`240.6 GB`), all 4 GPUs at `13.3–13.5 GB/s` Gen3 x16 links. Handled a live 117,408-token prompt at **~985 tok/s** with zero OOM.
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261215-dsv41-reserve`, revert `configs/profiles.json`, and restart cluster `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-15 Maya `v1.2.17` (`44ff1ea602c0`) + `maya-dsv41-1214-heabsy` (`MXFP4` + `IQ4_NL` Engram + DSpark + vision) live on 4 cards

- What: upgraded `runner/maya/Dockerfile` to Maya `v1.2.17` (`32ff1101`), rebased `0013-ds4-lane-read-ahead.patch`, kept `0017-glm-row-halves-hip.patch`, dropped upstreamed `0018`–`0021`, tagged rollback `before-v1.2.17-20261215` (`a5342270`), and built `local-llm-runner-maya:v1.2.17` (`44ff1ea602c0`) -> `:latest` on `ubt26`. Downloaded `heabsy/DeepSeek-V4.1-Flash-1214-Uncensored-GGUF` `MXFP4` shards 1–7 (297.8 GB) + `dspark-DeepSeek-V4.1-Flash-1214-BF16.gguf` (8.5 GB), `unsloth/DeepSeek-V4.1-Flash-1214-GGUF` `engram-IQ4_NL` (110.6 GB), and `peasantsmith/DeepSeek-V4.1-Flash-1214-Maya-GGUF` `vision/` (970.5 MB) into `/mnt/models/heabsy-dsv41-1214/`. Packed DSpark via `drafter_from_gguf.py` (0 extra bytes) and model via `pack_gguf.py --without ...-00008-of-00008.gguf --engram ...-engram-IQ4_NL.gguf --drafter ... --vision ...` into `/mnt/models/heabsy-dsv41-1214/MXFP4/maya-ds4` (48,792 tensors). Added `maya-dsv41-1214-heabsy` (`default` 4-card) to `configs/profiles.json`, `configs/accepted/maya-dsv41-1214-heabsy.json`, and `ubt26` `~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261215-dsv41-1214-heabsy`) + `runs/accepted/`. Started on cluster `0663b08f`.
- Why: user requested DeepSeek-V4.1-Flash-1214 Uncensored (`heabsy`) and latest Maya (`v1.2.17`). `maya-ds4` only reads `Q6_K`/`Q5_K`/`IQ4_NL`/`MXFP8` Engram tables (not `Q8_0`/`Q4_K`), so `--without` + `unsloth` `engram-IQ4_NL` gives native MXFP4 experts + Q8_0 dense + 4-bit Engram (KL ~0.00062 vs FP8) while fitting on `/mnt/models` (29 GB free).
- Effect: `Restarts=0`, loaded in 2m18s, 4× RX 7900 XT TP4 (`CUDA0–3` free: `450 / 586 / 586 / 1634 MiB`), `2999 / 2999 / 2999 / 2968` experts in VRAM (**82.0%** cache hit), all 12,683 CPU-lane experts copied into 2-socket NUMA RAM (`238.4 GB`, 44 threads). `:8088/v1/models` and `:3200/v1/models` report `524288` ctx and `["text", "image"]`. Cold code completion hit **69.6 tok/s** (256 tok in 3.68 s; DSpark kept **174/199 = 87.4%** drafts, overall 198/244 = 81.1%).
- Rollback: `docker tag local-llm-runner-maya:before-v1.2.17-20261215 local-llm-runner-maya:latest`, restore `~/.local/share/local_llm/profiles.json.bak-20261215-dsv41-1214-heabsy`, remove `runs/accepted/maya-dsv41-1214-heabsy.json`, and `POST /api/clusters/0663b08f/start {"family":"maya-hy4-flash-maya-l","profile":"default"}`.
- Commit: uncommitted (pending).

### 2026-12-15 Replacement motherboard live: 4× Gen3 x16 GPUs, cluster `0663b08f` back to `default` (4-card)

- What: replaced motherboard on `ubt26` (booted UEFI, kernel `7.2.13-ubt26`). Backed up `~/.local/share/local_llm/runs/clusters/0663b08f.json` (`0663b08f.json.bak-20261215-4card`) and updated `gpu_pci_ids` from 3 cards (`07:00.0`, `a3:00.0`, `a6:00.0`) to all 4 cards (`0000:05:00.0`, `0000:08:00.0`, `0000:a3:00.0`, `0000:a6:00.0`). Started `maya-hy4-flash-maya-l` with profile `default` (`maya_gpus: [0, 1, 2, 3]`) via `POST /api/clusters/0663b08f/start`.
- Why: restore full 4-GPU operation with symmetric Gen3 x16 links (2 per socket) after the old board's Slot1 failure.
- Effect: all 4 RX 7900 XTs train at full PCIe Gen3 x16 (`8.0 GT/s x16`; symmetric streaming `132 / 131 / 134 / 134 us/MB`), power caps applied cleanly (`05/a3` 253 W, `08/a6` 238 W). `maya-hy4-flash-maya-l` loaded in 61.8 s (+69 s one-time 4-GPU prompt-route calibration), `Restarts=0`, 78.1 GB VRAM (`CUDA0–3` free: `330 / 1632 / 1328 / 1328 MiB`), `12,997/20,992` (**62%**) routed experts in VRAM (up from 42% on 3 cards). `:8088/v1/models` and `:3200/v1/models` report `524288` ctx and `["text", "image"]`. Cold code completion hit **37.0 tok/s** (235 tok in 6.35 s, up from 30.6 tok/s on 3 cards).
- Rollback: restore `~/.local/share/local_llm/runs/clusters/0663b08f.json.bak-20261215-4card` and `POST /api/clusters/0663b08f/start {"family":"maya-hy4-flash-maya-l","profile":"3card"}`.
- Commit: uncommitted (pending).

### 2026-12-14 Hy4-Flash Maya-L (`IQ4_XS` + `MTP-Q3_K` + vision) live on `3card` (4-card `default` ready)

- What: downloaded `peasantsmith/Hy4-Flash-Maya-GGUF` `Maya-L` (`IQ4_XS` shards 1 & 2, `mmproj-Hy4-Flash-Maya-L.gguf`, `Hy4-Flash-Maya-L-drafter.dfly2` pinned to `9d73294d`, plus `mtp/Hy4-Flash-mtp-Q3_K.gguf_file`, all 5 SHA256-verified) into `/mnt/models/hy4-flash-maya-l/` on `ubt26` and packed with `tools/hy4/pack_gguf.py` into `/mnt/models/hy4-flash-maya-l/maya-hy4` (1,944 tensors, 42 layers + 1 MTP + DFly2 + 4 Engram + vision). Added family `maya-hy4-flash-maya-l` (`3card` + 4-card `default`) to `configs/profiles.json`, `configs/accepted/maya-hy4-flash-maya-l.json`, and `ubt26` `~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261214-hy4-maya-l`) + `runs/accepted/maya-hy4-flash-maya-l.json`. Switched cluster `0663b08f` from `maya-dsv41-q4xl-huihui` `3card` to `maya-hy4-flash-maya-l` `3card`.
- Why: user wanted Hy4-Flash `Maya-L` set up on 3 cards now, with a 4-card `default` profile ready for when the motherboard is replaced. `--dfly2` auto-disables on a multi-GPU layer split (requires layers 25–41 + head on one GPU, giving 16.6 tok/s undrafted), so switched to `--mtp` (`Hy4-Flash-mtp-Q3_K.gguf`, 1.69 GB) which works across the 3-GPU split.
- Effect: `Restarts=0`, loaded in 12.3 s (total start 1m12s), 58.8 GB VRAM across 3 GPUs (`CUDA0/1/2` free: `308 / 670 / 2096 MiB`), 8,856/20,992 (42%) routed experts in VRAM (44 CPU threads for misses, `HY4_HOT` active), `:8088/v1/models` and `:3200/v1/models` report `524288` ctx and `["text", "image"]`. Cold code completion hit **30.6 tok/s** (218 tok in 7.1 s; MTP kept **161/183 = 88.0%** drafts).
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261214-hy4-maya-l`, remove `runs/accepted/maya-hy4-flash-maya-l.json`, and `POST /api/clusters/0663b08f/start {"family":"maya-dsv41-q4xl-huihui","profile":"3card"}`.
- Commit: uncommitted (pending).

### 2026-12-11 DS4 `3card` profile: `--reserve-mib` 512 -> 1024 (fix light-sets 64 MB scratch OOM)

- What: bumped `--reserve-mib` from `512` to `1024` in `maya-dsv41-q4xl-huihui` profile `3card` (both repo
  `configs/profiles.json` and ubt26 `~/.local/share/local_llm/profiles.json`), then restarted cluster `0663b08f`
  (`local-llm-runner-cluster-7900s-maya-0663b08f`).
- Why: under deep-context prefills (136K+ prompt), `CUDA0` (`GPU[1]`) and `CUDA2` (`GPU[0]`) dropped to 26–41 MiB free
  VRAM, causing `ds4_iq.cu` `light_buf()`'s lazy 64 MB (+8 MB scales) scratch `hipMalloc` to fail on every layer
  (`ds4 iq: the light sets' scratch (64 MB) failed` / `ds4 gguf set_gate_up|set_down: out of memory`), stalling prefill.
- Effect: post-load free VRAM rose to `1256 / 2020 / 1144 MiB` (`CUDA0 / CUDA1 / CUDA2`; `1.1 / 1.9 / 1.0 GB` free after
  a test prompt) at a cost of 89 / 89 / 31 fewer VRAM-resident experts (`1429 / 1398 / 593`). `/v1/models` and a test
  `/v1/chat/completions` succeeded with zero OOM or light-sets errors.
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261211-ds4-reserve`, revert `configs/profiles.json`,
  and restart cluster `0663b08f`.
- Commit: uncommitted (pending).

### 2026-12-11 Retired low-bit DS4 families; deleted XS + ISTA weights

- What: removed `maya-dsv41-flash-xs`, `maya-dsv41-flash-xs-huihui`, `maya-dsv41-ista-iq2xxs`,
  `maya-dsv41-ista-huihui` (state `profiles.json` + `runs/accepted`, repo seeds). Deleted
  `/mnt/hfcache/maya/dsv41-ista/` and from `/mnt/hfcache/maya/dsv41/`: the Maya-XS IQ1_S shards, `Maya-XS/maya-ds4*`
  packs, `Maya-XS/wo_b-huihui-abl.bin`, `huihui-maya/`, the Engram IQ4_NL stub. ~255 GB freed.
- Kept: `dsv41/dspark/dspark.bin` and `dsv41/Maya-XS/wo_b-huihui-official.bin` -- the live Q4 pack's `tensors.txt`
  names both by absolute path.
- Why: Q4 huihui (`maya-dsv41-q4xl-huihui`) replaced the low-bit bake-off variants; one DS4 entry on the Models page.
- Effect: Models page lists 9 families. DS4 runner on `0663b08f` untouched.
- Rollback: families from `~/.local/share/local_llm/profiles.json.bak-20261211-ds4` and
  `runs/accepted.bak-20261211-ds4/`; weights need a re-download + repack (not reversible on disk).

### 2026-12-11 Models page: real on-disk status for Maya/Strata; dead families retired

- What: `routes/models.py` `_is_downloaded` now falls back to the host paths in the family profile's
  `maya_args`/`strata_args` (all must exist; `/opt/...` paths are in-image and skipped). mgmt mounts `/mnt/models`,
  `/mnt/hfcache` and `/mnt/spare/build/strata-data` read-only at their host paths. Retired families whose weights are
  gone: `maya-ml4-q4xl`, `maya-ml4-q2kxl`, `maya-hy4-flash-q4km`, `maya-glm53-xs`, `strata-atomicchat-ad427`,
  `strata-ista-iq3s` (state `profiles.json` + `runs/accepted`, repo seeds). Moved 10 empty HF cache stubs (only
  `refs/main`) to `~/scratch/hf-stubs-20261211`. ubt26 checkout drift stashed (`git stash list`: `drift-20261211`).
- Why: every Maya/Strata row showed "not downloaded": the accepted JSONs carry no path, and mgmt only mounted the HF cache.
- Effect: Models page lists 13 families, all downloaded. mgmt container recreated (UI deps upgraded in b24b69c,
  bundle rebuilt on host); DS4 runner on `0663b08f` untouched.
- Rollback: state backups `~/.local/share/local_llm/profiles.json.bak-20261211-models` and
  `runs/accepted.bak-20261211-models/`; `docker tag local-llm-mgmt:before-20261211-models local-llm-mgmt:latest` + `docker compose up -d --no-deps local-llm-mgmt`.

### 2026-12-03 AppArmor `who` profile: allow name-service lookups

- What: new `/etc/apparmor.d/local/who` = `include <abstractions/nameservice>`, profile reloaded
  (`apparmor_parser -r /etc/apparmor.d/who`).
- Why: `apparmor 5.0.2-0ubuntu1~26.04.1` ships an enforcing `who` profile without name-service access, so `who`
  (uutils) was denied `/etc/passwd` + `/etc/nsswitch.conf` (~96 kernel audit lines / 30 min from some poller).
- Effect: no `profile="who"` denials since the reload. `who` still lists no ssh sessions: 26.04 has no `/run/utmp` and
  logind records no TTY for them (`who -a` shows the boot record). Writes stay denied by the stock profile.
- Rollback: `sudo rm /etc/apparmor.d/local/who && sudo apparmor_parser -r /etc/apparmor.d/who`.
- Commit: this commit.

### 2026-12-03 Maya v1.1.93 (`4c85ea5b`) live with `maya-dsv41-q4xl-huihui` `3card`; cluster `0663b08f` remapped 05:00.0 -> 07:00.0

- What: host booted with the P3600 and the Sabrent both detected but with no PCIe link (`/mnt/models`, `/mnt/hfcache`, `/mnt/spare`
  unmounted, `maya-ik2-small` restart-looping on a missing tokenizer); a software retrain, a Gen1 target and a remove/rescan
  did not bring the links up, and a cold power-off did. Port 2 enumerating moved the Slot4 card from bus 05 to 07, so
  mgmt `/state/runs/clusters/0663b08f.json` `gpu_pci_ids` went 05:00.0 -> 07:00.0 (runtime-only: no repo seed; backup
  `0663b08f.json.bak-20261203`). Then `MAYA_REF` -> v1.1.93 in `runner/maya/Dockerfile`, `0018` rebased over upstream's
  Windows `IK2_SPLIT_EARLY` guards (#1320: HIP `return false` in `split_lane_ok` dropped as before, `pfx_reserve` takes
  `max(T_sup, Tm)` in both branches), built `:v1.1.93-ik2` with `scripts/build-runner.sh` from a clean copy
  (`~/scratch/build-v1193`, the ubt26 checkout has drifted), `latest` retagged, cluster `0663b08f` started on
  `maya-dsv41-q4xl-huihui` `3card`.
- Why: user asked for DS4 on the latest Maya. v1.1.92/93 hold no DS4 changes (GLM, Intel Arc, Windows and #1466 startup-500 fixes).
- Effect: `restarts=0`, VRAM 99/99/97%, `:8088` and router `:3200` healthy, two code prompts correct at 25.2 / 28.7 tok/s
  decode (v1.1.91 same profile minutes earlier: 'pong' check OK). Not benched against v1.1.91.
- Rollback: `docker tag local-llm-runner-maya:before-v1.1.93-20261203 local-llm-runner-maya:latest` + restart cluster
  `0663b08f`; revert this commit's `runner/maya` changes.
- Commit: this commit.

### 2026-12-02 Live `maya-ik2-small` set `IK2_SUP=4096` for 256K resident KV prefill

- What: added `"IK2_SUP": "4096"` to `maya-ik2-small` `default` in `configs/profiles.json` and remote `~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261202-sup2048`), and restarted cluster `0663b08f`.
- Why: with 256K resident FP8 KV (`4.55 GiB` on GPU 0), `W.T_sup` auto-sized to `2048` instead of `4096` (~`9.5 GiB` free fell just below the `9×` `10.35 GiB` heuristic), halving prefill pass size and dropping 94K prefill from `~384` to `~287 tok/s`.
- Effect: cluster `0663b08f` running cleanly with `IK2_SUP=4096` (`RestartCount=0`, `:8088` `loaded ctx=262144`, `modalities=['text', 'image', 'video']`, VRAM `19.78 / 19.93 / 19.92 GiB`, `:3200` `'OK'`).
- Rollback: `cp ~/.local/share/local_llm/profiles.json.bak-20261202-sup2048 ~/.local/share/local_llm/profiles.json` + restart cluster `0663b08f`.
- Commit: updated in same commit.

### 2026-12-02 Live `maya-ik2-small` switched back to `256K` (`262144`) resident KV (removed `--kv-streaming on`)

- What: updated `maya-ik2-small` `default` profile in `configs/profiles.json`, `configs/accepted/maya-ik2-small.json`, and remote `~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261202-512k`) from `--max-context 524288 --kv-streaming on` to `--max-context 262144` (resident FP8 KV in GPU 0 VRAM + `IK2_LEND`), and restarted cluster `0663b08f` on `v1.1.91-ik2` (`2fa75515`).
- Why: at 93K live context depth (`92,880` tokens, `92.1%` expert cache hit), `--kv-streaming on` streamed `7/8` full-attention visits (`~1.30 GiB/tok`) over GPU 0's PCIe Gen3 x16 link (`11.2 GB/s`), capping decode at `6.8 tok/s` (`~116 ms/tok` KV transfer overhead).
- Effect: cluster `0663b08f` verified healthy on `:8088` (`status: loaded`, `context_length: 262144`, `input_modalities: ["text", "image", "video"]`, `RestartCount=0`, VRAM `19.78 / 19.93 / 19.93 GiB`, `0 ms` KFD eviction delta) and `:3200` (`'OK'`).
- Rollback: `cp ~/.local/share/local_llm/profiles.json.bak-20261202-512k ~/.local/share/local_llm/profiles.json` + restart cluster `0663b08f`.
- Commit: updated in same commit.

### 2026-12-02 Maya v1.1.91 (`ecda34a8`) + rebased `0018`–`0021` live on `maya-ik2-small`

- What:
  - Bumped `MAYA_REF` in `runner/maya/Dockerfile` from `v1.1.89` (`c9f55601`) to `v1.1.91` (`ecda34a8`), bringing in upstream's AMD RDNA 3+ HIP kernels (`ik2_rdna_iq.inc`, `ik2_rdna_pf.inc`, `ik2_rdna_rg.inc`, `ik2_rdna_at.inc`, AMD Q8_0 drafter), confidence-based drafting (`IK2_DRAFT_CONF`), CPU-lane auto-tuning, and the `serve/frontend.py` thinking-off first-line streaming fix.
  - Rebased local patches `0018`–`0021` cleanly onto `v1.1.91` (`0013` and `0017` applied cleanly; `0019` wired ahead of upstream `rq_gu`/`rq_down` so `IK2_IQ_FAST=0` falls through to `ik2_rdna_iq.inc` for runtime A/B).
  - Tagged previous `:latest` (`7cad91f6`, `v1.1.89-ik2-vision`) as `before-v1.1.91-20261202`, built `local-llm-runner-maya:v1.1.91-ik2` (`2fa75515`, zstd export), promoted to `:latest`, and restarted cluster `0663b08f` via `local-llm-mgmt`.
- Why: pick up `v1.1.91`'s Inkling 2 AMD RDNA 3+ prefill/attention/drafting improvements and thinking-off streaming fix while keeping local 3-GPU HIP patches (`0018`–`0021`).
- Effect: cluster `0663b08f` running on `2fa75515` (`VERSION=1.1.91`, `RestartCount=0`, VRAM `19.83 / 19.95 / 19.96 GiB`, `0 ms` KFD eviction delta); `:8088/v1/models` reports `status: loaded`, `n_ctx: 524288`, `input_modalities: ["text", "image", "video"]`; `:3200` chat completion returned `'OK'`. Matched `IK2_HOT=0` CLI A/B (`--gen 64`, 25-token prompt) produced 100% bit-identical output tokens vs `v1.1.89` (`7.76` vs `7.97 tok/s` synthetic decode; `1,988`-token prefill `353.1 tok/s`; note short-prompt `T = 25 <= 96` was `5.25 s` vs `3.28 s` on `v1.1.89` — `IK2_RDNA_RG=0` disables the new `gfx1151`-tuned short-prompt kernel if needed).
- Rollback: `docker tag local-llm-runner-maya:before-v1.1.91-20261202 local-llm-runner-maya:latest` and restart cluster `0663b08f`.
- Commit: updated in same commit.

### 2026-12-02 Live `maya-ik2-small` enabled CPU `maya-vision` (`inkling2v_patch.py` + `mmproj-Inkling-2-Small-F16.gguf`)

- What:
  - Added `/opt/maya/venv/bin/python tools/vision/inkling2v_patch.py third_party/llama.cpp` to `runner/maya/Dockerfile` before building `maya-vision`, and rebuilt/promoted `local-llm-runner-maya:v1.1.89-ik2-vision` (`7cad91f6`) as `:latest` (previous `:v1.1.89-ik2-kv` `d3ea14d5` tagged `before-ik2-vision-20261202`).
  - Updated `runner/maya/maya-runner.py` to accept `--vision-mmproj` without `--vision-model` for `--model` (`maya-ik2`) and omit `"model"` from `cfg["vision"]` when empty (Inkling 2 `maya-vision` reads only `mmproj`).
  - Restored `maya-ik2-small` profile `default` to `Inkling-2-Small-IQ2_XXS-mix` Mode A (removed `IK2_LANE=1` after rejecting `Q8_0-NVFP4` at `3.5 tok/s`) and set `"mmproj": "/mnt/models/Inkling-2-Small/mmproj-Inkling-2-Small-F16.gguf"` in `configs/profiles.json` and remote `~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261202-novision`); restarted cluster `0663b08f`.
- Why: image requests to `maya-ik2-small` returned HTTP 400 (`reads text only without the image encoder`).
- Effect: cluster `0663b08f` running on `7cad91f6` (`RestartCount=0`, VRAM `19.80 / 19.95 / 19.95 GiB`, `0 ms` KFD eviction delta); `:8088/v1/models` advertises `"input_modalities": ["text", "image", "video"]` at `n_ctx: 524288` (`:3200` advertises `['text', 'image']`); live 64×64 red PNG `/v1/chat/completions` returned HTTP 200 in `11.56 s` (`"The image is red"`).
- Rollback: `docker tag local-llm-runner-maya:before-ik2-vision-20261202 local-llm-runner-maya:latest`, `cp ~/.local/share/local_llm/profiles.json.bak-20261202-novision ~/.local/share/local_llm/profiles.json`, and restart cluster `0663b08f`.
- Commit: updated in same commit.

### 2026-12-02 Live `maya-ik2-small` enabled `IK2_LANE=1` alongside 512K `--kv-streaming on`

- What: added `"IK2_LANE": "1"` to `maya-ik2-small` profile `default` in `configs/profiles.json` and remote `~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261202-lane0`), and restarted cluster `0663b08f` on image `d3ea14d5`.
- Why: evaluate hybrid 42-thread AVX2 CPU lane + 3× RX 7900 XT alongside 512K `--kv-streaming on` on live 22K+ prompts.
- Effect: cluster `0663b08f` verified healthy on `:8088` (`n_ctx: 524288`, `status: loaded`, `RestartCount=0`, `0 ms` KFD eviction delta), live 128-token smoke completion **`15.1 tok/s`** (`66.13 ms/tok`).
- Rollback: `cp ~/.local/share/local_llm/profiles.json.bak-20261202-lane0 ~/.local/share/local_llm/profiles.json` + restart cluster `0663b08f`.
- Commit: uncommitted.

### 2026-12-02 Live `maya-ik2-small` switched to 512K (`524288`) context with `--kv-streaming on`

- What: updated `maya-ik2-small` profile `default` in `configs/profiles.json`, `configs/accepted/maya-ik2-small.json`, and remote `~/.local/share/local_llm/profiles.json` (backup: `profiles.json.bak-20261202-256k`) from `--max-context 262144` to `--max-context 524288 --kv-streaming on`, and restarted live cluster `0663b08f` via `local-llm-mgmt` (`:3100`). Filed upstream PR [#1482](https://github.com/mw00/project-maya/pull/1482) for `0021`.
- Why: doubles live context window to 512K while moving 7/8 full-attention KV visits to pinned host RAM (`8.00 GiB`), actually increasing GPU 0's resident expert tier from `921` (`6.7 GiB` at 256K) to `1,187` slots (`8.6 GiB` at 512K).
- Effect: live 512K cluster `0663b08f` verified healthy on `:8088` (`n_ctx: 524288`, `status: loaded`) and `:3200`, `RestartCount=0`, VRAM `19.80 / 19.94 / 19.95 GiB`, `0 ms` KFD eviction delta, live 128-token smoke completion **`16.5 tok/s`** (`60.69 ms/tok`), and 7,069-token multi-chunk prefill **`481.2 tok/s`** (`12.6 tok/s` decode at 7K depth after adding `kv_swing(M, true, pos0)` to `forward_prefill_sup()`, image `0ec17038`).
- Rollback: `cp ~/.local/share/local_llm/profiles.json.bak-20261202-256k ~/.local/share/local_llm/profiles.json` + restart cluster `0663b08f` (reverts to 256K resident KV + `IK2_LEND`).
- Commit: uncommitted.

### 2026-12-02 Maya v1.1.89 + 0021 multi-GPU KV lending (`IK2_LEND`) & `--kv-streaming` unlock live

- What: added `runner/maya/patches/0021-ik2-multi-gpu-kv-lend-and-stream.patch` (unlocks `IK2_LEND` KV lending on multi-GPU splits by filtering `lend_grow` candidates to GPU 0's own uncached misses `!(g_two.on && g_held[key]) && !(g_pfetch && g_fby[key])` and skipping `g_mpart.on`; unlocks `--kv-streaming` on multi-GPU since GPU 0 owns all KV buffers), built `local-llm-runner-maya:v1.1.89-ik2-kv` (`d542dc18`, tagged `:latest`; rollback `before-0021-mgpu-kv-20261202` = `2294d39b`), and started live cluster `0663b08f` (`maya-ik2-small`, 256K ctx) via `local-llm-mgmt` (`:3100`).
- Why: at 256K ctx, all `4.23–4.55 GiB` of FP8 KV sits on GPU 0, shrinking GPU 0's expert tier to 921 slots (`6.7 GiB`) and blocking 512K–1M ctx. Multi-GPU `IK2_LEND` puts the unused tail of GPU 0's 256K KV buffer to work holding `+526` extra hot experts with zero KV PCIe traffic (handing rows back seamlessly as context grows), while multi-GPU `--kv-streaming on` streams 7/8 full-attention visits from host RAM to support 512K–1M ctx.
- Effect: strictly matched deterministic 448-token `IK2_HOT=0` A/B at 256K ctx: `14.89 -> 15.73 tok/s` (**+5.6%**, **−3.58 ms/tok**), GPU 0 VRAM hit `92.0% -> 95.3%`, GPU 0 fetch `87.7 -> 49.7 MiB/tok` (**−43.3%**), bit-identical (`270/448 = 60.27%`). At 512K ctx with `--kv-streaming on`: loads cleanly with 7/8 full visits in RAM (`8.00 GiB`), `1,187` GPU 0 experts (`8.6 GiB`), `15.23 tok/s`, bit-identical (`270/448 = 60.27%`).
- Rollback: `docker tag local-llm-runner-maya:before-0021-mgpu-kv-20261202 local-llm-runner-maya:latest` + restart cluster `0663b08f` (or set `IK2_LEND=0` to disable KV lending at runtime).
- Commit: uncommitted.

### 2026-12-02 Maya v1.1.89 + 0020 single-stream peer look-ahead (`T.s`) & GPU 0 ahead grid cap live

- What: added `runner/maya/patches/0020-ik2-hip-peer-ahead-single-stream.patch` (single-stream peer look-ahead on `T.s` right after `mail_publish` via a 128-byte coherent host-mapped `g_ahead.top` broadcast, HIP default `IK2_PEER_AHEAD_CAP=2`; plus GPU 0 `g_ahead.s` `off_fetch_copy` grid cap, HIP default `IK2_AHEAD_BLOCKS=24`; both overrideable to `0`), built `local-llm-runner-maya:v1.1.89-ik2-pa` (`2294d39b`, tagged `:latest`; rollback `before-0020-peer-ahead-20261202` = `7d9d6c58`), and started live cluster `0663b08f` (`maya-ik2-small`, 256K ctx) via `local-llm-mgmt` (`:3100`).
- Why: zero-stall 6-bucket profiling inside `fast_token_launches` revealed that dense + resident expert compute is already at the RX 7900 XT floor (`15.8 ms/tok`), while GPU 0's `g_ahead.s` `off_fetch_copy<<<168, 256>>>` starved GPU 0 CUs (`+20 ms` on Bucket 4) and GPU 1 & GPU 2 sat idle during GPU 0's `12.6 ms` QKV/Attention window because upstream disables multi-stream `T.as` peer look-ahead when `T.mail` (`IK2_PEER_DIRECT_SIGNAL=1`) is enabled. Running peer look-ahead strictly in-order on `T.s` after `mail_publish` eliminates cross-stream races/deadlocks and halves peer on-demand PCIe misses (`6.3%/5.9% -> 3.1%/2.9%`).
- Effect: strictly matched deterministic 448-token `IK2_HOT=0` A/B: `15.38 -> 15.72 tok/s` (**+2.2%**, **−1.41 ms/tok**), bit-identical agreement (`270/448 = 60.27%`), zero deadlocks. Live 256K cluster `0663b08f` verified healthy on `:8088` and `:3200` (`ctx 262144`, `RestartCount=0`, VRAM `19.79 / 19.93 / 19.93 GiB`, `0 ms` KFD eviction delta, cold-topic smoke `15.3 tok/s`).
- Rollback: `docker tag local-llm-runner-maya:before-0020-peer-ahead-20261202 local-llm-runner-maya:latest` + restart cluster `0663b08f` (or set `IK2_PEER_AHEAD_CAP=0 IK2_AHEAD_BLOCKS=0` in profile env to disable at runtime without rebuilding).
- Commit: uncommitted.

### 2026-12-02 Maya v1.1.89 + 0019 Wave32-native RDNA 3 (`gfx1100`) IQ expert GEMV kernels live

- What: added `runner/maya/patches/0019-ik2-hip-rdna3-iq-gemv.patch` (lossless Wave32 `gfx1100` kernels `experts_rdna_iq_gu_kernel` for `IQ2_XXS`/`IQ2_XS`/`IQ3_XXS` and `experts_rdna_iq_down_kernel` for `IQ1_S`/`IQ1_M`/`IQ2_XXS`/`IQ2_XS`/`IQ3_XXS`, plus `__HIP_DEVICE_COMPILE__` fix on `iq*_grid_at`/`iq_signs8`, gated by `IK2_IQ_FAST=0` off), built `local-llm-runner-maya:v1.1.89-ik2-iq` (`7d9d6c58`, tagged `:latest`; rollback `before-0019-rdna3-iq-20261201`), and restarted live cluster `0663b08f` (`maya-ik2-small`, 256K ctx) via `local-llm-mgmt` (`:3100`).
- Why: stock `maya-ik2` disabled NVIDIA's `IqFast` on HIP and fell back to the monolithic unspecialized `sub32_dot`/`row_dot_2` switch (135–218 GB/s on RX 7900 XT, 18–27% of GDDR6 bandwidth, plus `#ifdef __CUDA_ARCH__` missed HIP on `iq*_grid_at`/`iq_signs8`). Wave32-native 128-thread kernels (`W=4`, `LPR=8/16`, `1–8 KiB` LDS grid tables, zero LDS for `x`, and `v_dot2_f32_f16` + `v_perm_b32` + precomputed LDS `sm_sx` on native FP16 `down` inputs) lift expert GEMV to `330–547 GB/s` (**2.0–2.9×** faster; 48-layer resident expert compute `8.31 -> 3.47 ms/tok` at 4/8 active).
- Effect: strictly matched `IK2_HOT=0` 3-GPU 448-token A/B (`80.5 MiB/tok` fetched on both): `14.28 -> 15.47 tok/s` (**+8.3%**, **−5.37 ms/tok**); warm `IK2_HOT=1` CLI eval **17.95 tok/s** with lossless quality (`KL 0.0040`, `top1 97.3%`, `PPL 5.246` vs stock `5.240`). Live 256K cluster `0663b08f` verified healthy on `:8088` and `:3200` (`ctx 262144`, `RestartCount=0`, VRAM `21.24–21.40 / 21.46 GiB` × 3, `0 ms` KFD eviction delta); live decode reached **17.2 tok/s** at `88.5%` cache hit (router smoke **14.5 tok/s** @ 83.3% hit).
- Rollback: `docker tag local-llm-runner-maya:before-0019-rdna3-iq-20261201 local-llm-runner-maya:latest` + restart cluster `0663b08f` (or set `IK2_IQ_FAST=0` in profile env to disable at runtime without rebuilding).
- Commit: uncommitted.

### 2026-12-01 Inkling-2-Small bumped to 256K (`262144`) context + host AutoNUMA disabled (`kernel.numa_balancing=0`)

- What: raised `maya-ik2-small` (`default` profile + accepted manifest) from `32768` to `262144` (256K) context and restarted cluster `0663b08f`. Added `/etc/sysctl.d/99-local-llm-rocm.conf` on `ubt26` (`kernel.numa_balancing = 0`, `vm.compaction_proactiveness = 0`) and applied via `sysctl -p`. Filed upstream PR [#1456](https://github.com/mw00/project-maya/pull/1456) to port `maya-ds4`'s `set_mempolicy(MPOL_LOCAL)` opt-out into `maya-ik2` (alongside [#1453](https://github.com/mw00/project-maya/pull/1453)–[#1455](https://github.com/mw00/project-maya/pull/1455); details and next targets in `docs/INKLING2-RDNA3.md`).
- Why: user requested >= 256K context. On 3x 7900 XT, Inkling-2-Small's FP8 KV cache is only 16 KB/tok (`4.55 GiB` at 256K in GPU 0 VRAM), leaving `47.23 GiB` for experts. During initial 256K testing, generation stalled for 3–8 s mid-decode and tripped the 5 s HIP mailbox timeout (`visit 10364 waited more than 5000 ms for GPU 2`). Inspecting `/sys/class/kfd/kfd/proc/<pid>/stats_*/evicted_ms` caught **105.8 s** of cumulative KFD queue eviction (`+7,716 ms` during a single 13.5 s 80-token decode!) caused by `kernel.numa_balancing=1` firing `+2.46M` PTE updates / `+398K` page migrations against the 144 GiB `hipHostRegister`'d userptr arena.
- Effect: immediately after `kernel.numa_balancing=0`, KFD `evicted_ms` delta dropped to **`0 ms`** across all 3 GPUs. At full 256K (`262144`) context: decode jumped from `5.9 tok/s` (eviction-stalled) to **14.6–17.1 tok/s** (avg 16.1 tok/s across 3 prompts; 14.0 tok/s on cold 80-tok check), 4,256-token uncached prefill **304.2 tok/s** (**15.5 tok/s** decode), `/v1/models` reports `262144` on `:8088` and `:3200`, `RestartCount=0`, VRAM 21.29–21.41 / 21.46 GiB. Benefits all ROCm pinned-host-memory engines on `ubt26` (GLM-5.3, DS4, Hy4, IK2).
- Rollback: restore `~/.local/share/local_llm/profiles.json.bak-20261201-ctx256k` for 32K context; remove `/etc/sysctl.d/99-local-llm-rocm.conf` and `sudo sysctl -w kernel.numa_balancing=1 vm.compaction_proactiveness=20` for sysctl.
- Commit: uncommitted.

### 2026-12-01 Maya v1.1.89 + 0018 HIP perf; Inkling-2-Small (`maya-ik2-small`) live on 3x 7900 XT

- What: built `local-llm-runner-maya:v1.1.89-ik2` (`58dfd06e`) = upstream `v1.1.89` (`c9f55601`, including `392dd473` VRAM trim) + `0013` + `0017` + new `0018-ik2-hip-perf.patch`, retagged `:latest`. Updated `local-llm-mgmt:/app/backend/runtime.py` (writable `<gguf_dir>/maya-ik2` bind-mount for `--model` profiles), installed `maya-ik2-small.json` accepted manifest, registered `maya-ik2-small/default` in repo + live `local-llm-mgmt`, stopped dev container `ik2-dev`, and started cluster `0663b08f` (`:8088`, routed on `:3200`).
- Why: stock `maya-ik2` on 2x 7900 XT with GPU drafting ran at 3.7–5.8 tok/s (~4.8 avg) because drafting stole 6.4 GiB VRAM and HIP disabled the host-mapped peer mailbox (`IK2_PEER_DIRECT_SIGNAL=1`), 3-GPU parallel prefill (`IK2_PFX=1`), and super-chunk prefill (`W.T_sup` gated at 20 GiB free). Moving to all 3 working 7900 XTs (`--gpus 3 --drafting off`, `maya_gpus [1,2,0]`), porting the coherent HIP mailbox, unlocking `IK2_PFX=1` + `W.T_sup=4096`, and enabling `IK2_AHEAD=8` lifts VRAM hit rate to ~95.4% + 2.5% staging (58.7 MiB/tok fetched vs 723.1 MiB/tok on 2 GPUs) with lossless quality (KL 0.0049 on 448-tok eval). `IK2_HOT_FILE` and `IK2_LT_STORE` point into the writable `/mnt/models/Inkling-2-Small/maya-ik2/` mount so learned hot experts persist across restarts.
- Effect: cluster `0663b08f` running cleanly (`RestartCount=0`), `/v1/models` healthy on `:8088` and `:3200` (`maya-ik2-small`, ctx `32768`), VRAM 21.39 / 21.24 / 21.39 GiB of 21.46 GiB across GPU 0/1/2, `expert-hot.bin` persisted (73.7 KB). Live production benchmark: cold decode 9.8 → 12.3 tok/s, warm decode **12.7 / 14.6 tok/s** on `:8088` (**13.5 tok/s** via `:3200`), 4,256-token uncached prefill **403.5 tok/s**.
- Rollback: `docker tag local-llm-runner-maya:before-v1.1.89-ik2-20261201 local-llm-runner-maya:latest`, restore `ubt26:~/.local/share/local_llm/runtime.py.bak-20261201-ik2` into `local-llm-mgmt:/app/backend/runtime.py` + `docker restart local-llm-mgmt`, restore `profiles.json.bak-20261201-ik2` (or `POST /api/clusters/0663b08f/start` with `maya-glm53-flash-q4xl-huihui` / `3card`).
- Commit: uncommitted.

### 2026-11-30 3-card running after Slot1/Slot2 failures; GLM-5.3-Flash huihui 3card live

What: CPU1 Slot1 (00:01.1) and Slot2 (00:02.0) stopped training GPUs; Sabrent NVMe removed. Added `3card` profiles to
`maya-glm53-xs` (split cards 19.89:800 x3), `maya-dsv41-q4xl-huihui` (`--tp 2`, `maya_gpus [1,2,0]`,
`MAYA_DS4_DRAFT_DEV=0,1,0`; cannot load without `/mnt/hfcache`) and `maya-glm53-flash-q4xl-huihui` (no DFlash2 / vision
/ usage file, `MAYA_GLM_SPLIT=16,31`). Cluster `0663b08f` remapped to 05:00.0/a3:00.0/a6:00.0. mgmt would not start
(`~/.cache/huggingface` symlinks into unmounted `/mnt/hfcache`); created empty `/mnt/hfcache/huggingface/hub` on the
root fs as a placeholder (hidden once the Sabrent mounts again; restart mgmt then).
Why: get a model serving on the 3 GPUs that still enumerate. Hidden BIOS setup (IntelSetup) dumped via UEFI shell:
all PCIe settings stock (bifurcation Auto, no hidden ports), so the dead slots are hardware.
Effect: GLM Flash 3card loads in ~270 s, 0 restarts, VRAM 99% x3, short request OK (~10 tok/s on 10 tokens, cold).
Rollback: ubt26 `runs/clusters/0663b08f.json.bak-20261130-07` (and `.bak-20261130-3card`), `profiles.json.bak-20261130-glmf3`;
start `maya-glm53-xs` default once 4 cards are back.
Commit: uncommitted.

### 2026-11-24 Maya v1.1.78 (0016 upstream)
- What: image `local-llm-runner-maya:v1.1.78-ra` (`bf7e2dd2`) = v1.1.78 (1016876a) + 0013 + 0017, built from a synced
  copy in ubt26 `~/scratch/build-v1178` (buildx zstd), retagged `:latest`; 0016 deleted. Cluster `0663b08f` restarted
  via `POST /api/clusters/0663b08f/start` (family `maya-glm53-xs`, profile `default`, unchanged).
- Why: upstream fixed the full GLM-5.3 FFN widths itself (3f63499, #1200, crediting our PR #1191, closed unmerged)
  and added a full-model load check. Also: GLM CPU-lane threads pinned one per core on 2-socket hosts with 3+ GPUs
  (default, `MAYA_GLM_CPU_PIN=0` turns it off), shard mappings dropped after load (#1182).
- Effect: health ok, version 1.1.78, 0 restarts, row halves on in every arena, VRAM 98-99%, 0 launch errors.
  Router smoke (auto, effort high): 181 tokens in 14 s, finish=stop, reasoning separate. 1K prompt: prefill 76,
  decode 12.48 tok/s.
- Rollback: `docker tag local-llm-runner-maya:before-v1.1.78-20261124 local-llm-runner-maya:latest` then
  `POST /api/clusters/0663b08f/start` (same body); restore 0016 and `MAYA_REF` 8621f7a7 from git.
- Commit: this entry's commit.

### 2026-11-24 Full GLM-5.3 splits RAM-tier expert rows across both sockets (patch 0017)
- What: image `local-llm-runner-maya:v1.1.75-ra2` (`81186e2e`) = v1.1.75 + 0013 + 0016 + new 0017, built from a synced
  copy of `runner/maya` in ubt26 `/mnt/scratch/maya-v1.1.75-ra2` (buildx zstd), retagged `:latest`. Added
  `MAYA_GLM_ROW_HALVES=1` to the repo and managed `maya-glm53-xs/default` profile; the profile PUT restarted only
  cluster `0663b08f`.
- Why: Maya's row halves (each RAM-tier expert's low rows on node 0, high rows on node 1, CPU-lane threads read
  their own node's rows) never engaged on HIP: `numa_pinned` refuses when `CanUseHostPointerForRegisteredMem` is 0,
  which every 7900 XT reports although registered memory maps at the host address. 0017 checks that mapping
  (`hipHostGetDevicePointer` == host pointer) instead and keeps the old fallback otherwise.
- Effect: isolated A/B on :18088 with the live profile, stock vs 0017, order stock/rows/rows/stock, the same 6 fresh
  prompts per round for both arms (temp 0, 160 tokens): decode 14.51 -> 14.95 tok/s mean (+3.0%), 9 of 12 paired
  prompts faster. Upstream reports +8% on 2x E5-2690 v4; not reproduced here. Answers are meant to be bit-identical.
  Same session: lossless per-request `strata_tune` sweeps (CPU threads, PCIe share, CPU split, eviction, promotion,
  MTP keep, prefetch) all measured at or below the defaults; `miss_skip_w` 0.15 from layer 23 (+25% decode) was
  rejected by a teacher-forced KL check (KL 0.36, top-1 77.6%, PPL +25%), 0.10 (+8%) also not adopted (KL 0.11).
  Scripts and logs: ubt26 `~/scratch/glm53-xs/sweep*.{py,log}`, `/mnt/scratch/glm53-kl`, `/mnt/scratch/rowhalves`.
- Live verification: every part logged `RAM arena ... in row halves (nodes 0 / 1)` (11 arenas), engine RAM 73.7 / 70.1 GB
  on nodes 0 / 1, health ok, ctx 262144, short completion correct, VRAM 98-99%, 0 restarts, first two cold decodes
  13.2 / 13.6 tok/s.
- Rollback: `docker tag local-llm-runner-maya:before-0017-20261124 local-llm-runner-maya:latest`, restore
  `maya-glm53-xs/default` from manager snapshot `20261124T014834024169Z_before-glm53-row-halves` (drops the env and
  restarts the cluster), and remove `MAYA_GLM_ROW_HALVES` from the repo profile.
- Commit: this entry's commit.

### 2026-11-23 Full GLM-5.3 serves a 256K window with RAM-backed KV
- What: set `context=262144`, `--kv-streaming on`, and `--kv-resident 32768` in the repo and managed
  `maya-glm53-xs/default` profile. Retained the tested 4,096-token prefill limit and image `:v1.1.75-ra`.
  The manager restarted only cluster `0663b08f`. The pinned engine source supports full-model streaming.
  An explicit resident window is needed to force it when the whole cache fits on the GPUs.
- Effect: each GPU logged 32,768 resident positions per DSA layer and the rest of the latent capacity backed
  by pinned RAM. Total host allocation was 13.9 GB. The GPU expert pools grew from 44.3 GiB at resident 256K
  to 55.5 GiB with streaming. The layer split returned to 22/16/20/20.
- Verification: runner health, manager model listings, and a short completion passed. The 68,496-token
  uncached smoke prompt returned both verification words. Probe inputs, results, and allocation logs are in
  `/mnt/scratch/glm-adjacent.l9rpkg` on ubt26.
- Rollback: restore only `maya-glm53-xs/default` from manager snapshot
  `20261123T230225566959Z_before-glm53-256k-streaming` for 256K with resident KV, or
  `20261123T225828236991Z_before-glm53-256k` for the previous 64K profile. Match the repo profile to the
  chosen snapshot. The resident 256K profile passed health, model listing, and a short completion.
- Commit: this entry's commit.

### 2026-11-23 Full GLM-5.3 uses 4,096-token prefill chunks
- What: set `--prefill 4096` in the repo and managed `maya-glm53-xs/default` profile, then started only
  cluster `0663b08f`. Image `:v1.1.75-ra` (`a957a466`).
- Why: the isolated candidate read both matched uncached prompts in three pipeline chunks. The auto setting used two.
- Effect: API prefill rose from 207.6 to 231.7 tok/s on 10,793 code tokens (+11.6%) and from 224.6 to 239.5 tok/s
  on 10,629 prose tokens (+6.6%). Code decode held at 12.5 tok/s. Prose decode fell from 12.9 to 11.1 tok/s in the
  320-token trial, with draft acceptance dropping from 223 to 195 of 318. Total request time moved from 77.85
  to 72.23 seconds for code and from 72.72 to 73.84 for prose.
- Live verification: all four parts accepted the chunk cap. The code prompt reached 233.9 tok/s through the
  managed API and produced a 64-token completion. Engine logs showed three chunks. Health, model listing, GPU
  allocation, and zero container restarts were verified.
- Other candidates: fixed PCIe shares 0 and 0.12 fell behind measured auto on prose. The experimental HIP row-halves
  build mapped 105 GiB across both sockets and four GPUs, but the isolated benchmark request was rejected for
  missing authentication. There is no decode comparison for that build. Logs and scratch patches are on ubt26
  under `/mnt/scratch/glm-adjacent.l9rpkg`.
- Rollback: restore only family `maya-glm53-xs`, profile `default`, from manager snapshot
  `20261123T222914260090Z_before-glm53-prefill`. Set the matching repo argument back to `--prefill auto`.
- Commit: this entry's commit.

### 2026-11-23 Full GLM-5.3 NUMA and prefill diagnostics
- What: benchmarked the Maya-XS default profile on v1.1.75-ra, checked HIP host registration and NUMA placement,
  then ran an instrumented Maya binary against the same pack in a network-isolated container. The diagnostic
  was runtime-only. Its patch, inputs, and logs are on ubt26 under `/mnt/scratch/glm-adjacent.l9rpkg`.
- Decode: all four gfx1100 devices returned zero for `hipDeviceAttributeCanUseHostPointerForRegisteredMem`.
  Maya exits `numa_pinned` before evaluating row halves, so a config-only A/B could not change placement.
  The temporary profile was removed. A two-page `hipHostRegister` test returned the same device address
  and passed a kernel read on every GPU. Inside the managed runner, `mbind` and `move_pages` verified
  one page on each socket. Full expert-arena placement and decode improvement still need measurement.
- Baseline: 2,662 / 7,857 / 17,739 uncached prompt tokens at 126 / 217.6 / 311.1 tok/s.
  The 400-token counting continuations ran at 16.5 / 14.4 / 20.4 tok/s with 93–100% draft acceptance.
- Prefill: sampled 6,384 neighboring query pairs across 21 full indexer layers on each of three inputs
  (records 17,721 tokens, code 10,745, prose 10,583). The selected top-2,048 KV rows overlapped by
  83.1–85.5% at 2–8K and 75.6–77.6% in the 8–16K bucket. The records prompt measured 70.7% beyond 16K.
  A shared gather could eliminate 35–43% of logical KV-row loads for these samples, before cache effects or
  extra kernel work.
- Rollback: the diagnostic container exits and the manager restarts `maya-glm53-xs/default` using the existing
  image tag. The initial diagnostic invocation rejected an extra command argument and was retried with the
  corrected argument list.
- Commit: this entry's commit.

### 2026-11-23 Maya v1.1.75 + 0016 (glm-dsa fix)
- What: `local-llm-runner-maya:v1.1.75-ra` a957a466 = v1.1.75 (8621f7a7) + 0013 + new 0016, built in ubt26
  /mnt/scratch/maya-v1.1.75 (buildx zstd), retagged `:latest`. Dockerfile CMake options renamed `STRATA_*` ->
  `MAYA_*` (upstream rename; old names still accepted). `maya-glm53-xs` maya_env + `MAYA_GLM_SAME_ANSWERS=0`.
- Why: user asked to move to the latest Maya and look for speedups. v1.1.73-75 is mostly Inkling 2 Mini / NVIDIA;
  for us: #1026 reserve held for the whole run, GLM same-answers default (fixed MTP draft length 2 unless maya.py setup
  calibrates it - our runner skips that; upstream measured decode -6% / prompt -2.5%), so turned off.
- Bug: stock v1.1.75 fails every full GLM-5.3 request (`glm_fast mv` / `moe_gate_up: invalid configuration argument`,
  with and without SAME_ANSWERS). GLM-TP rework (2e6d9410) made the shared MoE code size launches from `Ly.ff`, which
  only the Flash loader sets; `fast_bind_dsa` (glm_dsa_fast.cu) leaves it 0. 0016 sets ff/ffd/f0 there. Hits CUDA too.
- Effect (~/scratch/glm53-xs/depth.py, bench-v1175.log; prompts a bit longer than the v1.1.72 run): 3.1K 109 prefill /
  11.9 decode (first request after restart); 18.9K prefill 292, decode 11.33 cold / 12.72 cached (v1.1.72 at 16.7K:
  276, 11.39 / 13.21). Flat - no speedup for this model. VRAM hit 72-75%, CPU lane 41-50 ms/tok. Reserve held (510-618
  MiB free/card), split 22/16/20/20, 0 restarts. ~15 min outage from the stock-image attempt (rolled back meanwhile).
- Rollback: `docker tag local-llm-runner-maya:before-v1.1.75-20261123 local-llm-runner-maya:latest`, drop
  `MAYA_GLM_SAME_ANSWERS` (harmless either way), restart 0663b08f (profile PUT). Profiles backup
  ~/.local/share/local_llm/profiles.json.bak-20261123-pre-v1175.
- Commit: this entry's commit ("runner/maya: v1.1.75 + 0013 + 0016 ...").

### 2026-11-21 Maya v1.1.72 + full GLM-5.3 744B Maya-XS (upstream's glm-dsa port)
- What: `local-llm-runner-maya:v1.1.72-ra` 886084fe = v1.1.72 (cce2de0e) + 0013, built in ubt26
  /mnt/scratch/maya-v1.1.72 (buildx zstd), retagged `:latest`. New family `maya-glm53-xs`: peasantsmith
  GLM-5.3-Maya-GGUF Maya-XS (rev 2fb34fe0, 4 shards sha256 OK) in /mnt/models/maya-glm53/Maya-XS, pack built in the
  image (`tools/iq_pack.py --compat-bf16` + stamp/template). Started on 0663b08f in place of DS4.
- Why: user asked to measure upstream's own full GLM-5.3 port against ours (Cass67/project-maya `glm53-port`, closed
  10-29 at 8.9-9.0 decode / ~227-258 prefill at 16.7K, CPU-lane bound).
- Split fix: HIP reports no memory clock/bus width, so the split search priced every card at 100 GB/s (= host RAM)
  and put 1/1/52/24 layers on the cards, 0 expert slots on CUDA0/1, CUDA2 token-by-token prefill (~7 tok/s), 219 ms
  predicted. `MAYA_GLM_SPLIT_CARDS=19.89:800,...` (glm-dsa only; stands in for the readings) -> auto picks 22/16/20/20,
  ~58 GB of expert pools, batched prefill on all cards.
- Effect (~/scratch/glm53-xs/depth.py = old port's harness, 400 tokens, no thinking): warm 2.5K 12.83 decode; 16.7K
  prefill 276 tok/s, decode 11.39 cold / 13.21 prompt-cached. glm stat 75.5 ms/tok, VRAM hit 75%, CPU lane 48.7 ms/tok.
  vs our port's base 8.9 at 16.7K: +28-48% decode. Context 65536 (KV in VRAM, no KV streaming upstream). 0 restarts.
  Clients synced to ctx 63488 / output 32768 (model-switch sync on Mac, ubt26, fed).
- Rollback: `docker tag local-llm-runner-maya:before-v1.1.72-20261121 local-llm-runner-maya:latest`, then
  POST /api/clusters/0663b08f/start {"family":"maya-dsv41-q4xl-huihui","profile":"default"}; model-switch sync.

### 2026-11-20 Maya v1.1.70: compactions in picture conversations stop re-reading from token 0
- What: `local-llm-runner-maya:v1.1.70-ra` b90b1bc8 = v1.1.70 (b6632a0b) + 0013; 0015 dropped (upstream). Built in
  ubt26 /mnt/scratch/maya-v1.1.70 (buildx zstd), retagged `:latest`, DS4 restarted on 0663b08f.
- Why: opencode v2 compaction branches one response back; the old server gave prompts with pictures no restore points,
  so every compaction in a 7-picture session read 407-456K tokens from 0 (6 in 46 h, 14-16 min each). Upstream #1007
  fixes it; #1070 (vision tower no longer takes ROCm HW queues at load) comes along.
- Effect: picture conversation branched one response back: 22060 reused + 12 read (0.3 s). Warm 40.5K read 375 tok/s
  (old image 350-400 at 50-60K: flat). Health 1.1.70, /v1/models 524288, 0 restarts, idle GPUs 0% busy.
- Rollback: `docker tag local-llm-runner-maya:before-v1.1.70-20261120 local-llm-runner-maya:latest`, then
  POST /api/clusters/0663b08f/start {"family":"maya-dsv41-q4xl-huihui","profile":"default"}.

### 2026-11-18 Runner seccomp profile: move_pages for maya-hy4's NUMA placer
- What: new `container/backend/seccomp-runner.json` (Docker 29.1.3's default profile + `move_pages`, gated on
  CAP_SYS_NICE); `runtime.py` passes it as `HostConfig.SecurityOpt` on every runner. mgmt HOT-PATCHED (docker cp of
  both files into /app/backend, mgmt restarted; backup `~/.local/share/local_llm/runtime.py.bak-20261118-seccomp`),
  Hy4 restarted on 0663b08f. Test in `container/tests/test_runtime_docker.py`.
- Why: Docker's default profile has no rule for `move_pages` (EPERM even with SYS_NICE), so maya-hy4's placer silently
  left ~96% of the model's pages on node 0 and both sockets' CPU-lane threads read socket 0's memory.
- Effect: CPU-lane experts now split by expert number (node 1: 7.9 -> 27 GB). Lane 56 -> 70 GB/s, verify round
  135 -> 121-126 ms; decode 27.2 -> 28.8/29.6 tok/s (`--gen` 512, code/prose), live 29.5-30.3 tok/s on 700-token
  code answers. 0 restarts.
- Rollback: `docker cp ~/.local/share/local_llm/runtime.py.bak-20261118-seccomp local-llm-mgmt:/app/backend/runtime.py`,
  restart mgmt, restart the cluster (the pages already moved stay put until evicted).

### 2026-11-18 Hy4 image with the upstream-candidate 0015
- What: `local-llm-runner-maya:v1.1.67-hy4b` a9c5bc6c = same base, 0015 replaced by the version sent upstream
  (Cass67 hy4-hip e73129a, PR needmorevram/project-maya#1): shared `include/strata/kernels/fresh_load.hpp`, clock
  guarded to gfx11/12, setup takes HIP on Linux, docs. build-runner.sh (zstd), retagged `:latest`, Hy4 restarted.
- Why: run what was submitted upstream.
- Effect: same device code on gfx1100. Load 22.4 s, 512K, 79.4 GB VRAM; answers, 4.4K prompt (172 tok/s prefill),
  tool call ok; 0 restarts.
- Rollback: `docker tag local-llm-runner-maya:before-hy4b-20261118 local-llm-runner-maya:latest`, restart the family.

### 2026-11-18 Hy4-flash: 512K context, chunk 2048, expert profile collection
- What: `maya-hy4-flash-q4km` args `--max-context 524288 --chunk 2048 --profile-out <pack>/expert-profile.bin` (was
  131072, default chunk 1024). Live `profiles.json` + `runs/accepted/` (backups `*.bak-20261118-hy4-512k`,
  `maya-hy4-flash-q4km.json.bak-20261118`) and repo seeds.
- Why: user needs 512K. Chunk 2048 is the PR's measured setting; the profile file feeds a later `--profile`.
- Effect: experts in VRAM 61% -> 50%, 79.4 GB VRAM. Decode 24.6/29.6 tok/s short (was 28.4/33.3), 18.4 after 4.4K
  (was 20.3); prefill 171 tok/s at 4.4K (was 158). Answers + tool call ok, 0 restarts, /v1/models 524288.
  Upstream only tested to 128K.
- Rollback: restore `profiles.json.bak-20261118-hy4-512k` + the accepted backup, then restart the family on 0663b08f.

### 2026-11-18 Hy4-flash on maya-hy4 (Maya v1.1.67 + PR #1040)
- What: image `local-llm-runner-maya:v1.1.67-hy4` 5aea13d9 = PR #1040 head 444855d (v1.1.67 + Hy4-flash engine) +
  0013 + new 0015 (HIP port), 0014 dropped (upstream). build-runner.sh (zstd), retagged `:latest`. New family
  `maya-hy4-flash-q4km` (repo `configs/profiles.json` + `configs/accepted/`, live `profiles.json` + `runs/accepted/`;
  backup `profiles.json.bak-20261118-hy4`). `maya-runner.py` picks `maya-hy4` for a pack with `hy4.txt`. Model
  `/mnt/models/angelslim-hy4-flash` (pinned ecd803c8, sha256 match), pack via `tools/hy4/pack_gguf.py`.
  Cluster 0663b08f switched to Hy4; DS4 left stopped at the user's request.
- Why: user wanted Hy4-flash on AMD; upstream engine was NVIDIA-only.
- Effect: hy4_kernels_test + hy4_experts_test pass on gfx1100. Load 22.8 s, 77.5 GB VRAM, 12751/20992 experts in
  VRAM. Decode 28-33 tok/s (MTP), 20 tok/s after 4.4K prompt; prefill 158 tok/s. Thinking, tool calls ok; 0 restarts;
  /v1/models advertises 131072. DS4 started once on the new image (ready, 512K ctx) but was not benched.
- Rollback: `docker tag local-llm-runner-maya:before-v1.1.67-20261118 local-llm-runner-maya:latest`, then
  POST /api/clusters/0663b08f/start {"family":"maya-dsv41-q4xl-huihui","profile":"default"}.

### 2026-11-17 Maya v1.1.65
- What: image `local-llm-runner-maya:v1.1.65-ra906` d71f3f70 = v1.1.65 c81fab6 + 0013 + 0014 (0014 regenerated;
  #906 still not upstream), built 11-16 via build-runner.sh (zstd), retagged `:latest`; DS4 restarted on 0663b08f.
- Why: latest release. For this box: #956 (v1.1.64) turns the PCIe expert lane off again on `--tp` unless it measures
  faster (cost ~4-5% decode since v1.1.58); v1.1.61 RDNA3 prompt path (+14-17% prefill measured on Halo APUs).
- Effect: health 1.1.65, 0 restarts, idle GPUs 0% busy / 8-15 W, all 12607 CPU experts + 202.8 GB Engram in RAM,
  0 GB SSD in bench. Warm pair.py 55.6 tok/s (code6k 58.4, pipeline 52.9, math 70.9, story 40.3) vs 58.5 on
  v1.1.58 - but that bench ran uncapped (333 W boot race, fixed 11-15), so not comparable. Prefill not re-measured.
- Rollback: `docker tag local-llm-runner-maya:before-v1.1.65-20261117 local-llm-runner-maya:latest`, then
  POST /api/clusters/0663b08f/start {"family":"maya-dsv41-q4xl-huihui","profile":"default"}.

### 2026-11-15 GPU power caps re-applied (boot race)
- What: `scripts/gpu-power-cap` retries each card up to 60 s until the cap reads back; unit gets
  `TimeoutStartSec=300`. Old `amdgpu-powercap.service` (raises every cap to 333 W) disabled. Caps now 253/238/253/238 W
  (04/09/a3/a6). Live backups `/usr/local/bin/gpu-power-cap.bak-20261115`, `gpu-power-cap.service.bak-20261115`.
- Why: both units ran at boot together; gpu-power-cap hit EBUSY on `power1_cap_min` and failed, the raise-to-max unit
  retried and won. Cards ran uncapped at 333 W since the 11-10 boot.
- Effect: caps hold; model not restarted. Not reboot-tested yet.
- Rollback: restore the .bak files, `systemctl enable --now amdgpu-powercap` for 333 W.

### 2026-11-11 Maya v1.1.58
- What: image `local-llm-runner-maya:v1.1.58-ra906` bffe1532 = v1.1.58 + 0013 + 0014 (0014 regenerated for context
  drift), retagged `:latest`; DS4 restarted on 0663b08f. 0012 (full GLM-5.3 + ML4) dropped: upstream's own glm-dsa
  port (v1.1.57) conflicts in 19 files. `container/build.sh` now builds runners through `scripts/build-runner.sh` (zstd).
- Why: latest release (loop guard #921, SIGTERM hang fix, think:false, Responses image detail #914, GLM-5.3 upstream).
- Effect: health 1.1.58, 0 restarts, idle GPU busy 0%. Warm pair.py 58.5 tok/s vs 65.5 on 11-07; v1.1.58's DS4 diff
  (per-request ablate, NVIDIA one-GPU path #920, stream tie rule #697) does not run here, so likely the rack move. Not A/B'd.
- Rollback: `docker tag local-llm-runner-maya:before-v1.1.58-20261111 local-llm-runner-maya:latest`, then
  POST /api/clusters/0663b08f/start {"family":"maya-dsv41-q4xl-huihui","profile":"default"}.

### 2026-11-10 Cluster PCI addresses after GPU rack move
- What: all 9 mgmt cluster defs (`~/.local/share/local_llm/runs/clusters/*.json` = mgmt `/state/runs/clusters`)
  rewritten `0000:05:00.0 -> 0000:04:00.0`, `0000:08:00.0 -> 0000:09:00.0` (a3/a6 unchanged). Backup
  `runs/clusters.bak-20261110-pci/`.
- Why: host moved and GPUs remounted in the rack; socket-0 cards re-enumerated. Start failed with "references GPUs
  not present in the inventory".
- Effect: maya-dsv41-q4xl-huihui back up on 0663b08f :8088, 0 restarts. HIP/rocm-smi order notes may be stale.
- Rollback: copy the backup files back (only valid if cards return to old slots).

### 2026-11-08 OpenCode prune off (cache misses)
- What: `compaction.prune: false` in Mac `~/.config/opencode/opencode.json`, ubt26
  `~/.config/local_llm/agents/opencode{,2}/opencode.json`, repo seeds `agents/opencode{,2}.json`;
  `scripts/model-switch.py sync` now enforces it. Backups `*.bak-20261108-pre-prune`.
- Why: prune clears old tool outputs in place, so the prompt stops continuing Maya's kept conversation and the
  whole history is read again. Seen 03:04: a 470,562-token turn read from 0 in 572 s (the turn before: 10 s). Proof:
  the 470,188 slot was not superseded by the next save, so its tokens were no longer a prefix.
- Effect: pending restart of the OpenCode instances (Mac `opencode serve`, `local-llm-opencode`, `-opencode2`).
  Chats fill faster without pruning, so compaction comes sooner.
- Rollback: restore the `.bak-20261108-pre-prune` files, restart the agents.

### 2026-11-08 Model router started again
- What: `docker start local-llm-router` (:3200).
- Why: it was stopped by hand at 2026-11-07 12:46 UTC, before the reboot. With `restart: unless-stopped`, an explicit stop
  keeps it down across reboots, so OpenCode (Mac, phone) and anything using `auto` could not reach a model.
- Effect: `/v1/models` 200; an `auto` prompt answers from maya-dsv41-q4xl-huihui.
- Note: the running router image predates commit b008a60 (`GET /v1` answer for base-URL probes); its log shows clients
  probing `/` and getting 404. Rebuild the router image to pick that up.

### 2026-11-07 Maya v1.1.56 + PR #906 (0014)
- What: added upstream PR #906 (its own commit 7dd91aa only) as patch 0014. Image `:v1.1.56-ra906` 1c46e0191843.
- Why: after a STOP, a kept shared start left in the model was taken for a conversation.
- Effect: STOP mid-answer, then follow-up and fresh requests correct. Warm 65.5 tok/s (noise vs 64.3).
- Rollback: `docker tag local-llm-runner-maya:before-906-20261107 local-llm-runner-maya:latest`, restart the cluster.
- Commit: 119de90.

### 2026-11-07 Maya v1.1.56 + CPU-lane read-ahead (0013)
- What: v1.1.55 -> v1.1.56 plus patch 0013. Profile adds `MAYA_DS4_AHEAD_RAM=1`, `MAYA_DS4_LANE_PF=2`.
- Why: the lane reads RAM at ~78 GB/s in bursts and idles 60% of the time. The engine's next-layer guesses were off
  for all-RAM layers; the top 2 guesses cover 64% of what the lane computes, so the lane reads them into cache while
  the GPUs run.
- Effect: warm decode 61.2-62.1 -> 64.3 tok/s (+3.5-5%). Lane compute 481 -> 371 us a call.
- Rollback: tag `before-v1.1.56-20261107` as latest, restore `profiles.json.bak-20261107-pre-ra`, restart.
- Commit: 4f91e1f. Analysis: `runner/maya/diagnostics/ds4-decode/README.md`.

### 2026-11-07 GPU fans: zero-rpm on
- What: `scripts/gpu-fan-floor` sets `fan_zero_rpm_enable=1` (`ZERO_RPM=1`). Live copy backup
  `/usr/local/bin/gpu-fan-floor.bak-20261107`.
- Why: the 35% floor kept the fans at ~1400-1550 rpm while the cards were cold.
- Effect: silent at idle. Target 85 C and min pwm 35 under load unchanged.
- Rollback: `ZERO_RPM=0` in the script; the timer re-applies it.
- Commit: 9860fd0.

### 2026-11-07 Docker image cleanup
- What: removed all strata runner images, Maya images v1.1.43-v1.1.53 and their old `before-*` tags, old GitLab CE
  versions (18.2.1-19.2.9), ROCm runner `new`/`prev`/`hostpin`/`vendored` tags, `rocm/dev-ubuntu-24.04:7.2`.
- Why: root disk at 97%.
- Effect: root 97% -> 72% (250 GB free). Kept every backend's `:latest`, `gitlab-ce:19.5.1`, ML4 images,
  `rocmunslothsrc:b12017` and `:adaptive`.
- Rollback: none (rebuild from the repo's runner Dockerfiles).

### 2026-11-06 RAM_SKIP_W 0.16 (lossy)
- What: `MAYA_DS4_RAM_SKIP_W=0.16`: a token skips CPU-lane experts with route weight under 16% of its total.
- Effect: decode 37.5 -> 56.0 tok/s (+49%), draft acceptance 82 -> 79%. Perplexity: code flat, prose +5-7% (small sample).
- Rollback: remove the key; backup `profiles.json.bak-20261106-pre-ramskip`. Try removing it first if answers look off.

### 2026-11-06 YOCO_TP
- What: `MAYA_DS4_YOCO_TP=1`: layers 20-39 skip all but the last ~2,700 tokens of long prompts on a TP group.
- Effect: prefill 32K 548 -> 834, 64K 521 -> 914 tok/s; decode unchanged; first-token KL within noise.
- Rollback: backup `profiles.json.bak-20261106-pre-yoco`.

### 2026-11-05 Maya v1.1.55
- What: image a2430cbf (v1.1.55 + 0012). Reason: DS4 GPU-fault recovery (#688). No decode change.
- Rollback tag: `before-v1.1.55-20261105`.

### 2026-11-04 DS4_TP_SHARES=off
- What: works around upstream #841: from v1.1.52 the cards sat at 100% busy, ~92 W each, while idle.
- Effect: idle 0% busy, 7-14 W a card.

### 2026-11-03 Maya v1.1.52 + tensor-parallel lending
- What: `MAYA_DS4_TP_BORROW=1`, `--prefill-chunk 16384` (needs `DS4_FLOW_TP=1`).
- Effect: prefill 461 -> 648 tok/s (+29-45%), 130K prompt 279-299 -> 211 s; decode +2-9%.
- Rollback: `/mnt/scratch/maya-v1.1.52/profile-before-tpb.json`.

### ~2026-10-30 UD-Q4_K_XL huihui across 4 cards
- What: family `maya-dsv41-q4xl-huihui`, `--tp 4`, `TP_GGUF_UNEVEN`, plus the engine's fuse/trim settings (see Live now).
- Effect: the current model and layout. (Date approximate.)

### 2026-10-27 NUMA binding (CAP_SYS_NICE + patch 0008 MPOL_LOCAL)
- What: runner containers get `CAP_SYS_NICE` so the expert copies really bind per socket; Maya patch 0008 takes the
  engine out of kernel NUMA balancing. (0008 later landed upstream.)
- Effect: lane call 1.55 -> 1.00 ms; full-quality decode 21.9 -> 30.5 tok/s.

### 2026-10-26 GPUs moved to the T7910
- What: 4x 7900 XT into the dual-Xeon 1 TB box; every CPU expert held in RAM (`DS4_REQUIRE_ALL_RAM=1`,
  `DS4_ENGRAM_RAM=1`, `--mmap-experts off`). Same day: huihui abliteration (official patch bytes).
- Effect: no disk reads in decode.

### 2026-10-22 DS4 first live
- What: DeepSeek-V4.1-Flash Maya-XS on the old box (60 GB RAM), image `v1.1.23-ds4`, `--tp 1`, DSpark on.
- Effect: decode 26-28 tok/s, 31-33 with DSpark. Starting point.

## Tried and rejected

Details in `runner/maya/diagnostics/ds4-decode/README.md`. Do not re-test without a new reason.
- Cross-socket P2P all-reduce: cross-socket transfers 0.25-0.29 GB/s, uncached P2P -37%.
- Hyperthreading off, the SMT lane, lane thread counts other than one per core, pinning the launch threads.
- PR 784 (Engram NUMA balance), PR 821 (expert cache substitution: 55.5 vs 61-62).
- Segment graphs and whole-layer graphs: launch cost is not on the critical path (+3 us a launch changed nothing).
- HIP runtime settings (`AMD_DIRECT_DISPATCH`, `GPU_MAX_HW_QUEUES`, `HIP_FORCE_DEV_KERNARG`).
- Wider read-ahead (`LANE_PF=3`): flat.

## Template

```
### YYYY-MM-DD Short title
- What: the change, where it lives (image tag, profile key, file).
- Why:
- Effect: measured before -> after, and how measured.
- Rollback: backup file or tag, and the command.
- Commit:
```
