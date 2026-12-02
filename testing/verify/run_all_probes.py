"""批量运行全部行为探针（round 23-153，132 文件 / 2611 项），每个独立新进程。

用法: .venv/bin/python testing/verify/run_all_probes.py
耗时: 约 1-2 分钟（本机实测）。
输出: 有 FAIL 的文件逐行打印；末尾汇总 + 与已知 FAIL 基线比对。
判读: "NEW FAILS: 0" = 通过；NEW = 潜在回归，必须定位（真实缺陷修复后
      该项从 NEW 消失）。退出码 0/1 对应。

已知 FAIL 基线（13 项，均为预期差异，非回归）：
- 11 项 = 去引用清理（2026-12-01 用户指令）的有意消息/字段变更——行为对齐，
  仅措辞不含厂商名：SGB.transform list 8 项（NotImplementedError 消息删 URL）、
  D.to_json table 2 项（schema 删 pandas_version 字段）、S.repeat axis=1 1 项
  （消息 "this implementation"）、D.stack dropna=False 1 项（消息删 "of pandas"）
  中的前 11 项 + SGB.transform list 实际 7 项（round37/64/81/82/83×2/84）——
  明细以 KNOWN 集合为准。
- 2 项 = 预存显示差异（记录不改）：S.reset_index（列名 '0' str vs 0 int，
  _columns 字符串化架构偏差）、D.set_index multi（空 DF to_numpy (2,0) vs (0,0)）。
"""
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

# (文件名, 项名) —— 去引用清理有意变更（行为对齐，消息/字段措辞差异）
KNOWN_REFACTOR = {
    ("behavior_probe_round37.py", "S.gb transform list"),
    ("behavior_probe_round64.py", "SGB.transform list"),
    ("behavior_probe_round81.py", "SGB.transform list"),
    ("behavior_probe_round82.py", "SGB.transform list str keys"),
    ("behavior_probe_round83.py", "SGB.transform list 4fn"),
    ("behavior_probe_round83.py", "SGB.transform list 1fn"),
    ("behavior_probe_round84.py", "SGB.transform 4fn str keys"),
    ("behavior_probe_round47.py", "D.to_json table"),
    ("behavior_probe_round76.py", "D.to_json table dt idx"),
    ("behavior_probe_round73.py", "S.repeat axis=1"),
    ("behavior_probe_round60.py", "D.stack dropna=False"),
}
# 预存显示差异（记录不改）
KNOWN_PREEXIST = {
    ("behavior_probe_round23.py", "S.reset_index"),
    ("behavior_probe_round23.py", "D.set_index multi"),
}
KNOWN = KNOWN_REFACTOR | KNOWN_PREEXIST


def main() -> int:
    files = sorted(
        f for f in os.listdir(HERE)
        if f.startswith("behavior_probe_round") and f.endswith(".py")
    )
    total_fails = 0
    new_fails = []
    known_hits = 0
    t0 = time.time()
    for f in files:
        try:
            r = subprocess.run(
                [PY, os.path.join(HERE, f)],
                capture_output=True, text=True, timeout=120,
            )
        except subprocess.TimeoutExpired:
            print(f"{f}: TIMEOUT(120s)")
            new_fails.append((f, "<timeout>"))
            continue
        out = r.stdout
        m = re.search(r"TOTAL FAILS: (\d+)", out)
        if m is None:
            print(f"{f}: NO_TOTAL (exit {r.returncode})")
            new_fails.append((f, f"<exit {r.returncode}>"))
            continue
        n = int(m.group(1))
        total_fails += n
        if n == 0:
            continue
        fm = re.search(r"FAIL 清单: (\[.*\])", out)
        items = [s.strip().strip("'\"") for s in fm.group(1)[1:-1].split(",")] if fm else []
        print(f"{f}: FAILS={n} {items}")
        for it in items:
            if (f, it) in KNOWN:
                known_hits += 1
            else:
                new_fails.append((f, it))
    dt = time.time() - t0
    print(f"\n=== {len(files)} 个探针文件，TOTAL FAILS: {total_fails}，耗时 {dt:.0f}s ===")
    print(f"已知基线命中: {known_hits} / {len(KNOWN)}")
    if new_fails:
        print(f"NEW FAILS: {len(new_fails)}（潜在回归，须定位）:")
        for f, it in new_fails:
            print(f"  {f}: {it}")
        return 1
    print("NEW FAILS: 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
