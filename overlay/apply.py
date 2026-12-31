#!/usr/bin/env python3
"""Turn an upstream RustDesk source tree into the SmartNPV support client.

Every change is either a new file or a replacement of text that must appear exactly once.
When upstream moves that text, this fails and nothing is built, so a release never ships
with a change missing.
"""
import argparse
import base64
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE_URL = "https://github.com/SMART-NPV/support-client"
# For test builds before the server exists. Such a client can't connect anywhere.
TEST_KEY = base64.b64encode(bytes(32)).decode()


def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    found = text.count(old)
    if found != 1:
        raise SystemExit(f"{path}: expected once, found {found} times: {old!r}")
    path.write_text(text.replace(old, new), encoding="utf-8", newline="")


def client_config(test_build: bool) -> bytes:
    config = json.loads((ROOT / "config/client.json").read_text(encoding="utf-8"))
    key_file = ROOT / "config/server.pub"
    if key_file.exists():
        key = key_file.read_text().strip()
    elif test_build:
        key = TEST_KEY
    else:
        raise SystemExit("config/server.pub is missing: the server's id_ed25519.pub")
    if len(base64.b64decode(key, validate=True)) != 32:
        raise SystemExit("config/server.pub is not an ed25519 public key")
    config["override-settings"]["key"] = key
    return json.dumps(config, indent=2).encode()


def embed_config(tree: Path, config: bytes) -> None:
    """RustDesk reads its branding and locked settings from custom.txt, signed with
    RustDesk's own key. Ours are compiled in instead, and custom.txt is not read."""
    (tree / "src/support_client.json").write_bytes(config)
    common = tree / "src/common.rs"
    replace_once(
        common,
        "pub fn load_custom_client() {\n",
        "pub fn load_custom_client() {\n"
        '    apply_custom_client(include_bytes!("support_client.json"));\n'
        "}\n\n"
        "#[allow(dead_code)]\n"
        "fn load_signed_custom_client() {\n",
    )
    parse = (
        "    let Ok(mut data) =\n"
        "        serde_json::from_slice::<std::collections::HashMap<String, serde_json::Value>>(&data)\n"
    )
    replace_once(
        common,
        parse,
        "    apply_custom_client(&data);\n}\n\nfn apply_custom_client(data: &[u8]) {\n"
        + parse.replace("(&data)", "(data)"),
    )


def lock_server(tree: Path) -> None:
    """RustDesk takes the server and key from the .exe's name, ahead of locked settings. A
    renamed copy of our signed client would then connect to someone else's server."""
    signature = "pub fn get_license_from_exe_name() -> ResultType<CustomServer> {\n"
    replace_once(
        tree / "src/platform/windows.rs",
        signature,
        signature + '    bail!("the server is compiled in");\n'
        "}\n\n"
        "#[allow(dead_code)]\n"
        "fn license_from_exe_name() -> ResultType<CustomServer> {\n",
    )


def brand(tree: Path, name: str) -> None:
    # icon.png is a file upstream looks for and doesn't ship. The .ico files are its own.
    shutil.copy(ROOT / "branding/icon.png", tree / "flutter/assets/icon.png")
    for icon in ("res/icon.ico", "flutter/windows/runner/resources/app_icon.ico"):
        if not (tree / icon).exists():
            raise SystemExit(f"{icon} is gone")
        shutil.copy(ROOT / "branding/icon.ico", tree / icon)

    # The file properties Windows shows. The copyright line stays upstream's.
    runner = tree / "flutter/windows/runner/Runner.rc"
    replace_once(runner, '"CompanyName", "Purslane Tech Pte. Ltd."', '"CompanyName", "SmartNPV"')
    replace_once(runner, '"FileDescription", "RustDesk Remote Desktop"', f'"FileDescription", "{name}"')
    replace_once(runner, '"ProductName", "RustDesk"', f'"ProductName", "{name}"')
    for manifest in ("Cargo.toml", "libs/portable/Cargo.toml"):
        replace_once(tree / manifest, 'ProductName = "RustDesk"', f'ProductName = "{name}"')
        replace_once(tree / manifest, 'FileDescription = "RustDesk Remote Desktop"', f'FileDescription = "{name}"')

    # "Powered by RustDesk" leads to this source, which the AGPL asks us to offer.
    replace_once(
        tree / "flutter/lib/common.dart",
        "launchUrl(Uri.parse('https://rustdesk.com'));\n      },\n      child: Opacity(",
        f"launchUrl(Uri.parse('{SOURCE_URL}'));\n      }},\n      child: Opacity(",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path, help="upstream source, submodules included")
    parser.add_argument("--test-build", action="store_true", help="allow a missing config/server.pub")
    args = parser.parse_args()

    config = client_config(args.test_build)
    embed_config(args.tree, config)
    lock_server(args.tree)
    brand(args.tree, json.loads(config)["app-name"])
    # The build needs these after the overlay checkout is gone, and the published source
    # should contain them.
    shutil.copytree(ROOT / "overlay", args.tree / ".support", ignore=shutil.ignore_patterns("__pycache__"))


if __name__ == "__main__":
    main()
