"""End-to-end verification suite for the VRModmaker workflow."""

from __future__ import annotations

import hashlib
import json
import re
import struct
import subprocess
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
VENV_PYTHON = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
VRMOD_CLI = REPO_ROOT / "vrmod.py"
SKILLS_DIR = REPO_ROOT / ".agents" / "skills"
CLAUDE_SKILLS_DIR = REPO_ROOT / ".claude" / "skills"

EXPECTED_SKILLS = (
    "vr-mod-research",
    "vr-game-design",
    "vr-controls-design",
    "vr-mod-test-harness",
    "vr-feedback-loop",
    "vr-mod-game-patches",
    "vr-mod-release",
    "vr-playbook-lookup",
)

COPIED_UPSTREAM_SKILLS = (
    "vr-mod-research",
    "vr-controls-design",
    "vr-mod-test-harness",
    "vr-mod-game-patches",
    "vr-mod-release",
)

_MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#\s]+)(?:#[^)\s]+)?\)")


def _make_minimal_pe(path: Path, machine: int, extra_ascii: bytes = b"") -> str:
    """Create a tiny valid MZ/PE file with the requested COFF machine type."""
    buf = bytearray(0x200)
    buf[0:2] = b"MZ"
    struct.pack_into("<I", buf, 0x3C, 0x80)
    buf[0x80:0x84] = b"PE\x00\x00"
    struct.pack_into("<H", buf, 0x84, machine)
    data = bytes(buf) + extra_ascii
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def _dir_snapshot(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts and p.suffix.lower() not in {".pyc", ".pyo"}
    }


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(VENV_PYTHON), str(VRMOD_CLI), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )


class TestSkillsAndHygiene(unittest.TestCase):
    def test_expected_skills_frontmatter_and_sync(self) -> None:
        self.assertEqual(
            sorted(p.name for p in SKILLS_DIR.iterdir() if p.is_dir()),
            sorted(EXPECTED_SKILLS),
        )
        self.assertEqual(
            sorted(p.name for p in CLAUDE_SKILLS_DIR.iterdir() if p.is_dir()),
            sorted(EXPECTED_SKILLS),
        )
        for skill in EXPECTED_SKILLS:
            a_dir = SKILLS_DIR / skill
            c_dir = CLAUDE_SKILLS_DIR / skill
            skill_md = (a_dir / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(skill_md.startswith("---\n"), f"{skill}/SKILL.md missing YAML frontmatter")
            end = skill_md.find("\n---", 4)
            self.assertGreater(end, 4, f"{skill}/SKILL.md unterminated YAML frontmatter")
            fm = skill_md[4:end]
            self.assertIn(f"name: {skill}", fm)
            self.assertIn("description:", fm)
            self.assertEqual(_dir_snapshot(a_dir), _dir_snapshot(c_dir), f"Mirror mismatch for {skill}")

    def test_no_broken_relative_markdown_links(self) -> None:
        broken: list[str] = []
        for md_file in SKILLS_DIR.rglob("*.md"):
            text = md_file.read_text(encoding="utf-8")
            for match in _MD_LINK_RE.finditer(text):
                target = match.group(1)
                if target.startswith(("http://", "https://", "mailto:", "file://")):
                    continue
                resolved = (md_file.parent / target).resolve()
                if not resolved.exists():
                    broken.append(f"{md_file.relative_to(REPO_ROOT)} -> {target}")
        self.assertEqual(broken, [], f"Broken relative links found: {broken}")

    def test_no_voice_artifacts_or_upstream_references(self) -> None:
        for base in (SKILLS_DIR, CLAUDE_SKILLS_DIR):
            self.assertFalse((base / "vr-playtest-loop").exists())
            self.assertEqual(list(base.rglob("voice_capture.py")), [])
            self.assertEqual(list(base.rglob("interleave.py")), [])
        forbidden = re.compile(r"vr-playtest-loop|voice_capture|faster_whisper", re.IGNORECASE)
        for skill in COPIED_UPSTREAM_SKILLS:
            for path in (SKILLS_DIR / skill).rglob("*"):
                if path.is_file() and path.suffix.lower() in {".md", ".py", ".txt", ".json"}:
                    text = path.read_text(encoding="utf-8", errors="ignore")
                    self.assertIsNone(
                        forbidden.search(text),
                        f"Forbidden voice reference in {path.relative_to(REPO_ROOT)}",
                    )


class TestDetectionAndScaffolding(unittest.TestCase):
    def test_detect_pe_and_engines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Unreal Engine x64 + D3D12
            ue_dir = root / "ue_game"
            (ue_dir / "Engine" / "Binaries").mkdir(parents=True)
            ue_sha = _make_minimal_pe(
                ue_dir / "Demo-Win64-Shipping.exe",
                0x8664,
                b"\x00d3d12.dll\x00d3d11.dll\x00",
            )
            proc = _run_cli("detect", str(ue_dir), "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            res = json.loads(proc.stdout)
            self.assertEqual(res["arch"], "x64")
            self.assertEqual(res["exe_sha256"], ue_sha)
            self.assertEqual(res["engine"], "Unreal Engine")
            self.assertEqual(res["recommended_route"], "uevr-companion")
            self.assertIn("D3D12", res["graphics_apis"])

            # 2. Unity-IL2CPP x64
            il2cpp_dir = root / "unity_il2cpp"
            il2cpp_sha = _make_minimal_pe(il2cpp_dir / "Game.exe", 0x8664, b"\x00d3d11.dll\x00")
            (il2cpp_dir / "UnityPlayer.dll").write_bytes(b"stub")
            (il2cpp_dir / "GameAssembly.dll").write_bytes(b"stub")
            res = json.loads(_run_cli("detect", str(il2cpp_dir), "--json").stdout)
            self.assertEqual(res["exe_sha256"], il2cpp_sha)
            self.assertEqual(res["engine"], "Unity-IL2CPP")
            self.assertEqual(res["recommended_route"], "unity-uuvr-hybrid")

            # 3. Unity-Mono x86
            mono_dir = root / "unity_mono"
            _make_minimal_pe(mono_dir / "OldGame.exe", 0x014C, b"\x00d3d9.dll\x00")
            (mono_dir / "UnityPlayer.dll").write_bytes(b"stub")
            (mono_dir / "OldGame_Data" / "Managed").mkdir(parents=True)
            res = json.loads(_run_cli("detect", str(mono_dir), "--json").stdout)
            self.assertEqual(res["arch"], "x86")
            self.assertEqual(res["engine"], "Unity-Mono")
            self.assertIn("D3D9", res["graphics_apis"])

            # 4. Custom engine D3D11 + EasyAntiCheat warning
            custom_dir = root / "custom_eac"
            _make_minimal_pe(
                custom_dir / "Custom.exe",
                0x8664,
                b"\x00d3d11.dll\x00openvr_api.dll\x00",
            )
            (custom_dir / "EasyAntiCheat").mkdir()
            (custom_dir / "start_protected_game.exe").write_bytes(b"MZ")
            res = json.loads(_run_cli("detect", str(custom_dir), "--json").stdout)
            self.assertEqual(res["engine"], "Custom / Unknown")
            self.assertEqual(res["recommended_route"], "vrframework-re-owned")
            self.assertIn("EasyAntiCheat", res["anticheat"])
            self.assertIn("OpenVR", res["existing_vr"])
            self.assertTrue(any("EasyAntiCheat" in w for w in res["warnings"]))

    def test_init_and_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ue_dir = root / "fake_ue"
            (ue_dir / "Engine" / "Binaries").mkdir(parents=True)
            _make_minimal_pe(ue_dir / "Sample-Win64-Shipping.exe", 0x8664, b"\x00d3d12.dll\x00")
            games_root = root / "games"

            proc = _run_cli(
                "init",
                "demo-game",
                "--name",
                "Demo Game",
                "--game-dir",
                str(ue_dir),
                "--games-root",
                str(games_root),
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)

            game_ws = games_root / "demo-game"
            for name in (
                "AGENTS.md",
                "CLAUDE.md",
                "STATUS.md",
                "TARGET_PROFILE.md",
                "RESEARCH.md",
                "GAMEPLAY_ANALYSIS.md",
                "VR_DESIGN.md",
                "CONTROLS.md",
                "DECISIONS.md",
                "BUGS.md",
            ):
                content = (game_ws / name).read_text(encoding="utf-8")
                self.assertNotIn("{{", content, f"Unresolved placeholder in {name}")
            self.assertIn("anti-nausea", (game_ws / "CONTROLS.md").read_text(encoding="utf-8").lower())
            self.assertIn("subagent", (game_ws / "VR_DESIGN.md").read_text(encoding="utf-8").lower())
            self.assertIn("core gameplay loop", (game_ws / "GAMEPLAY_ANALYSIS.md").read_text(encoding="utf-8").lower())
            self.assertIn("pre-qa implementation compliance", (game_ws / "STATUS.md").read_text(encoding="utf-8").lower())
            self.assertTrue((game_ws / "mod").is_dir())
            self.assertTrue((game_ws / "runs").is_dir())

            st = _run_cli("status", "--games-root", str(games_root))
            self.assertEqual(st.returncode, 0, st.stderr)
            self.assertIn("[demo-game]", st.stdout)
            self.assertIn("uevr-companion", st.stdout)


class TestPlaybookAndStereoHarness(unittest.TestCase):
    def test_playbook_lookup(self) -> None:
        sym = _run_cli("lookup", "--symptom", "canted", "--json")
        self.assertEqual(sym.returncode, 0, sym.stderr)
        sym_data = json.loads(sym.stdout)
        self.assertGreater(len(sym_data["symptom"]["failure_atlas"]), 0)

        pat = _run_cli("lookup", "--pattern", "CAM-001", "--json")
        self.assertEqual(pat.returncode, 0, pat.stderr)
        pat_data = json.loads(pat.stdout)
        self.assertGreater(len(pat_data["pattern"]["matches"]), 0)

        pa = _run_cli("lookup", "--engine", "unreal", "--api", "d3d11", "--json")
        self.assertEqual(pa.returncode, 0, pa.stderr)
        pa_data = json.loads(pa.stdout)
        self.assertNotIn("error", pa_data["prior_art"])
        self.assertGreater(len(pa_data["prior_art"]["matches"]), 0)

        gd = _run_cli("lookup", "--guide", "stereo", "--json")
        self.assertEqual(gd.returncode, 0, gd.stderr)
        gd_data = json.loads(gd.stdout)
        self.assertGreater(len(gd_data["guide"]["matches"]), 0)
        self.assertTrue(any("vrframework" in m["file"] for m in gd_data["guide"]["matches"]))

        ct = _run_cli("lookup", "--controls", "takeover", "--json")
        self.assertEqual(ct.returncode, 0, ct.stderr)
        ct_data = json.loads(ct.stdout)
        self.assertGreater(len(ct_data["controls"]["matches"]), 0)
        self.assertTrue(any("vr-controls-design" in m["file"] for m in ct_data["controls"]["matches"]))

    def test_verify_stereo_frame_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            rng = np.random.default_rng(42)
            h, w = 256, 512
            # Smooth multi-frequency background covering the frame (shift 0 px)
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
            wave = (
                128.0
                + 45.0 * np.sin(xx * 2.0 * np.pi / 64.0) * np.cos(yy * 2.0 * np.pi / 53.0)
                + 30.0 * np.sin((xx + yy) * 2.0 * np.pi / 37.0)
                + 20.0 * np.cos((xx - 0.7 * yy) * 2.0 * np.pi / 29.0)
            )
            bg = np.clip(wave, 0, 255).astype(np.uint8)

            # Distinct textured foreground patch (~12% area) shifted +8 px horizontally
            fg_h, fg_w = 88, 160
            coarse_fg = rng.integers(0, 255, size=(fg_h // 4, fg_w // 4), dtype=np.uint8)
            fg = np.repeat(np.repeat(coarse_fg, 4, axis=0), 4, axis=1)

            y0, x0 = 84, 176
            shift_px = 8
            left = bg.copy()
            right = bg.copy()
            left[y0:y0 + fg_h, x0:x0 + fg_w] = fg
            right[y0:y0 + fg_h, x0 - shift_px:x0 - shift_px + fg_w] = fg

            waiting = np.full((h, w), 20, dtype=np.uint8)
            waiting[h // 2 - 4:h // 2 + 4, :] = 220
            blank = np.zeros((h, w), dtype=np.uint8)

            left_p = tdir / "left.png"
            right_p = tdir / "right.png"
            ref_p = tdir / "golden_left.png"
            waiting_p = tdir / "waiting.png"
            blank_p = tdir / "blank.png"
            Image.fromarray(left).save(left_p)
            Image.fromarray(right).save(right_p)
            Image.fromarray(left).save(ref_p)
            Image.fromarray(waiting).save(waiting_p)
            Image.fromarray(blank).save(blank_p)

            ok_proc = _run_cli(
                "verify-stereo",
                "frame_check",
                str(left_p),
                str(right_p),
                "--reject",
                str(waiting_p),
                "--ref",
                str(ref_p),
            )
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stdout + ok_proc.stderr)
            self.assertIn("VERDICT PASS", ok_proc.stdout)

            mono_proc = _run_cli(
                "verify-stereo",
                "frame_check",
                str(left_p),
                str(left_p),
                "--reject",
                str(waiting_p),
                "--ref",
                str(ref_p),
            )
            self.assertEqual(mono_proc.returncode, 1, mono_proc.stdout + mono_proc.stderr)
            self.assertIn("VERDICT FAIL", mono_proc.stdout)

            blank_proc = _run_cli(
                "verify-stereo",
                "frame_check",
                str(blank_p),
                str(blank_p),
                "--reject",
                str(waiting_p),
                "--ref",
                str(ref_p),
            )
            self.assertEqual(blank_proc.returncode, 1, blank_proc.stdout + blank_proc.stderr)
            self.assertIn("VERDICT FAIL", blank_proc.stdout)

    def test_verify_graphics_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)

            # 1. Known-good dedicated multithreaded xrDevice + KeyedMutex + Debug Layer + Concurrency Probe
            good_log = tdir / "good_xr_bridge.log"
            good_log.write_text(
                "\n".join(
                    [
                        "[Bridge][+40 ms] Unity D3D11 device creation flags: 0x00000001 (SINGLETHREADED=1)",
                        "[Bridge][+45 ms] Dedicated xrDevice created: featureLevel=0xB100 flags=0x00000020 (SINGLETHREADED=0)",
                        "[Bridge][+45 ms] xrDevice MultithreadProtected: before=0 -> after=1",
                        "[Bridge][+45 ms] xrContext MultithreadProtected: before=1 -> after=1",
                        "[Bridge][+46 ms] D3D11 Debug Layer enabled (ID3D11InfoQueue active)",
                        "[Bridge][+60 ms] OpenXR D3D11 requirements: adapterLuid=0x0:0xBF62 vs Unity=0x0:0xBF62 (match=1)",
                        "[Bridge][+70 ms] Swapchain[0] created 3 RTVs (fmt=29)",
                        "[Bridge][+72 ms] Swapchain[1] created 3 RTVs (fmt=29)",
                        "[Bridge][+80 ms] SharedEyeBridge[0] created: 2064x2208 fmt=27 keyedMutex=1",
                        "[Bridge][+82 ms] SharedEyeBridge[1] created: 2064x2208 fmt=27 keyedMutex=1",
                        "[Bridge][+85 ms] Blitter SRV/RTV format pairing: srcTexFmt=27 srcSrvFmt=29 dstTexFmt=27 dstRtvFmt=29 dstIsSrgb=1",
                        "[Bridge][+88 ms] free_vas_mb=2150",
                        "[Bridge][+90 ms] Concurrency probe started",
                        "[Bridge][+120 ms] First frame submitted successfully (swapchain=2064x2208, flipY=1)",
                        "[Bridge][+300 ms] Concurrency probe passed (0 faults)",
                    ]
                ),
                encoding="utf-8",
            )
            p_good = _run_cli(
                "verify-graphics",
                str(good_log),
                "--require-api",
                "d3d11",
                "--require-debug-layer",
                "--strict-real-runtime",
            )
            self.assertEqual(p_good.returncode, 0, p_good.stdout + p_good.stderr)
            self.assertIn("VERDICT PASS", p_good.stdout)
            self.assertIn("srgb_blit_parity", p_good.stdout)
            self.assertIn("vas_headroom", p_good.stdout)

            # 1b. Missing srgb_blit_parity fails under --require-srgb-parity
            no_srgb = tdir / "no_srgb.log"
            no_srgb.write_text(
                "\n".join(
                    [
                        "[Bridge] Dedicated xrDevice created: flags=0x00000020 (SINGLETHREADED=0)",
                        "[Bridge] xrDevice MultithreadProtected: before=0 -> after=1",
                        "[Bridge] SharedEyeBridge[0] created: 2064x2208 fmt=27 keyedMutex=1",
                        "[Bridge] SharedEyeBridge[1] created: 2064x2208 fmt=27 keyedMutex=1",
                        "[Bridge] First frame submitted successfully",
                    ]
                ),
                encoding="utf-8",
            )
            p_ns = _run_cli("verify-graphics", str(no_srgb), "--require-api", "d3d11", "--require-srgb-parity")
            self.assertEqual(p_ns.returncode, 1, p_ns.stdout + p_ns.stderr)
            self.assertIn("VERDICT FAIL", p_ns.stdout)
            self.assertIn("srgb_blit_parity", p_ns.stdout)

            # 2. Known-bad Unity SINGLETHREADED device bound directly to OpenXR (BUG-001 signature)
            bad_single = tdir / "bad_single.log"
            bad_single.write_text(
                "\n".join(
                    [
                        "[Bridge][+46 ms] D3D11 device creation flags: 0x00000001 (SINGLETHREADED=1)",
                        "[Bridge][+46 ms] WARN: D3D11_CREATE_DEVICE_SINGLETHREADED is set on Unity device!",
                        "[Bridge][+46 ms] WARN: QueryInterface(ID3D10Multithread) on device failed (hr=0x80004002)",
                        "[Bridge][+390 ms] First frame submitted successfully",
                    ]
                ),
                encoding="utf-8",
            )
            p_bad = _run_cli("verify-graphics", str(bad_single), "--require-api", "d3d11")
            self.assertEqual(p_bad.returncode, 1, p_bad.stdout + p_bad.stderr)
            self.assertIn("VERDICT FAIL", p_bad.stdout)
            self.assertIn("xr_device_not_singlethreaded", p_bad.stdout)
            self.assertIn("xr_multithread_protected", p_bad.stdout)

            # 3. Known-bad D3D11 Debug Layer error & LUID mismatch
            bad_dbg = tdir / "bad_dbg.log"
            bad_dbg.write_text(
                "\n".join(
                    [
                        "[Bridge] Dedicated xrDevice created: flags=0x00000020 (SINGLETHREADED=0)",
                        "[Bridge] xrDevice MultithreadProtected: before=0 -> after=1",
                        "[Bridge] OpenXR D3D11 requirements: adapterLuid=0x0:0x1 vs Unity=0x0:0x2 (match=0)",
                        "[Bridge] SharedEyeBridge[0] created: 2064x2208 fmt=27 keyedMutex=1",
                        "[Bridge] SharedEyeBridge[1] created: 2064x2208 fmt=27 keyedMutex=1",
                        "[Bridge] Blitter SRV/RTV format pairing: srcTexFmt=27 srcSrvFmt=28 dstTexFmt=27 dstRtvFmt=29 dstIsSrgb=0",
                        "D3D11 ERROR: ID3D11DeviceContext::OMSetRenderTargets: Resource being set to OM RenderTarget slot 0 is still bound on input!",
                        "[Bridge] First frame submitted successfully",
                    ]
                ),
                encoding="utf-8",
            )
            p_dbg = _run_cli("verify-graphics", str(bad_dbg), "--require-api", "d3d11")
            self.assertEqual(p_dbg.returncode, 1, p_dbg.stdout + p_dbg.stderr)
            self.assertIn("VERDICT FAIL", p_dbg.stdout)
            self.assertIn("D3D11 ERROR", p_dbg.stdout)
            self.assertIn("srgb_blit_parity", p_dbg.stdout)

            # 4. Inconclusive when device flags / multithread telemetry are omitted
            inc_log = tdir / "inconclusive.log"
            inc_log.write_text(
                "[Bridge] OpenXR D3D11 bridge initialized successfully!\n[Bridge] First frame submitted successfully\n",
                encoding="utf-8",
            )
            p_inc = _run_cli("verify-graphics", str(inc_log), "--require-api", "d3d11")
            self.assertEqual(p_inc.returncode, 2, p_inc.stdout + p_inc.stderr)
            self.assertIn("VERDICT INCONCLUSIVE", p_inc.stdout)

    def test_verify_controls_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)

            def write_jsonl(path: Path, rows: list[dict]) -> None:
                path.write_text(
                    "\n".join(json.dumps(r) for r in rows) + "\n",
                    encoding="utf-8",
                )

            # 1. Known-GOOD: walk forward along +Z (0 deg), snap-turn +90 deg to +X, walk forward along +X;
            # standing cam_y matches orig_cam_y within 0.02 m.
            good_rows = [
                {"frame": 25, "context": "exploration", "yaw": 0.0, "cam_fwd": [0.0, 1.0], "cam_y": -24.67, "orig_cam_y": -24.67, "player_pos": [0.0, -25.57, 0.0], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
                {"frame": 35, "context": "exploration", "yaw": 0.0, "cam_fwd": [0.0, 1.0], "cam_y": -24.66, "orig_cam_y": -24.67, "player_pos": [0.0, -25.57, 0.40], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
                {"frame": 45, "context": "exploration", "yaw": 0.0, "cam_fwd": [0.0, 1.0], "cam_y": -24.67, "orig_cam_y": -24.67, "player_pos": [0.0, -25.57, 0.80], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
                {"frame": 55, "context": "exploration", "yaw": 90.0, "cam_fwd": [1.0, 0.0], "cam_y": -24.67, "orig_cam_y": -24.67, "player_pos": [0.0, -25.57, 0.80], "stick_l": [0.0, 0.0], "stick_r": [0.95, 0.0], "verdict_errors": 0},
                {"frame": 65, "context": "exploration", "yaw": 90.0, "cam_fwd": [1.0, 0.0], "cam_y": -24.68, "orig_cam_y": -24.67, "player_pos": [0.40, -25.57, 0.80], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
                {"frame": 75, "context": "exploration", "yaw": 90.0, "cam_fwd": [1.0, 0.0], "cam_y": -24.67, "orig_cam_y": -24.67, "player_pos": [0.80, -25.57, 0.80], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
            ]
            p_good_f = tdir / "good.jsonl"
            write_jsonl(p_good_f, good_rows)
            p_good = _run_cli("verify-controls", str(p_good_f))
            self.assertEqual(p_good.returncode, 0, p_good.stdout + p_good.stderr)
            self.assertIn("VERDICT PASS", p_good.stdout)

            # 2. Known-BAD BUG-002 (90 deg rotated / frozen walking direction after snap-turn)
            bad_walk_rows = [
                {"frame": 25, "context": "exploration", "yaw": 90.0, "cam_fwd": [-1.0, 0.0], "cam_y": -24.67, "orig_cam_y": -24.67, "player_pos": [127.0, -25.57, -57.0], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
                {"frame": 35, "context": "exploration", "yaw": 90.0, "cam_fwd": [-1.0, 0.0], "cam_y": -24.67, "orig_cam_y": -24.67, "player_pos": [127.0, -25.57, -57.4], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
                {"frame": 45, "context": "exploration", "yaw": 90.0, "cam_fwd": [-1.0, 0.0], "cam_y": -24.67, "orig_cam_y": -24.67, "player_pos": [127.0, -25.57, -57.8], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
            ]
            p_bad_walk_f = tdir / "bad_walk.jsonl"
            write_jsonl(p_bad_walk_f, bad_walk_rows)
            p_bw = _run_cli("verify-controls", str(p_bad_walk_f))
            self.assertEqual(p_bw.returncode, 1, p_bw.stdout + p_bw.stderr)
            self.assertIn("VERDICT FAIL", p_bw.stdout)
            self.assertIn("walk_heading_alignment", p_bw.stdout)

            # 3. Known-BAD BUG-003 (standing camera floating +2.2 m above original flat camera)
            bad_height_rows = [dict(r, cam_y=r["orig_cam_y"] + 2.20) for r in good_rows]
            p_bad_h_f = tdir / "bad_height.jsonl"
            write_jsonl(p_bad_h_f, bad_height_rows)
            p_bh = _run_cli("verify-controls", str(p_bad_h_f))
            self.assertEqual(p_bh.returncode, 1, p_bh.stdout + p_bh.stderr)
            self.assertIn("VERDICT FAIL", p_bh.stdout)
            self.assertIn("standing_eye_height", p_bh.stdout)

            # 4. Known-BAD single-heading-only test (fails walk_tested_across_turns!)
            single_hdg_rows = good_rows[:3]
            p_single_f = tdir / "single_hdg.jsonl"
            write_jsonl(p_single_f, single_hdg_rows)
            p_sh = _run_cli("verify-controls", str(p_single_f))
            self.assertEqual(p_sh.returncode, 1, p_sh.stdout + p_sh.stderr)
            self.assertIn("walk_tested_across_turns", p_sh.stdout)

            # 5. Known-BAD BUG-004 (turning swings camera horizontally by 0.65 m while stationary)
            bad_turn_rows = [
                {"frame": 25, "context": "exploration", "yaw": 0.0, "cam_fwd": [0.0, 1.0], "cam_pos": [0.0, -24.67, 0.0], "cam_y": -24.67, "orig_cam_y": -24.67, "hmd_pos": [0.30, 0.0, 0.20], "player_pos": [0.0, -25.57, 0.0], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
                {"frame": 35, "context": "exploration", "yaw": 0.0, "cam_fwd": [0.0, 1.0], "cam_pos": [0.0, -24.67, 0.40], "cam_y": -24.67, "orig_cam_y": -24.67, "hmd_pos": [0.30, 0.0, 0.20], "player_pos": [0.0, -25.57, 0.40], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
                {"frame": 45, "context": "exploration", "yaw": 30.0, "cam_fwd": [0.5, 0.866], "cam_pos": [0.65, -24.67, 0.40], "cam_y": -24.67, "orig_cam_y": -24.67, "hmd_pos": [0.30, 0.0, 0.20], "player_pos": [0.0, -25.57, 0.40], "stick_l": [0.0, 0.0], "stick_r": [0.95, 0.0], "verdict_errors": 0},
                {"frame": 55, "context": "exploration", "yaw": 90.0, "cam_fwd": [1.0, 0.0], "cam_pos": [0.65, -24.67, 0.40], "cam_y": -24.67, "orig_cam_y": -24.67, "hmd_pos": [0.30, 0.0, 0.20], "player_pos": [0.0, -25.57, 0.40], "stick_l": [0.0, 0.0], "stick_r": [0.95, 0.0], "verdict_errors": 0},
                {"frame": 65, "context": "exploration", "yaw": 90.0, "cam_fwd": [1.0, 0.0], "cam_pos": [1.05, -24.67, 0.40], "cam_y": -24.67, "orig_cam_y": -24.67, "hmd_pos": [0.30, 0.0, 0.20], "player_pos": [0.40, -25.57, 0.40], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
            ]
            p_bt_f = tdir / "bad_turn.jsonl"
            write_jsonl(p_bt_f, bad_turn_rows)
            p_bt = _run_cli("verify-controls", str(p_bt_f))
            self.assertEqual(p_bt.returncode, 1, p_bt.stdout + p_bt.stderr)
            self.assertIn("turn_zero_translation", p_bt.stdout)

            # 6. Origin-only stationary turn fails under --require-offcenter-turn (hides BUG-004 arc swing!)
            origin_turn_rows = [
                {"frame": 25, "context": "exploration", "yaw": 0.0, "cam_fwd": [0.0, 1.0], "cam_pos": [0.0, -24.67, 0.0], "cam_y": -24.67, "orig_cam_y": -24.67, "hmd_pos": [0.0, 0.0, 0.0], "player_pos": [0.0, -25.57, 0.0], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
                {"frame": 35, "context": "exploration", "yaw": 0.0, "cam_fwd": [0.0, 1.0], "cam_pos": [0.0, -24.67, 0.40], "cam_y": -24.67, "orig_cam_y": -24.67, "hmd_pos": [0.0, 0.0, 0.0], "player_pos": [0.0, -25.57, 0.40], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
                {"frame": 45, "context": "exploration", "yaw": 90.0, "cam_fwd": [1.0, 0.0], "cam_pos": [0.0, -24.67, 0.40], "cam_y": -24.67, "orig_cam_y": -24.67, "hmd_pos": [0.0, 0.0, 0.0], "player_pos": [0.0, -25.57, 0.40], "stick_l": [0.0, 0.0], "stick_r": [0.95, 0.0], "verdict_errors": 0},
                {"frame": 55, "context": "exploration", "yaw": 90.0, "cam_fwd": [1.0, 0.0], "cam_pos": [0.40, -24.67, 0.40], "cam_y": -24.67, "orig_cam_y": -24.67, "hmd_pos": [0.0, 0.0, 0.0], "player_pos": [0.40, -25.57, 0.40], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
            ]
            p_ot_f = tdir / "origin_turn.jsonl"
            write_jsonl(p_ot_f, origin_turn_rows)
            p_ot = _run_cli("verify-controls", str(p_ot_f), "--require-offcenter-turn")
            self.assertEqual(p_ot.returncode, 1, p_ot.stdout + p_ot.stderr)
            self.assertIn("turn_offcenter_coverage", p_ot.stdout)

            # 7. Off-center stationary turn with 0 drift passes --require-offcenter-turn
            offcenter_ok_rows = [dict(r, hmd_pos=[0.35, 0.0, 0.25]) for r in origin_turn_rows]
            p_oc_f = tdir / "offcenter_ok.jsonl"
            write_jsonl(p_oc_f, offcenter_ok_rows)
            p_oc = _run_cli("verify-controls", str(p_oc_f), "--require-offcenter-turn")
            self.assertEqual(p_oc.returncode, 0, p_oc.stdout + p_oc.stderr)
            self.assertIn("VERDICT PASS", p_oc.stdout)
            self.assertIn("turn_offcenter_coverage", p_oc.stdout)

            # 8. Inconclusive when cam_fwd / cam_y / orig_cam_y fields are missing
            legacy_rows = [
                {"frame": 30, "context": "exploration", "yaw": 0.0, "player_pos": [0.0, 0.0, 0.0], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
                {"frame": 40, "context": "exploration", "yaw": 0.0, "player_pos": [0.0, 0.0, 0.4], "stick_l": [0.0, 1.0], "stick_r": [0.0, 0.0], "verdict_errors": 0},
            ]
            p_leg_f = tdir / "legacy.jsonl"
            write_jsonl(p_leg_f, legacy_rows)
            p_leg = _run_cli("verify-controls", str(p_leg_f))
            self.assertEqual(p_leg.returncode, 2, p_leg.stdout + p_leg.stderr)
            self.assertIn("VERDICT INCONCLUSIVE", p_leg.stdout)

            # 9. Known-BAD stationary idle camera sway (1.8 cm breathing / 1.2 deg CameraShake while HMD & sticks are still!)
            wobble_idle = [
                {"frame": 25 + i, "context": "exploration", "yaw": 0.0, "cam_fwd": [0.0, 1.0], "cam_pos": [0.0, -24.67 + 0.018 * (i % 2), 0.0], "cam_rot": [1.2 * (i % 2), 0.0, 0.6 * (i % 2)], "cam_y": -24.67, "orig_cam_y": -24.67, "hmd_pos": [0.35, 0.0, 0.25], "hmd_rot": [0.0, 0.0, 0.0], "player_pos": [0.0, -25.57, 0.0], "stick_l": [0.0, 0.0], "stick_r": [0.0, 0.0], "verdict_errors": 0}
                for i in range(6)
            ] + [dict(r, frame=r["frame"] + 20) for r in offcenter_ok_rows]
            p_wob_f = tdir / "wobble_idle.jsonl"
            write_jsonl(p_wob_f, wobble_idle)
            p_wob = _run_cli("verify-controls", str(p_wob_f), "--require-stationary-stability")
            self.assertEqual(p_wob.returncode, 1, p_wob.stdout + p_wob.stderr)
            self.assertIn("stationary_camera_zero_sway", p_wob.stdout)

            # 10. Known-GOOD stationary idle camera (0.0 cm / 0.0 deg sway) passes --require-offcenter-turn --require-stationary-stability
            steady_idle = [
                {"frame": 25 + i, "context": "exploration", "yaw": 0.0, "cam_fwd": [0.0, 1.0], "cam_pos": [0.0, -24.67, 0.0], "cam_rot": [0.0, 0.0, 0.0], "cam_y": -24.67, "orig_cam_y": -24.67, "hmd_pos": [0.35, 0.0, 0.25], "hmd_rot": [0.0, 0.0, 0.0], "player_pos": [0.0, -25.57, 0.0], "stick_l": [0.0, 0.0], "stick_r": [0.0, 0.0], "verdict_errors": 0}
                for i in range(6)
            ] + [dict(r, frame=r["frame"] + 20) for r in offcenter_ok_rows]
            p_std_f = tdir / "steady_idle.jsonl"
            write_jsonl(p_std_f, steady_idle)
            p_std = _run_cli("verify-controls", str(p_std_f), "--require-offcenter-turn", "--require-stationary-stability")
            self.assertEqual(p_std.returncode, 0, p_std.stdout + p_std.stderr)
            self.assertIn("VERDICT PASS", p_std.stdout)
            self.assertIn("stationary_camera_zero_sway", p_std.stdout)

    def test_verify_scene_audit_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            img = tdir / "cap.png"
            Image.fromarray(np.full((32, 32, 3), 120, dtype=np.uint8)).save(img)
            e2e = tdir / "e2e_results.json"
            e2e.write_text(json.dumps({"total": 16, "passed": 16, "failed": 0}), encoding="utf-8")

            good_audit = {
                "collectibles": [
                    {"family": "PizzaSlice", "total": 54, "static_batched": 47, "max_pivot_offset_m": 0.05, "physical_grab": True, "proxy_supported": True, "visual_hold_tested": True, "visual_hold_passed": True},
                    {"family": "Cookie", "total": 15, "static_batched": 0, "max_pivot_offset_m": 0.80, "physical_grab": True, "proxy_supported": True, "visual_hold_tested": True, "visual_hold_passed": True},
                ],
                "triggers": [
                    {"mechanism": "proximity_trigger", "count": 11, "representatives_tested": ["Yvan"], "passed": 1},
                    {"mechanism": "mouse_over", "count": 8, "representatives_tested": ["Dennis"], "passed": 1},
                ],
                "floating_ui": {"checked": 36, "occluded": 0, "flipped": 0, "min_scrim_behind_m": 0.04},
                "dual_hand_actions": [
                    {"action": "grab_collectible", "left_tested": True, "left_passed": True, "right_tested": True, "right_passed": True},
                ],
                "body_zone_conflicts": [
                    {"zone": "chest_ticket_folder", "shared_button": "grip", "world_target": "PizzaSlice", "overlap_tested": True, "world_priority_passed": True},
                ],
                "visual_captures": {
                    "opening_view": {"path": "cap.png", "inspected": True, "verdict": "PASS"},
                    "held_prop": {"path": "cap.png", "inspected": True, "verdict": "PASS"},
                    "npc_dialogue": {"path": "cap.png", "inspected": True, "verdict": "PASS"},
                    "vr_menu": {"path": "cap.png", "inspected": True, "verdict": "PASS"},
                    "special_fx_or_finale": {"path": "cap.png", "inspected": True, "verdict": "PASS"},
                },
            }
            good_p = tdir / "good_audit.json"
            good_p.write_text(json.dumps(good_audit), encoding="utf-8")
            p_ok = _run_cli("verify-scene-audit", str(good_p), "--e2e", str(e2e), "--require-visual-captures")
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout + p_ok.stderr)
            self.assertIn("VERDICT PASS", p_ok.stdout)

            # Missing mouse_over representative (BUG-008), unproxied static batch (BUG-006),
            # left-hand untested + body zone conflict fail (BUG-007), occluded scrim (BUG-008)
            bad_audit = json.loads(json.dumps(good_audit))
            bad_audit["collectibles"][0]["proxy_supported"] = False
            bad_audit["triggers"][1]["representatives_tested"] = []
            bad_audit["triggers"][1]["passed"] = 0
            bad_audit["floating_ui"]["occluded"] = 2
            bad_audit["dual_hand_actions"][0]["left_tested"] = False
            bad_audit["body_zone_conflicts"][0]["world_priority_passed"] = False
            bad_audit["visual_captures"]["npc_dialogue"]["inspected"] = False
            bad_p = tdir / "bad_audit.json"
            bad_p.write_text(json.dumps(bad_audit), encoding="utf-8")
            p_bad = _run_cli("verify-scene-audit", str(bad_p), "--require-visual-captures")
            self.assertEqual(p_bad.returncode, 1, p_bad.stdout + p_bad.stderr)
            self.assertIn("VERDICT FAIL", p_bad.stdout)
            for name in (
                "collectible_visual_hold",
                "trigger_mechanism_coverage",
                "floating_ui_scrim_depth",
                "dual_hand_symmetry",
                "body_zone_conflict_priority",
                "visual_capture_checklist",
            ):
                self.assertIn(name, p_bad.stdout)

            # 6-DOF weapon/aim decoupling gate: missing under --require-6dof-decoupling -> FAIL
            p_missing_6dof = _run_cli("verify-scene-audit", str(good_p), "--require-6dof-decoupling")
            self.assertEqual(p_missing_6dof.returncode, 1, p_missing_6dof.stdout + p_missing_6dof.stderr)
            self.assertIn("weapon_6dof_decoupling", p_missing_6dof.stdout)

            # Fake right-stick camera-nudge aim + head-locked viewmodel + placeholder HUD -> FAIL
            fake_6dof = json.loads(json.dumps(good_audit))
            fake_6dof["weapon_decoupling"] = {
                "viewmodel_follows_hand": False,
                "shot_follows_hand_ray": False,
                "fake_stick_aim_used": True,
                "hand_head_angle_deg": 40.0,
                "shot_hand_dot": 0.76,
                "camera_hijack_deg": 14.5,
                "hud_live_memory_bound": False,
            }
            fake_p = tdir / "fake_6dof.json"
            fake_p.write_text(json.dumps(fake_6dof), encoding="utf-8")
            p_fake = _run_cli("verify-scene-audit", str(fake_p), "--require-6dof-decoupling")
            self.assertEqual(p_fake.returncode, 1, p_fake.stdout + p_fake.stderr)
            self.assertIn("VERDICT FAIL", p_fake.stdout)
            self.assertIn("fake_stick_aim_used=True", p_fake.stdout)
            self.assertIn("viewmodel_follows_hand=False", p_fake.stdout)
            self.assertIn("hud_live_memory_bound=False", p_fake.stdout)

            # True 6-DOF hand-held weapon + independent off-axis shot ray + zero camera hijack -> PASS
            real_6dof = json.loads(json.dumps(good_audit))
            real_6dof["weapon_decoupling"] = {
                "viewmodel_follows_hand": True,
                "shot_follows_hand_ray": True,
                "fake_stick_aim_used": False,
                "hand_head_angle_deg": 40.0,
                "shot_hand_dot": 0.992,
                "camera_hijack_deg": 0.25,
                "hud_live_memory_bound": True,
            }
            real_p = tdir / "real_6dof.json"
            real_p.write_text(json.dumps(real_6dof), encoding="utf-8")
            p_real = _run_cli("verify-scene-audit", str(real_p), "--e2e", str(e2e), "--require-visual-captures", "--require-6dof-decoupling")
            self.assertEqual(p_real.returncode, 0, p_real.stdout + p_real.stderr)
            self.assertIn("VERDICT PASS", p_real.stdout)
            self.assertIn("weapon_6dof_decoupling", p_real.stdout)

    def test_verify_gamma_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            h, w = 180, 320
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
            # Rich dark-to-bright synthetic scene gradient (1%..85% sRGB luminance)
            base = np.clip(0.03 + 0.78 * (xx / w) ** 1.8 * (0.4 + 0.6 * (yy / h)), 0.0, 1.0)
            rgb_ref = np.stack([base, base * 0.92, base * 0.85], axis=-1)
            ref_p = tdir / "flat_ref.png"
            Image.fromarray(np.round(rgb_ref * 255.0).astype(np.uint8)).save(ref_p)

            # 1. Matched VR eye (tiny horizontal shift & 2% exposure tolerance) -> PASS
            vr_ok = np.roll(rgb_ref, 4, axis=1) * 1.02
            vr_ok_p = tdir / "vr_ok.png"
            Image.fromarray(np.round(np.clip(vr_ok, 0.0, 1.0) * 255.0).astype(np.uint8)).save(vr_ok_p)
            p_ok = _run_cli("verify-gamma", str(vr_ok_p), str(ref_p))
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout + p_ok.stderr)
            self.assertIn("VERDICT PASS", p_ok.stdout)

            # 2. Double-gamma (x^(1/2.2), BUG-005 signature!) -> FAIL
            vr_dbl = np.power(np.clip(rgb_ref, 0.0, 1.0), 1.0 / 2.2)
            vr_dbl_p = tdir / "vr_double_gamma.png"
            Image.fromarray(np.round(vr_dbl * 255.0).astype(np.uint8)).save(vr_dbl_p)
            p_dbl = _run_cli("verify-gamma", str(vr_dbl_p), str(ref_p))
            self.assertEqual(p_dbl.returncode, 1, p_dbl.stdout + p_dbl.stderr)
            self.assertIn("VERDICT FAIL", p_dbl.stdout)
            self.assertIn("DOUBLE-GAMMA", p_dbl.stdout)
            self.assertIn("dark_shadow_lift", p_dbl.stdout)

            # 3. Crushed blacks / inverse-gamma (x^2.2) -> FAIL
            vr_crush = np.power(np.clip(rgb_ref, 0.0, 1.0), 2.2)
            vr_crush_p = tdir / "vr_crushed.png"
            Image.fromarray(np.round(vr_crush * 255.0).astype(np.uint8)).save(vr_crush_p)
            p_cr = _run_cli("verify-gamma", str(vr_crush_p), str(ref_p))
            self.assertEqual(p_cr.returncode, 1, p_cr.stdout + p_cr.stderr)
            self.assertIn("VERDICT FAIL", p_cr.stdout)
            self.assertIn("CRUSHED-BLACKS", p_cr.stdout)

            # 4. Uniform flat image -> INCONCLUSIVE
            blank_p = tdir / "blank.png"
            Image.fromarray(np.full((h, w, 3), 10, dtype=np.uint8)).save(blank_p)
            p_inc = _run_cli("verify-gamma", str(blank_p), str(blank_p))
            self.assertEqual(p_inc.returncode, 2, p_inc.stdout + p_inc.stderr)
            self.assertIn("VERDICT INCONCLUSIVE", p_inc.stdout)


class TestDoctorAndNativeOpenXR(unittest.TestCase):
    def test_doctor_passes(self) -> None:
        proc = _run_cli("doctor")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("VERDICT PASS", proc.stdout)

    def test_xrtape_selftest_passes(self) -> None:
        selftest = REPO_ROOT / "vendor" / "xr-tape" / "tools" / "xrtape_selftest.py"
        proc = subprocess.run(
            [str(VENV_PYTHON), str(selftest)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_xrsim_headless_probe_passes(self) -> None:
        probe = REPO_ROOT / "vendor" / "xr-sim" / "build" / "x64-nmake" / "bin" / "xrsim_probe.exe"
        dll = REPO_ROOT / "vendor" / "xr-sim" / "build" / "x64-nmake" / "bin" / "xrsim.dll"
        with tempfile.TemporaryDirectory() as tmp:
            env = {"XRSIM_DIR": tmp, "SystemRoot": r"C:\Windows", "PATH": r"C:\Windows\System32"}
            proc = subprocess.run(
                [str(probe), str(dll), "headless"],
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class TestReToolboxIntegration(unittest.TestCase):
    def test_mcp_and_codex_configs_valid(self) -> None:
        mcp_path = REPO_ROOT / ".mcp.json"
        self.assertNotEqual(mcp_path.read_bytes()[:3], b"\xef\xbb\xbf")
        mcp = json.loads(mcp_path.read_text(encoding="utf-8"))
        rea_mcp = mcp["mcpServers"]["rea"]
        self.assertTrue(Path(rea_mcp["command"]).is_file())
        self.assertTrue(Path(rea_mcp["args"][0]).is_file())
        self.assertTrue(Path(rea_mcp["env"]["GHIDRA_INSTALL_DIR"]).is_dir())
        self.assertTrue(Path(rea_mcp["env"]["JAVA_HOME"]).is_dir())

        codex_path = REPO_ROOT / ".codex" / "config.toml"
        self.assertNotEqual(codex_path.read_bytes()[:3], b"\xef\xbb\xbf")
        codex_text = codex_path.read_text(encoding="utf-8")
        self.assertNotIn("danger-full-access", codex_text)
        self.assertNotIn("approval_policy", codex_text)
        codex = tomllib.loads(codex_text)
        rea_cx = codex["mcp_servers"]["rea"]
        self.assertTrue(Path(rea_cx["command"]).is_file())
        self.assertTrue(Path(rea_cx["args"][0]).is_file())
        self.assertTrue(Path(rea_cx["env"]["GHIDRA_INSTALL_DIR"]).is_dir())
        self.assertTrue(Path(rea_cx["env"]["JAVA_HOME"]).is_dir())

    def test_tools_cli_reports_statichanhua_tools(self) -> None:
        proc = _run_cli("tools", "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        status_map = {t["name"]: t["available"] for t in data["tools"]}
        expected = (
            "rea",
            "ghidra-headless",
            "minhook",
            "dnspy",
            "assetripper",
            "uabea",
            "bepinex",
            "umodel",
            "repak",
            "unreal-assets",
            "gdre",
            "quickbms",
            "xdelta3",
            "hdiffz",
            "hpatchz",
        )
        for name in expected:
            self.assertTrue(status_map.get(name), f"RE tool not available: {name}")

    def test_rea_doctor_via_cli(self) -> None:
        proc = subprocess.run(
            [str(VENV_PYTHON), str(VRMOD_CLI), "rea", "doctor", "--provider", "ghidra", "--json"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data.get("healthy"))

    def test_rea_unc_guard(self) -> None:
        proc = _run_cli("rea", "inspect", r"\\localhost\share\fake.exe")
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("UNC path", proc.stderr)


class TestManualGateReleaseWorkflow(unittest.TestCase):
    def test_release_init_audit_pack_scripts_and_manual_publish_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_game = root / "FakeGame"
            fake_game.mkdir()
            exe_sha = _make_minimal_pe(fake_game / "SampleGame.exe", 0x8664, b"\x00d3d11.dll\x00")
            (fake_game / "savegame.sav").write_text("player-save-data", encoding="utf-8")
            (fake_game / "existing_cfg.ini").write_text("vanilla=1\n", encoding="utf-8")

            games_root = root / "games"
            init_ws = _run_cli(
                "init",
                "sample-game",
                "--name",
                "Sample Game",
                "--game-dir",
                str(fake_game),
                "--games-root",
                str(games_root),
            )
            self.assertEqual(init_ws.returncode, 0, init_ws.stderr)

            # 1. Scaffold release staging
            rel_init = _run_cli(
                "release-init",
                "sample-game",
                "--version",
                "1.0.0",
                "--owner",
                "testuser",
                "--platform",
                "Steam (PC)",
                "--game-version",
                "Build 12345",
                "--games-root",
                str(games_root),
                "--json",
            )
            self.assertEqual(rel_init.returncode, 0, rel_init.stderr)
            info = json.loads(rel_init.stdout)
            self.assertEqual(info["repo_name"], "sample-game-vrmod")
            rel_dir = Path(info["release_dir"])
            repo_dir = Path(info["repo_dir"])
            pkg_dir = Path(info["package_dir"])

            # Verify default tested setup (RTX 5080 + Quest 3 + Virtual Desktop) and bilingual links
            en_readme = (repo_dir / "README.md").read_text(encoding="utf-8")
            zh_readme = (repo_dir / "README.zh-CN.md").read_text(encoding="utf-8")
            self.assertIn("README.zh-CN.md", en_readme)
            self.assertIn("README.md", zh_readme)
            self.assertIn("RTX 5080", en_readme)
            self.assertIn("Meta Quest 3", en_readme)
            self.assertIn("Virtual Desktop", en_readme)
            self.assertIn("RTX 5080", zh_readme)
            self.assertTrue((pkg_dir / "Install_VR_Mod.bat").is_file())
            self.assertTrue((pkg_dir / "Uninstall_VR_Mod.bat").is_file())
            self.assertTrue((pkg_dir / "README.txt").is_file())
            self.assertTrue((pkg_dir / "使用说明.txt").is_file())
            for chk_p in (
                repo_dir / "README.md",
                repo_dir / "README.zh-CN.md",
                pkg_dir / "README.txt",
                pkg_dir / "使用说明.txt",
                pkg_dir / "scripts" / "install.ps1",
            ):
                chk_txt = chk_p.read_text(encoding="utf-8")
                self.assertNotIn("MANUAL_EN.md", chk_txt, f"Stale MANUAL_EN.md in {chk_p.name}")
                self.assertNotIn("MANUAL_ZH.md", chk_txt, f"Stale MANUAL_ZH.md in {chk_p.name}")

            # 2. Audit fails initially (missing screenshots & empty payload)
            aud_fail = _run_cli("release-audit", "sample-game", "--games-root", str(games_root))
            self.assertEqual(aud_fail.returncode, 1, aud_fail.stdout)
            self.assertIn("readme_screenshots", aud_fail.stdout)
            self.assertIn("package_structure", aud_fail.stdout)

            # 3. Populate screenshots and payload
            shots = repo_dir / "docs" / "screenshots"
            for name in ("01-vr-world.png", "02-vr-interaction.png", "03-vr-menu.png"):
                Image.fromarray(np.full((32, 32, 3), 90, dtype=np.uint8)).save(shots / name)
            (pkg_dir / "payload" / "vr_mod.dll").write_bytes(b"mod-binary-payload")
            (pkg_dir / "payload" / "vr_settings.cfg").write_text("snap_turn=45\n", encoding="utf-8")
            (pkg_dir / "payload" / "existing_cfg.ini").write_text("modded=1\n", encoding="utf-8")

            # Update manifest preserve_paths to test config preservation
            mpath = pkg_dir / "manifest.json"
            mdata = json.loads(mpath.read_text(encoding="utf-8"))
            self.assertEqual(mdata["expected_exe"], "SampleGame.exe")
            self.assertEqual(mdata["expected_exe_sha256"], exe_sha)
            mdata["preserve_paths"] = ["vr_settings.cfg"]
            mpath.write_text(json.dumps(mdata, indent=2), encoding="utf-8")

            # 4. Inject dev jargon into README.md and verify purity check catches it
            (repo_dir / "README.md").write_text(en_readme + "\nFixed BUG-001 with IDXGIKeyedMutex.\n", encoding="utf-8")
            aud_leak = _run_cli("release-audit", "sample-game", "--games-root", str(games_root))
            self.assertEqual(aud_leak.returncode, 1, aud_leak.stdout)
            self.assertIn("readme_player_purity", aud_leak.stdout)

            # Restore clean README.md -> audit passes (with WARN on pending permission)
            (repo_dir / "README.md").write_text(en_readme, encoding="utf-8")
            aud_ok = _run_cli("release-audit", "sample-game", "--games-root", str(games_root))
            self.assertEqual(aud_ok.returncode, 0, aud_ok.stdout + aud_ok.stderr)
            self.assertIn("VERDICT PASS", aud_ok.stdout)

            # Audit with --require-permission MUST fail while RELEASE_PERMISSION.md is PENDING
            aud_perm = _run_cli(
                "release-audit",
                "sample-game",
                "--games-root",
                str(games_root),
                "--require-permission",
            )
            self.assertEqual(aud_perm.returncode, 1, aud_perm.stdout)
            self.assertIn("human_permission_gate", aud_perm.stdout)

            # 5. Pack release zip + .sha256
            pack_proc = _run_cli("release-pack", "sample-game", "--games-root", str(games_root), "--json")
            self.assertEqual(pack_proc.returncode, 0, pack_proc.stdout + pack_proc.stderr)
            pack_info = json.loads(pack_proc.stdout)
            zip_path = Path(pack_info["zip_path"])
            sha_path = Path(pack_info["sha256_path"])
            self.assertTrue(zip_path.is_file())
            self.assertTrue(sha_path.is_file())
            self.assertEqual(zip_path.name, "sample-game-vrmod-v1.0.0.zip")
            self.assertEqual(hashlib.sha256(zip_path.read_bytes()).hexdigest(), pack_info["sha256"])

            # 6. Extract built zip and test one-click install.ps1 + uninstall.ps1 end-to-end
            extracted = root / "unzipped"
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(extracted)
            pkg_extracted = extracted / "sample-game-vrmod-v1.0.0"
            self.assertTrue((pkg_extracted / "Install_VR_Mod.bat").is_file())
            self.assertTrue((pkg_extracted / "Uninstall_VR_Mod.bat").is_file())
            self.assertTrue((pkg_extracted / "README.txt").is_file())
            self.assertTrue((pkg_extracted / "使用说明.txt").is_file())

            # First install
            inst_proc = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(pkg_extracted / "scripts" / "install.ps1"),
                    "-GameDir",
                    str(fake_game),
                    "-NonInteractive",
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(inst_proc.returncode, 0, inst_proc.stdout + inst_proc.stderr)
            self.assertTrue((fake_game / "vr_mod.dll").is_file())
            self.assertTrue((fake_game / ".vrmod_installed_files.json").is_file())
            self.assertEqual((fake_game / "existing_cfg.ini").read_text(encoding="utf-8"), "modded=1\n")

            # Customize player config and reinstall -> player config must be preserved!
            (fake_game / "vr_settings.cfg").write_text("snap_turn=30\n", encoding="utf-8")
            reinst_proc = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(pkg_extracted / "scripts" / "install.ps1"),
                    "-GameDir",
                    str(fake_game),
                    "-NonInteractive",
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(reinst_proc.returncode, 0, reinst_proc.stdout + reinst_proc.stderr)
            self.assertEqual((fake_game / "vr_settings.cfg").read_text(encoding="utf-8"), "snap_turn=30\n")

            # Uninstall -> mod files gone, vanilla backup restored, saves & exe intact
            uninst_proc = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(pkg_extracted / "scripts" / "uninstall.ps1"),
                    "-GameDir",
                    str(fake_game),
                    "-NonInteractive",
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(uninst_proc.returncode, 0, uninst_proc.stdout + uninst_proc.stderr)
            self.assertFalse((fake_game / "vr_mod.dll").exists())
            self.assertFalse((fake_game / "vr_settings.cfg").exists())
            self.assertFalse((fake_game / ".vrmod_installed_files.json").exists())
            self.assertEqual((fake_game / "existing_cfg.ini").read_text(encoding="utf-8"), "vanilla=1\n")
            self.assertEqual((fake_game / "savegame.sav").read_text(encoding="utf-8"), "player-save-data")

            # 7. Publish MUST fail closed without --confirm-human-approved and while PENDING
            pub_no_flag = _run_cli("release-publish", "sample-game", "--games-root", str(games_root), "--dry-run")
            self.assertEqual(pub_no_flag.returncode, 2, pub_no_flag.stdout + pub_no_flag.stderr)

            pub_pending = _run_cli(
                "release-publish",
                "sample-game",
                "--games-root",
                str(games_root),
                "--confirm-human-approved",
                "--dry-run",
            )
            self.assertEqual(pub_pending.returncode, 2, pub_pending.stdout + pub_pending.stderr)

            # Approve RELEASE_PERMISSION.md -> dry-run publish succeeds
            perm_file = rel_dir / "RELEASE_PERMISSION.md"
            perm_txt = perm_file.read_text(encoding="utf-8")
            perm_txt = perm_txt.replace("Status: PENDING", "Status: APPROVED")
            perm_txt = perm_txt.replace("Human confirmation date: TBD", "Human confirmation date: 2026-12-27")
            perm_txt = perm_txt.replace("reviewed by human: no", "reviewed by human: yes")
            perm_file.write_text(perm_txt, encoding="utf-8")

            pub_dry = _run_cli(
                "release-publish",
                "sample-game",
                "--games-root",
                str(games_root),
                "--confirm-human-approved",
                "--dry-run",
                "--json",
            )
            self.assertEqual(pub_dry.returncode, 0, pub_dry.stdout + pub_dry.stderr)
            dry_info = json.loads(pub_dry.stdout)
            self.assertTrue(dry_info["dry_run"])
            self.assertEqual(dry_info["full_repo"], "testuser/sample-game-vrmod")
            self.assertEqual(dry_info["tag"], "v1.0.0")

    def test_chinese_patch_matching_audit_and_dual_hash_installer(self) -> None:
        from vrmod_lib.release import match_chinese_patch_repo

        repos = [
            {"name": "off-peak-vrmod", "url": "https://github.com/me/off-peak-vrmod", "description": "Off-Peak VR Mod 汉化兼容"},
            {"name": "off-peak-chs-patch", "url": "https://github.com/me/off-peak-chs-patch", "description": "Off-Peak 简体中文汉化补丁"},
            {"name": "other-game-chs", "url": "https://github.com/me/other-game-chs", "description": "Other Game 汉化"},
        ]
        matched = match_chinese_patch_repo(repos, game_name="Off-Peak", slug="off-peak")
        self.assertIsNotNone(matched)
        self.assertEqual(matched["url"], "https://github.com/me/off-peak-chs-patch")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_game = root / "PatchGame"
            fake_game.mkdir()
            vanilla_sha = _make_minimal_pe(fake_game / "Hero.exe", 0x8664, b"\x00d3d11.dll\x00")
            # Simulate a Chinese-patched EXE with a distinct SHA-256
            patched_exe_bytes = (fake_game / "Hero.exe").read_bytes() + b"\x00ZH_PATCH_v1\x00"
            patched_sha = hashlib.sha256(patched_exe_bytes).hexdigest()
            (fake_game / "Hero.exe").write_bytes(patched_exe_bytes)
            (fake_game / "zh_patch_strings.dat").write_text("汉化补丁原始数据", encoding="utf-8")

            games_root = root / "games"
            patch_url = "https://github.com/testuser/hero-chs-patch"
            rel_init = _run_cli(
                "release-init",
                "hero-game",
                "--name",
                "Hero Game",
                "--version",
                "1.0.0",
                "--owner",
                "testuser",
                "--exe-name",
                "Hero.exe",
                "--exe-sha256",
                vanilla_sha,
                "--zh-patch-name",
                "Hero Game 简体中文汉化补丁 v1.0",
                "--zh-patch-url",
                patch_url,
                "--zh-patch-exe-sha256",
                patched_sha,
                "--games-root",
                str(games_root),
                "--json",
            )
            self.assertEqual(rel_init.returncode, 0, rel_init.stderr)
            info = json.loads(rel_init.stdout)
            repo_dir = Path(info["repo_dir"])
            pkg_dir = Path(info["package_dir"])

            # Add required screenshots & payload
            shots = repo_dir / "docs" / "screenshots"
            for name in ("01-vr-world.png", "02-vr-interaction.png", "03-vr-menu.png"):
                Image.fromarray(np.full((32, 32, 3), 100, dtype=np.uint8)).save(shots / name)
            (pkg_dir / "payload" / "hero_vr.dll").write_bytes(b"vr-dll")
            # Simulate overlapping file that VR mod layers on top of Chinese patch
            (pkg_dir / "payload" / "zh_patch_strings.dat").write_text("vr-overlaid", encoding="utf-8")

            # Audit passes and verifies chinese_patch_docs
            aud_ok = _run_cli("release-audit", "hero-game", "--games-root", str(games_root))
            self.assertEqual(aud_ok.returncode, 0, aud_ok.stdout + aud_ok.stderr)
            self.assertIn("chinese_patch_docs", aud_ok.stdout)
            self.assertIn("VERDICT PASS", aud_ok.stdout)

            # Removing the patch URL from README.zh-CN.md must fail audit
            zh_path = repo_dir / "README.zh-CN.md"
            orig_zh = zh_path.read_text(encoding="utf-8")
            zh_path.write_text(orig_zh.replace(patch_url, "no-link"), encoding="utf-8")
            aud_bad = _run_cli("release-audit", "hero-game", "--games-root", str(games_root))
            self.assertEqual(aud_bad.returncode, 1, aud_bad.stdout)
            self.assertIn("chinese_patch_docs", aud_bad.stdout)
            zh_path.write_text(orig_zh, encoding="utf-8")

            # Installer must accept the Chinese-patched EXE SHA-256 (compatible_exe_sha256s)
            inst_proc = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(pkg_dir / "scripts" / "install.ps1"),
                    "-GameDir",
                    str(fake_game),
                    "-NonInteractive",
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(inst_proc.returncode, 0, inst_proc.stdout + inst_proc.stderr)
            self.assertIn("compatible patched edition", inst_proc.stdout)
            self.assertTrue((fake_game / "hero_vr.dll").is_file())

            # Uninstalling VR Mod restores the Chinese patch's original file cleanly
            uninst_proc = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(pkg_dir / "scripts" / "uninstall.ps1"),
                    "-GameDir",
                    str(fake_game),
                    "-NonInteractive",
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(uninst_proc.returncode, 0, uninst_proc.stdout + uninst_proc.stderr)
            self.assertFalse((fake_game / "hero_vr.dll").exists())
            self.assertEqual((fake_game / "zh_patch_strings.dat").read_text(encoding="utf-8"), "汉化补丁原始数据")

            # Unknown third EXE SHA-256 must STILL be rejected fail-closed
            (fake_game / "Hero.exe").write_bytes(patched_exe_bytes + b"UNKNOWN_UPDATE")
            inst_bad = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(pkg_dir / "scripts" / "install.ps1"),
                    "-GameDir",
                    str(fake_game),
                    "-NonInteractive",
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertNotEqual(inst_bad.returncode, 0, inst_bad.stdout + inst_bad.stderr)
            self.assertIn("Unsupported game version", inst_bad.stdout)

    def test_release_promo_prepare_gate_and_mock_reddit_discord(self) -> None:
        from vrmod_lib.promo import check_promo_config, mask_webhook_url, post_to_discord, post_to_reddit, prepare_promo_bundle

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            games_root = root / "games"
            fake_game = root / "MyGame"
            _make_minimal_pe(fake_game / "MyGame.exe", 0x8664, b"\x00d3d11.dll\x00")
            self.assertEqual(
                _run_cli("init", "my-game", "--name", "My Game", "--game-dir", str(fake_game), "--games-root", str(games_root)).returncode,
                0,
            )
            self.assertEqual(
                _run_cli(
                    "release-init",
                    "my-game",
                    "--version",
                    "1.0.0",
                    "--owner",
                    "testuser",
                    "--platform",
                    "Steam (PC)",
                    "--game-version",
                    "v1.0",
                    "--games-root",
                    str(games_root),
                ).returncode,
                0,
            )
            rel_dir = games_root / "my-game" / "release"
            shots_dir = rel_dir / "repo" / "docs" / "screenshots"
            shots_dir.mkdir(parents=True, exist_ok=True)
            Image.fromarray(np.full((32, 32, 3), 120, dtype=np.uint8)).save(shots_dir / "vr_01.png")
            dist_dir = rel_dir / "dist"
            dist_dir.mkdir(parents=True, exist_ok=True)
            (dist_dir / "my-game-vrmod-v1.0.0.zip.sha256").write_text("abc123def456  my-game-vrmod-v1.0.0.zip\n", encoding="utf-8")

            # 1. Prepare promo bundle works without permission and auto-reads owner from RELEASE_PERMISSION.md
            prep = prepare_promo_bundle(rel_dir)
            self.assertEqual(prep["repo_url"], "https://github.com/testuser/my-game-vrmod")
            promo_dir = Path(prep["promo_dir"])
            for fn in (
                "reddit_post.json",
                "reddit_post.md",
                "discord_payload.json",
                "flat2vr_discord.md",
                "steam_guide_en.bbcode",
                "bilibili_zh.md",
            ):
                self.assertTrue((promo_dir / fn).is_file(), f"Missing promo file: {fn}")
            self.assertIn("abc123def456", (promo_dir / "reddit_post.md").read_text(encoding="utf-8"))
            self.assertIn("raw.githubusercontent.com/testuser/my-game-vrmod/main/docs/screenshots/vr_01.png", (promo_dir / "discord_payload.json").read_text(encoding="utf-8"))

            # 2. Manual gate blocks posting while PENDING or without --confirm-human-approved
            with self.assertRaises(ValueError):
                post_to_reddit(rel_dir, confirm_human_approved=False, dry_run=True)
            with self.assertRaises(ValueError):
                post_to_discord(rel_dir, confirm_human_approved=True, dry_run=True)

            # Approve permission
            perm_p = rel_dir / "RELEASE_PERMISSION.md"
            perm_p.write_text(perm_p.read_text(encoding="utf-8").replace("Status: PENDING", "Status: APPROVED"), encoding="utf-8")

            # 3. Local config + secret masking
            cfg_p = root / "publish.local.json"
            cfg_p.write_text(
                json.dumps(
                    {
                        "reddit": {
                            "enabled": True,
                            "client_id": "cid123",
                            "client_secret": "csec456",
                            "username": "alice",
                            "password": "pw",
                            "subreddits": ["flat2vr", "pcvr"],
                        },
                        "discord": {
                            "enabled": True,
                            "webhook_urls": ["https://discord.com/api/webhooks/111222333/supersecrettoken9999"],
                        },
                    }
                ),
                encoding="utf-8",
            )
            chk = check_promo_config(cfg_p)
            self.assertTrue(chk["reddit"]["ready"])
            self.assertTrue(chk["discord"]["ready"])
            self.assertNotIn("supersecrettoken", json.dumps(chk))
            self.assertEqual(mask_webhook_url("https://discord.com/api/webhooks/111222333/supersecrettoken9999"), "https://discord.com/api/webhooks/111222333/****9999")

            # 4. Dry-run succeeds without network
            r_dry = post_to_reddit(rel_dir, confirm_human_approved=True, dry_run=True, config_path=cfg_p)
            d_dry = post_to_discord(rel_dir, confirm_human_approved=True, dry_run=True, config_path=cfg_p)
            self.assertTrue(r_dry["dry_run"] and r_dry["credentials_ready"])
            self.assertTrue(d_dry["dry_run"] and d_dry["credentials_ready"])

            # 5. Mocked Reddit OAuth2 + submit across 2 subreddits
            reddit_calls: list[tuple[str, bytes, dict[str, str]]] = []

            def fake_reddit_http(url: str, body: bytes, headers: dict[str, str], _timeout: float) -> tuple[int, str]:
                reddit_calls.append((url, body, headers))
                if "access_token" in url:
                    return 200, json.dumps({"access_token": "tok_xyz"})
                return 200, json.dumps({"json": {"errors": [], "data": {"url": "https://reddit.com/r/flat2vr/comments/1", "id": "t3_1"}}})

            r_live = post_to_reddit(
                rel_dir,
                confirm_human_approved=True,
                dry_run=False,
                config_path=cfg_p,
                delay_sec=0.0,
                http_post=fake_reddit_http,
            )
            self.assertTrue(r_live["ok"])
            self.assertEqual(len(r_live["results"]), 2)
            self.assertEqual(len(reddit_calls), 3)  # 1 token + 2 submits
            self.assertIn("Basic ", reddit_calls[0][2]["Authorization"])
            self.assertEqual(reddit_calls[1][2]["Authorization"], "bearer tok_xyz")

            # 6. Mocked Discord Webhook Embed post
            discord_calls: list[tuple[str, bytes, dict[str, str]]] = []

            def fake_discord_http(url: str, body: bytes, headers: dict[str, str], _timeout: float) -> tuple[int, str]:
                discord_calls.append((url, body, headers))
                return 200, json.dumps({"id": "987654321"})

            d_live = post_to_discord(
                rel_dir,
                confirm_human_approved=True,
                dry_run=False,
                config_path=cfg_p,
                http_post=fake_discord_http,
            )
            self.assertTrue(d_live["ok"])
            self.assertEqual(d_live["results"][0]["message_id"], "987654321")
            self.assertTrue(discord_calls[0][0].endswith("?wait=true"))
            sent_json = json.loads(discord_calls[0][1].decode("utf-8"))
            self.assertEqual(len(sent_json["embeds"]), 1)

    def test_release_media_prerelease_autorecord_gif_audit_and_youtube_upload(self) -> None:
        import os

        from vrmod_lib.media import (
            create_desktop_playtest_launcher,
            format_chapter_time,
            init_media_plan_template,
            parse_timestamp,
            prune_raw_recordings,
            record_prerelease_session,
            remove_desktop_playtest_launcher,
            should_prerelease_record,
            upload_youtube_video,
            watch_and_record_prerelease,
        )
        from vrmod_lib.promo import prepare_promo_bundle
        from vrmod_lib.release import audit_release

        # Timestamp helpers
        self.assertEqual(parse_timestamp("01:30"), 90.0)
        self.assertEqual(parse_timestamp("1:02:03.5"), 3723.5)
        self.assertEqual(format_chapter_time(90.0), "01:30")
        self.assertEqual(format_chapter_time(3723.0), "1:02:03")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            games_root = root / "games"
            fake_game = root / "MediaGame"
            fake_game.mkdir(parents=True)
            fake_exe = fake_game / "MediaGame.exe"
            fake_exe.write_bytes(b"MZ" + b"\x00" * 512)

            self.assertEqual(_run_cli("init", "media-game", "--name", "Media Game", "--game-dir", str(fake_game), "--games-root", str(games_root)).returncode, 0)
            self.assertEqual(
                _run_cli(
                    "release-init",
                    "media-game",
                    "--version",
                    "1.0.0",
                    "--owner",
                    "alice",
                    "--game-version",
                    "v1.0",
                    "--games-root",
                    str(games_root),
                ).returncode,
                0,
            )
            rel_dir = games_root / "media-game" / "release"

            # 1. Pre-release auto-record & Steam watcher MUST be enabled while PENDING
            allowed, _ = should_prerelease_record(rel_dir)
            self.assertTrue(allowed)
            dry_rec = record_prerelease_session(rel_dir, exe_path=fake_exe, dry_run=True)
            self.assertFalse(dry_rec["skipped"])
            self.assertTrue(dry_rec["dry_run"])
            dry_watch = watch_and_record_prerelease(rel_dir, dry_run=True)
            self.assertFalse(dry_watch["skipped"])
            self.assertTrue(dry_watch["dry_run"])
            self.assertEqual(dry_watch["process_name"], "MediaGame.exe")

            # Desktop playtest-record .bat launcher created pre-release & removed cleanly
            fake_desk = root / "Desktop"
            made = create_desktop_playtest_launcher(rel_dir, desktop_dir=fake_desk)
            self.assertTrue(made["created"])
            bat_p = Path(made["launcher_path"])
            self.assertTrue(bat_p.is_file())
            self.assertIn("--record-session", bat_p.read_text(encoding="utf-8"))
            rem = remove_desktop_playtest_launcher(rel_dir, desktop_dir=fake_desk)
            self.assertTrue(rem["removed"])
            self.assertFalse(bat_p.exists())

            # Rolling prune keeps newest N recordings
            raw_dir = rel_dir / "raw_video"
            raw_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(5):
                f = raw_dir / f"clip_{idx}.mp4"
                f.write_bytes(b"mp4data")
                os.utime(f, (1700000000 + idx * 10, 1700000000 + idx * 10))
            removed = prune_raw_recordings(raw_dir, max_keep=3)
            self.assertEqual(len(removed), 2)
            self.assertEqual(len(list(raw_dir.glob("*.mp4"))), 3)

            # 2. Media plan template + audit rejects .mp4 in repo/
            plan_p = init_media_plan_template(rel_dir, source_video=raw_dir / "clip_4.mp4")
            self.assertTrue(plan_p.is_file())
            leaked_mp4 = rel_dir / "repo" / "docs" / "screenshots" / "raw.mp4"
            leaked_mp4.write_bytes(b"not-allowed-in-git-repo")
            aud_leaked = audit_release(rel_dir)
            hyg = next(c for c in aud_leaked["checks"] if c["name"] == "hygiene_no_leaks")
            self.assertEqual(hyg["status"], "FAIL")
            leaked_mp4.unlink()

            # 3. Approve RELEASE_PERMISSION.md -> post-release auto-record turns OFF automatically!
            perm = rel_dir / "RELEASE_PERMISSION.md"
            perm.write_text(
                perm.read_text(encoding="utf-8")
                .replace("Status: PENDING", "Status: APPROVED")
                .replace("reviewed by human: no", "reviewed by human: yes"),
                encoding="utf-8",
            )
            allowed_post, _ = should_prerelease_record(rel_dir)
            self.assertFalse(allowed_post)
            post_rec = record_prerelease_session(rel_dir, exe_path=fake_exe, dry_run=False)
            self.assertTrue(post_rec["skipped"])
            post_watch = watch_and_record_prerelease(rel_dir, dry_run=False)
            self.assertTrue(post_watch["skipped"])
            post_launcher = create_desktop_playtest_launcher(rel_dir, desktop_dir=fake_desk)
            self.assertTrue(post_launcher["skipped"])

            # 4. YouTube resumable upload: manual gate + mocked chunked upload + promo auto-embed
            media_dir = rel_dir / "media"
            vid_file = media_dir / "gameplay.mp4"
            vid_file.write_bytes(b"A" * 2048)
            thumb_file = media_dir / "thumb.jpg"
            thumb_file.write_bytes(b"\xff\xd8\xff\xd9")
            meta_file = media_dir / "youtube_metadata.json"
            meta_file.write_text(
                json.dumps(
                    {
                        "title": "Media Game VR Mod v1.0.0 Gameplay",
                        "description": "00:00 Overview",
                        "tags": ["VR", "PCVR"],
                        "categoryId": "20",
                        "privacyStatus": "public",
                        "video_path": str(vid_file),
                        "thumbnail_path": str(thumb_file),
                    }
                ),
                encoding="utf-8",
            )
            sec_file = root / "youtube_client_secret.json"
            sec_file.write_text(
                json.dumps({"installed": {"client_id": "yt_cid", "client_secret": "yt_csec"}}),
                encoding="utf-8",
            )
            tok_file = root / "youtube_token.json"
            tok_file.write_text(json.dumps({"refresh_token": "yt_rtok"}), encoding="utf-8")

            # Must refuse without --confirm-human-approved
            with self.assertRaises(ValueError):
                upload_youtube_video(rel_dir, client_secret_path=sec_file, token_path=tok_file, confirm_human_approved=False)

            # Dry-run passes
            yt_dry = upload_youtube_video(
                rel_dir,
                client_secret_path=sec_file,
                token_path=tok_file,
                confirm_human_approved=True,
                dry_run=True,
            )
            self.assertTrue(yt_dry["dry_run"] and yt_dry["ready"])

            # Mocked chunked resumable upload (2 chunks of 1024 bytes) + thumbnail upload
            yt_calls: list[tuple[str, str]] = []

            def fake_yt_http(method: str, url: str, body: bytes, headers: dict[str, str], _timeout: float):
                yt_calls.append((method, url))
                if "oauth2.googleapis.com/token" in url:
                    return 200, {}, json.dumps({"access_token": "yt_access_123"})
                if "uploadType=resumable" in url:
                    return 200, {"location": "https://upload.example/session/abc"}, ""
                if url == "https://upload.example/session/abc":
                    cr = headers.get("Content-Range", "")
                    if cr.startswith("bytes 0-1023/"):
                        return 308, {}, ""
                    return 200, {}, json.dumps({"id": "dQw4w9WgXcQ"})
                if "thumbnails/set" in url:
                    return 200, {}, json.dumps({"items": []})
                return 404, {}, "unexpected"

            yt_live = upload_youtube_video(
                rel_dir,
                client_secret_path=sec_file,
                token_path=tok_file,
                confirm_human_approved=True,
                dry_run=False,
                http_request=fake_yt_http,
                chunk_size=1024,
            )
            self.assertTrue(yt_live["ok"])
            self.assertEqual(yt_live["url"], "https://youtu.be/dQw4w9WgXcQ")
            self.assertTrue(yt_live["thumbnail_uploaded"])
            self.assertEqual(len(yt_calls), 5)  # token + init + chunk1(308) + chunk2(200) + thumbnail
            self.assertTrue((media_dir / "youtube_published.json").is_file())

            # Promo bundle now auto-embeds the YouTube URL & Steam [previewyoutube=...] player!
            prepare_promo_bundle(rel_dir, owner="alice")
            steam_bb = (rel_dir / "promo" / "steam_guide_en.bbcode").read_text(encoding="utf-8")
            reddit_md = (rel_dir / "promo" / "reddit_post.md").read_text(encoding="utf-8")
            self.assertIn("[previewyoutube=dQw4w9WgXcQ;full][/previewyoutube]", steam_bb)
            self.assertIn("https://youtu.be/dQw4w9WgXcQ", reddit_md)
            manual_guide = (rel_dir / "promo" / "MANUAL_POST_GUIDE.md").read_text(encoding="utf-8")
            self.assertIn("https://discord.gg/flat2vr", manual_guide)
            self.assertIn("https://www.reddit.com/r/flat2vr/submit", manual_guide)
            self.assertIn("Steam Community Guide", manual_guide)


class TestDesignBenchmarksAndFirstPrinciples(unittest.TestCase):
    def test_design_cards_schema_index_and_first_principles_integrity(self) -> None:
        a_bench = SKILLS_DIR / "vr-game-design" / "benchmarks"
        c_bench = CLAUDE_SKILLS_DIR / "vr-game-design" / "benchmarks"
        self.assertTrue(a_bench.is_dir())
        self.assertTrue(c_bench.is_dir())

        # Exact SHA-256 parity for benchmarks directory including FIRST_PRINCIPLES.md
        a_snap = _dir_snapshot(a_bench)
        c_snap = _dir_snapshot(c_bench)
        self.assertEqual(set(a_snap.keys()), set(c_snap.keys()))
        for rel, data in a_snap.items():
            self.assertEqual(
                hashlib.sha256(data).hexdigest(),
                hashlib.sha256(c_snap[rel]).hexdigest(),
                f"Benchmark mirror SHA-256 mismatch: {rel}",
            )

        # Tier-0 FIRST_PRINCIPLES.md exists, stays lean, is open/evolvable, has >=10 unique FP-## axes, and is linked from SKILL.md & INDEX.md
        fp_path = a_bench / "FIRST_PRINCIPLES.md"
        self.assertTrue(fp_path.is_file())
        self.assertLessEqual(fp_path.stat().st_size, 8000, "FIRST_PRINCIPLES.md should stay ultra-lean (<8 KB)")
        fp_text = fp_path.read_text(encoding="utf-8")
        self.assertIn("Evolution Rule", fp_text)
        fp_ids = re.findall(r"^##\s+(FP-\d{2})\s*:", fp_text, flags=re.MULTILINE)
        self.assertEqual(len(fp_ids), len(set(fp_ids)), f"Duplicate FP-## IDs: {fp_ids}")
        self.assertGreaterEqual(len(fp_ids), 10)
        for i in range(1, 11):
            self.assertIn(f"FP-{i:02d}", fp_ids)

        # English-only KB policy: zero CJK characters inside benchmarks/*.md
        cjk_re = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
        for md_file in sorted(a_bench.glob("*.md")):
            text = md_file.read_text(encoding="utf-8")
            self.assertIsNone(cjk_re.search(text), f"Non-English CJK text found in English-only KB file: {md_file.name}")

        # Standing English-only KB & lookup rule present in always-loaded project rule docs & synced skills
        for doc_rel in (
            "AGENTS.md",
            "templates/AGENTS.md",
            ".agents/skills/vr-game-design/SKILL.md",
            ".agents/skills/vr-playbook-lookup/SKILL.md",
            ".claude/skills/vr-game-design/SKILL.md",
            ".claude/skills/vr-playbook-lookup/SKILL.md",
        ):
            doc_text = (REPO_ROOT / doc_rel).read_text(encoding="utf-8").lower()
            self.assertIn("english-only", doc_text, f"Standing English-only KB/lookup rule missing from {doc_rel}")
            self.assertIn("translate non-english", doc_text, f"Translation guidance missing from {doc_rel}")

        # Templates include FP-09, FP-10, and Native Button Ownership Matrix
        vr_design_tpl = (REPO_ROOT / "templates" / "VR_DESIGN.md").read_text(encoding="utf-8")
        self.assertIn("FP-09", vr_design_tpl)
        self.assertIn("FP-10", vr_design_tpl)
        controls_tpl = (REPO_ROOT / "templates" / "CONTROLS.md").read_text(encoding="utf-8")
        self.assertIn("Native Button Ownership vs. Mod Intercept/Pass-Through Matrix", controls_tpl)
        self.assertIn("Zero Silent Masking Rule", controls_tpl)

        skill_text = (SKILLS_DIR / "vr-game-design" / "SKILL.md").read_text(encoding="utf-8")
        index_text = (a_bench / "INDEX.md").read_text(encoding="utf-8")
        self.assertIn("FIRST_PRINCIPLES.md", skill_text)
        self.assertIn("FIRST_PRINCIPLES.md", index_text)
        for fp_id in fp_ids:
            self.assertIn(fp_id, index_text, f"{fp_id} missing from benchmarks/INDEX.md")

        # Validate all DESIGN-### cards across topic files
        topic_files = [
            "locomotion-and-traversal.md",
            "combat-weapons-and-physics.md",
            "tools-vehicles-and-cockpits.md",
            "ui-inventory-narrative-and-puzzles.md",
        ]
        seen_ids: list[str] = []
        required_fields = (
            "Keywords:",
            "Benchmarks:",
            "Core VR Pattern:",
            "When to Use:",
            "Flat-to-VR Pitfalls & Guardrails:",
            "Related Rules:",
        )
        for fname in topic_files:
            fpath = a_bench / fname
            self.assertTrue(fpath.is_file(), f"Missing benchmark topic file: {fname}")
            text = fpath.read_text(encoding="utf-8")
            matches = list(re.finditer(r"^##\s+(DESIGN-\d{3})\s*:\s*(.+)$", text, flags=re.MULTILINE))
            self.assertGreater(len(matches), 0, f"No DESIGN-### cards in {fname}")
            for idx, m in enumerate(matches):
                cid = m.group(1)
                seen_ids.append(cid)
                start = m.end()
                end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
                card_body = text[start:end]
                for field in required_fields:
                    self.assertIn(field, card_body, f"{cid} in {fname} missing field {field}")
                self.assertIn(cid, index_text, f"{cid} not indexed in benchmarks/INDEX.md")

        self.assertEqual(len(seen_ids), len(set(seen_ids)), f"Duplicate DESIGN-### IDs: {seen_ids}")
        self.assertGreaterEqual(len(seen_ids), 25)
        self.assertIn("DESIGN-024", seen_ids)
        self.assertIn("DESIGN-025", seen_ids)

    def test_lookup_design_and_principles_english_recall(self) -> None:
        # lookup --help states English-only policy & FP-01..FP-10
        hlp = _run_cli("lookup", "--help")
        self.assertEqual(hlp.returncode, 0, hlp.stderr)
        self.assertIn("English-only", hlp.stdout)
        self.assertIn("FP-01..FP-10", hlp.stdout)

        # --principles lists all active FP-## axes cleanly (open set, >=10)
        pr = _run_cli("lookup", "--principles", "--json")
        self.assertEqual(pr.returncode, 0, pr.stderr)
        pr_data = json.loads(pr.stdout)
        fp_ids = [item["id"] for item in pr_data["principles"]["items"]]
        self.assertGreaterEqual(len(fp_ids), 10)
        self.assertEqual(fp_ids[:10], [f"FP-{i:02d}" for i in range(1, 11)])

        # Crisp English mechanic & pilot queries must recall the right card at rank #1
        expected_top1 = {
            "grapple": "DESIGN-002",
            "sniper scope": "DESIGN-010",
            "cockpit": "DESIGN-015",
            "rover cockpit": "DESIGN-015",
            "weapon wheel": "DESIGN-008",
            "backpack": "DESIGN-020",
            "climbing": "DESIGN-005",
            "climbing ledge": "DESIGN-005",
            "stealth": "DESIGN-007",
            "console switch": "DESIGN-022",
            "tabletop": "DESIGN-023",
            "walkie-talkie": "DESIGN-016",
            "radio dialogue choice": "DESIGN-016",
            "slope teleport": "DESIGN-001",
            "helmet visor": "FP-02",
            "carry body": "FP-02",
            "remote drone probe": "FP-01",
            "laser designator": "FP-04",
            "cutscene camera takeover": "DESIGN-021",
            "novel": "FP-08",
            "DESIGN-014": "DESIGN-014",
            "DESIGN-024": "DESIGN-024",
            "DESIGN-025": "DESIGN-025",
            "FP-01": "FP-01",
            "FP-09": "FP-09",
            "FP-10": "FP-10",
            # SW2 pilot precision, stemming, and modifier-dampening regression queries
            "bullet time slow motion": "DESIGN-024",
            "chi magic spell": "DESIGN-019",
            "dual wielding": "DESIGN-024",
            "rpg inventory upgrade crafting": "DESIGN-025",
            "floating damage numbers enemy health bar": "FP-10",
            "hub fast travel": "DESIGN-025",
        }
        for query, expected_id in expected_top1.items():
            proc = _run_cli("lookup", "--design", query, "--limit", "5", "--json")
            self.assertEqual(proc.returncode, 0, f"lookup --design {query!r} failed: {proc.stderr}")
            data = json.loads(proc.stdout)
            matches = data["design"]["matches"]
            self.assertGreater(len(matches), 0, f"Zero hits for query {query!r}")
            self.assertEqual(
                matches[0]["id"],
                expected_id,
                f"Expected {expected_id} at #1 for {query!r}, got {[(m['id'], m['score']) for m in matches[:3]]}",
            )

        # Direct unit checks for word-boundary precision & light English stemming
        from vrmod_lib.playbook import _match_term_tokens, _word_tokens

        self.assertEqual(_match_term_tokens(["motion"], _word_tokens("locomotion")), (False, False))
        self.assertEqual(_match_term_tokens(["chi"], _word_tokens("branching dialogue")), (False, False))
        self.assertEqual(_match_term_tokens(["two"], _word_tokens("Firewatch VR (TwoForksVR)")), (False, False))
        for q_word, doc_word in (
            ("wielding", "dual wield"),
            ("sliding", "slide rail"),
            ("climbing", "climb ledge"),
            ("throwing", "throw assist"),
            ("crafting", "craft gem"),
        ):
            matched, _ = _match_term_tokens([q_word], _word_tokens(doc_word))
            self.assertTrue(matched, f"Expected stem match for {q_word!r} in {doc_word!r}")

        # Negative word-boundary & modifier-dampening guards (must NOT false-hit substrings)
        forbidden_hits = {
            "bullet time slow motion": {"DESIGN-001", "FP-06"},
            "chi magic spell": {"DESIGN-016", "FP-09"},
        }
        for query, bad_ids in forbidden_hits.items():
            proc = _run_cli("lookup", "--design", query, "--limit", "10", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            hit_ids = {m["id"] for m in json.loads(proc.stdout)["design"]["matches"]}
            self.assertEqual(
                hit_ids & bad_ids,
                set(),
                f"Word-boundary false hit for {query!r}: {hit_ids & bad_ids} in {hit_ids}",
            )
        bt_top3 = {
            m["id"]
            for m in json.loads(
                _run_cli("lookup", "--design", "bullet time slow motion", "--limit", "3", "--json").stdout
            )["design"]["matches"]
        }
        self.assertNotIn("DESIGN-006", bt_top3)

        cs_top3 = {
            m["id"]
            for m in json.loads(
                _run_cli("lookup", "--design", "chainsaw two handed melee", "--limit", "3", "--json").stdout
            )["design"]["matches"]
        }
        self.assertNotIn("DESIGN-016", cs_top3)
        self.assertTrue({"DESIGN-009", "DESIGN-012"}.issubset(cs_top3))

        # Generic modifier dampening: DESIGN-008 must NOT rank #1 for hub fast travel or fast sprint slide,
        # and DESIGN-009 must NOT outrank DESIGN-024 or DESIGN-013 for dual wielding
        for query, forbidden_top1 in (
            ("hub fast travel", "DESIGN-008"),
            ("fast sprint slide", "DESIGN-008"),
        ):
            proc = _run_cli("lookup", "--design", query, "--limit", "5", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            matches = json.loads(proc.stdout)["design"]["matches"]
            self.assertGreater(len(matches), 0)
            self.assertNotEqual(
                matches[0]["id"],
                forbidden_top1,
                f"{forbidden_top1} should not hijack #1 for {query!r}: {[(m['id'], m['score']) for m in matches[:3]]}",
            )
        dw_matches = json.loads(
            _run_cli("lookup", "--design", "dual wielding", "--limit", "5", "--json").stdout
        )["design"]["matches"]
        dw_ids = [m["id"] for m in dw_matches]
        self.assertEqual(dw_ids[0], "DESIGN-024")
        self.assertIn("DESIGN-013", dw_ids)
        if "DESIGN-009" in dw_ids:
            self.assertLess(dw_ids.index("DESIGN-013"), dw_ids.index("DESIGN-009"))

        # Multi-card pilot queries must surface all key target cards in top results
        expected_top3_sets = {
            "comic journal": {"FP-09", "DESIGN-022", "DESIGN-016"},
            "optical zoom telemeter": {"FP-02", "DESIGN-010"},
            "handheld scanner detector": {"DESIGN-014", "DESIGN-020"},
            "radio dialogue choice": {"DESIGN-016", "FP-09"},
            "slope teleport": {"DESIGN-001", "FP-06"},
            "remote drone probe": {"FP-01", "DESIGN-021"},
        }
        for query, expected_ids in expected_top3_sets.items():
            proc = _run_cli("lookup", "--design", query, "--limit", "5", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            top3 = {m["id"] for m in json.loads(proc.stdout)["design"]["matches"][:3]}
            self.assertTrue(
                expected_ids.issubset(top3),
                f"Expected {expected_ids} in top 3 for {query!r}, got {top3}",
            )

        # "first principles" recalls all FP-01..FP-10
        proc = _run_cli("lookup", "--design", "first principles", "--limit", "12", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        ids = {m["id"] for m in json.loads(proc.stdout)["design"]["matches"]}
        for i in range(1, 11):
            self.assertIn(f"FP-{i:02d}", ids, f"FP-{i:02d} not recalled for 'first principles'")

        # Non-ASCII/CJK query emits a concise English-only hint when no strong hits match
        zh_json = _run_cli("lookup", "--design", "漫游车座舱", "--limit", "5", "--json")
        self.assertEqual(zh_json.returncode, 0, zh_json.stderr)
        zh_data = json.loads(zh_json.stdout)["design"]
        self.assertEqual(zh_data["matches"], [])
        self.assertIn("English-only", zh_data.get("hint", ""))
        zh_txt = _run_cli("lookup", "--design", "漫游车座舱", "--limit", "5")
        self.assertEqual(zh_txt.returncode, 0, zh_txt.stderr)
        self.assertIn("Hint:", zh_txt.stdout)
        self.assertIn("English-only", zh_txt.stdout)


if __name__ == "__main__":
    unittest.main()
