"""上游更新跟进脚本：查新版 -> 升级 -> 兼容自检 -> 跑测试。

用法（在项目根目录，用 .venv 的解释器）：

    .\\.venv\\Scripts\\python.exe scripts\\update_check.py            # 检查并升级，然后自检+测试
    .\\.venv\\Scripts\\python.exe scripts\\update_check.py --check     # 只看版本，不动环境
    .\\.venv\\Scripts\\python.exe scripts\\update_check.py --no-install # 升级跳过，只自检+测试
    .\\.venv\\Scripts\\python.exe scripts\\update_check.py --yes        # 不询问直接升级

退出码：0 全部正常；1 有不兼容项或测试失败。
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jmcomic_gui.compat import TESTED_JMCOMIC, check_compat  # noqa: E402
from jmcomic_gui.updater import (  # noqa: E402
    fetch_latest_version,
    installed_version,
    is_newer,
    upgrade_command,
)


def _line(title: str) -> None:
    print()
    print("=" * 60)
    print(title)
    print("=" * 60)


def report_versions() -> tuple[str, str]:
    installed = installed_version() or "未安装"
    try:
        latest = fetch_latest_version()
    except Exception as exc:  # noqa: BLE001
        print(f"[!] 查询 PyPI 失败：{exc}")
        latest = installed

    _line("版本信息")
    print(f"  已安装：jmcomic {installed}")
    print(f"  最新版：jmcomic {latest}")
    print(f"  客户端验证版本：{TESTED_JMCOMIC}")
    return installed, latest


def run_upgrade() -> bool:
    cmd = upgrade_command()
    _line("升级 jmcomic")
    print("  执行：" + " ".join(cmd))
    result = subprocess.run(cmd, cwd=str(ROOT))
    if result.returncode != 0:
        print(f"[!] pip 退出码 {result.returncode}")
        return False
    print(f"  升级后版本：{installed_version()}")
    return True


def run_compat() -> bool:
    _line("兼容自检")
    issues = check_compat()
    if not issues:
        print("  [OK] 客户端依赖的接口全部可用")
        return True
    for issue in issues:
        print(f"  [FAIL] {issue.area}：{issue.detail}")
    print()
    print("  上游接口有变化，需要按提示调整 jmcomic_gui（worker.py / config.py 最可能受影响）。")
    return False


def run_tests() -> bool:
    _line("单元测试")
    cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
    result = subprocess.run(cmd, cwd=str(ROOT))
    if result.returncode == 0:
        print("  [OK] 测试通过")
        return True
    print(f"  [FAIL] 测试失败，退出码 {result.returncode}")
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="跟进 jmcomic 上游更新")
    parser.add_argument("--check", action="store_true", help="只查看版本，不做任何改动")
    parser.add_argument("--no-install", action="store_true", help="跳过升级，只做自检与测试")
    parser.add_argument("--no-test", action="store_true", help="跳过单元测试")
    parser.add_argument("--yes", action="store_true", help="不询问，直接升级")
    args = parser.parse_args()

    installed, latest = report_versions()

    if args.check:
        if is_newer(latest, installed):
            print("\n有新版本可用：运行 update.bat 或去掉 --check 重新执行即可升级。")
        else:
            print("\n已是最新版本。")
        return 0

    if not args.no_install and is_newer(latest, installed):
        if not args.yes:
            answer = input(f"\n是否升级到 jmcomic {latest}？[y/N] ").strip().lower()
            if answer not in ("y", "yes"):
                print("已跳过升级。")
            elif not run_upgrade():
                return 1
        elif not run_upgrade():
            return 1
    else:
        _line("升级 jmcomic")
        print("  无需升级（已是最新版本，或指定了 --no-install）")

    ok = run_compat()
    if not args.no_test:
        ok = run_tests() and ok

    _line("结果")
    print("  [OK] 客户端与当前 jmcomic 匹配" if ok else "  [FAIL] 需要处理上面的问题")
    if ok and is_newer(latest, installed):
        print("  提示：已升级依赖，重启客户端后生效。")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
