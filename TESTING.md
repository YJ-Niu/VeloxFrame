# veloxframe 构建后测试文档

> 用途：每次 `./build_wheel.sh` 构建后的完整测试流程——功能上对齐 pandas 3.1.1
> （行为对照），性能上验收 **veloxframe 必须快过 pandas**（Rust 层加速的立身之本）。
>
> 本文所有命令均在本机（macOS arm64，Python 3.14，pandas 3.1.1）实测可跑，
> 预期输出即当前基线值。基线漂移（新增测试/行为修复）时同步更新本文与
> `OPTIMIZATION_LIST.md`。

## 0. 前置条件

| 项 | 要求 |
|---|---|
| Python | 3.14（`.venv`），uv 可用 |
| Rust | rustc 1.100.1（build_wheel.sh 内含 fmt/clippy 门禁） |
| pandas | 3.1.1（行为/性能对照基线，`.venv` 内已装） |
| 构建 | `./build_wheel.sh`（fmt → clippy `-D warnings` → release 构建 → 安装 → 内置测试） |

## 1. pandas 测试体系 → veloxframe 测试映射

pandas 测试套件（`pandas-main/pandas/tests/`，约 1000 个 test 文件）按其自研
C/Cython 实现组织；veloxframe 不逐文件移植，而是按**同一模块的行为对照**组织：
同一 API 在 vf 与 pandas 上执行，断言归一化后结果一致（None/nan→`<missing>`、
int/float→float、bool 保留）。映射如下：

| pandas 模块（test 文件数） | veloxframe 覆盖 | 状态 |
|---|---|---|
| frame（114） | `test_pandas3_parity.py` DF 段 + `test_api_gaps*.py` | 核心已覆盖 |
| series（103） | `test_pandas3_parity.py` Series 段 | 核心已覆盖 |
| indexes（174） | `test_pandas3_parity.py` Index 段 | 核心已覆盖 |
| groupby（41） | parity GroupBy 段 + probe | 核心已覆盖 |
| indexing（28） | loc/iloc 对照 | 已覆盖 |
| reshape（28） | melt/pivot/stack/crosstab 对照 | 已覆盖 |
| tseries（29） | tz/resample/dt 对照 | 核心已覆盖 |
| window（20） | rolling/ewm 对照 | 已覆盖 |
| dtypes（17） | dtype/astype/convert 对照 | 已覆盖 |
| arithmetic（10） | 算子对照 + verify 脚本 | 已覆盖 |
| apply（9） | apply/transform 对照 | 已覆盖 |
| strings（9） | str 访问器对照 | 已覆盖 |
| resample（7） | resample 对照 | 核心已覆盖 |
| extension（17） | Categorical 对照 | 已覆盖 |
| io（120） | read_csv/write_csv/json 等常用格式 | 常用已覆盖 |
| scalar（32） | 标量运算对照 | 核心已覆盖 |
| base/generic/api/config/tools | 通用 API/行为 | 部分 |
| copy_view（20） | 副本/视图语义 | 部分 |
| arrays（96）/internals/tslibs/libs/util/interchange/computation | 内部实现相关 | 不直接覆盖 |
| plotting（16） | — | 未覆盖（依赖 matplotlib，缺库面） |

已知缺库面（记录不修，详见 `OPTIMIZATION_LIST.md` Blocked 节）：plot/hist
（matplotlib）、to_markdown（tabulate）、to_latex（jinja2）、to_stata/read_html
（lxml）、feather/excel/parquet、hdf（pytables）、iceberg（pyiceberg）、
rolling win_type 与 spearman corr（scipy）等。

## 2. 构建后测试流程（必跑）

### 2.1 build_wheel.sh 内置测试（构建自动执行）

```bash
./build_wheel.sh
```

自动依次执行（任一失败即退出非 0）：

| 步骤 | 内容 | 通过判据 |
|---|---|---|
| 门禁 | `cargo fmt --check` + `cargo clippy --all-targets -- -D warnings` | 无输出错误 |
| 构建 | maturin release → wheel → `uv pip install --force-reinstall` | wheel 安装成功 |
| 冒烟 | `testing/smoke_test.py` | 输出 `All smoke tests passed!` |
| verify×16 | `testing/verify/verify_*.py`（8.81-8.88/8.91/8.92 语义电池 + argmax_skew_pct_change/astype_isin/compare_cross_dtype/dot/duplicated_mode_where_mask/rust_ops/typed_read；独立进程，正确性硬断言 + 提速打印） | 每个退出码 0（PASS/ALL PASS/done） |
| pytest×6 | `pytest testing/test_{pandas3_parity, api_parity, api_gaps, api_gaps2, api_gaps3, api_gaps4}.py -q`（按文件逐个、新进程） | **993 passed + 10 skipped** |

**构建判读注意**：判成败看输出文本（`all post-build tests passed.` /
`Error: post-build test failed`），不要依赖 `| tail` 管道的退出码（=tail 的 0）。

### 2.2 手动回归（构建后必跑，快速段 ~1 分钟 + 深度探针 ~10 秒）

```bash
.venv/bin/python testing/verify/behavior_probe_round153.py  # 最新行为探针
.venv/bin/python testing/verify_round161_check.py
.venv/bin/python testing/verify_round162_check.py
.venv/bin/python testing/verify_round163_check.py
.venv/bin/python testing/smoke_round21.py                    # 277 行历史功能冒烟
.venv/bin/python testing/perf/perf_verify_write.py           # CSV 写路径 Python/Rust 一致性
.venv/bin/python testing/verify/run_all_probes.py            # 深度回归：全部历史探针（131 文件 / 2611 项）
```

| 脚本 | 预期输出（当前基线） |
|---|---|
| `behavior_probe_round153.py` | `TOTAL FAILS: 0` |
| `verify_round161_check.py` | `TOTAL DIFFS: 4`（ctor dt/td/tz/date，预存）+ `KNOWN(预存): 1` |
| `verify_round162_check.py` | `PASS=41 FAIL=0 KNOWN=7`（KNOWN 全预存） |
| `verify_round163_check.py` | `PASS=29 FAIL=0 KNOWN=5`（KNOWN 全预存） |
| `smoke_round21.py` | `TOTAL FAILS: 0` |
| `perf_verify_write.py` | `是否一致: True` + Python/Rust 长度相等 |
| `run_all_probes.py` | `TOTAL FAILS: 12`（= 已知基线 12 项全命中）+ `NEW FAILS: 0`，退出码 0 |

**判读**：`FAIL`/新增 `DIFF` = 回归，必须定位修复；`KNOWN` 为预存已知差异
（清单见 `OPTIMIZATION_LIST.md`），允许存在但不得增加。`run_all_probes.py`
的 12 项已知 FAIL 基线 = 去引用清理的有意消息/字段差异 11 项 + 预存显示
差异 1 项（D.set_index multi 空 DF to_numpy 形状；S.reset_index 列名
8.93 已修复），明细见脚本头部 `KNOWN_REFACTOR`/`KNOWN_PREEXIST`
集合——**出现 NEW FAIL 即真实回归，退出码 1**。

## 3. 性能验收（veloxframe 必须快过 pandas）

### 3.1 总体 workload 对照（主验收线）

```bash
.venv/bin/python testing/perf/perf_vf_baseline.py       # veloxframe
.venv/bin/python testing/perf/perf_pandas_baseline.py   # pandas 3.1.1
```

同口径：workload（N=1M）= Series 构造/算术/比较/isin/boolean filter/apply/聚合
+ DataFrame 构造/列赋值/行过滤/to_dict；1 次预热 + 1 次 cProfile 计时。

| 实现 | 总耗时（当前基线） | 函数调用数 |
|---|---|---|
| veloxframe | **0.317s** | 1,000,393 |
| pandas 3.1.1 | **0.696s** | 4,003,211 |

**通过判据**：`veloxframe 总耗时 < pandas 总耗时`（当前 2.20x 更快）。
注意：机器热状态波动 ±20%，比值以同机同刻对比为准，绝对值仅作趋势参考。
回归线：vf 单测 > 0.6s（较基线劣化 >20%）须用
`.venv/bin/python testing/perf/perf_hotspots.py` 定位热点后处理。

### 3.2 方法级提速（Rust 内核 vs 纯 Python 参考，全部 ≥1）

6 个 verify 脚本运行时会打印各方法提速倍数（`x` 后缀；≥1 = 不慢于参考）。
历史实测代表值（release .so，N 视脚本）：

| 方法 | 提速 |
|---|---|
| dot(Series) | 95.72x |
| round / abs | 79.26x / 27.66x |
| argmax / argmin | 62.69x / 59.58x |
| skew / mad | 49.55x / 19.88x |
| autocorr / prod | 48.49x / 24.02x |
| pct_change / argsort | 17.12x / 2.57x |
| 标量比较 / isin | 68x / 55x |
| where / mask | ~7x |
| duplicated / mode | 1.31x / 2.49x |
| `s + 1`（算术）/ 构造（1M） | 5x / 2.1x |
| 聚合 sum/mean/max/min | ~1.6ms（4 聚合合计） |

**通过判据**：verify 脚本打印的所有提速 ≥1（任一 <1 = Rust 路径被 Python 回退
或内核退化，须排查）。

### 3.3 性能回归趋势（workload 总耗时，cProfile 同口径）

```
10.535s（初版）→ 2.195s（159 轮）→ 1.045s（161 轮）→ 0.705s（162 轮）
→ 0.539s（163 轮，首跑）/ 0.505s（163 轮，预热+计时 = 现行基线）
→ 0.321s（8.89 轮，默认索引共享 + dt 检测快路径 + to_dict 去冗余）
→ 0.301s（8.90 轮，SGB 单列 typed 内核 + NaN/None 键统一）
→ 0.317s（8.91 轮，std/var Welford + typed value_counts；workload
   不变，热态波动）
→ 0.317s（8.92 轮，零穿越边界 + 死绑定清理；workload 不变，热态波动）
→ 0.333s（8.93 轮，release 最终修正；workload 不变，热态波动）
```

累计 **-97.0%**（0.317s vs 10.535s）。后续轮次只做「持平或更快」的变更；
任何新功能的接线若抬高基线，必须在 `OPTIMIZATION_LIST.md` 记录并说明。

## 4. 测试文件清单

| 文件 | 用途 | 运行方式 | 预期 |
|---|---|---|---|
| `testing/smoke_test.py` | 冒烟（导入 + 基础运算） | 脚本（build 内置） | `All smoke tests passed!` |
| `testing/test_pandas3_parity.py` | pandas 3.1.1 主对照（864+10sk） | pytest 新进程 | 全过 |
| `testing/test_api_parity.py` | API 签名/行为对照（25） | pytest 新进程 | 全过 |
| `testing/test_api_gaps{,2,3,4}.py` | API 缺口覆盖（48/19/17/20） | pytest 新进程 | 全过 |
| `testing/verify/verify_*.py`（16） | Rust 内核正确性 + 提速打印 + 8.8x-8.9x 语义电池 | 脚本（build 内置） | 每个退出码 0 |
| `testing/verify/verify_892_zero_crossing.py` | 8.92 语义电池（59 用例：value_counts str 分支 / 旧内核 typed 化 / 门控收窄 / 恢复绑定回归 / object vc 分组） | 脚本（build 内置） | `59 PASS / 0 FAIL` |
| `testing/verify/behavior_probe_round153.py` | 最新行为探针（round153 起为现行探针） | 脚本 | `TOTAL FAILS: 0` |
| `testing/verify/run_all_probes.py` | **深度回归**：批量运行全部历史探针（131 文件 / 2611 项，独立进程 4 路并行，~10s）+ 已知 FAIL 基线比对 | 脚本 | `TOTAL FAILS: 12`（已知基线全命中）+ `NEW FAILS: 0` |
| `testing/verify/behavior_probe_round{23..152}.py`、`_gen_round*.py` | 历史探针 = 深度回归库（vf vs pandas 实时对照，非静态归档）/ 生成器 | 经 `run_all_probes.py` 批量 | 见上行 |
| `testing/verify_round{161,162,163}_check.py` | 轮级对照（零穿越/isin 语义/filter dtype） | 脚本 | 见 2.2 基线 |
| `testing/smoke_round21.py` | 历史功能冒烟（277 行，有断言） | 脚本 | `TOTAL FAILS: 0` |
| `testing/perf/perf_verify_write.py` | CSV 写路径一致性验证（Python vs Rust，有断言） | 脚本 | `是否一致: True` |
| `testing/perf/perf_vf_baseline.py` | 性能对照（vf 侧，主验收） | 脚本 | ~0.5s |
| `testing/perf/perf_pandas_baseline.py` | 性能对照（pandas 侧，主验收） | 脚本 | ~0.73s |
| `testing/perf/perf_hotspots.py` | 热点剖析（优化用，非验收） | 脚本 | top-35 tottime |
| `testing/perf/perf_test*.py`、`perf_cprofile*.py`、`perf_prof*.py` | 历史剖析脚本（无断言，剖析工具；单个秒级，按需手动跑） | 按需 | 时间/profile 输出 |
| `testing/testing_*.py` | 手工性能对比大脚本（依赖 matplotlib/rsplotlib，本机缺库无法运行） | 归档 | — |

## 5. 运行约束（本机资源）

1. **禁止全目录/全套件 pytest**：本机资源有限，pytest 一律按文件、新进程
   运行（每个文件秒级）；后台长跑测试作业失败或拖慢机器时立即 kill。
2. **基准必须用 release .so**（build_wheel.sh 产物）：`maturin develop` 的 dev
   .so 慢 2-5x，不可用于计时；`python/veloxframe/veloxframe.cpython-314-darwin.so`
   是 dev 残留，rsync 同步时必须 `--exclude='*.so'`。
3. **cProfile 口径**：总耗时含 profiler 开销（~0.2s/百万调用），同口径可比；
   分段裸计时（best-of-3）用于定位，两者不可混比。

## 6. 已知差异（预存，记录不改，不计回归）

清单见 `OPTIMIZATION_LIST.md`（「记录不改 / Blocked / 已知差异」节），代表项：
isin float 列 NaN 快路径回退、
EWM span=3 NaN gap（cython 源码不可得）、GroupBy take（pandas 3.1.1 自身 bug）、
缺库面（matplotlib/scipy/lxml/pyarrow 等）。`verify_round*_check.py` 的
KNOWN 项与 `run_all_probes.py` 的 12 项已知 FAIL 基线均在此范围——
**允许存在，不得新增**（新增即回归）。

## 7. 归档审查结论（2026-12-01）

对 TESTING.md 原标注「不跑」的历史文件逐一实测后的处置：

| 类别 | 判定 | 依据 |
|---|---|---|
| 历史探针 131 个（round23-152，2611 项） | **不归档**，升级为深度回归库 | 每项为 vf vs pandas 实时对照（非固定期望），全量可跑 ~35s；首轮批量即暴露 5 个真实缺陷（S.set_axis/S.droplevel/S.swaplevel 索引缓存遮蔽、to_json 默认 orient 写读往返丢失 index），已全部修复 |
| `smoke_round21.py`、`perf_verify_write.py` | **不归档**，纳入手动回归 | 有硬断言且当前全过（0.32s / 0.4s） |
| 剖析脚本 10 个（perf_test1-7 / cprofile / prof 系） | 保留归档 | 无断言（纯剖析工具），单个秒级，按需手动跑 |
| `testing_*.py` 4 个大脚本 | 保留归档 | 依赖 matplotlib/rsplotlib，本机缺库无法运行 |
