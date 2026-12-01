#!/usr/bin/env python3
"""tools/make-primer-movie.py — render the sumonix primer movie.

Narration: Kokoro-82M (open weights, ONNX) via kokoro-onnx.
Footage:   static slides rendered with Pillow; terminal slides use text that was
           captured from real commands (see FOOTAGE below and docs/movie/footage/).
Music:     a very quiet synthesized pad under the narration (about -34 dBFS).
Output:    docs/movie/nix-sumo-primer.mp4, docs/movie/nix-sumo-primer.srt,
           docs/movie/script.md

Requirements (not installed by this repo):
    pip install kokoro-onnx soundfile numpy pillow
    ffmpeg on PATH
    Model files, from https://github.com/thewh1teagle/kokoro-onnx/releases
    (tag model-files-v1.0): kokoro-v1.0.onnx and voices-v1.0.bin, placed in
    --model-dir (default: $KOKORO_DIR or ./.kokoro).

Usage:
    python3 tools/make-primer-movie.py --model-dir /path/to/kokoro
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "movie"
FOOTAGE_DIR = OUT_DIR / "footage"
W, H = 1280, 720
SR = 24000
VOICE = "af_heart"
SPEED = 0.92

BG = (14, 17, 23)
FG = (230, 237, 243)
DIM = (139, 148, 158)
GREEN = (126, 231, 135)
BLUE = (121, 192, 255)
AMBER = (255, 203, 107)
PANEL = (27, 33, 43)

FONT_SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

# ---------------------------------------------------------------------------
# Footage: real command output, captured once and committed under docs/movie/footage
# ---------------------------------------------------------------------------
FOOTAGE = {
    "query": FOOTAGE_DIR / "query.txt",
    "gate": FOOTAGE_DIR / "gate.txt",
    "rules": FOOTAGE_DIR / "rules.txt",
    "config": FOOTAGE_DIR / "config.txt",
    "laziness": FOOTAGE_DIR / "laziness.txt",
    "proofcheck": FOOTAGE_DIR / "proofcheck.txt",
}

# ---------------------------------------------------------------------------
# The script. Each scene: slide spec + narration. Facts cited here come from
# README.md, container/README.md, AGENTS.md, docs/d3m/2026-11-22.md and the
# captured footage. Anything not in this checkout is labelled as such.
# ---------------------------------------------------------------------------
SCENES = [
    {
        "id": "title",
        "slide": {"type": "title",
                  "title": "sumonix",
                  "subtitle": "Proofs, Nix, and a NixOS system that checks itself",
                  "foot": "Narrated by Kokoro, a synthetic voice. Footage is rendered from repository output."},
        "text": "sumonix. A primer on proofs, Nix, and a NixOS system that checks itself. "
                "This video is narrated by a synthetic voice, and every terminal line on screen "
                "was captured from a command in this repository.",
    },
    {
        "id": "roadmap",
        "slide": {"type": "bullets", "title": "What we will cover",
                  "items": ["What Nix is, in the minimum you need",
                            "Ontological inference: facts, rules, and proofs",
                            "The NixOS gate, and the live loop called metavisor",
                            "What is planned, and what exists only in another machine's record"]},
        "text": "We will go in order. First, what Nix is, in the minimum you need. Then ontological "
                "inference, which is the part of this project that answers questions with proofs. "
                "Then the NixOS gate, and the live loop that watches a running machine. After that, "
                "the parts that exist only as plans, or as records from another machine. I will say "
                "which is which as we go.",
    },
    {
        "id": "nix",
        "slide": {"type": "bullets", "title": "Nix in one minute",
                  "items": ["A package is a function of its inputs",
                            "Its result lives at a path named by a hash of everything that went into it",
                            "Same inputs give the same path, so software can be compared by name",
                            "You never edit the store. You write a new expression, and Nix makes a new path"]},
        "text": "Nix describes software as expressions. A package is a function of its inputs, and its result "
                "is stored under a path whose name is a hash of everything that went into it. That place is "
                "the store. Two builds with the same inputs get the same path, so you can ask whether two "
                "machines hold the same software by comparing names. You never edit a file in the store. "
                "You write a new expression, and Nix makes a new path.",
    },
    {
        "id": "thunks",
        "slide": {"type": "diagram", "title": "Thunks: a value is a promise until something needs it",
                  "nodes": ["expression", "thunk", "forced when asked", "result"],
                  "note": "Only the options a question touches are evaluated."},
        "text": "Nix is lazy. When you write a value, Nix does not compute it yet. It records a thunk, which is a "
                "promise that says how to compute the value, and forces that thunk only when something needs the "
                "answer. That is why a configuration with thousands of options can be checked cheaply. Only the "
                "options a question touches get evaluated. sumo is written in pure Nix, so it inherits this.",
    },
    {
        "id": "laziness",
        "slide": {"type": "terminal", "title": "Laziness, on the command line",
                  "command": "nix eval --impure --expr 'let x = throw \"never forced\"; y = 1 + 1; in y'",
                  "file": "laziness", "lines": 4,
                  "note": "x is a thunk that would fail if forced. Only y is needed, so only y is computed."},
        "text": "Here is laziness on the command line. The expression binds x to a throw, which fails if it is forced, "
                "and binds y to one plus one. The result is two. The failing binding was never forced, so the error "
                "never happened. Cheap checks depend on this: a question forces only the values it needs.",
    },
    {
        "id": "inference",
        "slide": {"type": "diagram", "title": "Ontological inference, as this project uses it",
                  "nodes": ["declarations and observations", "facts", "Horn rules", "derived facts with proofs", "verdict"],
                  "note": "A conclusion is valid only as far as its proof goes."},
        "text": "sumonix turns declarations and observations into facts. A fact is a small statement. For example: "
                "nginx is a package, nginx depends on openssl, and openssl is vulnerable to a named CVE. Rules are "
                "Horn clauses: if these facts hold, then this new fact holds. The engine applies rules until nothing "
                "new follows, and records for every derived fact which rule fired and which facts it used. That "
                "record is the proof. Ontological here means the kinds of thing, such as package, service, or "
                "listener, are declared in the facts, and a conclusion counts only as far as its proof goes.",
    },
    {
        "id": "rules",
        "slide": {"type": "terminal", "title": "The rules are short, and universal",
                  "command": "cat rules.kif   # the four Horn clauses, one per line",
                  "file": "rules", "lines": 14,
                  "note": "Variables start with a question mark. Facts differ per machine; rules do not."},
        "text": "The rules file is short. Each rule is a Horn clause: conditions on the left, one conclusion on the right. "
                "The first two rules say that a direct dependency is a transitive one, and that transitivity chains. "
                "The third says a package is vulnerable if one of its transitive dependencies is. The fourth says a "
                "running service has a policy violation if it is vulnerable to a critical CVE. The question marks mark "
                "variables. Nothing is special-cased per machine. Rules are universal, and facts are per machine.",
    },
    {
        "id": "proof",
        "slide": {"type": "terminal", "title": "A real proof, from this checkout",
                  "command": "./bin/sumo query '(vulnerable nginx CVE-2026-9999)'",
                  "file": "query", "lines": 22,
                  "note": "Fixture facts: the curated demo scenario, not a scan of a live machine."},
        "text": "Here is a real query, run from this checkout. The goal is that nginx is vulnerable to CVE-2026-9999. "
                "The engine derives it. Read the tree from the bottom. Some facts are asserted: nginx is a package, "
                "it depends on openssl, and openssl is vulnerable. The fact that nginx depends on openssl transitively "
                "is derived by a rule. These facts are fixtures, the curated scenario the demo uses, not a scan of a "
                "running machine. If a fact has no proof, it is not an answer.",
    },
    {
        "id": "proofcheck",
        "slide": {"type": "terminal", "title": "Who checks the checker",
                  "command": "./nix-eval.sh --expr '(import ./proof-check.nix { file = ./proof.kif; })'",
                  "file": "proofcheck", "lines": 4,
                  "note": "proof-check.nix shares no code with the engine that produced proof.kif."},
        "text": "Now the trust question. A proof is only as good as its checker. proof-check.nix is a separate Nix file. "
                "It takes an exported proof and re-checks its steps itself. On this checkout it re-checks nine steps "
                "and reports that they pass. The checker shares no code with the engine, so a bug in the engine cannot "
                "quietly agree with itself.",
    },
    {
        "id": "flakes",
        "slide": {"type": "bullets", "title": "Flakes and NixOS modules",
                  "items": ["A flake names its inputs, and flake.lock pins them",
                            "A NixOS machine is one configuration: modules merged together",
                            "A module can assert a condition, and a failed assertion stops the build",
                            "The gate lifts a configuration into facts, then checks them against system.kif"]},
        "text": "Flakes name the inputs of a Nix project, and the lock file pins them, so the same lock gives the same "
                "build. A NixOS machine is a configuration: a set of modules, merged together into one result. A module "
                "can assert a condition, and a failed assertion stops the build. The gate takes a configuration, lifts "
                "it into facts, and checks those facts against the system's rules.",
    },
    {
        "id": "config",
        "slide": {"type": "terminal", "title": "The bad configuration, in its three files",
                  "command": "cat container/nixos/d1-bad.nix and the two modules it imports",
                  "file": "config", "lines": 9,
                  "note": "Nothing here is a hand-written fact. The gate derives its facts from these modules."},
        "text": "This is the bad configuration, in three files. The top file imports two modules. The first forces postgres "
                "to listen on every address. The second is a firewall that allows no TCP ports at all. Neither file "
                "states a fact about the machine. The gate derives the facts from the modules, which is why its proof "
                "names option paths rather than file names.",
    },
    {
        "id": "gate",
        "slide": {"type": "terminal", "title": "The NixOS gate refuses a contradicting configuration",
                  "command": "./bin/sumo gate --configuration container/nixos/d1-bad.nix   # exit 1",
                  "file": "gate", "lines": 20,
                  "note": "Flakes pin inputs in flake.lock; a NixOS machine is one configuration built from modules."},
        "text": "Flakes pin the inputs of a Nix project, so one lock file gives one build. In NixOS, a whole machine is "
                "one configuration, assembled from modules. The gate reads a configuration, lifts it into facts, and checks "
                "them against the system's rules. The configuration on screen is deliberately bad. It enables postgres, "
                "opens its listener to every address, and the firewall does not allow the port. The gate exits with status "
                "one, and names the option paths that contradict each other. The image build is gated as well, through a "
                "module assertion.",
    },
    {
        "id": "roles",
        "slide": {"type": "bullets", "title": "Discrete roles and joint roles",
                  "items": ["Discrete: one command answers one question from one set of facts, such as sumo query or sumo gate",
                            "Joint: a timer lifts observed state on each tick, and the checks run on what it saw",
                            "Both use the same rules, and both produce the same kind of proof"]},
        "text": "The pieces of this project play two kinds of role. In a discrete role, one command answers one question "
                "from one set of facts. sumo query and sumo gate are discrete. In a joint role, several parts cooperate "
                "over time. The metavisor timer lifts the observed state on each tick, and the drift check and the rogue "
                "listener check run on what it saw. Both roles use the same rules, and both produce the same kind of proof.",
    },
    {
        "id": "metavisor",
        "slide": {"type": "table", "title": "The metavisor live loop, as recorded in the container README",
                  "header": ["Scene", "What happens", "Recorded evidence"],
                  "rows": [["Gate", "A contradicting module is refused", "Exit 1, proof names two option paths"],
                           ["Drift", "Stop postgresql, one timer tick", "Status drift, a journal line, one events.jsonl line"],
                           ["Violation", "Listen on port 9999", "Next tick reports rogueListener, with proof"],
                           ["Repair", "Rank single-option edits", "Three patches, each re-lifted and re-gated in about 5 s"],
                           ["Rebuild", "Apply patch one", "System builds, gate passes, about 1.5 min"]]},
        "text": "The live loop runs inside a real NixOS system under Podman, with systemd as process one. The container "
                "README records five scenes. A gate refuses a bad module. Stopping postgres is seen as drift on the next "
                "timer tick. A process listening on port 9999 is reported as a rogue listener, with a proof. Repair ranks "
                "single-option edits, and each candidate is re-lifted and re-gated before anyone applies it. Applying the "
                "top patch rebuilds the system through the same gate. I did not re-run the container for this video, so "
                "these are the recorded results. The README is also honest about a limit: systemd reports degraded, "
                "because two kernel mounts fail in a rootless container.",
    },
    {
        "id": "repair",
        "slide": {"type": "diagram", "title": "Repair is proposed, re-gated, and then a human decides",
                  "nodes": ["ranked single-option edit", "re-lift the configuration", "re-gate", "human applies"],
                  "note": "Recorded run: applying the top patch rebuilt the system through the same gate, in about 1.5 minutes."},
        "text": "Repair is where the loop could act, and it is deliberately held back. sumo repair proposes single-option "
                "edits, and ranks them. Each candidate is re-lifted and re-gated, so a proposal has to pass the same gate "
                "as everything else. Then a human applies it. In the recorded run, applying the top patch rebuilt the "
                "system through the gate, in about a minute and a half.",
    },
    {
        "id": "events",
        "slide": {"type": "bullets", "title": "Events, tracing, and teach mode",
                  "items": ["Each metavisor tick appends findings to events.jsonl, one JSON object per line",
                            "A tracing ontology gives those events a shared vocabulary",
                            "Teach mode: a person confirms or rejects inferred events, and the marks curate the rules",
                            "Teach mode is not in this checkout. It is a planned direction."]},
        "text": "Each metavisor tick writes its findings to a log of events, one JSON object per line. That log is the raw "
                "material for what the project calls a tracing ontology, a shared vocabulary for events, so a machine can "
                "read a trace as well as a person. Teach mode is the planned step where a person confirms or rejects "
                "inferred events, and those confirmations curate the rules. I could not find teach mode in this checkout. "
                "It is a direction, not a feature yet.",
    },
    {
        "id": "oversight",
        "slide": {"type": "bullets", "title": "Oversight in three layers",
                  "items": ["A separate proof checker re-runs each certificate, rejects tampering, and shares no code with the engine",
                            "The gate blocks a build that contradicts the policy",
                            "Repairs are proposals. A human applies them",
                            "No language model sits in the reasoning path"]},
        "text": "Oversight has three layers. A separate proof checker re-runs each certificate and rejects tampering, "
                "and it shares no code with the engine that produced it. The gate stops a build that contradicts the policy. "
                "Repairs are proposals, and a human applies them. The README states that no language model is in the "
                "reasoning path, and that the test suite evaluates only.",
    },
    {
        "id": "status",
        "slide": {"type": "table", "title": "What is here, and what is only referenced",
                  "header": ["Item", "Where it stands"],
                  "rows": [["Sumo proof engine, pure Nix", "In this checkout. 27 eval-only tests (README)"],
                           ["NixOS container harness", "In this checkout. Recorded results; not re-run here"],
                           ["mlnix, built from mlir-nix", "D3M record, 22 Nov. 22 of 27 tests passed on one Mac"],
                           ["MLIR dialects", "Not in this checkout. Not shown in this video"],
                           ["TrikeShed D3M contract", "Named in the D3M record. Its document is not in this repo"],
                           ["Headless mlnixci", "Planned. Not in this checkout"],
                           ["Teach mode", "Planned. Not in this checkout"]]},
        "text": "MLIR is a compiler framework built from dialects, which are sets of typed operations at a chosen level. "
                "The notes describe build steps, such as turning a configuration into a derivation, becoming operations "
                "that lower to simpler ones, with each lowering traced. I found no MLIR dialect code in this checkout, so "
                "I am not showing one. The D3M record of 22 November describes mlnix, a Nix built from the mlir-nix work "
                "tree. On one Mac it passed 22 of 27 tests, and the five that failed needed a nixpkgs channel that was not "
                "on the search path. The public repository is named autonull slash sumonix. This checkout's branch is "
                "claude slash gifted-einstein.",
    },
    {
        "id": "headless",
        "slide": {"type": "bullets", "title": "Headless checks, and the plan for mlnixci",
                  "items": ["sumo and metavisor print JSON for machines, and tests run without a build",
                            "Repository rule: builds are CI-only",
                            "Planned: one continuous integration path, mlnixci, where the terminal gate also runs on every change",
                            "Gradual replacement of build tools is a plan. It is not shown here"]},
        "text": "sumo and metavisor can run without a screen. Their commands print JSON when asked, and the tests evaluate "
                "without building. The repository's agents file says builds are CI-only. The plan the notes describe, "
                "which this video calls mlnixci, is one continuous integration path, where the same gate that runs in a "
                "terminal also runs on every change. Replacing build tools gradually is part of that plan. It is not shown "
                "here, and I would not call it done.",
    },
    {
        "id": "induction",
        "slide": {"type": "bullets", "title": "A forward-looking induction, labelled as a forecast",
                  "items": ["Observation: every check in this video ends in a proof or a refusal",
                            "Pattern: where a check can be written as facts and rules, a separate program can re-check it",
                            "Forecast, not finding: build steps written this way are the candidates for gradual replacement"]},
        "text": "Here is a small induction, and I will label it as a forecast. In every check in this video, the output is "
                "a proof or a refusal. Where a check can be written as facts and rules, a separate program can re-check it. "
                "So the build steps that can be written this way are the natural candidates for gradual replacement. "
                "That is a forecast. The evidence in this checkout covers the checks, not yet the build steps.",
    },
    {
        "id": "close",
        "slide": {"type": "bullets", "title": "What is proven, and what is planned",
                  "items": ["Proven here: a proof engine, checked by an independent checker",
                            "Recorded: a gate that refuses contradicting NixOS configurations, and a loop that observed and repaired drift",
                            "Planned: teach mode, MLIR-level dialects, headless CI, and gradual replacement of build tools"]},
        "text": "So, what is proven today: a proof engine, checked by an independent checker, and a gate that refuses "
                "contradicting NixOS configurations. The container loop observed and repaired drift on its recorded run. "
                "What is planned: teach mode, MLIR-level dialects, headless continuous integration, and gradual replacement "
                "of build tools. Each planned item has a name in the notes, and none of them appears as footage here. "
                "Thank you.",
    },
]

# ---------------------------------------------------------------------------
# Slide rendering
# ---------------------------------------------------------------------------

def font(path, size):
    return ImageFont.truetype(path, size)


def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if draw.textlength(cand, font=fnt) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def header(draw, title):
    draw.rectangle([0, 0, W, 6], fill=GREEN)
    draw.text((64, 48), title, font=font(FONT_BOLD, 40), fill=FG)


def footer(draw, text):
    draw.text((64, H - 52), text, font=font(FONT_SANS, 20), fill=DIM)


def render_title(s, path):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((96, 230), s["title"], font=font(FONT_BOLD, 96), fill=GREEN)
    d.text((96, 360), s["subtitle"], font=font(FONT_SANS, 40), fill=FG)
    d.text((96, 470), "sumo · Nix · NixOS · metavisor", font=font(FONT_MONO, 26), fill=BLUE)
    footer(d, s["foot"])
    im.save(path)


def render_bullets(s, path):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    header(d, s["title"])
    y = 170
    fb = font(FONT_SANS, 34)
    for item in s["items"]:
        d.ellipse([72, y + 16, 88, y + 32], fill=GREEN)
        lines = wrap(d, item, fb, W - 80 - 150)
        for ln in lines:
            d.text((120, y), ln, font=fb, fill=FG)
            y += 46
        y += 26
    footer(d, "sumonix primer")
    im.save(path)


def render_diagram(s, path):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    header(d, s["title"])
    nodes = s["nodes"]
    fb = font(FONT_SANS, 30)
    n = len(nodes)
    per_row = min(n, 3)
    rows = [nodes[i:i + per_row] for i in range(0, n, per_row)]
    box_w, box_h, gap = 300, 130, 90
    y0 = 200
    for r_i, row in enumerate(rows):
        total = len(row) * box_w + (len(row) - 1) * gap
        x = (W - total) // 2
        y = y0 + r_i * (box_h + 90)
        for c_i, label in enumerate(row):
            fill = PANEL
            d.rounded_rectangle([x, y, x + box_w, y + box_h], radius=16, fill=fill, outline=BLUE, width=3)
            lines = wrap(d, label, fb, box_w - 30)
            ty = y + (box_h - len(lines) * 38) // 2
            for ln in lines:
                tw = d.textlength(ln, font=fb)
                d.text((x + (box_w - tw) / 2, ty), ln, font=fb, fill=FG)
                ty += 38
            if c_i < len(row) - 1:
                ax1, ax2, ay = x + box_w + 12, x + box_w + gap - 12, y + box_h // 2
                d.line([ax1, ay, ax2, ay], fill=AMBER, width=4)
                d.polygon([(ax2, ay - 9), (ax2, ay + 9), (ax2 + 14, ay)], fill=AMBER)
            x += box_w + gap
        if r_i < len(rows) - 1:
            # arrow from last box of this row down to first box of next row
            cx = (W // 2)
            d.line([cx, y + box_h + 8, cx, y + box_h + 60], fill=AMBER, width=4)
            d.polygon([(cx - 9, y + box_h + 60), (cx + 9, y + box_h + 60), (cx, y + box_h + 74)], fill=AMBER)
    if s.get("note"):
        note_lines = wrap(d, s["note"], font(FONT_SANS, 26), W - 160)
        ny = H - 150 - 34 * (len(note_lines) - 1)
        for ln in note_lines:
            d.text((80, ny), ln, font=font(FONT_SANS, 26), fill=DIM)
            ny += 34
    footer(d, "sumonix primer")
    im.save(path)


def render_terminal(s, path):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    header(d, s["title"])
    # command bar
    d.rounded_rectangle([64, 120, W - 64, 170], radius=10, fill=PANEL)
    d.text((84, 132), "$ " + s["command"], font=font(FONT_MONO, 22), fill=GREEN)
    # output panel
    fm = font(FONT_MONO, 19)
    raw = FOOTAGE[s["file"]].read_text(encoding="utf-8").splitlines()
    lines = []
    for ln in raw:
        ln = re.sub(r"\s{2,}", "  ", ln.rstrip())
        lines += wrap(d, ln, fm, W - 160) or [""]
    lines = lines[: s["lines"]]
    d.rounded_rectangle([64, 190, W - 64, H - 110], radius=10, outline=DIM, width=1)
    y = 206
    for ln in lines:
        d.text((84, y), ln, font=fm, fill=FG)
        y += 25
    if s.get("note"):
        d.text((64, H - 92), s["note"], font=font(FONT_SANS, 20), fill=AMBER)
    footer(d, "captured from the repository's own commands")
    im.save(path)


def render_table(s, path):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    header(d, s["title"])
    cols = [300, 400, W - 128 - 700]
    fh = font(FONT_BOLD, 24)
    fb = font(FONT_SANS, 22)
    y = 150
    x = 64
    for c, h in zip(cols, s["header"]):
        d.text((x + 12, y), h, font=fh, fill=BLUE)
        x += c
    y += 50
    d.line([64, y - 8, W - 64, y - 8], fill=DIM, width=1)
    for row in s["rows"]:
        x = 64
        row_h = 0
        cells = []
        for c, cell in zip(cols, row):
            ls = wrap(d, cell, fb, c - 24)
            cells.append((x, ls))
            row_h = max(row_h, len(ls) * 30)
            x += c
        for cx, ls in cells:
            yy = y
            for ln in ls:
                d.text((cx + 12, yy), ln, font=fb, fill=FG)
                yy += 30
        y += row_h + 18
        d.line([64, y - 9, W - 64, y - 9], fill=PANEL, width=1)
    footer(d, "sumonix primer")
    im.save(path)


RENDERERS = {"title": render_title, "bullets": render_bullets, "diagram": render_diagram,
             "terminal": render_terminal, "table": render_table}

# ---------------------------------------------------------------------------
# Audio
# ---------------------------------------------------------------------------

def synth(kokoro, text):
    samples, sr = kokoro.create(text, voice=VOICE, speed=SPEED, lang="en-us")
    assert sr == SR, sr
    return np.asarray(samples, dtype=np.float32)


def pad_track(n_samples):
    """A very quiet, slowly moving pad: three sine partials on a soft chord."""
    t = np.arange(n_samples, dtype=np.float32) / SR
    out = np.zeros(n_samples, dtype=np.float32)
    for freq, lfo in [(110.0, 0.05), (165.0, 0.07), (220.0, 0.04), (277.2, 0.06)]:
        amp = 0.5 + 0.5 * np.sin(2 * np.pi * lfo * t)
        out += (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32) * 0.25
    fade = np.ones(n_samples, dtype=np.float32)
    f_in, f_out = int(4 * SR), int(6 * SR)
    fade[:f_in] = np.linspace(0, 1, f_in)
    fade[-f_out:] = np.linspace(1, 0, f_out)
    out *= fade
    peak = np.max(np.abs(out)) or 1.0
    return out / peak * 0.02  # about -34 dBFS


def srt_time(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def caption_cues(text, start, dur):
    sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]
    total = sum(len(x) for x in sentences) or 1
    cues, t = [], start
    for sen in sentences:
        d = dur * len(sen) / total
        cues.append((t, t + d, sen))
        t += d
    return cues


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def read_srt(path):
    cues = []
    for block in Path(path).read_text(encoding="utf-8").strip().split("\n\n"):
        lines = block.splitlines()
        if len(lines) < 3:
            continue
        a, b = lines[1].split(" --> ")
        cues.append((srt_seconds(a), srt_seconds(b), " ".join(lines[2:])))
    return cues


def srt_seconds(t):
    h, m, rest = t.split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def build_site():
    """Write docs/index.html (GitHub Pages) and the WebVTT captions from the SRT."""
    cues = read_srt(OUT_DIR / "nix-sumo-primer.srt")
    total = cues[-1][1]
    # Scene start = the cue whose text matches the scene's first sentence, in order.
    starts, k = [], 0
    for scene in SCENES:
        first = re.split(r"(?<=[.!?])\s+", scene["text"].strip())[0]
        while k < len(cues) and cues[k][2] != first:
            k += 1
        starts.append(cues[k][0] if k < len(cues) else total)

    vtt = ["WEBVTT", ""]
    for a, b, text in cues:
        vtt += [f"{srt_vtt(a)} --> {srt_vtt(b)}", text, ""]
    (OUT_DIR / "nix-sumo-primer.vtt").write_text("\n".join(vtt), encoding="utf-8")

    def mmss(sec):
        return f"{int(sec // 60)}:{int(sec % 60):02d}"

    chapters, sections = [], []
    for i, (scene, t0) in enumerate(zip(SCENES, starts)):
        title = scene["slide"].get("title", scene["id"])
        chapters.append(f'<li><button type="button" data-t="{t0:.2f}">{mmss(t0)}</button> {html_escape(title)}</li>')
        sections.append(
            f'<div class="scene" id="s{i}"><h3><span class="t">{mmss(t0)}</span> {html_escape(title)}</h3>'
            f'<p>{html_escape(scene["text"])}</p></div>')

    page = (PAGE.replace("@@MINUTES@@", f"{total/60:.1f}")
                .replace("@@CHAPTERS@@", "\n".join(chapters))
                .replace("@@SECTIONS@@", "\n".join(sections)))
    (ROOT / "docs" / "index.html").write_text(page, encoding="utf-8")
    print(f"wrote docs/index.html and {OUT_DIR / 'nix-sumo-primer.vtt'} ({total/60:.1f} min, {len(SCENES)} chapters)")


def srt_vtt(t):
    return t.replace(",", ".") if isinstance(t, str) else srt_time(t).replace(",", ".")


def html_escape(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


PAGE = '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>nix-sumo-primer</title>\n<meta name="description" content="A narrated primer on sumonix: Nix, ontological inference, proofs, and the NixOS gate, with the recorded demos and the project\'s docs.">\n<style>\n:root { --bg:#0e1117; --fg:#e6edf3; --dim:#8b949e; --green:#7ee787; --blue:#79c0ff; --panel:#1b212b; --line:#30363d; }\n@media (prefers-color-scheme: light) {\n  :root:not([data-theme="dark"]) { --bg:#f6f8fa; --fg:#1f2328; --dim:#57606a; --green:#1a7f37; --blue:#0969da; --panel:#ffffff; --line:#d0d7de; }\n}\n:root[data-theme="light"] { --bg:#f6f8fa; --fg:#1f2328; --dim:#57606a; --green:#1a7f37; --blue:#0969da; --panel:#ffffff; --line:#d0d7de; }\n:root[data-theme="dark"] { --bg:#0e1117; --fg:#e6edf3; --dim:#8b949e; --green:#7ee787; --blue:#79c0ff; --panel:#1b212b; --line:#30363d; }\n* { box-sizing: border-box; }\nhtml { scroll-behavior: smooth; }\nbody { margin:0; background:var(--bg); color:var(--fg); font:16px/1.6 system-ui, -apple-system, "Segoe UI", sans-serif; }\na { color: var(--blue); }\nnav { position: sticky; top: 0; z-index: 5; background: var(--bg); border-bottom: 1px solid var(--line); }\nnav .in { max-width: 1040px; margin: 0 auto; padding: 8px 16px; display: flex; gap: 16px; flex-wrap: wrap; align-items: baseline; }\nnav .brand { color: var(--green); font-weight: 700; margin-right: auto; font-family: ui-monospace, Menlo, monospace; }\nnav a { text-decoration: none; color: var(--dim); }\nnav a:hover { color: var(--fg); }\nmain { max-width: 1040px; margin: 0 auto; padding: 16px; }\nh1 { color: var(--green); font-size: clamp(2rem, 6vw, 3.2rem); margin: 0.5em 0 0.2em; line-height: 1.1; }\nh2 { color: var(--blue); margin: 2.2em 0 0.5em; scroll-margin-top: 56px; }\nh3 { margin: 0 0 0.3em; font-size: 1.05rem; }\nh3 .t { color: var(--dim); font-family: ui-monospace, Menlo, monospace; font-size: 0.9rem; margin-right: 0.5em; }\n.lede { color: var(--dim); font-size: 1.1rem; max-width: 46em; }\nvideo { width: 100%; height: auto; background:#000; border-radius: 8px; display:block; }\nimg { max-width: 100%; height: auto; border-radius: 8px; border: 1px solid var(--line); display: block; }\nfigure { margin: 0 0 20px; }\nfigcaption { color: var(--dim); font-size: 0.92rem; margin-top: 6px; }\nol.chapters { list-style: none; padding: 0; columns: 2 280px; }\nol.chapters li { margin: 0 0 0.4em; break-inside: avoid; }\nbutton { font: inherit; color: var(--blue); background: var(--panel); border: 1px solid var(--line); border-radius: 6px; padding: 0 6px; cursor: pointer; font-family: ui-monospace, Menlo, monospace; }\n.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 12px; }\n.card { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 12px 16px; }\n.card a.t { font-weight: 600; text-decoration: none; }\n.card p { margin: 4px 0 0; color: var(--dim); font-size: 0.95rem; }\n.scene { background: var(--panel); border-radius: 8px; padding: 12px 16px; margin: 10px 0; }\n.scene p { margin: 0; }\ndetails > summary { cursor: pointer; color: var(--blue); }\nfooter { color: var(--dim); font-size: 0.9rem; margin: 3em 0 2em; border-top: 1px solid var(--line); padding-top: 12px; }\ncode { font-family: ui-monospace, Menlo, monospace; }\n</style>\n</head>\n<body>\n<nav><div class="in">\n<span class="brand">nix-sumo-primer</span>\n<a href="#primer">Primer</a>\n<a href="#chapters">Chapters</a>\n<a href="#run">See it run</a>\n<a href="#read">Read more</a>\n<a href="#script">Script</a>\n<a href="#limits">Limits</a>\n</div></nav>\n<main>\n<section id="primer">\n<h1>nix-sumo-primer</h1>\n<p class="lede">A narrated primer, about @@MINUTES@@ minutes, on Nix, ontological inference, proofs, and the NixOS gate in sumonix. The narration is a synthetic voice (Kokoro-82M). Every terminal shot is output captured from a command in this repository.</p>\n<video controls preload="metadata" src="movie/nix-sumo-primer.mp4" aria-label="nix-sumo-primer, narrated video">\n  <track kind="captions" src="movie/nix-sumo-primer.vtt" srclang="en" label="English" default>\n  Your browser cannot play this video. The <a href="movie/nix-sumo-primer.mp4">MP4 is here</a>, and the <a href="movie/nix-sumo-primer.srt">captions</a> and <a href="movie/script.md">script</a> are alongside it.\n</video>\n</section>\n\n<h2 id="chapters">Chapters</h2>\n<ol class="chapters">\n@@CHAPTERS@@\n</ol>\n\n<h2 id="run">See it run</h2>\n<p class="lede">Recorded from the repository\'s own tools, so the video\'s claims can be checked against the real output.</p>\n<figure>\n  <img src="demo/tour.gif" alt="sumo walkthrough: live facts from the host, the fixture scenario and its proof, the capability atlas, what-if flips, the policy gate refusing the build, an independent proof check, and the dashboard">\n  <figcaption>The tour from <code>tools/tour.sh</code>: facts, a proof, the capability atlas, what-if flips, the gate refusing a build, an independent proof check, and the dashboard.</figcaption>\n</figure>\n<figure>\n  <img src="demo/dashboard.png" alt="The sumo terminal dashboard">\n  <figcaption>The terminal dashboard, rendered by <code>tools/shot.sh</code>.</figcaption>\n</figure>\n<p>Raw asciinema recordings: <a href="demo/tour.cast">tour.cast</a> and <a href="demo/metavisor-tour.cast">metavisor-tour.cast</a>.</p>\n\n<h2 id="read">Read more</h2>\n<div class="grid">\n  <div class="card"><a class="t" href="https://github.com/jnorthrup/sumo-nix/blob/master/docs/pick-your-ai-os.md">Pick Your AI OS</a><p>One idea: keep a project\'s knowledge the way NixOS keeps a computer. Declared in files, pinned by hash, checked before it takes effect.</p></div>\n  <div class="card"><a class="t" href="https://github.com/jnorthrup/sumo-nix/blob/master/README.md">README</a><p>Quick start, architecture, the CLI cheatsheet, extensions and coverage.</p></div>\n  <div class="card"><a class="t" href="https://github.com/jnorthrup/sumo-nix/blob/master/container/README.md">The NixOS container harness</a><p>A real NixOS system under Podman, and what its metavisor scenes verified.</p></div>\n  <div class="card"><a class="t" href="https://github.com/jnorthrup/sumo-nix/blob/master/AGENTS.md">AGENTS.md</a><p>How to develop the repo: the two store mechanisms and why they must not be mixed.</p></div>\n  <div class="card"><a class="t" href="https://github.com/jnorthrup/sumo-nix/blob/master/docs/d3m/2026-11-22.md">D3M record, 22 November</a><p>The merge record that mentions mlnix and the five tests that need a nixpkgs channel. Earlier records: <a href="https://github.com/jnorthrup/sumo-nix/blob/master/docs/d3m/2026-11-17.md">17 Nov</a>, <a href="https://github.com/jnorthrup/sumo-nix/blob/master/docs/d3m/2026-11-19.md">19 Nov</a>.</p></div>\n</div>\n\n<h2 id="script">Script</h2>\n<details>\n<summary>Show the full narration, scene by scene</summary>\n@@SECTIONS@@\n</details>\n\n<h2 id="limits">What is not in this video</h2>\n<p>MLIR dialects, TrikeShed, mlnix, the headless mlnixci path and teach mode are not in this checkout. They are named in the notes and the D3M record, and the video labels them as referenced or planned, not shown running. The NixOS container results are as recorded in the container README; they were not re-run for the video.</p>\n\n<footer>\nBuilt from <code>tools/make-primer-movie.py</code>. Footage: <code>docs/movie/footage/</code>.\n</footer>\n</main>\n<script>\ndocument.querySelectorAll(\'button[data-t]\').forEach(function (b) {\n  b.addEventListener(\'click\', function () {\n    var v = document.querySelector(\'video\');\n    v.currentTime = parseFloat(b.dataset.t);\n    v.play();\n    v.scrollIntoView({ behavior: \'smooth\', block: \'center\' });\n  });\n});\n</script>\n</body>\n</html>\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", default=os.environ.get("KOKORO_DIR", str(ROOT / ".kokoro")))
    ap.add_argument("--work", default=None, help="scratch directory (default: a temp dir)")
    ap.add_argument("--site-only", action="store_true",
                    help="rebuild docs/index.html and the VTT from the existing SRT, without rendering")
    args = ap.parse_args()
    if args.site_only:
        build_site()
        return 0

    from kokoro_onnx import Kokoro

    model_dir = Path(args.model_dir)
    kokoro = Kokoro(str(model_dir / "kokoro-v1.0.onnx"), str(model_dir / "voices-v1.0.bin"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    work = Path(args.work) if args.work else Path(tempfile.mkdtemp(prefix="primer-"))
    (work / "slides").mkdir(parents=True, exist_ok=True)
    (work / "segs").mkdir(parents=True, exist_ok=True)

    gap = np.zeros(int(0.7 * SR), dtype=np.float32)
    tail = np.zeros(int(1.4 * SR), dtype=np.float32)
    narr_parts, seg_specs, cues = [], [], []
    clock = 0.0
    for i, scene in enumerate(SCENES):
        voice = synth(kokoro, scene["text"])
        block = np.concatenate([voice, tail])
        narr_parts.append(block)
        dur = len(block) / SR
        cues += caption_cues(scene["text"], clock, len(voice) / SR)
        slide = work / "slides" / f"{i:02d}.png"
        RENDERERS[scene["slide"]["type"]](scene["slide"], slide)
        seg_specs.append((slide, dur))
        clock += dur
        narr_parts.append(gap)
        clock += len(gap) / SR
        print(f"scene {i:02d} {scene['id']:<10} {dur:6.1f}s", flush=True)

    narration = np.concatenate(narr_parts)
    total = len(narration) / SR
    mix = narration + pad_track(len(narration))
    mix = np.clip(mix, -1.0, 1.0)
    wav = work / "audio.wav"
    sf.write(str(wav), mix, SR, subtype="PCM_16")

    # Per-scene video segments, held on the still slide for each scene's duration.
    seg_files = []
    for i, (slide, dur) in enumerate(seg_specs):
        seg = work / "segs" / f"{i:02d}.mp4"
        run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "2", "-i", str(slide),
             "-t", f"{dur:.3f}", "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
             "-r", "2", "-vf", "scale=1280:720", str(seg)])
        seg_files.append(seg)
    concat = work / "concat.txt"
    concat.write_text("".join(f"file '{p}'\n" for p in seg_files), encoding="utf-8")
    video = work / "video.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat),
         "-c", "copy", str(video)])

    out_mp4 = OUT_DIR / "nix-sumo-primer.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-i", str(wav),
         "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
         "-movflags", "+faststart", "-t", f"{total:.3f}", str(out_mp4)])

    srt_lines = []
    for n, (a, b, text) in enumerate(cues, 1):
        srt_lines.append(f"{n}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n")
    (OUT_DIR / "nix-sumo-primer.srt").write_text("\n".join(srt_lines), encoding="utf-8")

    md = ["# nix-sumo-primer: narration script", "",
          "Generated by `tools/make-primer-movie.py`. Narration: Kokoro-82M, voice "
          f"`{VOICE}`, speed {SPEED}. Total length about {total/60:.1f} minutes.", ""]
    for i, scene in enumerate(SCENES, 1):
        md += [f"## {i}. {scene['slide'].get('title', scene['id'])}", "", scene["text"], ""]
    (OUT_DIR / "script.md").write_text("\n".join(md), encoding="utf-8")

    print(f"wrote {out_mp4} ({total/60:.2f} min, {out_mp4.stat().st_size/1e6:.1f} MB)")
    print(f"wrote {OUT_DIR / 'nix-sumo-primer.srt'} and {OUT_DIR / 'script.md'}")


if __name__ == "__main__":
    sys.exit(main())
