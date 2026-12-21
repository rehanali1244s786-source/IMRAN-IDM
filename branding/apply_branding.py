#!/usr/bin/env python3
"""Apply an unofficial IMRAN IDM visual rebrand to a fresh v0.6.1 source checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
OLD = "Mister Download Manager"
NEW = "IMRAN IDM"

# A fixed ID for this fork's Windows installer; distinct from the original application.
FORK_GUID = "B01222C4-5BFD-49A8-BB4F-8046381ACD0A"
ORIGINAL_GUID = "667DB4D8-32C2-4487-A0E5-5825BF29778C"
UPDATE_MESSAGE = "Updates for IMRAN IDM are installed manually. This is an unofficial build."
ABOUT_OLD = "The download manager you already know, rebuilt to be faster. Free and open source under the GNU GPL, version 3 or later. Videos are found by yt-dlp; torrents run on librqbit."
ABOUT_NEW = "Unofficial IMRAN IDM fork of Mister Download Manager (2026-12-21). Copyright: Ahmed Nefzaoui and contributors. GPL version 3 or later."
NOTICE = """# IMRAN IDM — unofficial modified edition

This edition modifies Mister Download Manager v0.6.1.
Branding changes: 2026-12-21. Original project and copyright holders:
Ahmed Nefzaoui and contributors. Original project:
https://github.com/anefzaoui/misterdownloadmanager

Licensed under GNU GPL version 3 or later. See LICENSE and ATTRIBUTION.md.
The original copyright, notices, and third-party credits are retained.
This is not the original project, an official release of it, or Internet Download Manager.
The IMRAN IDM logo and name identify the modified edition only.
This software has no warranty (see the GPL).

If you distribute a binary built from this tree, supply its complete corresponding
modified source, build scripts, and license to recipients in compliance with GPL.
Publish your own support and source-download links before public distribution.
"""

PREFIXES = ("crates/", "i18n/", "extension/", "tools/", "android/", "data/")
SUFFIXES = {".rs", ".toml", ".tsv", ".po", ".pot", ".json", ".xml", ".kt", ".kts",
            ".iss", ".isl", ".ps1", ".py", ".sh", ".js", ".html", ".css", ".plist",
            ".desktop", ".txt", ".yml", ".yaml"}
# Keep official URLs and identifiers, which are not ours to claim. In particular,
# upstream git dependencies, signing-key locations, extension store IDs and Android package
# identifiers are NOT mechanically renamed.
URL_ORIGIN = re.compile(r'https?://[^\s"\'<>\x60]+|anefzaoui/misterdownloadmanager|(?:[\w.-]+\.)?misterdownloadmanager\.com', re.I)
EXE = re.compile(r'(?<![\w.-])misterdownloadmanager(?P<tail>-(?:nmhost|cli|mcp))?\.exe\b', re.I)
BIN = re.compile(r'(?<![\w./@-])misterdownloadmanager(?P<tail>-(?:nmhost|cli|mcp))?(?![\w.-])', re.I)
# The bare bin pattern deliberately excludes periods, paths and domain segments; explicit
# Cargo and executable references are also handled below.
ASSET_MAP = {
    **{f"crates/app/assets/icons/app/mdm-{s}.png": f"icon-{s}.png" for s in (16,20,24,32,48,64,128,256)},
    "crates/app/assets/icons/app/mdm.ico": "IMRAN-IDM.ico",
    **{f"extension/icons/icon-{s}.png": f"icon-{s}.png" for s in (16,32,48,128)},
    "docs/images/logo.png": "logo-640.png",
    "website/assets/logo-256.webp": "logo-256.webp",
    "website/assets/logo-64.png": "logo-64.png",
    "website/assets/logo-640.png": "logo-640.png",
    "website/assets/favicon-32.png": "icon-32.png",
    "website/favicon.ico": "IMRAN-IDM.ico",
}
SYMBOLIC = """<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
<style>.ColorScheme-Text { color:#bebebe; }</style>
<path class="ColorScheme-Text" fill="none" stroke="currentColor" stroke-width="1.25" d="M7.5 1a7 7 0 1 0 6.7 9M1 7.5h5.5M7.5 1C4 4 4 10 7.5 14"/>
<path class="ColorScheme-Text" fill="currentColor" d="M10 3h3v5h2.5L11.5 12 7.5 8H10z"/>
<path class="ColorScheme-Text" fill="currentColor" d="M8 13h7v1.5H8z"/>
</svg>
"""

def once(s: str, old: str, new: str, path: str) -> str:
    if s.count(old) != 1:
        raise ValueError(f"{path}: expected one exact v0.6.1 anchor, found {s.count(old)}")
    return s.replace(old, new, 1)


def protect_and_rename(s: str, p: str) -> str:
    # Preserve legal/attribution lines and external links unchanged.
    def line_rebrand(line: str) -> str:
        if re.search(r'copyright|SPDX-License-Identifier', line, re.I):
            return line
        def piece(value: str) -> str:
            value = re.sub(r'Mister[ ]Download[ ]Manager', NEW, value, flags=re.I)
            value = value.replace("MisterDownloadManager-", "IMRAN-IDM-")
            value = EXE.sub(lambda m: "imran-idm" + (m.group("tail") or "").lower() + ".exe", value)
            value = value.replace("MisterDownloadManager", "IMRANIDM")
            # Bare CLI command names (including tests and Cargo env references).
            value = re.sub(r'(?<![\w.-])misterdownloadmanager-(nmhost|cli|mcp)(?![\w.-])', r'imran-idm-\1', value)
            value = value.replace("CARGO_BIN_EXE_misterdownloadmanager", "CARGO_BIN_EXE_imran-idm")
            if p.endswith("Cargo.toml"):
                value = re.sub(r'(?<=name = ")misterdownloadmanager(?=")', 'imran-idm', value)
            return value
        parts = []
        last = 0
        for match in URL_ORIGIN.finditer(line):
            parts.extend((piece(line[last:match.start()]), match.group()))
            last = match.end()
        parts.append(piece(line[last:]))
        return "".join(parts)
    s = "\n".join(line_rebrand(l) for l in s.split("\n"))
    # Abbreviation in translated display text only. Keep the lookup keys stable
    # (they are source strings and can be used as translation identifiers).
    if p.startswith("i18n/") and p.endswith(".tsv") and not p.endswith("languages.tsv"):
        rows = []
        for line in s.split("\n"):
            if not line.startswith("#") and line.count("\t") >= 2:
                a = line.rsplit("\t", 1)
                a[-1] = re.sub(r'\bMDM\b', NEW, a[-1])
                line = "\t".join(a)
            rows.append(line)
        s = "\n".join(rows)
    if p.startswith("extension/_locales/") and p.endswith("/messages.json"):
        # Don't rewrite message keys; only their user-visible values.
        doc = json.loads(s)
        for obj in doc.values():
            if isinstance(obj, dict) and isinstance(obj.get("message"), str):
                obj["message"] = re.sub(r"\bMDM\b", NEW, obj["message"])
        s = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    return s


def transform(s: str, p: str) -> str:
    # Structural patches first, while anchors still use upstream branding.
    if p == "crates/app/src/help.rs":
        s = once(s, ABOUT_OLD, "__IMRAN_ABOUT_NOTICE__", p)
        start = "fn check_against(rt: &tokio::runtime::Handle, ctx: &egui::Context, current: &'static str) -> Slot {"
        a = s.index(start) if s.count(start) == 1 else -1
        if a < 0:
            raise ValueError(f"{p}: missing update check")
        b = s.index("\n}\n", a) + 2
        s = s[:a] + """fn check_against(_rt: &tokio::runtime::Handle, ctx: &egui::Context, _current: &'static str) -> Slot {
    let slot: Slot = Arc::new(Mutex::new(Some(Err("Updates for IMRAN IDM are installed manually. This is an unofficial build.".to_owned()))));
    ctx.request_repaint();
    slot
}""" + s[b:]
    elif p == "crates/app/src/theme.rs":
        # Load the new palette only when Classic is selected; keep its name, ID, layout,
        # metrics, control styles, toolbar icons, and all other original theme options.
        helper = """fn imran_classic_colours() -> Theme {
    let mut theme = crate::themefile::builtin(
        "imran-idm-colours",
        include_str!("../assets/themes/imran-idm-colours.toml"),
    );
    theme.id = CLASSIC.id.clone();
    theme.name = CLASSIC.name.clone();
    theme
}

"""
        s = once(s, "pub fn select(id: &str, ctx: &egui::Context) -> Vec<String> {",
                 helper + "pub fn select(id: &str, ctx: &egui::Context) -> Vec<String> {", p)
        if s.count("set(CLASSIC.clone());") != 2:
            raise ValueError(f"{p}: original Classic selection anchors changed")
        s = s.replace("set(CLASSIC.clone());", "set(imran_classic_colours());")
    elif p == "crates/ipc/src/lib.rs":
        s = once(s, '''        let dir = base.join("misterdownloadmanager");
        let legacy = base.join("idmnext");
        if !dir.exists() && legacy.is_dir() {
            let _ = std::fs::rename(&legacy, &dir);
        }
        Some(dir)''', '''        // A fork must not take ownership of the original app's profile.
        Some(base.join("imran-idm"))''', p)
    elif p == "crates/crash/src/auto.rs":
        # No submission of private crash payloads to the upstream project's relay.
        a = "pub async fn send(http: &reqwest::Client, url: &str, p: &Payload) -> Outcome {"
        s = once(s, a, '''#[allow(unreachable_code)]
pub async fn send(http: &reqwest::Client, url: &str, p: &Payload) -> Outcome {
    return Outcome::Refused("Automatic reporting is disabled in this unofficial build.".to_owned());''', p)
    elif p == "tools/installer/mdm.iss":
        s = once(s, ORIGINAL_GUID, FORK_GUID, p)
        s = once(s, "AppPublisher=Ahmed Nefzaoui", "AppPublisher=IMRAN IDM (unofficial modified edition)", p)
        s = once(s, "VersionInfoCompany=Ahmed Nefzaoui", "VersionInfoCompany=IMRAN IDM", p)
        s = once(s, "AppUpdatesURL=https://github.com/anefzaoui/misterdownloadmanager/releases\n", "; No update provider is configured for this unofficial edition.\n", p)
        s = once(s, 'Source: "{#Root}\\ATTRIBUTION.md"; DestDir: "{app}"; DestName: "ATTRIBUTION.txt"; Flags: ignoreversion', 'Source: "{#Root}\\ATTRIBUTION.md"; DestDir: "{app}"; DestName: "ATTRIBUTION.txt"; Flags: ignoreversion\nSource: "{#Root}\\IMRAN-BRANDING-NOTICE.md"; DestDir: "{app}"; DestName: "IMRAN-BRANDING-NOTICE.txt"; Flags: ignoreversion', p)
    elif p == "tools/installer/build.ps1":
        s = once(s, '  Copy-Item (Join-Path $root "ATTRIBUTION.md") (Join-Path $stage "ATTRIBUTION.txt")', '  Copy-Item (Join-Path $root "ATTRIBUTION.md") (Join-Path $stage "ATTRIBUTION.txt")\n  Copy-Item (Join-Path $root "IMRAN-BRANDING-NOTICE.md") (Join-Path $stage "IMRAN-BRANDING-NOTICE.txt")', p)
    elif p == "crates/version/src/winres.rs":
        s = once(s, '.set("CompanyName", "Ahmed Nefzaoui")', '.set("CompanyName", "IMRAN IDM")', p)
    elif p == "crates/tools/src/update.rs":
        # Prefix of the fork's own installers differs from upstream packages.
        pass
    s = protect_and_rename(s, p)
    if p == "crates/app/src/help.rs":
        s = s.replace("__IMRAN_ABOUT_NOTICE__", ABOUT_NEW)
    # Ordinary bare executable basename references in code, including non-extension names on
    # cross-platform paths. Do not edit domains or resource identifiers.
    if p.startswith(("crates/", "tools/")) and p.endswith((".rs", ".toml", ".ps1", ".py", ".sh")):
        s = re.sub(r'(?<=["\'])misterdownloadmanager(?=["\'])', "imran-idm", s)
        s = re.sub(r'(?<=/bin/)misterdownloadmanager(?=["\s\'])', "imran-idm", s)
    return s


def read_text(path: Path) -> tuple[str, bool, bytes]:
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    crlf = b"\r\n" in raw
    return text.replace("\r\n", "\n"), crlf, raw


def plan(root: Path) -> dict[Path, bytes]:
    # Only a fresh source copy of the exact reviewed release.
    required = ("Cargo.toml", "LICENSE", "ATTRIBUTION.md", "crates/app/src/help.rs",
                "crates/ipc/src/lib.rs", "crates/crash/src/auto.rs", "crates/version/src/winres.rs",
                "crates/app/src/theme.rs",
                "tools/installer/mdm.iss", "tools/installer/build.ps1")
    for p in required:
        if not (root/p).is_file():
            raise ValueError(f"Missing source file {p}. Extract/clone the full upstream v0.6.1 source.")
    if not re.search(r'^version\s*=\s*"0\.6\.1"\s*$', (root/"Cargo.toml").read_text(encoding="utf-8"), re.M):
        raise ValueError("This kit is pinned to source version 0.6.1.")
    if (root/"IMRAN-BRANDING-NOTICE.md").exists():
        raise ValueError("Branding notice already exists. Use a fresh clone; this script is not a second-pass editor.")
    changes: dict[Path, bytes] = {}
    for folder in PREFIXES:
        base = root/folder
        if not base.is_dir():
            continue
        for f in base.rglob("*"):
            if not f.is_file() or f.is_symlink() or f.suffix.lower() not in SUFFIXES:
                continue
            p = f.relative_to(root).as_posix()
            if "target" in f.relative_to(root).parts or ".git" in f.relative_to(root).parts:
                continue
            if re.search(r'(?:^|/)(?:license|copying|attribution|notice)(?:[.-]|$)', p, re.I):
                continue
            try:
                old, crlf, raw = read_text(f)
            except UnicodeDecodeError:
                continue
            new = transform(old, p)
            if new != old:
                new = new.replace("\n", "\r\n") if crlf else new
                changes[f] = (b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + new.encode("utf-8")
    # Keep upstream LICENSE, original author metadata and attribution unchanged.
    for p,a in ASSET_MAP.items():
        dest = root/p
        if dest.exists():
            changes[dest] = (ASSETS/a).read_bytes()
        elif p.startswith(("crates/app/assets/icons/app/", "extension/icons/")):
            raise ValueError(f"Missing expected branding asset: {p}")
    for density, n in {"mdpi":48,"hdpi":64,"xhdpi":128,"xxhdpi":128,"xxxhdpi":256}.items():
        path = root/f"android/app/src/main/res/mipmap-{density}/ic_launcher.png"
        if path.exists():
            changes[path] = (ASSETS/f"icon-{n}.png").read_bytes()
    sym = root/"crates/app/assets/icons/app/mdm-symbolic.svg"
    if sym.exists():
        changes[sym] = SYMBOLIC.encode()
    changes[root/"crates/app/assets/themes/imran-idm-colours.toml"] = (HERE/"IMRAN-IDM-Colours.toml").read_bytes()
    changes[root/"IMRAN-BRANDING-NOTICE.md"] = NOTICE.encode()
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory of an unmodified v0.6.1 source checkout")
    parser.add_argument("--dry-run", action="store_true", help="plan/check without writing")
    args = parser.parse_args()
    root = args.source.resolve()
    try:
        changes = plan(root)
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 2
    for p in sorted(changes):
        print(p.relative_to(root).as_posix())
    if not args.dry_run:
        for p, data in changes.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        report = { "original": "v0.6.1", "modified": "2026-12-21", "changes": { p.relative_to(root).as_posix(): hashlib.sha256(data).hexdigest() for p,data in changes.items() }}
        (root/"IMRAN-BRANDING-REPORT.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(f"{'Would modify' if args.dry_run else 'Rebranded'} {len(changes)} files.")
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
