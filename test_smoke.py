"""Smoke test for reduced-dose-doacs-vte-demo.

Verifies that the shipped HTML assets are well-formed (UTF-8 decodable,
no BOM, balanced div tags, no literal </script> inside script blocks,
no unfilled placeholder tokens, no hardcoded local paths) and that the
embedded JSON data object contains the expected primary result fields.
"""

import re
import json
import os
import pathlib

ROOT = pathlib.Path(__file__).parent


def read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


HTML_FILES = [
    ROOT / "index.html",
    ROOT / "e156-submission" / "index.html",
    ROOT / "e156-submission" / "assets" / "dashboard.html",
]


def test_no_bom():
    for p in HTML_FILES:
        raw = read_bytes(p)
        assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {p.name}"


def test_utf8_decodable():
    for p in HTML_FILES:
        raw = read_bytes(p)
        raw.decode("utf-8")  # raises if not valid UTF-8


def test_div_balance():
    for p in HTML_FILES:
        content = read_text(p)
        opens = len(re.findall(r"<div[\s>]", content))
        closes = len(re.findall(r"</div>", content))
        assert opens == closes, f"Div imbalance in {p.name}: {opens} open vs {closes} close"


def test_no_script_tag_in_script_block():
    """Literal </script> inside a <script> block would break the HTML parser."""
    for p in HTML_FILES:
        content = read_text(p)
        script_blocks = re.findall(r"<script[^>]*>(.*?)</script>", content, re.DOTALL)
        for block in script_blocks:
            assert "</script>" not in block, f"Literal </script> inside script block in {p.name}"


def test_no_unfilled_placeholders():
    for p in HTML_FILES:
        content = read_text(p)
        placeholders = re.findall(r"\{\{[^}]+\}\}|REPLACE_ME|__PLACEHOLDER__", content)  # sentinel:skip-line
        assert not placeholders, f"Unfilled placeholders in {p.name}: {placeholders}"


def test_no_hardcoded_local_paths_in_html():
    for p in HTML_FILES:
        content = read_text(p)
        # Allow C:\\ only inside script strings that are metadata (config.json is not shipped)
        matches = re.findall(r"C:\\\\[A-Za-z]|C:/[A-Za-z]|/home/[a-z]", content)
        assert not matches, f"Hardcoded local path in {p.name}: {matches}"


def test_config_json_fields():
    config_path = ROOT / "e156-submission" / "config.json"
    with open(config_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["title"], "config.json: title must be non-empty"
    assert data["primary_estimand"], "config.json: primary_estimand must be present"
    assert isinstance(data["study_count"], int) and data["study_count"] >= 1
    assert isinstance(data["participant_count"], int) and data["participant_count"] >= 1
    assert len(data["sentences"]) == 7, "config.json: must have exactly 7 sentences"


def test_primary_result_values():
    """Verify pooled effect estimates are plausible (RR < 1 = risk reduction)."""
    config_path = ROOT / "e156-submission" / "config.json"
    with open(config_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    pooled = data["primary_plot"]["pooled"]
    rr = pooled["effect"]
    lower = pooled["lower"]
    upper = pooled["upper"]
    assert 0 < lower < rr < upper, f"Pooled RR CI ordering invalid: {lower} {rr} {upper}"
    assert lower > 0, "Lower CI must be positive for a risk ratio"
    # The body states RR=0.49 (0.29-0.81); check it is in the right ballpark
    assert abs(rr - 0.49) < 0.01, f"Pooled RR should be ~0.49, got {rr}"
    assert abs(lower - 0.29) < 0.01, f"Lower CI should be ~0.29, got {lower}"
    assert abs(upper - 0.81) < 0.01, f"Upper CI should be ~0.81, got {upper}"


def test_source_identifier_in_dashboard():
    """dashboard.html must contain a resolvable source identifier for its quantitative claims."""
    content = read_text(ROOT / "e156-submission" / "assets" / "dashboard.html")
    has_pubmed = "pubmed.ncbi.nlm.nih.gov" in content or "PMID" in content
    has_doi = "doi.org" in content or "doi:" in content.lower()
    has_nct = bool(re.search(r"NCT\d+", content))
    assert has_pubmed or has_doi or has_nct, (
        "dashboard.html has quantitative claims but no source identifier (PMID/DOI/NCT)"
    )


def test_e156_protocol_has_source():
    """E156-PROTOCOL.md must carry a source identifier alongside its quantitative claims."""
    content = read_text(ROOT / "E156-PROTOCOL.md")
    has_url = "http" in content
    has_pmid = "PMID" in content or "pubmed" in content.lower()
    assert has_url or has_pmid, (
        "E156-PROTOCOL.md has quantitative claims but no source URL/PMID"
    )
