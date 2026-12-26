"""Tests for backend variant metadata helpers."""

from backend.model_variants import (
    backend_variant_id,
    copy_backend_variant,
    migrate_backend_variant,
)


def test_backend_variant_id_replaces_existing_backend_suffix():
    assert backend_variant_id("qwen-cuda", "rocm") == "qwen-rocm"
    assert backend_variant_id("qwen-rocm", "cuda") == "qwen-cuda"
    assert backend_variant_id("qwen", "maya") == "qwen-maya"
    assert backend_variant_id("qwen-maya", "strata") == "qwen-strata"


def test_copy_backend_variant_preserves_model_source_and_changes_identity():
    source = {
        "family": "qwen-rocm",
        "alias": "qwen-rocm",
        "model_name": "Qwen",
        "backend": "rocm",
        "model_path": "/models/qwen.gguf",
        "hf_repo": "Org/Qwen",
        "hf_file": "qwen.gguf",
        "config": {"backend": "rocm", "visible_devices": "0", "tensor_split": "1,1"},
    }

    copied = copy_backend_variant(source, "maya")

    assert copied["family"] == "qwen-maya"
    assert copied["alias"] == "qwen-maya"
    assert copied["backend"] == "maya"
    assert copied["model_name"] == "Qwen (Maya)"
    assert copied["model_path"] == "/models/qwen.gguf"
    assert copied["hf_repo"] == "Org/Qwen"
    assert copied["hf_file"] == "qwen.gguf"
    assert copied["config"]["backend"] == "maya"
    assert copied["config"]["tensor_split"] == "1,1"


def test_migrate_backend_variant_adds_missing_suffix():
    source = {"family": "qwen", "alias": "qwen", "backend": "cuda", "config": {}}

    migrated = migrate_backend_variant(source)

    assert migrated["family"] == "qwen-cuda"
    assert migrated["alias"] == "qwen-cuda"
    assert migrated["backend"] == "cuda"
    assert migrated["config"]["backend"] == "cuda"


def test_copy_backend_variant_cuda_label():
    source = {
        "family": "qwen",
        "alias": "qwen",
        "model_name": "Qwen",
        "backend": "rocm",
    }

    copied = copy_backend_variant(source, "cuda")

    assert copied["family"] == "qwen-cuda"
    assert copied["model_name"] == "Qwen (CUDA)"
    assert copied["config"]["backend"] == "cuda"
