# Third-party notices

NikkiNet is distributed under the MIT License (see `LICENSE`). It downloads and
bundles the following third-party components in release builds:

| Component | License | Source |
| --- | --- | --- |
| [sing-box](https://github.com/SagerNet/sing-box) | GPL-3.0-or-later (library/Android client: GPL-3.0) | https://github.com/SagerNet/sing-box (pinned release v1.14.10) |
| [Wintun](https://www.wintun.net/) | WireGuard / GPL-2.0 / MIT (see upstream) | https://www.wintun.net/ |

The full text of the sing-box license shipped with the pinned release is in
`LICENSES/sing-box-LICENSE.txt`. The Windows TUN driver `wintun.dll` is
downloaded unmodified from the official Wintun release archive; its license is
included inside that archive.

NikkiNet's own source code is MIT-licensed and does not include or modify
sing-box source code. `tools/sing-box.exe` and `tools/wintun.dll` are fetched
from upstream at build time and redistributed unmodified. If you redistribute
NikkiNet binaries, keep this file and the `LICENSES/` directory together with
the binaries and point recipients to the upstream source above, as required by
the GPL.

The Android client in `mobile/` is a build script that rebrands an unmodified
checkout of the official sing-box-for-android client at build time; the
resulting APK is a GPL-3.0 work and its source is available from
https://github.com/SagerNet/sing-box and the `mobile/` scripts in this
repository.
