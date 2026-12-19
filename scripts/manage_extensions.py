#!/usr/bin/env python3
# ResearchOS maintenance header.
# 中文：ResearchOS 扩展示例的一条命令入口；只管 config/extensions 的示例与 Git 忽略的 config/extensions.local，改动后重跑扩展校验。
# English: One-command entry point for bundled ResearchOS extension examples; manages config/extensions examples and the Git-ignored config/extensions.local, and re-validates extensions after a change.

"""Install, enable, disable or uninstall a bundled ResearchOS task extension, locally and reversibly."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from researchos_data.extension_lifecycle import ExtensionLifecycleError, apply_action, catalog


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage bundled ResearchOS task-extension examples safely.")
    parser.add_argument("action", choices=("list", "status", "install", "enable", "disable", "uninstall", "upgrade"))
    parser.add_argument("extension_id", nargs="?")
    parser.add_argument("--language", choices=("zh-CN", "en"), help="default: the language in config/ros.json")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    if args.language is None:
        try:
            configured = json.loads((ROOT / "config" / "ros.json").read_text(encoding="utf-8")).get("language")
        except (OSError, ValueError):
            configured = None
        args.language = configured if configured in ("zh-CN", "en") else "zh-CN"

    try:
        if args.action == "list":
            result = catalog(ROOT, args.language)
        elif args.action == "status":
            entries = catalog(ROOT, args.language)
            if args.extension_id:
                entries = [item for item in entries if item["id"] == args.extension_id]
                if not entries:
                    raise ExtensionLifecycleError(f"unknown bundled extension example: {args.extension_id}")
            result = entries
        else:
            if not args.extension_id:
                parser.error("extension_id is required for lifecycle actions")
            result = apply_action(ROOT, args.extension_id, args.action)
    except ExtensionLifecycleError as error:
        print(f"Extension action stopped safely: {error}")
        return 1

    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    entries = result if isinstance(result, list) else [result]
    zh = args.language == "zh-CN"
    for item in entries:
        if item["enabled"]:
            state = "已启用" if zh else "enabled"
        elif item["installed"]:
            state = "已安装但停用" if zh else "installed, disabled"
        else:
            state = "未安装" if zh else "not installed"
        managed = "" if item["managed"] else (" · 本地已改动，不覆盖" if zh else " · changed locally, not overwritten")
        print(f"{item['id']} · {item['title']} · {state}{managed}")
        print("  不访问网络，不直接写入长期记忆。" if zh else "  No network access; never writes long-term memory directly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
