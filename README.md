# IMRAN IDM — Windows build and releases

An unofficial GPL-3.0-or-later rebrand of Mister Download Manager v0.6.1 (Ahmed Nefzaoui and contributors). The original source is pinned to commit `1783656c2da093d0f402bed3969c61a1152c1b0f` from [the upstream repository](https://github.com/anefzaoui/misterdownloadmanager). This repository holds the branding, color palette, build workflow and mandatory activation integration. The GitHub Actions workflow checks out the pinned source, applies the branding, builds the full x64 Windows installer using upstream's build system, and publishes **only a successful build** as an unsigned private GitHub release with its modified source and SHA-256 checksums.

## Build and release

Open **Actions → Build Windows installer and release → Run workflow**, and enter the live IMRAN IDM activation service HTTPS origin. The final build always applies the desktop activation integration, checks the server health first, and publishes a release only after compilation and checksum verification. There is no new preview mode. Verify first launch, expiry, revocation, and all download paths on Windows before selling. No platform signing or credentials are provided. Do not ignore Windows warnings or install an unverified executable.

The `branding/assets.zip` contains the project's IMRAN IDM icon and logo renditions. The workflow expands these, applies `apply_branding.py` and uses the color theme with the original interface layout preserved. The release asset named `IMRAN-IDM-0.6.1-modified-source.zip` contains the exact modified source tree, including upstream's build scripts, copyright and GPL license. For bundled FFmpeg, see the upstream [mdm-ffmpeg project and release](https://github.com/anefzaoui/mdm-ffmpeg/releases/tag/9.1-20261207), its build instructions and license notices.

The separate website and activation service live at https://github.com/rehanali1244s786-source/IMRAN-IDM-Website (private). The website is not publicly deployed. The final build requires a running activation service. The GPL rights of recipients to inspect, modify and redistribute the covered program must remain intact. The original source and attribution are preserved.
