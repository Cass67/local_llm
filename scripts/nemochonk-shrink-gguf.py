#!/usr/bin/env python3
"""Shrink a NemoChonk-Flash-422B GGUF (lossless MXFP4 + BF16):
1. Quantize eligible 2D BF16 trunk/MTP dense linears to GGUF Q8_0 (-11.8 GiB VRAM).
2. Apply data-free ReLU^2 dead-neuron width pruning on early MoE blocks blk.3..blk.21
   (256-aligned widths based on TTGAI build_summary.json, -33.1 GiB experts):
     - ffn_up_exps (W1): direct packed MXFP4 row gather (zero re-quantization)
     - ffn_down_exps (W2): sliced columns re-packed to exact GGUF MXFP4 (type 39)
3. Update nemochonk.expert_feed_forward_length in shard 0 metadata.
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import struct
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

# GGUF types
T_F32 = 0
T_F16 = 1
T_Q8_0 = 8
T_BF16 = 30
T_MXFP4 = 39

# 256-aligned widths for the 15 early pruned MoE blocks (TTGAI L05..L37 mapped to blk.3..blk.21)
PRUNE_MAP: dict[int, int] = {
    3: 2560,  # L05 (2560)
    4: 5376,  # L07 (5248 -> 5376)
    5: 6144,  # L09 (6144)
    7: 2048,  # L12 (1920 -> 2048)
    8: 5888,  # L14 (5760 -> 5888)
    9: 1792,  # L16 (1792)
    11: 4352,  # L19 (4224 -> 4352)
    12: 2304,  # L21 (2304)
    13: 3840,  # L23 (3712 -> 3840)
    15: 3328,  # L26 (3328)
    16: 3072,  # L28 (3072)
    17: 4352,  # L30 (4224 -> 4352)
    19: 6656,  # L33 (6656)
    20: 6656,  # L35 (6656)
    21: 6400,  # L37 (6272 -> 6400)
}

Q8_DENSE_SUFFIXES = {
    "attn_q.weight",
    "attn_k.weight",
    "attn_v.weight",
    "attn_output.weight",
    "attn_gate.weight",
    "ffn_up.weight",
    "ffn_down.weight",
    "ffn_up_shexp.weight",
    "ffn_down_shexp.weight",
    "ffn_latent_down.weight",
    "ffn_latent_up.weight",
    "nextn.eh_proj.weight",
}

# Exact kvalues_mxfp4 (2 * E2M1) from nc_quant.cpp
KVALUES_MXFP4 = np.array(
    [0, 1, 2, 3, 4, 6, 8, 12, 0, -1, -2, -3, -4, -6, -8, -12], dtype=np.float32
)
# E8M0 half-table: d[e] = 2^(e - 128) for e > 0, 2^-127 for e == 0 (matches e8m0_half_table)
E8M0_HALF = np.zeros(256, dtype=np.float32)
E8M0_HALF[0] = np.float32(2.0**-128)
for _e in range(1, 256):
    E8M0_HALF[_e] = np.float32(2.0 ** (_e - 128))
E8M0_HALF[255] = np.float32(0.0)

# Midpoints for nearest_fp4 on |x| / d in [0, 12]
# Positive codes: 0->0, 1->1, 2->2, 3->3, 4->4, 5->6, 6->8, 7->12
FP4_MIDPOINTS = np.array([0.5, 1.5, 2.5, 3.5, 5.0, 7.0, 10.0], dtype=np.float32)


def tensor_nbytes(ttype: int, dims: tuple[int, ...]) -> int:
    ne = 1
    for d in dims:
        ne *= d
    if ttype == T_F32:
        return ne * 4
    if ttype in (T_F16, T_BF16):
        return ne * 2
    if ttype == T_Q8_0:
        return (ne // 32) * 34
    if ttype == T_MXFP4:
        return (ne // 32) * 17
    raise ValueError(f"Unsupported GGUF type {ttype}")


def align_up(n: int, align: int = 32) -> int:
    return (n + align - 1) & ~(align - 1)


def read_gguf_meta(path: str):
    """Parse GGUF v3 header, preserving raw KV blobs for lossless rewrite."""
    with open(path, "rb") as f:
        magic, ver, n_t, n_kv = struct.unpack("<4sIQQ", f.read(24))
        if magic != b"GGUF" or ver != 3:
            raise ValueError(f"Bad GGUF: {magic} v{ver}")

        def rstr():
            n = struct.unpack("<Q", f.read(8))[0]
            return f.read(n).decode("utf-8", "replace")

        def skip_or_read_val(t):
            if t == 0:
                return struct.unpack("<B", f.read(1))[0]
            if t == 1:
                return struct.unpack("<b", f.read(1))[0]
            if t == 2:
                return struct.unpack("<H", f.read(2))[0]
            if t == 3:
                return struct.unpack("<h", f.read(2))[0]
            if t == 4:
                return struct.unpack("<I", f.read(4))[0]
            if t == 5:
                return struct.unpack("<i", f.read(4))[0]
            if t == 6:
                return struct.unpack("<f", f.read(4))[0]
            if t == 7:
                return struct.unpack("<?", f.read(1))[0]
            if t == 8:
                return rstr()
            if t == 9:
                et, cnt = struct.unpack("<IQ", f.read(12))
                if et in (0, 1, 7):
                    raw = f.read(cnt)
                    return ("arr", et, cnt, raw)
                if et in (2, 3):
                    raw = f.read(cnt * 2)
                    return ("arr", et, cnt, raw)
                if et in (4, 5, 6):
                    raw = f.read(cnt * 4)
                    return ("arr", et, cnt, raw)
                if et in (10, 11, 12):
                    raw = f.read(cnt * 8)
                    return ("arr", et, cnt, raw)
                return [skip_or_read_val(et) for _ in range(cnt)]
            if t == 10:
                return struct.unpack("<Q", f.read(8))[0]
            if t == 11:
                return struct.unpack("<q", f.read(8))[0]
            if t == 12:
                return struct.unpack("<d", f.read(8))[0]
            raise ValueError(f"Unknown GGUF kv type {t}")

        kvs = []  # list of (key, vtype, raw_bytes_of_value)
        for _ in range(n_kv):
            k = rstr()
            t = struct.unpack("<I", f.read(4))[0]
            v_start = f.tell()
            skip_or_read_val(t)
            v_end = f.tell()
            f.seek(v_start)
            raw_v = f.read(v_end - v_start)
            kvs.append((k, t, raw_v))

        tensors = []
        for _ in range(n_t):
            name = rstr()
            nd = struct.unpack("<I", f.read(4))[0]
            dims = struct.unpack(f"<{nd}Q", f.read(8 * nd))
            ttype, off = struct.unpack("<IQ", f.read(12))
            tensors.append((name, dims, ttype, off))

        data_start = align_up(f.tell(), 32)
        return kvs, tensors, data_start


def pack_u32_array(vals: list[int]) -> bytes:
    return struct.pack("<IQ", 4, len(vals)) + struct.pack(f"<{len(vals)}I", *vals)


def bf16_to_q8_0(raw_bf16: bytes, ne0: int, nrows: int) -> bytes:
    """Vectorized BF16 -> GGUF Q8_0 (34 bytes per 32-element block)."""
    u16 = np.frombuffer(raw_bf16, dtype=np.uint16).reshape(nrows, ne0 // 32, 32)
    f32 = (u16.astype(np.uint32) << 16).view(np.float32)
    amax = np.max(np.abs(f32), axis=2, keepdims=True)
    d = amax / np.float32(127.0)
    id_ = np.where(d > 0.0, np.float32(1.0) / d, np.float32(0.0))
    q = np.clip(np.rint(f32 * id_), -128, 127).astype(np.int8)
    d_f16 = d.squeeze(-1).astype(np.float16).view(np.uint8).reshape(nrows, ne0 // 32, 2)
    out = np.empty((nrows, ne0 // 32, 34), dtype=np.uint8)
    out[:, :, :2] = d_f16
    out[:, :, 2:] = q.view(np.uint8)
    return out.tobytes()


def decode_mxfp4_block(raw: np.ndarray) -> np.ndarray:
    """raw: (..., n_blocks, 17) uint8 -> (..., n_blocks * 32) float32."""
    e = raw[..., 0]
    d = E8M0_HALF[e][..., None]  # (..., n_blocks, 1)
    qs = raw[..., 1:]  # (..., n_blocks, 16)
    lo = KVALUES_MXFP4[qs & 0x0F] * d
    hi = KVALUES_MXFP4[qs >> 4] * d
    out = np.concatenate([lo, hi], axis=-1)  # (..., n_blocks, 32)
    return out.reshape(*raw.shape[:-2], raw.shape[-2] * 32)


def encode_mxfp4_block(x: np.ndarray) -> np.ndarray:
    """x: (..., N) float32 where N % 32 == 0 -> (..., N // 32, 17) uint8."""
    orig_shape = x.shape[:-1]
    nb = x.shape[-1] // 32
    xb = x.reshape(*orig_shape, nb, 32)
    amax = np.max(np.abs(xb), axis=-1)  # (..., nb)
    with np.errstate(divide="ignore"):
        exp = np.floor(np.log2(np.where(amax > 0.0, amax, 1.0))) - 2.0 + 127.0
    e = np.where(amax > 0.0, np.clip(exp, 0, 254), 0).astype(np.uint8)
    d = E8M0_HALF[e][..., None]
    scaled = np.where(d > 0.0, xb / d, np.float32(0.0))
    sign = (scaled < 0.0).astype(np.uint8) << 3
    mag = np.searchsorted(FP4_MIDPOINTS, np.abs(scaled)).astype(np.uint8)
    code = np.where(mag == 0, np.uint8(0), sign | mag)
    lo = code[..., :16]
    hi = code[..., 16:]
    out = np.empty((*orig_shape, nb, 17), dtype=np.uint8)
    out[..., 0] = e
    out[..., 1:] = lo | (hi << 4)
    return out


def _prune_expert_chunk(args):
    up_chunk, dn_chunk, f_new = args
    # up_chunk: (E_c, F_old, L/32, 17) uint8
    # dn_chunk: (E_c, L, F_old/32, 17) uint8
    ec, f_old, l_blk, _ = up_chunk.shape
    L = l_blk * 32
    up_out = np.empty((ec, f_new, l_blk, 17), dtype=np.uint8)
    dn_out = np.empty((ec, L, f_new // 32, 17), dtype=np.uint8)
    for i in range(ec):
        w1 = decode_mxfp4_block(up_chunk[i])  # (F_old, L)
        w2 = decode_mxfp4_block(dn_chunk[i])  # (L, F_old)
        w1_n2 = np.sum(w1 * w1, axis=1, dtype=np.float64)
        w2_n2 = np.sum(w2 * w2, axis=0, dtype=np.float64)
        score = (w1_n2 * w1_n2) * w2_n2
        keep = np.sort(np.argpartition(score, -f_new)[-f_new:])
        up_out[i] = up_chunk[i, keep]
        dn_out[i] = encode_mxfp4_block(w2[:, keep])
    return up_out, dn_out


def prune_moe_block(
    up_path: str,
    up_off: int,
    up_dims: tuple[int, ...],
    dn_path: str,
    dn_off: int,
    dn_dims: tuple[int, ...],
    f_new: int,
    workers: int,
) -> tuple[bytes, bytes]:
    L, F_old, E = up_dims
    if dn_dims != (F_old, L, E):
        raise ValueError(f"Unexpected dims {up_dims} vs {dn_dims}")
    up_sz = tensor_nbytes(T_MXFP4, up_dims)
    dn_sz = tensor_nbytes(T_MXFP4, dn_dims)
    with open(up_path, "rb") as fu:
        fu.seek(up_off)
        up_raw = np.frombuffer(fu.read(up_sz), dtype=np.uint8).reshape(
            E, F_old, L // 32, 17
        )
    with open(dn_path, "rb") as fd:
        fd.seek(dn_off)
        dn_raw = np.frombuffer(fd.read(dn_sz), dtype=np.uint8).reshape(
            E, L, F_old // 32, 17
        )

    chunk = max(1, E // workers)
    tasks = []
    for s in range(0, E, chunk):
        e = min(E, s + chunk)
        tasks.append((up_raw[s:e].copy(), dn_raw[s:e].copy(), f_new))
    with ProcessPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(_prune_expert_chunk, tasks))
    up_pruned = np.concatenate([r[0] for r in res], axis=0)
    dn_pruned = np.concatenate([r[1] for r in res], axis=0)
    return up_pruned.tobytes(), dn_pruned.tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--src", required=True, help="Input directory with bspar GGUF shards"
    )
    ap.add_argument(
        "--dst", required=True, help="Output directory for shrunk GGUF shards"
    )
    ap.add_argument("--workers", type=int, default=32)
    args = ap.parse_args()

    t_start = time.time()
    src_shards = sorted(
        glob.glob(os.path.join(args.src, "*-[0-9][0-9][0-9][0-9][0-9]-of-*.gguf"))
    )
    if not src_shards:
        raise ValueError(f"No GGUF shards found in {args.src}")
    os.makedirs(args.dst, exist_ok=True)

    # 1. Read all headers and index tensors across all shards
    shard_metas = []
    tensor_index = {}  # name -> (shard_path, abs_off, dims, ttype)
    for sp in src_shards:
        kvs, tensors, data_start = read_gguf_meta(sp)
        shard_metas.append((sp, kvs, tensors, data_start))
        for name, dims, ttype, rel_off in tensors:
            tensor_index[name] = (sp, data_start + rel_off, dims, ttype)

    # 2. Precompute pruned MoE blocks (only 15 blocks, ~15-30s total on 32 cores)
    pruned_cache: dict[str, tuple[tuple[int, ...], bytes]] = {}
    for blk, f_new in sorted(PRUNE_MAP.items()):
        t0 = time.time()
        up_name = f"blk.{blk}.ffn_up_exps.weight"
        dn_name = f"blk.{blk}.ffn_down_exps.weight"
        up_sp, up_off, up_dims, _ = tensor_index[up_name]
        dn_sp, dn_off, dn_dims, _ = tensor_index[dn_name]
        up_bytes, dn_bytes = prune_moe_block(
            up_sp, up_off, up_dims, dn_sp, dn_off, dn_dims, f_new, args.workers
        )
        L, F_old, E = up_dims
        pruned_cache[up_name] = ((L, f_new, E), up_bytes)
        pruned_cache[dn_name] = ((f_new, L, E), dn_bytes)
        saved_gib = (
            tensor_nbytes(T_MXFP4, up_dims)
            + tensor_nbytes(T_MXFP4, dn_dims)
            - len(up_bytes)
            - len(dn_bytes)
        ) / (1024**3)
        print(
            f"[prune] blk.{blk:2d}: {F_old} -> {f_new} (-{saved_gib:.2f} GiB) in {time.time() - t0:.1f}s",
            flush=True,
        )

    # 3. Rewrite each shard with updated headers, Q8_0 dense linears, and pruned MoE blocks
    q8_count = 0
    q8_saved = 0
    for si, (sp, kvs, tensors, data_start) in enumerate(shard_metas):
        t0 = time.time()
        base_name = os.path.basename(sp).replace(
            "-BF16-MXFP4-MTP-", "-Q8Dense-Pruned-MXFP4-MTP-"
        )
        out_path = os.path.join(args.dst, base_name)

        # Update nemochonk.expert_feed_forward_length in shard 0
        out_kvs = []
        for k, vt, raw_v in kvs:
            if k == "nemochonk.expert_feed_forward_length":
                et, cnt = struct.unpack("<IQ", raw_v[:12])
                arr = list(struct.unpack(f"<{cnt}I", raw_v[12:]))
                for blk, f_new in PRUNE_MAP.items():
                    arr[blk] = f_new
                raw_v = pack_u32_array(arr)
            out_kvs.append((k, vt, raw_v))

        # Plan output tensors & offsets
        out_tensors = []  # (name, new_dims, new_ttype, out_rel_off, mode)
        cur_off = 0
        for name, dims, ttype, rel_off in tensors:
            suf = ".".join(name.split(".")[2:]) if name.startswith("blk.") else name
            if name in pruned_cache:
                new_dims, blob = pruned_cache[name]
                new_ttype = T_MXFP4
                nbytes = len(blob)
                mode = ("pruned", name)
            elif (
                ttype == T_BF16
                and len(dims) == 2
                and suf in Q8_DENSE_SUFFIXES
                and dims[0] % 32 == 0
            ):
                new_dims = dims
                new_ttype = T_Q8_0
                nbytes = tensor_nbytes(T_Q8_0, dims)
                q8_count += 1
                q8_saved += tensor_nbytes(T_BF16, dims) - nbytes
                mode = ("q8", data_start + rel_off, tensor_nbytes(T_BF16, dims))
            else:
                new_dims = dims
                new_ttype = ttype
                nbytes = tensor_nbytes(ttype, dims)
                mode = ("copy", data_start + rel_off, nbytes)
            out_tensors.append((name, new_dims, new_ttype, cur_off, mode))
            cur_off = align_up(cur_off + nbytes, 32)

        # Write header + tensor payloads
        with open(sp, "rb") as fin, open(out_path, "wb") as fout:
            fout.write(
                struct.pack("<4sIQQ", b"GGUF", 3, len(out_tensors), len(out_kvs))
            )
            for k, vt, raw_v in out_kvs:
                kb = k.encode("utf-8")
                fout.write(
                    struct.pack("<Q", len(kb)) + kb + struct.pack("<I", vt) + raw_v
                )
            for name, new_dims, new_ttype, rel_off, _ in out_tensors:
                nb = name.encode("utf-8")
                fout.write(
                    struct.pack("<Q", len(nb)) + nb + struct.pack("<I", len(new_dims))
                )
                fout.write(struct.pack(f"<{len(new_dims)}Q", *new_dims))
                fout.write(struct.pack("<IQ", new_ttype, rel_off))
            pad = align_up(fout.tell(), 32) - fout.tell()
            if pad:
                fout.write(b"\x00" * pad)
            out_data_start = fout.tell()

            for name, new_dims, new_ttype, rel_off, mode in out_tensors:
                if fout.tell() != out_data_start + rel_off:
                    raise ValueError(
                        f"Offset mismatch for {name}: {fout.tell()} != {out_data_start + rel_off}"
                    )
                if mode[0] == "pruned":
                    blob = pruned_cache.pop(mode[1])[1]
                    fout.write(blob)
                elif mode[0] == "q8":
                    fin.seek(mode[1])
                    raw_bf16 = fin.read(mode[2])
                    fout.write(bf16_to_q8_0(raw_bf16, new_dims[0], new_dims[1]))
                else:
                    fin.seek(mode[1])
                    rem = mode[2]
                    while rem > 0:
                        buf = fin.read(min(rem, 64 * 1024 * 1024))
                        fout.write(buf)
                        rem -= len(buf)
                pad = align_up(fout.tell() - out_data_start, 32) - (
                    fout.tell() - out_data_start
                )
                if pad:
                    fout.write(b"\x00" * pad)

        sz_gib = os.path.getsize(out_path) / (1024**3)
        print(
            f"[shard {si + 1}/{len(shard_metas)}] wrote {base_name} ({sz_gib:.2f} GiB) in {time.time() - t0:.1f}s",
            flush=True,
        )

    # Copy tokenizer + LICENSE.md
    for extra in ("LICENSE.md",):
        src_e = os.path.join(args.src, extra)
        if os.path.isfile(src_e):
            shutil.copy2(src_e, os.path.join(args.dst, extra))
    tok_src = os.path.join(args.src, "maya-nemochonk")
    tok_dst = os.path.join(args.dst, "maya-nemochonk")
    if os.path.isdir(tok_src) and not os.path.exists(tok_dst):
        shutil.copytree(tok_src, tok_dst)

    print(
        f"\nDONE in {time.time() - t_start:.1f}s | Q8_0 dense: {q8_count} tensors (-{q8_saved / 1024**3:.2f} GiB) | Pruned: {len(PRUNE_MAP)} MoE blocks",
        flush=True,
    )


if __name__ == "__main__":
    main()
