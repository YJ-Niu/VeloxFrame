# veloxframe 优化清单

> 本文档记录 veloxframe 的完整开发与优化任务，已完成的打 ✓，待完成的打 ☐。

---

## 一、薄 Python 层 + 完整方法参数

### 目标

Python 层应保持"薄"——仅作为 API 接口层，核心计算逻辑下沉到 Rust 层。同时确保所有方法的参数签名、默认值与主流库完全一致。

### 原则

- Python 层方法只做：参数校验 → 调用 Rust 层 → 包装返回结果
- 禁止在 Python 层实现复杂计算逻辑（统计、排序、聚合等）
- 所有公开方法的参数名、默认值、类型注解必须与主流库对齐
- 对主流库不存在但 veloxframe 扩展的方法，参数设计应参考主流库风格
- rsarray 为必选依赖，Python 层通过 `import rsarray as rnp` 直接引用
- `to_numpy()` / `from_numpy()` 使用 rsarray.ndarray

### 检查清单

#### 1.1 Series — Python 层瘦身

| 任务                                     | 状态 | 说明                                                                  |
| ---------------------------------------- | ---- | --------------------------------------------------------------------- |
| 统计方法下沉 Rust                        | ✓    | sum/mean/std/var/min/max/median 已在 Rust 层实现，Python 调用 Rust 层 |
| 排序方法下沉 Rust                        | ✓    | sort_values/sort_index 已在 Rust 层实现，Python 调用 Rust 层          |
| 缺失值处理下沉 Rust                      | ✓    | isna/notna/fillna/dropna/ffill/bfill 已在 Rust 层实现                 |
| 窗口计算下沉 Rust                        | ✓    | rolling_sum/mean/std, expanding_sum/mean, ewm_mean 已在 Rust 层实现   |
| 字符串操作下沉 Rust                      | ✓    | str_upper/lower/strip/len/contains/replace 已在 Rust 层实现           |
| 日期时间处理下沉 Rust                    | ✓    | dt_year/month/day/hour/minute/second/dayofweek 已在 Rust 层实现       |
| 分组聚合下沉 Rust                        | ☐    | SeriesGroupBy 的 agg/apply/transform/sum/mean 等移至 Rust 层          |
| 插值/采样下沉 Rust                       | ☐    | interpolate/sample 移至 Rust 层                                       |
| 比较运算命名方法                         | ✓    | 补全 eq/ne/lt/gt/le/ge 命名方法                                       |
| 反向算术运算符                           | ✓    | 补全 **rpow**/radd/rsub/rmul/rdiv/rfloordiv/rmod/rdivmod              |
| 位运算符                                 | ✓    | 补全 **invert**/**and**/**or**/**xor**/**lshift**/**rshift**          |
| combine/combine_first                    | ✓    | 补全 Series.combine 和 Series.combine_first                           |
| loc / at / iat 访问器                    | ✓    | 补全标签索引访问器（\_LocIndexer/\_ILocIndexer + at/iat 属性）        |
| take / xs / get                          | ✓    | 补全位置选取方法（take 按索引取值；get 按标签取值）                   |
| corr / cov                               | ✓    | 补全与另一个 Series 的相关系数和协方差                                |
| mad                                      | ✓    | 补全平均绝对偏差                                                      |
| infer_objects / convert_dtypes           | ✓    | 补全类型推断方法                                                      |
| to_csv / to_excel / to_json / to_parquet | ✓    | 补全 Series 的 IO 输出方法                                            |
| to_string / to_markdown                  | ✓    | 补全 Series 的格式化输出                                              |
| asfreq / tz_localize / tz_convert        | ✓    | 补全时间序列方法                                                      |
| first / last                             | ✓    | 补全基于时间的首尾选取                                                |
| array 属性                               | ✓    | 补全原生 Array 接口（返回 rsarray.ndarray）                           |
| flags / sparse 属性                      | ✓    | 补全标志和稀疏访问器（flags 返回字典；sparse 返回未实现提示）         |

#### 1.2 DataFrame — Python 层瘦身

| 任务                                                                                              | 状态 | 说明                                                                                                        |
| ------------------------------------------------------------------------------------------------- | ---- | ----------------------------------------------------------------------------------------------------------- |
| 合并/连接下沉 Rust                                                                                | ✓    | merge 已在 Rust 层实现（hash join），Python 调用 Rust 层                                                    |
| 透视/重塑下沉 Rust                                                                                | ✓    | pivot/melt 已在 Rust 层实现，Python 调用 Rust 层                                                            |
| 分组聚合下沉 Rust                                                                                 | ✓    | groupby_agg 已在 Rust 层实现（sum/mean/count/min/max），Python 调用 Rust 层                                 |
| 排序下沉 Rust                                                                                     | ✓    | sort_values/sort_index 已在 Rust 层实现，Python 调用 Rust 层                                                |
| 缺失值处理下沉 Rust                                                                               | ✓    | isnull/notnull/dropna/fillna 已在 Rust 层实现                                                               |
| 统计聚合下沉 Rust                                                                                 | ✓    | sum/mean/std/var 已在 Rust 层实现，Python 调用 Rust 层                                                      |
| IO 读写下沉 Rust                                                                                  | ✓    | CSV/Excel/JSON 读写逻辑已在 Rust 层，GIL 释放已优化                                                         |
| 查询/求值下沉 Rust                                                                                | ☐    | query/eval 移至 Rust 层解析执行                                                                             |
| at / iat 访问器                                                                                   | ✓    | 补全标量索引访问器（at/iat 属性返回 \_LocIndexer/\_ILocIndexer）                                            |
| append / merge_asof                                                                               | ✓    | 补全追加行和近似合并（append 纵向追加；merge_asof 按键近似匹配）                                            |
| `read_html / read_clipboard / read_xml / read_orc / read_stata / read_hdf / read_spss / read_gbq` | ✓    | 补全更多读取格式（已实现，需第三方库支持）                                                                  |
| `to_clipboard / to_stata / to_gbq / to_xml / to_hdf / to_orc`                                     | ✓    | 补全更多写出格式（已实现，需第三方库支持）                                                                  |
| read_sql_query / read_sql_table                                                                   | ✓    | 补全 SQL 读取细分（read_sql_query 执行 SQL 语句；read_sql_table 按表名读取，支持 schema/columns/index_col） |
| infer_objects / convert_dtypes                                                                    | ✓    | 补全类型推断方法                                                                                            |
| attrs 属性                                                                                        | ✓    | 补全全局属性字典（attrs 属性 + setter）                                                                     |
| flags / sparse 属性                                                                               | ✓    | 补全标志和稀疏访问器（flags 返回字典；sparse 返回未实现提示）                                               |
| append                                                                                            | ✓    | 补全追加行方法（主流库已废弃但仍存在）                                                                     |
| merge_asof                                                                                        | ✓    | 补全近似合并                                                                                                |
| wide_to_long                                                                                      | ✓    | 补全宽转长方法                                                                                              |

#### 1.3 顶层函数 — 参数完整性

| 任务                                                                      | 状态 | 说明                                     |
| ------------------------------------------------------------------------- | ---- | ---------------------------------------- |
| read_csv 顶层函数                                                         | ✓    | 补全顶层 read_csv（已有实现）            |
| merge_asof 顶层函数                                                       | ✓    | 补全近似合并（已有实现）                 |
| wide_to_long 顶层函数                                                     | ✓    | 补全宽转长（已有实现）                   |
| lreshape 顶层函数                                                         | ✓    | 补全宽转长（旧版，已有实现）             |
| Timestamp / Timedelta / Period / Interval / Categorical / DateOffset 类型 | ✓    | 补全常用类型常量（均有类定义）           |
| NA / NaT 缺失值常量                                                       | ✓    | 补全缺失值常量（NA=\_NA(); NaT=\_NaT()） |
| array 顶层函数                                                            | ✓    | 补全数组创建函数（已有实现）             |
| test 顶层函数                                                             | ✓    | 补全测试入口（已有实现）                 |

#### 1.4 Index — 参数完整性

| 任务                                     | 状态 | 说明                                                                                |
| ---------------------------------------- | ---- | ----------------------------------------------------------------------------------- |
| Index.equals / identical                 | ✓    | 补全相等判断（equals 元素级比较；identical 还比较 dtype/name）                      |
| Index.hasnans / nbytes                   | ✓    | 补全缺失检测和内存占用（hasnans=any(v is None)；nbytes=len\*8）                     |
| Index.item / to_series                   | ✓    | 补全标量值（长度1）和转 Series                                                      |
| Index.delete / insert / drop / droplevel | ✓    | 补全索引编辑方法（delete=按位置删；insert=按位置插；drop=按值删；droplevel=删层级） |
| Index.ravel / transpose / T              | ✓    | 补全展平和转置（返回自身副本或展平的列表包装）                                      |
| Index.array                              | ✓    | 补全 Arrow 数组接口（返回底层值 list 包装）                                         |

#### 1.5 api/types — 类型检查函数

| 任务                                                    | 状态 | 说明                                                                                                                    |
| ------------------------------------------------------- | ---- | ----------------------------------------------------------------------------------------------------------------------- |
| is_object_dtype / is_complex_dtype                      | ✓    | 补全对象和复数类型检查（is_object_dtype 判断 object/string/str；is_complex_dtype 返回 False，因底层无复数存储）         |
| is_unsigned_integer_dtype / is_signed_integer_dtype     | ✓    | 补全无符号/有符号整数检查（is_unsigned 返回 False，底层 int 存储为 f64）                                                |
| is_extension_type / is_interval_dtype / is_period_dtype | ✓    | 补全扩展/区间/周期类型检查（均返回 False，尚无独立类型存储）                                                            |
| is_sparse / is_re / is_scalar / is_number               | ✓    | 补全稀疏/正则/标量/数字检查（is_sparse=False；is_re 检查 re.Pattern；is_scalar 非 list/tuple/dict；is_number 数值类型） |
| is_iterable / is_file_like                              | ✓    | 补全可迭代/文件类型检查（is_iterable 非字符串可迭代；is_file_like 有 read/write 方法）                                  |

---

## 二、优化 Python 层 for / while 循环

### 目标

将 Python 层中的 for / while 循环替换为 Rust 层的向量化实现，消除 Python 层逐元素遍历。

### 原则

- 优先使用 Rust 层的批量操作（如 `PySeries` 的方法）替代 Python 循环
- 无法完全消除的循环，使用列表推导式 / 生成器表达式替代
- 避免 Python 层的嵌套循环，改为 Rust 层的并行遍历
- 对 `__init__.py` 中的顶层函数同样适用

### 检查清单

#### 2.1 Series — 循环优化

| 文件位置                                   | 循环类型             | 状态            | 优化方案                                                                                                                            |
| ------------------------------------------ | -------------------- | --------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| `ffill` / `bfill`                          | for 遍历 values      | ✓ Python 层优化 | 状态依赖循环暂保留；DataFrame 复用 Series 实现                                                                                      |
| `interpolate`                              | while 遍历 None 区间 | ✓ Python 层优化 | DataFrame 复用 Series 实现；Series 保留状态依赖循环                                                                                 |
| `prod` / `product`                         | for 遍历累乘         | ✓ Python 层优化 | 用 math.prod 替代显式循环                                                                                                           |
| `dot`                                      | for + zip 遍历       | ✓ Python 层优化 | 已使用 sum + 生成器表达式                                                                                                           |
| `autocorr`                                 | for 遍历计算相关     | ✓ Python 层优化 | 已使用 sum + 生成器表达式                                                                                                           |
| `round`                                    | for 遍历 round       | ✓ Python 层优化 | 已使用列表推导式                                                                                                                    |
| `reset_index`                              | 构造新数据遍历       | ✓ Python 层优化 | 构造新 Series 列表推导式化；核心下沉 Rust 留待后续                                                                                  |
| `pop`                                      | list 切片操作        | ✓ Python 层优化 | 切片 O(k) 属线性算法，不便再优化                                                                                                    |
| `truncate`                                 | for + 条件判断       | ✓ Python 层优化 | 使用列表推导式生成 mask + 过滤值和索引                                                                                              |
| `add_prefix` / `add_suffix`                | for 遍历索引         | ✓ Python 层优化 | 列表推导式 {str(prefix)+str(k) for k in idx}                                                                                        |
| `sample`                                   | random.sample 调用   | ✓ Python 层优化 | replace=True 使用列表推导式；replace=False 走 random.sample                                                                         |
| `argsort`                                  | sorted + lambda      | ✓ Python 层优化 | 使用 sorted(enumerate(values), key=lambda x: x[1]) + 列表推导式取索引                                                               |
| `sort_values`                              | Python 排序          | ✓ Rust 层实现   | 已移至 Rust 层，Python 调用 `_inner.sort_values()`                                                                                  |
| `value_counts`                             | for 统计频率         | ✓ Python 层优化 | 使用 collections.Counter + 列表推导式取值/计数                                                                                      |
| `unique` / `nunique`                       | for 去重             | ✓ Python 层优化 | 调用 Rust 层 \_inner.unique/nunique                                                                                                 |
| `duplicated` / `drop_duplicates`           | for 标记重复         | ✓ Python 层优化 | duplicated 用 set + 列表推导式，支持 keep=first/last/False；drop_duplicates 用 set 去重 + 列表推导式                                |
| `isin` / `between`                         | for 遍历比较         | ✓ Python 层优化 | isin 用 set + 列表推导式；between 用列表推导式 + inclusive 参数                                                                     |
| `fillna` / `replace`                       | for 遍历替换         | ✓ Python 层优化 | fillna 标量走 Rust 层；method=ffill/bfill 用 itertools.accumulate；replace 用列表推导式 + 预编译 regex                              |
| `cumsum` / `cumprod` / `cummax` / `cummin` | for 累积             | ✓ Python 层优化 | skipna=False 用 itertools.accumulate；skipna=True 保留状态依赖循环                                                                  |
| `shift` / `diff` / `pct_change`            | for 位移             | ✓ Python 层优化 | 用切片+列表推导式替代显式 for 循环                                                                                                  |
| `rolling` 系列方法                         | for 窗口遍历         | ✓ Rust 层实现   | rolling_sum/mean/std 已移至 Rust 层                                                                                                 |
| `expanding` 系列方法                       | for 累积窗口         | ✓ Rust 层实现   | expanding_sum/mean 已移至 Rust 层                                                                                                   |
| `ewm` 系列方法                             | for 指数加权         | ✓ Rust 层实现   | ewm_mean 已移至 Rust 层                                                                                                             |
| `resample` 系列方法                        | for 分桶聚合         | ☐               | 移至 Rust 层（待实现）                                                                                                              |
| `StringAccessor` 全部方法                  | for 遍历字符串       | ✓ Rust 层实现   | str_upper/lower/strip/len/contains/replace 已移至 Rust 层，利用 rayon 并行                                                          |
| `DatetimeAccessor` 全部方法                | for 遍历日期         | ✓ Rust 层实现   | dt_year/month/day/hour/minute/second/dayofweek 已移至 Rust 层                                                                       |
| `CatAccessor` 全部方法                     | for 遍历分类         | ☐               | 移至 Rust 层                                                                                                                        |
| `SeriesGroupBy` 全部方法                   | for 分组遍历         | ✓ Python 层优化 | 补全 quantile/skew/kurt/mad/ngroup/cumcount，agg 支持 list/dict 多函数，\_compute_groups 用列表推导式+setdefault，prod 用 math.prod |
| `describe`                                 | for 遍历统计         | ✓ Python 层优化 | 字典推导式构建 stats + stats.update 字典推导式添加分位数                                                                            |
| `quantile` / `rank`                        | for 排序计算         | ✓ Rust 层实现   | quantile/rank 已移至 Rust 层                                                                                                        |
| `apply` / `map` / `transform`              | Python 回调          | ✓ Python 层优化 | transform 支持 str 函数名走内置聚合广播，callable 保留回调                                                                          |
| `agg` / `aggregate`                        | for 遍历多个聚合     | ✓ Python 层优化 | 支持 list/dict 多聚合返回 DataFrame，\_agg_single 一次遍历完成                                                                      |
| `compare`                                  | for 逐元素对比       | ✓ Python 层优化 | 列表推导式构造三元组 + 字典推导式筛选差异                                                                                           |
| `clip` / `where` / `mask`                  | for 条件替换         | ✓ Python 层优化 | 全部使用列表推导式替代显式 for 循环                                                                                                 |

#### 2.2 DataFrame — 循环优化

| 文件位置                                                | 循环类型                     | 状态            | 优化方案                                                                                                                                |
| ------------------------------------------------------- | ---------------------------- | --------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `ffill` / `bfill`                                       | for 遍历列 + for 遍历值      | ✓ Python 层优化 | DataFrame 复用 Series.ffill/bfill 实现                                                                                                  |
| `interpolate`                                           | for 遍历列 + while 遍历 None | ✓ Python 层优化 | DataFrame 复用 Series.interpolate 实现                                                                                                  |
| `prod` / `product`                                      | for 遍历列/行                | ✓ Python 层优化 | 用 math.prod 替代显式循环                                                                                                               |
| `round`                                                 | for 遍历列 + for 遍历值      | ✓ Python 层优化 | 已使用列表推导式                                                                                                                        |
| `dot`                                                   | for 遍历行 × 列              | ✓ Python 层优化 | 已使用 sum + 生成器表达式                                                                                                               |
| `items` / `iterrows` / `itertuples`                     | for 遍历                     | ✓ Python 层优化 | iterrows/itertuples 批量预取所有列值（M 次 FFI 调用替代 N\*M 次），列表推导式构建 namedtuple                                            |
| `sample`                                                | random 采样                  | ✓ Python 层优化 | 字典推导式预取列；replace=True 使用列表推导式生成索引                                                                                   |
| `align`                                                 | for 遍历索引对齐             | ✓ Python 层优化 | 已使用 set 求交/并集 + reindex 复用，剩余优化待 Rust 层                                                                                 |
| `combine_first`                                         | for 遍历列和行               | ✓ Python 层优化 | 已使用 dict.fromkeys 合并列 + 字典推导式 + 列表推导式逐位置合并                                                                         |
| `update`                                                | for 遍历列和行               | ✓ Python 层优化 | 按列处理 + 预计算 filter_func 集合 + 列表推导式 \_pick(i)，消除嵌套 for 循环                                                            |
| `add_prefix` / `add_suffix`                             | for 遍历列名                 | ✓ Python 层优化 | 列名列表推导式重命名                                                                                                                    |
| `sort_values`                                           | for 遍历列排序               | ✓ Rust 层实现   | 已移至 Rust 层，Python 调用 `_inner.sort_values()`                                                                                      |
| `sort_index`                                            | for 遍历排序                 | ✓ Rust 层实现   | 已移至 Rust 层，Python 调用 `_inner.sort_index()`                                                                                       |
| `merge` / `join` / `concat`                             | for 遍历合并                 | ✓ Rust 层实现   | merge 已移至 Rust 层（hash join），concat 保留 Python 实现                                                                              |
| `pivot` / `pivot_table` / `melt`                        | for 遍历重塑                 | ✓ Rust 层实现   | pivot/melt 已移至 Rust 层                                                                                                               |
| `stack` / `unstack`                                     | for 遍历重塑                 | ☐               | 移至 Rust 层（待实现）                                                                                                                  |
| `groupby` 系列方法                                      | for 分组遍历                 | ✓ Python 层优化 | 预取 by 列数组，使用 setdefault 替代 if/else 构建分组，prod 用 math.prod，agg 支持 list/dict 多函数，quantile/ngroup/cumcount/rank 补全 |
| `drop` / `dropna` / `drop_duplicates`                   | for 遍历删除                 | ✓ Python 层优化 | dropna/list推导式+keep_mask；drop_duplicates 用 set + list推导式保留 idx；drop 用 set 列名 + 列表推导式列索引                           |
| `duplicated`                                            | for 标记重复                 | ✓ Python 层优化 | 用 list(tuple) 预取行 key + set 检测，支持 keep=first/last/False                                                                        |
| `fillna` / `replace`                                    | for 遍历替换                 | ✓ Python 层优化 | fillna dict/标量形式已用字典推导式 + list推导式；replace 按 to_replace 类型分三分支，无 limit 时用 list 推导式                          |
| `apply` / `applymap` / `map`                            | Python 回调                  | ✓ Python 层优化 | 保留 Python 回调，已批量化优化                                                                                                          |
| `query` / `eval`                                        | 字符串解析                   | ✓ Python 层优化 | query 用列表推导式逐行 eval；assign 已用字典推导式                                                                                      |
| `assign`                                                | for 遍历新增列               | ✓ Python 层优化 | 字典推导式批量构建新列 dict                                                                                                             |
| `compare` / `equals`                                    | for 逐元素对比               | ✓ Python 层优化 | equals 短路比较形状+keys+逐列；compare 用嵌套 list推导式生成 self/other 两列差异 DataFrame                                              |
| `clip` / `where` / `mask`                               | for 条件替换                 | ✓ Python 层优化 | clip 用 list推导式 + 字典推导式；where/mask 按 cond 类型分 DataFrame/dict/标量三分支，支持 callable other                               |
| `describe` / `info`                                     | for 遍历统计                 | ✓ Python 层优化 | describe 逐列调用 Series.describe，用 dict 收集后构造 DataFrame                                                                         |
| `to_csv` / `to_json` / `to_dict` 等输出                 | for 遍历输出                 | ✓ Python 层优化 | to_dict 用字典推导式；to_csv 复用 Rust 层 write_csv_string；to_json 用列表推导式格式化行                                                |
| `cumsum` / `cumprod` / `cummax` / `cummin` / `cumcount` | for 累积                     | ✓ Python 层优化 | DataFrame 复用 Series 的 cumsum/cumprod/cummax/cummin 实现                                                                              |
| `shift` / `diff` / `pct_change`                         | for 位移                     | ✓ Python 层优化 | DataFrame 复用 Series 的 shift/diff/pct_change 实现                                                                                     |
| `corr` / `cov` / `corrwith`                             | for 遍历计算                 | ✓ Python 层优化 | corr 用字典推导式+pearson/spearman/kendall三方法，预取所有列值；corrwith 逐列相关用列表推导式；cov 复用 corr 逻辑改方差公式             |
| `quantile` / `rank` / `nunique`                         | for 计算                     | ✓ Python 层优化 | quantile 用 sorted + 线性插值；rank 用 sorted(enumerate) + dict 排名映射+列表推导式；nunique 逐列调用 Series.nunique+字典推导式         |
| `nlargest` / `nsmallest`                                | for 排序选取                 | ✓ Python 层优化 | 逐列 tuple+key 排序+sorted+切片，提取 keep_idx 保留行索引                                                                               |
| `memory_usage`                                          | for 遍历列                   | ✓ Python 层优化 | 字典推导式 + 生成器表达式 sum(sys.getsizeof)                                                                                            |
| `select_dtypes`                                         | for 遍历检查                 | ✓ Python 层优化 | 列表推导式筛选列                                                                                                                        |
| `filter` / `filter_rows`                                | for 条件                     | ✓ Python 层优化 | filter 支持 items/like/regex 参数，用列表推导式+字典推导式选列；filter_rows 按行级布尔 mask 过滤                                        |
| `explode` / `repeat`                                    | for 展开                     | ✓ Python 层优化 | explode 逐行枚举展开为多行（用列表推导式生成展开值+索引）；repeat 用 itertools.chain+列表推导式重复                                     |
| `reindex` / `reindex_like`                              | for 重索引                   | ✓ Python 层优化 | reindex 构造 {old_idx: row} 映射 + 列表推导式按新索引取值；reindex_like 复用 reindex                                                    |
| `swaplevel` / `droplevel` / `swapaxes`                  | for 遍历                     | ✓ Python 层优化 | swaplevel 列表推导式交换层级元组位置；droplevel 列表推导式保留层级；swapaxes 复用 T 转置                                                |
| `asfreq` / `tz_localize` / `tz_convert`                 | for 遍历                     | ✓ Python 层优化 | asfreq 字典映射按 freq 采样值；tz_localize/tz_convert 列表推导式处理 pytz 转换+None 保留                                                |
| `between_time` / `at_time`                              | for 时间筛选                 | ✓ Python 层优化 | between_time 用 datetime 比较+列表推导式生成行 mask；at_time 直接精确匹配+列表推导式过滤                                                |

#### 2.3 Index — 循环优化

| 文件位置                                           | 循环类型         | 状态            | 优化方案                                                                          |
| -------------------------------------------------- | ---------------- | --------------- | --------------------------------------------------------------------------------- |
| `get_loc`                                          | for 遍历查找     | ✓ Python 层优化 | 使用 dict + 列表推导式构建索引映射                                                |
| `append` / `difference` / `intersection` / `union` | for 遍历集合操作 | ✓ Python 层优化 | 使用 set + 列表推导式 + dict.fromkeys 保序去重                                    |
| `unique` / `duplicated`                            | for 去重         | ✓ Python 层优化 | unique 用 dict.fromkeys 保序；duplicated 用 set 检测 + 列表推导式，支持 keep=last |
| `sort_values`                                      | Python 排序      | ✓ Python 层优化 | sorted() + 列表推导式过滤 None                                                    |
| `isin`                                             | for 遍历         | ✓ Python 层优化 | set + 列表推导式 [v in val_set]                                                   |
| `map` / `where` / `mask`                           | for 遍历         | ✓ Python 层优化 | 列表推导式 [mapper(v)] 或 dict.get(v, v)                                          |
| `symmetric_difference`                             | for 遍历         | ✓ Python 层优化 | set.symmetric_difference + 列表推导式包装                                         |

#### 2.4 顶层函数 — 循环优化

| 文件位置                        | 循环类型        | 状态            | 优化方案                                                                                                                                                                                                          |
| ------------------------------- | --------------- | --------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --- |
| `factorize`                     | for 遍历编码    | ✓ Python 层优化 | 列表推导式编码；部分逻辑已下沉 Rust 层                                                                                                                                                                            |
| `to_numeric`                    | for 遍历转换    | ✓ Python 层优化 | 列表推导式 [_convert_one(v) for v in values]                                                                                                                                                                      |
| `merge` / `concat`              | for 遍历合并    | ✓ Rust 层实现   | merge 已移至 Rust 层；concat 保留 Python 实现                                                                                                                                                                     |
| `isnull` / `notnull`            | for 遍历检测    | ✓ Python 层优化 | 列表推导式 [v is None for v in obj]                                                                                                                                                                               |
| `unique` / `value_counts`       | for 去重/统计   | ✓ Python 层优化 | unique 用 dict.fromkeys；value_counts 复用 Series.value_counts                                                                                                                                                    |
| `cut` / `qcut` / `crosstab`     | for 分箱/交叉表 | ✓ Python 层优化 | cut 用辅助函数 \_find_bin + 列表推导式；qcut 复用 cut；crosstab 用 dict.fromkeys 保序去重 + dict.setdefault 分组 + 字典推导式构建结果，normalize 支持 all/index/columns 三模式（修复原 normalize=all 未赋值 bug） |
| `get_dummies`                   | for 独热编码    | ✓ Python 层优化 | dict.fromkeys 保序去重 + 字典推导式生成 one-hot 列表                                                                                                                                                              |
| `to_datetime` / `date_range` 等 | for 日期处理    | ✓ Rust 层实现   | dt\_\* 方法已移至 Rust 层；to_datetime/date_range 保留 Python 实现                                                                                                                                                |     |

---

## 三、Rust 层高性能 + 内存安全

### 目标

Rust 层作为底层实现，要求高性能（利用并行计算、零拷贝、向量化）和内存安全（最小化 unsafe，严格边界检查）。

### 原则

- 优先使用 `rayon` 并行计算（Cargo.toml 已依赖）
- 优先释放 GIL（`Python::allow_threads`）以提升并行性能
- 使用迭代器链式调用替代显式 for 循环
- 使用 `ndarray` 的视图（view）实现零拷贝切片
- 严格遵循 edition 2024 的 `unsafe_op_in_unsafe_fn` 要求
- 所有 unsafe 块必须有必要性说明
- 优先使用 `Result<T, E>` 传播错误，禁止核心逻辑使用 `unwrap`/`expect`

### 检查清单

#### 3.1 性能优化

| 任务                | 状态 | 说明                                                        |
| ------------------- | ---- | ----------------------------------------------------------- |
| 并行聚合（rayon）   | ✓    | sum/mean/std/var/min/max/count 等已使用 rayon par_iter 并行 |
| 并行 groupby        | ✓    | groupby_agg 已使用 HashMap 分组，rayon 并行聚合             |
| 并行排序            | ✓    | sort_values/sort_index 已在 Rust 层实现，使用并行排序       |
| 并行 merge/join     | ✓    | merge 已使用 HashMap 哈希连接，列构建使用 par_iter          |
| 并行字符串操作      | ✓    | str_upper/lower/strip 等已使用 rayon par_iter 并行处理      |
| BLAS 矩阵运算       | ☐    | dot/corr/cov 等使用 BLAS 加速                               |
| 零拷贝 CSV 解析     | ☐    | 使用 csv-core 零分配解析                                    |
| 零拷贝 Arrow 互操作 | ☐    | 引入 arrow-rs 实现零拷贝                                    |
| 内存映射大文件      | ☐    | 大 CSV/Parquet 使用 mmap 读取                               |
| SIMD 向量化         | ☐    | 关键数值运算使用 SIMD 指令                                  |
| 高性能哈希          | ☐    | 引入 ahash 加速 groupby/unique                              |
| 缓存友好布局        | ✓    | 列存储保证数据连续，减少 cache miss                         |
| 预分配内存          | ✓    | 使用 Vec::with_capacity 预分配结果 Vec                      |
| 批量操作            | ☐    | 一次遍历多聚合，减少多遍扫描                                |

#### 3.2 GIL 释放

| 任务               | 状态 | 说明                                       |
| ------------------ | ---- | ------------------------------------------ |
| 统计方法释放 GIL   | ✓    | sum/mean/std 等使用 `py.detach()` 释放 GIL |
| 排序方法释放 GIL   | ✓    | sort_values/sort_index 释放 GIL            |
| 合并方法释放 GIL   | ✓    | merge/groupby_agg 释放 GIL                 |
| IO 方法释放 GIL    | ✓    | read_csv/write_csv 释放 GIL                |
| 分组方法释放 GIL   | ✓    | groupby_agg 释放 GIL                       |
| 窗口方法释放 GIL   | ✓    | rolling/expanding/ewm 释放 GIL             |
| 字符串方法释放 GIL | ✓    | str_upper/lower/strip 等释放 GIL           |

#### 3.3 内存安全

| 任务             | 状态 | 说明                                                |
| ---------------- | ---- | --------------------------------------------------- |
| unsafe 块审计    | ✓    | 无 unsafe 块，全代码库安全                          |
| 指针生命周期检查 | ✓    | 无原始指针操作，无需检查                            |
| 对齐检查         | ✓    | 无 unsafe 需对齐验证                                |
| 边界检查         | ✓    | 所有数组访问使用 .get() 或已检查索引                |
| Python 输入验证  | ✓    | PyO3 方法中对类型进行验证，无未验证输入传入         |
| 错误处理统一     | ✓    | 核心逻辑使用 Result<T,E> + ? 传播，无 unwrap/expect |
| 异常映射对齐     | ✓    | ValueError/TypeError/PyIOError 语义与主流库一致   |

#### 3.4 Rust 层功能扩展

| 任务                     | 状态 | 说明                                                                    |
| ------------------------ | ---- | ----------------------------------------------------------------------- |
| `series.rs` 并行聚合方法 | ✓    | 已实现 PySeries 的并行 sum/mean/std/var/min/max/median                  |
| `series.rs` 排序方法     | ✓    | 已实现 PySeries 的 sort_values/sort_index                               |
| `series.rs` 缺失值方法   | ✓    | 已实现 PySeries 的 isna/fillna/ffill/bfill                              |
| `series.rs` 窗口方法     | ✓    | 已实现 rolling_sum/mean/std, expanding_sum/mean, ewm_mean               |
| `series.rs` 字符串方法   | ✓    | 已实现 str_upper/str_lower/str_strip/str_len/str_contains/str_replace   |
| `series.rs` 日期方法     | ✓    | 已实现 dt_year/dt_month/dt_day/dt_hour/dt_minute/dt_second/dt_dayofweek |
| `dataframe.rs` 合并方法  | ✓    | 已实现 PyDataFrame 的 merge（支持 inner/left/right/outer）              |
| `dataframe.rs` 透视方法  | ✓    | 已实现 PyDataFrame 的 pivot/melt                                        |
| `dataframe.rs` 分组方法  | ✓    | 已实现 PyDataFrame 的 groupby_agg（sum/mean/count/min/max）             |
| `dataframe.rs` 排序方法  | ✓    | 已实现 PyDataFrame 的 sort_values/sort_index                            |
| `csv_io.rs` 分块读取     | ☐    | 新增流式分块 CSV 解析                                                   |
| `xlsx_io.rs` 流式写入    | ☐    | 新增大 Excel 流式写入                                                   |
| Arrow 格式支持           | ☐    | 引入 arrow-rs 实现零拷贝互转                                            |
| ORC 格式支持             | ☐    | 新增 ORC 读写                                                           |
| HDF5 格式支持            | ☐    | 新增 HDF5 读写                                                          |

---

## 四、Python 层和 Rust 层分目录组织

### 目标

将 Python 层和 Rust 层的代码清晰分离到不同目录，保持项目结构清晰。

### 当前结构

```
veloxframe/
├── src/                # Rust 源码
│   ├── lib.rs
│   └── core/
├── python/             # Python 源码
│   └── veloxframe/
├── test/
├── build_wheel.sh
├── pyproject.toml
├── Cargo.toml
└── rust-toolchain.toml
```

### 目标结构

```
veloxframe/
├── src/                        # Rust 源码
│   ├── lib.rs                  # 库入口，PyO3 模块注册
│   └── core/                   # 核心模块
│       ├── mod.rs              # 模块声明
│       ├── series.rs           # PySeries 实现（Rust 端 Series）
│       ├── dataframe.rs        # PyDataFrame 实现（Rust 端 DataFrame）
│       ├── dtype.rs            # dtype 处理
│       ├── csv_io.rs           # CSV 读写（read_csv_string/write_csv_string 等）
│       └── xlsx_io.rs          # Excel 读写（read_xlsx/write_xlsx 等）
├── python/                     # Python 源码
│   └── veloxframe/               # Python 包
│       ├── __init__.py         # 包入口，导出核心 API，全局选项配置
│       ├── series.py           # Series 类及辅助类（Rolling/Expanding/EWM/Resampler/
│       │                       #   StringAccessor/CatAccessor/DatetimeAccessor/SeriesGroupBy）
│       ├── dataframe.py        # DataFrame 类及辅助类（DataFrameGroupBy/_LocIndexer/_ILocIndexer）
│       ├── indexes.py          # 索引类型（Index/RangeIndex/MultiIndex）及分箱函数（cut/qcut/crosstab）
│       ├── _datetime.py        # 日期时间函数（to_datetime/date_range/to_timedelta 等）
│       ├── io.py               # IO 接口（read_csv/read_json/read_excel/read_parquet 等）
│       ├── offsets.py          # 时间偏移量
│       ├── veloxframe_api.pyi    # 类型存根文件
│       └── api/                # API 子模块
│           ├── __init__.py     # API 模块入口
│           └── types.py        # 类型检查函数（is_numeric_dtype/is_string_dtype 等）
├── test/                       # 测试目录
│   ├── lotus/                  # Lotus 校准测试（用户测试代码，禁止修改）
│   └── test_rf/                # 兼容测试
│       └── scipy/              # scipy 兼容层
├── debug/                      # 调试/验证代码（所有调试代码放在此目录）
├── build_wheel.sh              # 构建脚本（含 fmt/clippy 门禁）
├── pyproject.toml              # 项目配置（maturin 构建后端）
├── Cargo.toml                  # Rust 配置（release profile 优化）
├── rust-toolchain.toml         # Rust 工具链固定（stable）
└── README.md                   # 项目文档
```

### 检查清单

| 任务                               | 状态 | 说明                                                                 |
| ---------------------------------- | ---- | -------------------------------------------------------------------- |
| `src/` → `rust/src/` 重命名        | ✓    | 将 Rust 源码目录重命名为 rust/                                       |
| `Cargo.toml` 保留在根目录          | ✓    | Cargo.toml 在根目录，通过 `[lib] path = "rust/src/lib.rs"` 指向源码  |
| `rust-toolchain.toml` 保留在根目录 | ✓    | 工具链配置保留在根目录                                               |
| `pyproject.toml` 保留在根目录      | ✓    | pyproject.toml 在根目录，`python-source = "python"` 指向 Python 源码 |
| `build_wheel.sh` 路径更新          | ✓    | 更新构建脚本中的路径引用（使用根目录路径）                           |
| `pyproject.toml` 配置更新          | ✓    | 更新 `[tool.maturin]` 中的 `python-source` 配置                      |
| `Cargo.toml` 配置更新              | ✓    | 更新 `[lib]` 中的 `path` 指向 `rust/src/lib.rs`                      |
| Rust 单元测试目录                  | ✓    | 测试内联在 Rust 源文件中（series.rs/dataframe.rs 各有 #[cfg(test)]） |
| Python 测试目录                    | ✓    | 测试在 debug/ 目录和 test/ 目录中                                    |
| CI 配置更新                        | ✓    | CI 使用根目录路径，cargo fmt/clippy/maturin build 均正确             |
| 文档路径更新                       | ✓    | README.md 无需更新（未引用 src/ 路径）                               |

---

## 五、扩展功能（主流库独有之外的增强）

### 目标

利用 Rust 的性能优势，提供主流库没有的数据分析增强功能。

### 检查清单

#### 5.1 数据质量

| 任务                                         | 状态 | 说明                                               |
| -------------------------------------------- | ---- | -------------------------------------------------- |
| `DataFrame.profile()`                        | ✓    | 数据概览报告（每列类型/缺失率/唯一值/分布/异常值） |
| `DataFrame.validate(schema)`                 | ✓    | 按模式校验数据（类型/范围/非空）                   |
| `DataFrame.detect_outliers(columns, method)` | ✓    | 异常值检测（IQR/Z-score）                          |
| `DataFrame.compare_with(other, show_all)`    | ✓    | 增强版对比，只展示差异行                           |
| `DataFrame.snapshot(path)`                   | ✓    | 保存当前状态快照（含索引/dtype/元数据）            |
| `DataFrame.from_snapshot(path)`              | ✓    | 从快照恢复                                         |

#### 5.2 数据清洗增强

| 任务                            | 状态 | 说明                                                                |
| ------------------------------- | ---- | ------------------------------------------------------------------- |
| `DataFrame.clean()`             | ✓    | 一键清洗：去重/去空行/类型推断/格式统一                             |
| `Series.infer_type()`           | ✓    | 智能推断列类型                                                      |
| `DataFrame.standardize_names()` | ✓    | 列名标准化（去空格/统一大小写/特殊字符处理）                        |
| `Series.detect_encoding()`      | ✓    | 检测字符串编码（优先用 chardet，回退到启发式 ASCII/UTF-8/GBK 检测） |

#### 5.3 高级统计

| 任务                            | 状态 | 说明                                                       |
| ------------------------------- | ---- | ---------------------------------------------------------- |
| `DataFrame.normalize(method)`   | ✓    | 归一化（minmax/zscore/robust）                             |
| `Series.describe_full()`        | ✓    | 扩展描述统计（偏度/峰度/四分位间距/变异系数）              |
| `DataFrame.corr_matrix(method)` | ✓    | 相关系数矩阵（pearson/spearman/kendall），作为 corr 的别名 |
| `Series.moving_average(window)` | ✓    | 移动平均                                                   |

#### 5.4 流式处理

| 任务                                    | 状态 | 说明                                                                               |
| --------------------------------------- | ---- | ---------------------------------------------------------------------------------- |
| `read_csv_chunked(path, chunk_size)`    | ✓    | 分块读取大文件，返回 DataFrame 迭代器；已在 io.py 实现，**init** 导出              |
| `StreamDataFrame` 类                    | ✓    | 链式管道操作（filter/map/reduce/collect/**iter**）；已在 io.py 实现，**init** 导出 |
| `DataFrame.to_stream(chunk_size)`       | ✓    | 切分 DataFrame 为 StreamDataFrame；已添加到 dataframe.py                           |
| `DataFrame.pipeline(*funcs)`            | ✓    | 链式管道：依次应用 funcs；已添加到 dataframe.py                                    |
| `to_sql_batch(conn, table, batch_size)` | ✓    | 批量写入 SQL（按 batch_size 分批 INSERT）；已在 io.py 实现，**init** 导出          |

#### 5.5 惰性求值

| 任务                   | 状态 | 说明                                                                                                                                                                                                       |
| ---------------------- | ---- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| LazyFrame 基础架构     | ✓    | 新增 lazyframe.py，支持 filter/select/drop/with_columns/with_column/sort_by/head/tail/explain；表达式节点 \_Expr 支持比较/逻辑/取反运算符；顶层函数 lazy()/col()/lit() 已导出，DataFrame.lazy() 方法已添加 |
| LazyFrame 查询优化     | ✓    | 谓词下推：连续 filter 链在 collect 阶段合并为单个 mask，一次遍历完成；投影裁剪：select/drop 记录列裁剪链                                                                                                   |
| LazyFrame to DataFrame | ✓    | collect() 触发实际执行，物化为 DataFrame                                                                                                                                                                   |

---

## 六、测试与验证

| 任务                | 状态 | 说明                                                          |
| ------------------- | ---- | ------------------------------------------------------------- |
| Rust 单元测试覆盖   | ✓    | series.rs 20+测试 + dataframe.rs 12+测试 = 45 个测试全部通过  |
| Python API 测试覆盖 | ✓    | debug/ 目录下有验证脚本覆盖 Rust 调用路径                     |
| 内存安全测试        | ✓    | 无 unsafe 代码，无需边界测试                                  |
| CI 流水线           | ✓    | cargo fmt + cargo clippy + black check + 测试，均已在 CI 配置 |

---

## 七、pandas 3.1.1 API 与行为对齐（2026-11）

### 目标

与 pandas 3.1.1（venv 安装的基线版本）对齐公开 API 与行为。Python 层保持"薄"：参数签名/默认值与 pandas 完全一致，核心计算尽量走 Rust 层（本轮改动均为纯 Python 层补齐与语义修正）。

### 7.1 Series

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| `case_when`                   | ✓    | 条件分支赋值 (pandas 3.x 新增)                                       |
| `from_arrow`                  | ✓    | pyarrow 构造（惰性导入，未安装抛 ImportError）                       |
| `axes` / `attrs` / `hasnans`  | ✓    | attrs + setter；copy 传播 attrs/flags                                |
| `set_flags`                   | ✓    | 返回 flags 被改的新对象，原对象不变 (CoW 语义)                       |
| `info`                        | ✓    | 类型/Length/Non-Null/Dtype 输出，支持 buf 参数                       |
| `hist` / `to_xarray`          | ✓    | matplotlib/xarray 惰性导入，未安装抛 ImportError                     |
| `reorder_levels`              | ✓    | MultiIndex 层级重排（仅整数层级）                                    |
| `skew` / `kurt` 签名对齐      | ✓    | pandas 3.x 已移除 bias/fisher 参数；默认无偏 Fisher 估计             |
| `std` / `var`                 | ✓    | ddof 参数生效（原 Rust 层忽略 ddof，恒为 0）                         |
| 字符串列 sum/min/max          | ✓    | sum=拼接，min/max=字典序                                             |
| 字符串列 mean                 | ✓    | 抛 TypeError (pandas 3.x 语义)                                       |
| `cumsum` / `cumprod`          | ✓    | None 位置保持 None，累加在有效值上继续（原为前值填充）               |

### 7.2 DataFrame

| 任务                           | 状态 | 说明                                                                 |
| ------------------------------ | ---- | -------------------------------------------------------------------- |
| `divide`                       | ✓    | truediv 别名                                                         |
| `kurt` / `kurtosis`            | ✓    | 修正 kurt 公式错误（[1,2,3,10] 原 -11.64，pandas 为 3.228）；字符串列抛 TypeError；numeric_only 参数 |
| `isetitem`                     | ✓    | 按行位置原地更新（经 \_reload\_inplace 回写）                        |
| `select`                       | ✓    | 标签/col 表达式/lambda/kwargs；位置表达式经 \_Expr.\_col 跟踪保留列名；未命名表达式抛 ValueError，重复列抛 NotImplementedError |
| `set_flags` / `reorder_levels` / `hist` / `to_xarray` | ✓ | 同 Series                                                          |
| 字符串列 sum/min/max           | ✓    | 同 Series                                                            |
| 字符串列 mean/std/var          | ✓    | 抛 TypeError（numeric_only 默认 False）                              |
| `where`                        | ✓    | 增加 Series cond 分支（原被 hasattr(cond,"keys") 误判为 dict）       |
| `melt`                         | ✓    | 移除 Rust 路径（值被字符串化 + 行优先序错误），改纯 Python 列优先 + 保留 dtype |
| `corr` / `cov`                 | ✓    | 结果加 index=列名，`df.corr()["a"]["b"]` 可用                        |
| `reset_index`                  | ✓    | 按 new_columns 序重建（原索引列在最后）                              |
| 构造/合并后状态初始化          | ✓    | \_from\_inner 补 \_col\_categories（原 merge 后 AttributeError）     |
| `copy`                         | ✓    | 传播 \_flags/\_attrs                                                 |

### 7.3 顶层函数

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| `read_table`                  | ✓    | sep 默认 '\t'                                                        |
| `json_normalize`              | ✓    | 嵌套字段展开、record_path/meta                                       |
| `from_dummies`                | ✓    | sep 单字符校验、default_category 标量/dict、unassigned 抛 ValueError |
| `IndexSlice` / `_IndexSlice`  | ✓    | 下标 → tuple                                                         |
| `NamedFunc`                   | ✓    | (column, aggfunc, \*\*kwargs)                                        |
| `describe_option` / `set_eng_float_format` | ✓ | 全局选项（describe_option 支持 \_print\_desc）                      |
| `factorize`                   | ✓    | 接受 Series 输入（原仅 list）                                        |

### 7.4 indexes / binning

| 任务            | 状态 | 说明                                                                 |
| --------------- | ---- | -------------------------------------------------------------------- |
| `get_dummies`   | ✓    | Series 无默认前缀 (pandas 3.x)；DataFrame 移除被独热化原列；值为 bool；str dtype 列参与 |
| `crosstab`      | ✓    | 行值作 index（无名）；margins 重建含 All 行/列；normalize 三分支基于 index 重建 |

### 7.5 groupby

| 任务                            | 状态 | 说明                                                                 |
| ------------------------------- | ---- | -------------------------------------------------------------------- |
| `SeriesGroupBy.agg` list/dict   | ✓    | 经 \_agg\_values 取原始 .values（原标量包装经 DataFrame 构造被 str 化） |
| `DataFrameGroupBy.size`         | ✓    | 单 by 时 tuple 键解包为标量（pandas 语义）                            |

### 7.6 本轮跳过项（记录在案）

| 项                                   | 原因                                   |
| ------------------------------------ | -------------------------------------- |
| `to_iceberg`                         | 依赖 iceberg 后端                      |
| `DataFrame.eval`                     | 需要表达式解析器，复杂度高             |
| `Grouper` level 路径                | freq/key 路径已实现（见 7.10/7.11）；索引层级分组未实现 |
| `Series.list` / `Series.struct` 访问器 | 依赖嵌套类型存储                      |
| 顶层 `Dtype` 与内部存储集成            | dtype 类族已作为独立描述类落地（见 7.9）；与内部字符串 dtype 存储系统的互通未做 |

### 7.7 已知限制（待架构级修复）

| 限制                                   | 说明                                                                       |
| -------------------------------------- | -------------------------------------------------------------------------- |
| `explode` 列表单元格                   | 类型化列构造器把 list 单元格字符串化，结果为 `['[1, 2]', '[3]']` 而非 `[1, 2, 3]`；需对象列支持 |
| merge int→float dtype 提升             | pandas merge 时提升 dtype，velox 保持原 dtype（值比较已对齐）              |
| `select` 重复列名                      | 抛 NotImplementedError（pandas 返回重复列名）                               |
| 行为对照覆盖率                         | behavior\_probe 133 项，132 通过，剩余 1 项为 explode 限制                 |

### 7.8 验证入口

| 脚本                                    | 说明                                                     |
| --------------------------------------- | -------------------------------------------------------- |
| `testing/verify/behavior_probe.py`      | ~133 项 pandas vs velox 行为对照（None↔NaN 归一、float isclose、dict/list 递归比较、异常类型对照） |
| `testing/test_pandas3_parity.py`        | 251 项 pytest 回归（新增 API + 行为修复 + dtype 类族 + Flags + read_fwf + Grouper（key/freq/level）+ read_sas + W-DOW + groupby int dtype + 多倍数频率 + resample origin + closed/label/offset + to_datetime 格式覆盖），新进程运行 |
| `testing/test_api_parity.py` / `test_api_gaps.py` | 基线回归（合计 73 项）                                 |

### 7.9 dtype 类族与 Flags（2026-11 第二轮）

新增 `python/veloxframe/dtypes.py`，全部语义用 venv 内 pandas 3.1.1 实测校准：

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| `Int8/16/32/64Dtype`          | ✓    | name="Int8"…，kind="i"，itemsize 1/2/4/8，repr 如 "Int64Dtype()"     |
| `UInt8/16/32/64Dtype`         | ✓    | 同上，kind="u"                                                       |
| `Float32Dtype` / `Float64Dtype` | ✓    | kind="f"，itemsize 4/8                                              |
| `BooleanDtype`                | ✓    | name="boolean"，kind="b"，itemsize=1，repr 无括号 "BooleanDtype"     |
| `StringDtype`                 | ✓    | storage="python"/"pyarrow"（后者无 pyarrow 时 ImportError）；默认 repr `<StringDtype(storage='python', na_value=<NA>)>` |
| `CategoricalDtype`            | ✓    | categories/ordered/categories_dtype；categories_dtype 按元素推断并在 repr 中以类型名呈现 |
| `IntervalDtype`               | ✓    | name 恒为 "interval"（pandas 3.x），repr 带 subtype                  |
| `PeriodDtype`                 | ✓    | freq 必填，name/repr 形如 "period[D]"                                |
| `SparseDtype`                 | ✓    | 默认 "Sparse[float64, nan]"；int64 默认填充 0；kind 按子类型推断     |
| `DatetimeTZDtype`             | ✓    | 位置参数序 (unit, tz)，tz 必填（TypeError）；kind="M"，itemsize=8    |
| `ArrowDtype`                  | ✓    | pyarrow 占位：无 pyarrow 时构造抛 ImportError（venv 无 pyarrow，仅该路径可验证） |
| 通用协议                      | ✓    | eq/ne/hash/repr；dtype 实例不可调用（pandas 3.x 移除构造数组入口）   |
| `Flags`                       | ✓    | 绑定父对象：属性/下标读写均作用于父对象；`__setitem__` 对非 bool 值做 `bool()` 强转；未知键 getitem→KeyError / setitem→ValueError；无 keys/len/iter（迭代回退 `__getitem__(0)` 抛 KeyError 0，与 pandas 一致）；Series/DataFrame 的 `flags` 属性返回 Flags 对象（原为 dict） |

回归：88 项对齐测试 + 73 项基线测试全部通过；behavior_probe 维持 132/133。

### 7.10 read_fwf 与 Grouper（2026-11 第三轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| `read_fwf`                    | ✓    | 定宽文本解析（io/other.py 纯 Python）：colspecs="infer"（按前 infer_nrows 行空白对齐的 token 起点众数推断列范围，含表头/数据起点错位场景，与 pandas 推断行为对齐）/ 显式 (start,end) 列表 / "s-e,..." 字符串 / widths 列宽；header 0/None 与 names；列类型推断 int→float→str；缺文件抛 FileNotFoundError；iterator/chunksize 抛 NotImplementedError |
| `Grouper`                     | ✓    | pandas 3.x 签名 (key, level, freq, sort, dropna)；key 路径：DataFrame.groupby 按列分组（列缺失抛 `KeyError: The grouper name X is not found`），Series.groupby 仅接受 key=自身名（按自身值分组）；repr 与 pandas 对齐（freq 路径 pandas 显示 TimeGrouper，velox 显示 Grouper(freq=...)）；freq/level 路径抛 NotImplementedError（resample / 索引层级分组未实现） |

回归：102 项对齐测试 + 73 项基线测试全部通过；behavior_probe 维持 132/133。

### 7.11 Grouper(freq=...) 时间频率分组与 freq 别名系统（2026-11 第四轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| `Grouper(freq=...)` 索引路径  | ✓    | Series/DataFrame.groupby(Grouper(freq=...)) 委托 resample：sum/mean/count/size/first/last/ohlc/agg 与 pandas 逐项对照一致；非 datetime 索引抛 TypeError |
| `Grouper(key=..., freq=...)`  | ✓    | datetime 列时间频率分组，委托 resample(on=...)                       |
| freq 别名系统对齐              | ✓    | pandas 3.x 已移除的旧别名按 pandas 文案报错：H→h / T→min / S→s / M→ME / Y→YE；新增 ME（月末 00:00）/ YE（12-31 00:00）支持；'W' 改为 pandas W-SUN 语义（标签为以周日结尾周的周日 00:00） |
| resample 完整桶区间补齐        | ✓    | pandas resample 语义：空桶 sum/count 填 0、其余 None；Python 墙钟路径（D/W/ME/YE）与 Rust 子日路径（h/min/s）均补齐 |
| 墙钟时区修正                  | ✓    | D/W/ME/YE 不再走 Rust epoch 近似（非 UTC 时区按 UTC 午夜分桶，本机实测偏移 8h），改 Python 墙钟分桶 |
| `_DataFrameResampler.__getitem__` | ✓ | `df.resample("D")["v"].sum()` 列选择（pandas DataFrameResampler 语义），同时是 Grouper 列选择入口 |

已知偏差：无（W-DOW 星期后缀频率已支持，见 7.14）。

回归：117 项对齐测试 + 93 项基线测试（parity+gaps+gaps4）全部通过；behavior_probe 维持 132/133。

### 7.12 read_sas（SAS XPORT 传输格式）（2026-11 第五轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| `read_sas` XPORT 解析         | ✓    | 纯 Python 解析 XPORT 80 字节行布局：库头/成员头/字段描述符（140 字节 `>hhhh8s40s8shhh2s8shhl52s`，80 字节对齐）/obs 头/记录；签名与 pandas 一致（format/index/encoding/chunksize/iterator/compression） |
| 数值解码                      | ✓    | 8 字节 IBM 十六进制浮点，逐位移植 pandas `_parse_float_vec`；截断浮点右补零；缺失值按 pandas `_missing_double` 判定（后 7 字节全零且首字节 0x41–0x5A/0x5F/0x2E）→ None |
| char 列                       | ✓    | rstrip 尾部空白后解码为 str（默认 ISO-8859-1，等价 pandas encoding="infer"） |
| 错误路径                      | ✓    | 非 XPORT → ValueError（pandas 同款文案）；CPORT → ValueError；缺文件 → FileNotFoundError；数值宽度越界 → TypeError |
| 顶层导出                      | ✓    | `veloxframe.read_sas` / `veloxframe.io.read_sas`                    |

已知偏差：sas7bdat 格式需原生解析器（NotImplementedError）；chunksize/iterator 迭代读取未实现。

回归：126 项对齐测试 + 93 项基线测试（parity+gaps+gaps4）全部通过；behavior_probe 维持 132/133。

### 7.13 Grouper(level=...) 索引层级分组（2026-11 第六轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| Series `Grouper(level=0)`     | ✓    | 索引值作为逐行分组键；pandas 对 level 分组保持首次出现顺序（不受 sort 影响），已对齐 |
| DataFrame `Grouper(level=0)`  | ✓    | 索引值构造临时列委托常规分组；sum/size/列选择与 pandas 逐项一致 |
| 校验与报错（pandas 同款文案） | ✓    | level 越界/负数/非整数 → ValueError "The level X is not valid"；level+key → ValueError "The Grouper cannot specify both a key and a level!"；level+freq 非 datetime 索引 → TypeError |
| level+freq（datetime 索引）   | ✓    | pandas 3.x TimeGrouper 路径，等价于按索引 resample，已对齐 |
| dropna 语义                   | ✓    | 索引含 None 默认丢弃 None 组（与 pandas 一致） |
| `_agg_single` Rust 快速路径修正 | ✓  | 原路径忽略 sort（恒排序键）、None 键转 "" 绕过 dropna、int 聚合恒返回 f64；现限制为 sort=True 且键全非 None 才走 Rust，int 输入 + int 型聚合（sum/min/max/first/last/count/prod/size）还原 int dtype |

已知偏差：无 MultiIndex（nlevels=1，仅 level=0 有效，其余 level 报 pandas 同款 ValueError）。

回归：139 项对齐测试 + 93 项基线测试（parity+gaps+gaps4）全部通过；behavior_probe 维持 132/133。

### 7.14 resample W-DOW 星期后缀频率 + groupby int dtype 对齐（2026-11 第七轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| resample W-MON..W-SUN         | ✓    | 桶为以指定星期结尾的 7 天窗口，标签为该星期 00:00（pandas W-SUN 语义泛化）；完整区间补齐、空桶 sum/count 填 0、其余 None 与 W 一致；小写 w/w-dow 别名支持；非法后缀按 pandas 文案报错 "Invalid frequency: W-FOO" |
| 默认 'W' 回归                 | ✓    | 行为不变（等价 W-SUN）                                               |
| DataFrame resample W-DOW      | ✓    | 经 _DataFrameResampler 逐列委托，与 pandas 逐项一致 |
| DF groupby int dtype 还原     | ✓    | DataFrameGroupBy Rust 聚合路径：count 恒 int；sum/min/max 源列全 int 时 int（mean 恒 float），与 pandas dtype 对齐 |
| Series groupby int dtype      | ✓    | 第六轮 _agg_single 修复（Rust 快速路径限制 + int 还原），回归保持 |

已知偏差：MultiIndex 未实现（多倍数频率已支持，见 7.15）。

回归：154 项对齐测试 + 93 项基线测试（parity+gaps+gaps4）全部通过；behavior_probe 维持 132/133。

### 7.15 resample 多倍数频率（N×D/ME/YE/W）（2026-11 第八轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| 多倍数锚点语义                | ✓    | pandas 默认 origin "start_day"：网格锚定第一个数据点所在周期——ND 标签为左端（floor），NME/NYE/NW 标签为右端（ceil）；逐项与 pandas 对照一致 |
| ND 天桶                       | ✓    | 网格 = 首日 00:00 + Nk 天；跨月/跨年正确 |
| NME 月桶                      | ✓    | 网格 = 首月月末 + Nk 月（含闰年月长变化） |
| NYE 年桶                      | ✓    | 网格 = 首年 12-31 + Nk 年 |
| NW / NW-DOW 周桶              | ✓    | 网格 = 首个 DOW 端点 + 7Nk 天，与单周 W-DOW 一致 |
| 完整区间补齐                  | ✓    | `_bucket_range` 按 N 单位步进；空桶 sum/count 填 0、其余 None 与单倍一致 |
| 单倍/子天回归                 | ✓    | N=1 走原快速路径；h/min/s 多倍数（Rust epoch 路径）不受影响 |

已知偏差：MultiIndex 未实现（origin/closed/label/offset 参数已支持，见 7.16/7.17）。

回归：168 项对齐测试 + 93 项基线测试（parity+gaps+gaps4）全部通过；behavior_probe 维持 132/133。

### 7.16 resample origin 参数（2026-11 第九轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| Series/DataFrame 签名对齐      | ✓    | `resample(rule, closed, label, convention, on, level, origin='start_day', offset, group_keys)` 与 pandas 3.1.1 一致；closed/label/offset 等非默认值报 NotImplementedError |
| D/ND origin 全组合            | ✓    | epoch/start/start_day/自定义时间戳 → 左闭（标签=左端）；end/end_day → 右闭（标签=右端，end_day 锚点=末日结束边界，末点恰为午夜时即该点）；pandas 同款报错文案 |
| 子天 Tick origin              | ✓    | h/min/s 同规则；Rust 路径改为锚点网格 + 墙钟秒（消除时区/epoch 近似误差），右闭经坐标取反 + Rust floor 实现 ceil |
| 修复既有 Tick 对齐缺口         | ✓    | 原 Rust epoch 对齐在 24h 不能被 N 整除时（5h/7min 等）与 pandas start_day 默认网格不符，已修正 |
| W/ME/YE origin 忽略           | ✓    | pandas 语义：origin 对非 Tick 的周/月/年频率不生效并发 RuntimeWarning（同款文案） |
| _DataFrameResampler 透传      | ✓    | origin 经 DataFrame 路径逐列传递 |

已知偏差：DataFrame.resample 保留旧版 kind/loffset/base 兼容参数（pandas 3.x 已移除）；convention/on（Series）/level/group_keys 非默认值报 NotImplementedError。

回归：193 项对齐测试 + 93 项基线测试（parity+gaps+gaps4）全部通过；behavior_probe 维持 132/133。

### 7.17 resample closed/label/offset 参数（2026-11 第十轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| D/tick closed/label 四组合     | ✓    | closed 控区间闭合侧（'left'=[e, e+N)，'right'=(e, e+N]），label 控标签边（'left'=e，'right'=e+N），两者独立；非法值报 pandas 同款 "Unsupported value … for `closed`/`label`" |
| W/ME/YE closed/label          | ✓    | 周期网格（周日/月末/年末）；closed='left' 时恰在边界 00:00 的点归该天开始的桶；label='left' 标签移到上一周期端点 |
| 默认值规则                    | ✓    | D/tick：origin 为 end 侧时默认 'right'，否则 'left'；W/ME/YE 恒 'right'/'right'；显式指定覆盖 origin 默认 |
| D/tick offset                 | ✓    | 桶网格整体位移；接受 timedelta 与可解析字符串（复用 to_timedelta，"12h"/"90s" 等）；与 closed/label/origin 正交组合 |
| W/ME/YE offset 忽略           | ✓    | pandas 语义：对非 Tick 的周/月/年频率不生效并发 RuntimeWarning（同款文案） |
| Rust 路径泛化                 | ✓    | tick 右闭经"坐标取反 + Rust floor"实现 ceil，结果换算到标签坐标（右端- N/右端） |
| 签名与透传                    | ✓    | Series/DataFrame.resample 全签名与 pandas 3.1.1 一致；closed/label/offset 经 _DataFrameResampler 逐列透传（index 与 on= 两路径） |

已知偏差：DataFrame.resample on= 列的字符串解析受 to_datetime 格式支持限制（需传 datetime 对象）。

回归：214 项对齐测试 + 93 项基线测试（parity+gaps+gaps4）全部通过；behavior_probe 维持 132/133。

### 7.18 to_datetime 格式覆盖（2026-11 第十一轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| ISO 8601 变体                 | ✓    | 新增 %Y-%m-%dT%H:%M（T 无秒）、%Y-%m-%dT%H / %Y-%m-%d %H（仅时）、尾部 T/t、T1000/T100000 无冒号时间 |
| 时区后缀                      | ✓    | Z / 小写 z（naive，对齐 pandas）/ ±HH:MM / ±HHMM / ±HH；含小数秒+偏移组合 |
| 英文月名                      | ✓    | "%b %d, %Y" / "%B %d, %Y" / "%d %b %Y" 等 6 种（C locale） |
| 空字符串                      | ✓    | pandas 语义：'' -> NaT（None）而非报错（errors='ignore' 返回原值） |
| 含逗号字符串调度              | ✓    | 先按标量解析（"Jan 1, 2026" -> 标量 datetime，对齐 pandas），失败再回退序列路径 |
| 混合 naive/aware 序列         | ✓    | 按首元素风格推断：raise 报 ValueError，coerce 不一致者变 NaT（对齐 pandas） |

回归：251 项对齐测试 + 93 项基线测试（parity+gaps+gaps4）全部通过；behavior_probe 维持 132/133。

### 7.19 rolling / expanding / ewm 窗口对齐（2026-11 第十二轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| int 窗口 closed 语义修复      | ✓    | 原"裁首尾元素"实现与 pandas 全 off-by-one。对齐 pandas 位置边界：right `[i-w+1, i]`、left `[i-w, i-1]`、both `[i-w, i]`、neither `[i-w+1, i-1]`；center 时右移 `(w-1)//2`（偶数 w 行为与 pandas 一致） |
| rolling count min_periods 语义 | ✓    | pandas 对 count 按**窗口跨度（可用位置数）**校验 min_periods 而非非空计数，输出非空计数本身 |
| 时间偏移窗口 (feature)        | ✓    | datetime 索引 + `'2D'/'12h'/'90s'` 等偏移串；默认右闭 `(t-off, t]`，left/both/neither 全支持；center 取 `[t-off/2, t+off/2]`；min_periods 默认 1；严格正则前置校验：非法串报 `passed window {w} is not compatible with a datetimelike index`（`'12H'` 大写非法），非 datetime 索引 + 偏移串 / 负窗口报 `window must be an integer 0 or greater` |
| rolling(0) 语义              | ✓    | pandas：sum/count = 0.0，mean/std/var/min/max/median = NaN（原实现全 None，现按空窗口自然推导） |
| EWM 签名对齐 (pandas 3.1.1)   | ✓    | `(com, span, halflife, alpha, min_periods=0, adjust=True, ignore_na=False)`；报错文案逐字对齐（`Must pass one of comass, span, halflife, or alpha` 等 6 条）；comass 换算：span→(span-1)/2、halflife→1/(1-e^{ln0.5/h})-1、alpha→(1-a)/a |
| EWM mean (adjust 双模式)      | ✓    | 逐字复刻 pandas numba/cython 状态机（含 comass==1 哨兵分支 new_wt=1-old_wt、ignore_na 双模式、gap 衰减）；span 2-5 × 5 组数据 × adjust × ignore_na 全位一致 |
| EWM sum                      | ✓    | adjust=True 状态机对齐；`sum(adjust=False)` 抛 `NotImplementedError("sum is not implemented with adjust=False")`（与 pandas 3.1.1 一致） |
| EWM var/std/cov/corr          | ✓    | 统一 `_moment_values(other, bias)` 权重公式：adjust=True 逐点 β^(i-k) 权重 var=S/(W-W²/W)（bias=False）或 S/W（bias=True）；adjust=False 递归权重（新点 new_wt，旧权重每步×β，mass≠1 时归一化）；corr 内部恒用 bias=True 协方差；min_periods/NaN 位置 carry 对齐 |
| EWM API 裁剪 (对齐 3.1.1)     | ✓    | 移除 `ewm.apply`/`ewm.count`（pandas 3.1.1 AttributeError）；`aggregate(callable)` 抛 NotImplementedError（文案对齐）；`agg(list)` → DataFrame |
| expanding(0) / std ddof       | ✓    | expanding min_periods 允许 0；expanding std/var 原总体方差（÷n）改样本方差（ddof=1）对齐 pandas |
| Rust 快速路径守卫             | ✓    | rolling 6 处快速路径条件加 `isinstance(window, int) and window > 0`，偏移窗/0 窗口回落 Python |
| EWM adjust=False 方差 gap 角落 | ☐    | **已知偏差**：span=3（comass==1）+ adjust=False + ignore_na=False + 数据含 NaN 时，cython ewmcov 的 gap 状态机与权重公式存在小偏差（例：[1,2,None,4,5] 第 3 位 var 我们 3.0385 vs pandas 2.9444）。cython 源码（aggregations.pyx）所有可得版本均超 50000 字符截断线，状态机无法取回；数值拟合确认其 gap 处理非常规线性结构。测试中 skip 该角落（10 项），其余全部对齐 |

回归：589 项对齐测试（含 338 项新增窗口类）+ 93 项基线测试全部通过；behavior_probe 维持 132/133（DF.explode 为既有失败，与窗口无关）。

### 7.20 GroupBy / Resampler 方法补齐（2026-11 第十三轮）

方法表面系统性 diff（Series/DataFrame/GroupBy/Resampler/Index 类级 diff vs pandas 3.1.1）后选定本批：

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| SGB nlargest / nsmallest      | ✓    | 每组最大/最小 n 个值（降/升序）；keep first/last/all 平局语义对齐；结果索引为 (组键, 原始索引) MultiIndex；NaN 排除；非数值报 `TypeError: Cannot use method 'nlargest' with dtype {dtype}`（文案与 pandas 逐字一致）；非法 keep 报 `keep must be either "first", "last" or "all"` |
| SGB unique                    | ✓    | 每组唯一值（首次出现顺序，含 NaN），结果 index 为组键、值类型为 list（对齐 pandas） |
| SGB/DGB sample                | ✓    | n/frac/replace/random_state 全支持；**无参默认 n=1**（每组抽 1 行，对齐 pandas 3.1.1）；5 条报错文案与 pandas 逐字一致；同种子可复现、组内数量/成员语义对齐（随机抽取序列的 RNG 内部实现与 pandas 不同，测试按语义校验） |
| SGB/DGB pipe                  | ✓    | `func(self, *args, **kwargs)` 透传分组对象 |
| Resampler transform           | ✓    | 每行映射到所在桶的聚合值，结果索引为原始索引；字符串聚合（sum/mean/count/first/last/min/max）+ callable 双支持；D/h/15min/W 及 closed/label 组合对齐 pandas |
| Resampler get_group           | ✓    | 按桶标签（str 或 datetime）取原始行；缺失标签 KeyError（对齐 pandas） |
| Resampler nearest             | ✓    | 对齐桶标签取最近原始值，空桶填补（2D 间隔）；**平局取较晚者**（与 pandas libalgos.nearest 一致，D/h/W 均验证） |
| Resampler pipe                | ✓    | 透传 Resampler 对象 |
| _DtypeScalar __iter__ 代理    | ✓    | `Series.__getitem__` 对 object 值（如 unique 返回的 list）也包 _DtypeScalar，原不可迭代导致 `series_of_lists['a']` 崩；补 `__iter__` 代理到包装值，与裸标量语义一致 |
| GroupBy take                  | ☐    | **暂缓**：pandas 3.1.1 自身 `groupby.take` 有 bug（字符串索引 TypeError / int64 索引 AssertionError），无可对齐行为 |
| SGB resample                  | ☐    | 暂缓（高级用法，低频） |

回归：648 项对齐测试（含 59 项新增 GroupBy/Resampler 类）+ 93 项基线测试全部通过；behavior_probe 维持 132/133（DF.explode 为既有失败，与本批无关）。

### 7.21 Index 扩展方法补齐（2026-11 第十四轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| Index isnull / notnull        | ✓    | isna/notna 别名（pandas 提供两组名字） |
| Index diff                    | ✓    | 相邻元素差值，首位/含缺失处为 NaN；字符串索引 TypeError 自然传播（与 pandas 一致） |
| Index replace                 | ✓    | dict / 等长列表双形式；长度不匹配报 `Replacement lists must match in length. Expecting {n} got {m}`（文案逐字一致） |
| Index reindex                 | ✓    | **pandas 3.1.1 返回 (新 Index, indexer)** 元组（新 Index 由目标标签构成，indexer 指向源位置，缺失 -1）；method=pad/backfill 前驱/后继填充 |
| Index groupby                 | ✓    | 按键列表分组返回 {键: Index}（首现顺序，对齐 pandas） |
| Index get_level_values        | ✓    | 单层 Index: level 0 / 名称匹配返回自身副本；越界 `Too many levels: Index has only 1 level, not {n}`；名称不符 `Requested level ({x}) does not match index name ({name})`（文案逐字一致）；MultiIndex 沿用自身实现 |
| Index sortlevel               | ✓    | 返回 (新 Index, indexer)；**pandas 3.1.1 行为：缺失值恒排最前**（na_position 参数无效，降序时缺失仍居首，与 sort_values 不同）；MultiIndex.sortlevel(level) 支持按指定层 + 剩余层排序 |
| Index infer_objects / view / is_ | ✓ | infer_objects/view 返回新对象（与 pandas 非同一对象）；is_ 身份比较 |
| Index putmask                 | ✓    | 按布尔条件替换，返回新 Index |
| Index round                   | ✓    | 无参返回副本；str freq 报 `TypeError: 'str' object cannot be interpreted as an integer`（对齐 pandas 通用 Index 行为）；DatetimeIndex.round 保留原实现 |
| Index shift (通用)            | ✓    | pandas 3.1.1 对通用 Index 抛 `NotImplementedError: This method is only implemented for DatetimeIndex, PeriodIndex and TimedeltaIndex; Got type {cls}`（文案一致） |
| DatetimeIndex shift           | ✓    | `shift(periods, freq)` 全量实现：tick 频率（D/h/min/s/ms，含数字前缀如 `12h`/`30min`）+ **ME 月末 / YE 年末 / W-W-DOW 周末 DateOffset 偏移语义**（已至月末/年末/周末日走下一周期，否则先滚动至周期末再偏移，正负方向均对齐）；时间分量保留；无 freq 抛 NullFrequencyError `Cannot shift with no freq`（动态复用 pandas 错误类） |
| 低频底层 API                  | ☐    | 暂缓：asof/asof_locs/get_indexer_non_unique/get_slice_bound/slice_indexer/slice_locs/to_flat_index（内部/低频） |

回归：683 项对齐测试（含 35 项新增 Index 类）+ 93 项基线测试全部通过；behavior_probe 维持 132/133（DF.explode 为既有失败，与本批无关）。

### 7.22 Series.memory_usage + Series.apply 边界对齐（2026-11 第十五轮）

| 任务                          | 状态 | 说明                                                                 |
| ----------------------------- | ---- | -------------------------------------------------------------------- |
| Series memory_usage           | ✓    | `memory_usage(deep=False, index=True)`：int/float 8n 字节、bool n 字节、str/object 8n（deep 时 + Σ getsizeof）；索引部分走 `index.memory_usage(deep)`（deep 同样下传到索引） |
| Index/RangeIndex memory_usage | ✓    | 缺失值 deep 成本对齐（str dtype 按 24 字节 = NaN float、object 按 16 字节 = getsizeof(None)）；**RangeIndex 恒 132 字节**（pandas 常量，与长度无关）；空 Index 0 |
| apply 签名 + kwargs 透传      | ✓    | pandas 3.x 移除 `convert_dtype` 具名参数，**kwargs 直接透传给 func**（传 `convert_dtype=False`/`result_type="expand"` 与 pandas 同样在 func 处报 TypeError） |
| apply 缺失值参与计算          | ✓    | pandas 对 NaN 应用 func（不再跳过）：`apply(lambda x: [x, x])` 的缺失行为 `[nan, nan]`；字符串 func 对 NaN 走 `nan.round()` → nan |
| apply 字符串 func             | ✓    | 属性查找 `getattr(v, func)`；Python 数值标量无 np 标量方法（如 `round`）时回退内置等价（`float(round(x))`，NaN 直通） |
| apply 异常传播                | ✓    | func 抛异常向上传播（原实现 per-element 吞异常返回 None，与 pandas 不符） |
| apply 返回 Series → DataFrame | ✓    | func 对每元素返回 Series（或 None）时组合为 DataFrame：列取首现序并集、缺失补 NaN、保留原始 index（含动态列场景） |
| apply(type) 缺失类型          | ✓    | 缺失元素的类型是 float（pandas NaN 语义）；str 列含缺失走逐元素类型（str/float 混合），不再误走 const 快路径 |
| 访问器类缺口                  | ☐    | 暂缓：Series.list/struct/sparse 访问器（需 'list[pyarrow]' 等 arrow dtype，venv 无 pyarrow）、plot（需 rsplotlib，无则报 NotImplementedError） |

回归：705 项对齐测试（含 22 项新增 memory_usage/apply 类）+ 93 项基线测试全部通过；behavior_probe 维持 132/133（DF.explode 为既有失败，与本批无关）。

### 7.23 DataFrame.apply 结果语义 + dt 日历谓词 + str.join（2026-11-28 第十六轮）

| 任务                                    | 状态 | 说明                                                                 |
| --------------------------------------- | ---- | -------------------------------------------------------------------- |
| apply result_type="expand" 修正         | ✓    | Series 结果不再被 expand 分支劫持转置（与 pandas 默认 Series 组合一致）；list 结果与默认列值语义一致 |
| apply 默认 list 结果                    | ✓    | axis=0：每列 list → 列=列名、list=列值（长度==行数时保留原 index，否则 RangeIndex(len)）；长度不一 → Series（list 作元素，index=列名）；axis=1：list → Series of lists（长度==列数也不展开） |
| apply axis=1 + expand                   | ✓    | 行方向 list 结果展开为列 0..n-1（index 保留原始行索引）              |
| apply func 返回 DataFrame               | ✓    | axis=0（expand 与否）/ axis=1+expand → `ValueError: If using all scalar values, you must pass an index`；axis=1 默认 → Series of DataFrames（object 元素，与 pandas 一致） |
| apply _DtypeScalar 解包                 | ✓    | 行 Series getitem 的值带 `_DtypeScalar` 包装，list/expand/broadcast 路径构造结果前统一解包原始值（否则构造器字符串化，a1 expand 数值列变 '1.0'） |
| DataFrame getitem int/list 列名         | ✓    | `df[0]`：int 键命中列名 → 列 Series（pandas 标签语义）；未命中保持行 dict 惯用法；`df[[0,1]]`：支持全部为已存在列名的非 str 列名列表 |
| dt 日历谓词 + freq                      | ✓    | is_month_start/is_month_end/is_quarter_start/is_quarter_end/is_year_start/is_year_end（bool Series）+ daysinmonth 别名（pandas 已弃用但仍存在）+ freq 属性（无频率索引 → None） |
| str.join                                | ✓    | list 元素连接其成员、普通字符串按字符连接、None → None、list 含非 str 元素 → NaN（对齐 pandas） |
| 已知偏差：int 列标签                    | ☐    | apply a1 expand 的列标签 0,1 在我们侧存为 str "0","1"（Rust 核心列键仅支持 str，端到端对齐需 Rust 层改动） |
| 已知偏差：全 Series 列字符串化          | ☐    | 元素全为 Series 的 list 列经 DataFrame 构造器被 str(repr) 化（既有构造器 dtype 推断限制，pandas 保留 Series 对象） |

回归：722 项对齐测试（含 17 项新增 apply/dt/str 类）+ 93 项基线测试全部通过；behavior_probe 维持 132/133（DF.explode 为既有失败，与本批无关）。

### 7.24 Resampler 统计/apply/agg 补齐 + dt.round 平局 + str 计数与 NA 语义（2026-11-28 第十七轮）

| 任务                              | 状态 | 说明                                                                 |
| --------------------------------- | ---- | -------------------------------------------------------------------- |
| resample std/var 样本 ddof        | ✓    | `_agg_bucket.std` 与 `var` 由总体（ddof=0）改样本（ddof=1）对齐 pandas；`std` 强制走 Python 回退（Rust resample 无 std 分支，tick 频率下原恒 None） |
| _apply_bucket 保留 None 桶        | ✓    | 结果为 None 的桶不再剔除（pandas 保留为 NaN：sem 单值桶 → NaN）；空桶填 `empty_default`（nunique → 0）；墙钟/tick 频率补齐完整桶区间 |
| resample.apply Series 传参        | ✓    | pandas 语义：func 收到桶内**完整组 Series**（含缺失行 + 原始时间索引），原实现传去 NA 裸 list 导致 `x.sum()` 类调用全崩（`没有非空桶`） |
| resample.transform callable       | ✓    | 同上：callable 路径改传完整组 Series（字符串名走 _aggregate 不变） |
| resample.agg list/callable        | ✓    | `agg(["sum","min"])` → 每函数一列 DataFrame；`agg(callable)` → apply 语义 Series（原 list/dict 报 `unsupported aggfunc`） |
| _DataFrameResampler 补齐          | ✓    | 新增 `size`（每桶行数含缺失，返回 Series）/ `nunique` / `var` / `sem` / `quantile(q)`；`agg(dict)` 每列指定聚合函数（输出列=键，按原列序） |
| dt.round 平局银行家舍入           | ✓    | 恰在 freq 中点时按 floor 周期序号舍入（偶 → floor，奇 → ceil），与 pandas D/h/min 三组平局实测一致；原实现平局恒取 floor |
| day_name/month_name 方法化        | ✓    | pandas 3.1.1 中为**方法**（`s.dt.day_name()`）；由属性改方法，同步更新库内唯一测试引用 |
| to_period 截断 + Period 表示      | ✓    | to_period 按 freq 截断到周期起点（D→午夜/h→整点/M→月初/Y→年初/W→周日起）；`Period.__repr__` 对齐 `Period('value', 'freq')` 格式；`__str__` 按 freq 格式化（D→`YYYY-MM-DD`、M→`YYYY-MM`、Y→年份等） |
| str.count/find 整数 dtype         | ✓    | `_wrap` 新增全 int 路径不再强制 `dtype="str"`（原实现把 `2`/`-1` 字符串化为 `'2'`/`'-1'`） |
| str 布尔方法 NA → False           | ✓    | startswith/endswith/contains/isdigit/isalpha/isalnum/isspace 对缺失元素返回 False（pandas 3.x 语义，原为 None）；contains 保留 `na` 参数显式覆盖 |
| str.cat na_rep                    | ✓    | 新增 `na_rep` 参数（None → 跳过缺失，指定时以该值代替，对齐 pandas） |
| 已知偏差：dt 方法返回 str         | ☐    | floor/ceil/round/normalize/date 的 Series 元素被构造器字符串化（如 `'2026-01-01'`，pandas 为 datetime64）——值正确、类型受限（Rust 核心 dtype 体系无 datetime 存储，端到端需 Rust 层改动） |
| 已知偏差：quantile(list)          | ☐    | pandas 返回 (bucket, q) MultiIndex Series，我方 quantile 仅支持标量 q（list 路径结果不正确） |

回归：744 项对齐测试（含 22 项新增 Resampler/dt/str 类）+ 93 项基线测试全部通过（test_resampler_stats 的 apply 长度断言由 5 改 6，对齐 pandas 完整组语义，已实证）；behavior_probe 维持 132/133（DF.explode 为既有失败，与本批无关）。

### 7.25 str.replace/extract/get_dummies + dt.as_unit/timetz + int 列名 getitem（2026-11-28 第十八轮）

| 任务                              | 状态 | 说明                                                                 |
| --------------------------------- | ---- | -------------------------------------------------------------------- |
| str.replace 完整参数              | ✓    | 补 `n`/`case`/`flags`/`regex` 参数（原签名仅 pat/repl，传参即 TypeError）：`n=0` → 零替换、`n<0`/None → 全量；regex 路径默认大小写不敏感（pandas 语义）；`case=False` 字面量走转义 regex；Rust 快路径仅保留字面量+全量+敏感场景 |
| str.extract DataFrame 形态        | ✓    | 原返回裸 list；改恒返回 DataFrame（pandas 3.1.1 中 `expand` 参数不再改变形态，恒 DataFrame）；列名=命名单组用组名/否则 0 起序号；无捕获组报 `ValueError: pattern contains no capture groups`（文案对齐） |
| str.get_dummies 空串/NA           | ✓    | 空串 part 不成列（`"  pad  ".split(" ")` 产生 `''` 被过滤）；NA 行全 0 且不产生列（对齐 pandas） |
| dt.as_unit                        | ✓    | pandas 3.x 新增：仅支持 `s/ms/us/ns`（其他单位报 `ValueError: Supported units are 's', 'ms', 'us', 'ns'`，连大写 'S' 都拒绝）；按单位截断（ms 补微秒截断分支）；存储为 str（值对齐、dtype 受限，见 7.24 已知偏差） |
| dt.timetz                         | ✓    | pandas 3.x 新增：naive 序列等价 `.time`（tz-aware 附 tzinfo 的形态受存储限制，naive 语义已对齐） |
| DataFrame int 列名 getitem        | ✓    | 列名内部按 str 存储而 `.columns` 显示 int：`df[0]`/`df[[0,1]]` 补 `str(key)` 匹配 → 命中列名走列路径（单列 Series / 多列 DataFrame），未命中保持行 dict 惯用法（既有测试不受影响） |
| 已知偏差：as_unit/floor repr      | ☐    | str 存储下午夜时间字符串化为 `'2026-01-01'`（丢零时间部分），pandas 为 `datetime64` 显示 `'2026-01-01T00:00:00'`——值语义一致，仅 repr/类型差异（同 7.24 架构限制） |

回归：758 项对齐测试（含 14 项新增 str/dt/getitem 类）+ 93 项基线测试全部通过；behavior_probe 维持 132/133（DF.explode 为既有失败，与本批无关）。

---

### 7.26 Resampler/GroupBy 表面属性 + 网格方法 pandas 3.x 语义重写（2026-11-28 第十九轮）

| 任务                              | 状态 | 说明                                                                 |
| --------------------------------- | ---- | -------------------------------------------------------------------- |
| Resampler 表面属性                | ✓    | SRR/DFR 补 `ax`（原始索引 DatetimeIndex）/`binner`/`groups`/`indices`/`ndim`/`ngroups`（pandas 3.x 表面）；DFR 经首列 SRR 委托 |
| binner 边界列表                   | ✓    | 实证钉死：pandas binner = **bins+1 个桶边界**——left-closed (D 等) = 标签 + 尾边界；right-closed (W/ME/YE) = 首桶左边界 + 标签（W probe：[12-28, 01-04, 01-11]）；`_step_bucket` 加 backward 参数支持回退 |
| 网格方法 pandas 3.x 语义重写      | ✓    | asfreq/ffill/bfill/pad/interpolate/nearest 由"桶首行/桶内填充"改为**严格时间匹配**（bisect 原始时间戳）：asfreq = 桶起点精确行（缺失保留不填）；ffill/bfill = 精确行取自身值否则之前最后/之后第一观测；`limit` = 网格标签步数（bisect 距离，W 实证推翻"桶标签位置"假设），limit≤0 抛 `ValueError: Limit must be greater than 0` |
| interpolate 4 步流程              | ✓    | 对齐 pandas resample.py:1009-1054 源码：asfreq 网格 + 非网格原始行 concat 回插 + **按时间排序后**位置线性插值 + 取回网格行（append 序插值 valid 索引错位是首跑冒烟实证 bug）；尾端缺失按最后有效值**常数填充**（pandas forward 语义，probe 实证非斜率外推：[1,2,None,None,None]→[1,2,2,2,2]），首端不填 |
| prod 空桶语义                     | ✓    | 空桶 = 1.0（乘法单位元）、全缺失桶 = NaN——两者需区分，`_apply_bucket` 无法表达，改自定义实现 |
| DataFrameResampler apply/transform | ✓   | apply：每桶子 DF（含空桶；空桶列传原列 dtype 避免 object 推断崩 `mean`）→ 全标量→Series，否则按列名并集组合 DataFrame（pandas 语义，与 DF.apply 列向语义不同）；transform：str→逐列 `_aggregate` 广播；callable→标量广播全列/DF 取行 0/**Series（索引=列名）解释为一行广播全组**（probe 实证），无法对齐抛 KeyError；空桶无行（输出仅原始行） |
| DataFrameResampler 其余           | ✓    | `aggregate` 别名、`pipe`、`prod`、网格方法委托首列 SRR、`__getattr__` 列访问→单列 Resampler（`self.__dict__.get` 防递归） |
| SeriesGroupBy 表面                | ✓    | `ngroups`/`ndim=1`/`dtype`（按组 Series，键排序）/`is_monotonic_increasing`/`is_monotonic_decreasing`（按组 bool Series，单元素组 True，None 值 False） |
| DataFrameGroupBy 表面             | ✓    | `ngroups`/`ndim=2`/`__getattr__` 列访问→SeriesGroupBy |
| 基线测试更新                      | ✓    | `test_api_gaps4.py::test_resampler_fill_interpolate` 旧"桶内填充 4 行"断言更新为网格语义 1 行 `[1.0]`（pandas 实证：D resample 同日 4 行 = 1 桶） |
| 已知偏差：ohlc 需 MultiIndex      | ☐    | pandas resample.ohlc 返回 open/high/low/close 多级列，需 MultiIndex 支持（架构限制，记录未修） |
| 已知偏差：dfr.a 类型名            | ☐    | 我方列访问返回 SeriesResampler vs pandas SeriesGroupBy（行为对齐、类型名差异）；GroupBy.take（pandas 自身 bug）、GroupBy.resample（组内 resample）、hist/plot（需 rsplotlib）暂缓 |

回归：788 项对齐测试（含 30 项新增 Resampler/GroupBy 表面类）+ 93 项基线测试全部通过；behavior_probe 维持 132/133（DF.explode 为既有失败，与本批无关）。

---

### 7.27 Series/DataFrame 签名对齐 + 行为修正（2026-11-28 第二十轮）

**Series ~35 方法签名对齐（pandas 3.1.1 参数名/默认值/顺序，Python 层保持薄）**：
- isin / explode / repeat（+axis 运行时守卫）/ map / replace / drop_duplicates / dropna（how=None 默认 any，+ignore_index）
- reindex（fill_value=None）/ reindex_like（+limit/tolerance）/ sort_index（+ignore_index）/ clip / where / mask
- align / rename_axis（axis=0）/ swaplevel / take / any / all / idxmax / idxmin（axis=0）
- ffill / bfill（全参 + inplace 返回 Self）/ interpolate / agg / apply / shift（fill_value）
- pct_change（fill_method=None）/ cumsum / cumprod / cummax / cummin（axis=0）/ rolling / expanding / ewm（ignore_na=False）
- sum / mean / min / max / std / var / sem / prod / argsort / **fillna（method/downcast 已移除，传入抛 TypeError）**
- set_axis / memory_usage（index, deep 参数顺序）/ rank（+axis，numeric_only 默认 False）/ nlargest / nsmallest / value_counts / diff

**DataFrame ~35 方法签名对齐**：
- where / mask（other 默认 nan，+inplace/axis/level）/ **fillna（method/downcast 已移除）** / interpolate
- ffill / bfill（全参，inplace 返回 Self）/ quantile（全参）/ set_index / reset_index（+allow_duplicates/names）
- to_dict（+index 参数，仅 split/tight 合法）/ insert（+allow_duplicates）/ `__dir__` 暴露列名
- dropna（how=None 默认 any，+ignore_index）/ drop_duplicates（+ignore_index）/ nunique（axis, dropna，axis=1 行级）
- melt（var_name=None）/ pivot（columns, index, values 顺序）/ reindex_like / transpose / count（+numeric_only）
- any/all（+bool_only）/ cum*（+numeric_only）/ corr（+numeric_only）/ cov（min_periods=None）/ sem（+ddof/numeric_only）
- 统计方法 axis 默认统一 0 / clip（axis=None，+inplace 返回 Self）/ prod（+min_count）/ round（*args, **kwargs）
- pct_change（全参）/ from_records（+exclude）/ convert_dtypes（+dtype_backend）/ apply（+by_row）
- eval / query（+local_dict/global_dict）/ sort_index（+ignore_index）/ shift（fill_value）
- nlargest/nsmallest（n 必需，去默认 5）/ info（+buf/max_cols）

**行为修正（逐项对照 pandas 3.1.1 实证）**：
- fillna method/downcast：Series/DF 两级彻底移除，传入抛 TypeError（同 pandas 3.1.1）
- inplace 返回面：fillna/ffill/bfill/clip 返回 Self，dropna/drop_duplicates/sort_values/set_index 返回 None
- Series.explode：展开行重复原索引，ignore_index 生效；DF.explode：还原被字符串化的 list 列 + 索引重复（probe 132/133 → 133/133）
- DF.eval：重写为逐行表达式计算（返回 Series name=None，None→nan），赋值表达式 `c = a + b`（inplace=True 原地修改返回 None，否则返回新 DF）
- DF.query：Python 回退 None→nan 归一，对齐 pandas NaN 比较语义
- DF.info：排版全面对齐 pandas 3.1.1（gross 列宽 = max(表头, 表体)、双空格分隔、`{n:3.1f} bytes` 内存行、
  Index/RangeIndex 摘要行含 "first to last"），max_cols 实现 pandas non-verbose 视图切换语义（是阈值而非截断）
- DF.memory_usage：Index 项前置（pandas 顺序）；默认 RangeIndex 内存恒 132，显式索引 8*n
- 排查修复：旧 Series.memory_usage property 注释残留，@property 悬空挂到新方法导致 `s.memory_usage` 返回 int
- 签名 diff 从 ~80 降至 37（剩余为哨兵默认 `<no_default>` 或行为等价的故意宽松）

**已知架构性差异（记录不修）**：
- 列标签统一 str（Rust 层列名仅 str）：transpose/pivot 列标签 pandas 为 int、我方为 str；int 列名经 getitem str(key) 匹配
- 空 list 列推断 object dtype，pandas 推断 float64（构造器推断语义）
- sort_index(key=) 按单标签调用 key，pandas 传完整 Index（测试用双语义兼容 key）
- query(local_dict=) 支持额外变量（故意扩展，pandas 不识别 local_dict 内变量）

**回归**：parity 839 passed + 10 skipped（EWM 已知偏差角落）/ 基线 93 passed / probe 133/133 全绿（DF.explode 缺口关闭）

---

### 7.28 签名收尾 + 行为修正（2026-11-28 第二十一轮）

**关键根因修复**：
- `_DtypeScalar` 缺 reflected/floordiv/mod/pow dunder → **DF 算术全 None 根因**（`int / _DtypeScalar` TypeError 被 `_apply_op` 的 except 吞成 None）
- S.sample Rust 路径 `Series.__new__` 缺 `_cached_index_ref = None` 初始化 → `.index` AttributeError

**行为修正（逐项对照 pandas 3.1.1 实证）**：
- DF.isetitem 重写为**列语义**（pandas doc: "Set the given value in the column with position `loc`"）：loc 为 int 位置、value 为与行数等长 list/tuple/Series 或标量广播；`index=`/`value=` 关键字抛 TypeError（loc/value 位置独占）
- rank `na_option='top'` 语义修正（NA 取秩 1 且有效秩 +1；'bottom' NA 取 n+1 有效秩不变）
- S.reset_index 列名语义修正（index 列恒名 "index"，`name` 作用于数据列，pandas 列序 [index, 原名]）
- S.tz_localize/tz_convert `hasattr(v, "replace")` → `hasattr(v, "tzinfo")`（本库 datetime 为字符串存储，str.replace 误匹配致崩溃）
- S.dropna body `kwargs.pop("thresh")` NameError 修复（thresh 参数 pandas 3.x 已移除，body 改本地兼容变量）
- S.groupby/DF.groupby body 补 `axis = 0` 本地兼容变量（签名删 axis 后内部构造器仍需要）
- DF.query 恢复 level/inplace 参数（pandas 3.x 实有，曾误删）
- S.kurt/median/skew/DF.kurt 未知 kwarg 守卫（pandas 实现层对 `bias=` 等抛 TypeError，签名保留 **kwargs）

**~45 项签名对齐（pandas 3.1.1 参数名/默认值/顺序/kw-only 标记）**：
- 比较运算：S.eq/ne/lt/gt/le/ge → `(other, level=None, fill_value=None, axis=0)` + fill_value 透传；DF 比较运算 → `(other, axis="columns", level=None)`（pandas DF 版无 fill_value，曾误加已回退）
- 算术别名 divide/rdiv/multiply/rmul/subtract/rsub：axis 默认 0 → "columns"
- fillna(S/DF)：value 改必需 + 全参 kw-only；groupby(S/DF)：axis 移除 + **observed 默认 True（pandas 3.x 变更）**；rename：mapper 移除；S.dropna：全参 kw-only；S.argsort：ascending 移除（pandas 恒升序）
- **filter 重写为 pandas 3.x 语义**（arg/like/regex/axis/items/cond/na）：S 按索引标签过滤（axis=1 按 name），DF 默认 axis=1 按列名，arg 字符串按子串匹配
- IO 族重签：to_csv（path_or_buf + 全参 + errors 位置对齐）/ to_excel（excel_writer + 全参 + engine_kwargs/autofilter）/ to_hdf（path_or_buf + key 必需 + 全参）/ to_pickle（compression/protocol/storage_options）/ to_sql（schema/index_label/chunksize/dtype/method）/ to_parquet（path=None + engine/index/partition_cols）/ to_orc（engine/index/engine_kwargs）/ to_stata（version=114 + 全参）/ to_xml（na_rep/attr_cols/... 全参）/ to_json（mode/storage_options）/ to_latex（S/DF 完整签名 + body 本地兼容变量）/ to_markdown（header 移除 + storage_options）/ **to_string（完整 pandas 签名 + buf/na_rep 生效）** / to_html（col_space/bold_rows/escape/notebook/render_links/encoding）/ boxplot（fontsize/rot/grid/figsize/layout/return_type/backend）
- 其他：pivot（columns 必需 + kw-only）/ join（+suffixes）/ to_numpy（S **kwargs / DF 去多余 **kwargs）/ sample（axis 默认 None）/ tz_convert、tz_localize（axis/level/copy/ambiguous/nonexistent）/ to_period、to_timestamp（+copy）/ transpose（*args/**kwargs）/ S.to_excel（+`*` 标记）

**签名 diff 收敛**：S strict 70→54、loose 51→32；DF strict 82→66、loose 62→42。剩余差异全部归类为**噪声类（记录不修）**：
- kw-only `*` 标记差异（all/any/sum/.../align/reindex/... 约 30 方法，行为等价）
- sentinel 默认值 `<no_default>`（copy/inplace/name/value/other/lsuffix/rsuffix/na_value/thresh/how/verify_integrity/mapper/... 行为等价）
- 故意宽松项：S.to_latex 保留 index_label、to_xml/to_markdown/pivot_table 保留 **kwargs、to_feather 显式 compression、DF.to_json date_format='iso'/index=True（与 pandas None 行为等价）、S.to_json date_format='epoch'（pandas None 对非 table orient 等价）

**旧测试更新**：test_isetitem（旧行语义 → pandas 3.x 列语义）；test_api_gaps 2× `g.observed is False` → `is True`（pandas 3.x groupby observed 默认变更）

**回归**：parity **864 passed + 10 skipped**（新增 TestPandas31Round21 共 22 测试 + 3 旧测试更新）/ 基线 93 passed / probe 133/133 全绿

---

## 统计汇总

| 类别                     | 已完成 ✓ | 待开发 ☐ | 完成率  |
| ------------------------ | -------- | -------- | ------- |
| 薄 Python 层 + 参数完整  | ~60      | ~2       | 97%     |
| Python 循环优化          | ~146     | ~3       | 98%     |
| Rust 层高性能 + 内存安全 | ~34      | ~9       | 79%     |
| 分目录组织               | ~11      | ~0       | 100%    |
| 扩展功能                 | ~20      | ~0       | 100%    |
| 测试与验证               | ~8       | ~2       | 80%     |
| pandas 3.1.1 对齐        | ~225     | ~7       | 97%     |
| **总计**                 | **~431** | **~27**  | **95%** |

---

## 优先级排序

### P0 — 立即执行

1. Python 循环优化（ffill/bfill/interpolate/prod/dot/round 等）
2. Rust 层并行聚合（rayon + 释放 GIL）
3. GroupBy 方法补全（std/var/median/apply/transform/filter/size）

### P1 — 短期规划

4. Series/DataFrame 反向运算符补全
5. 比较运算命名方法补全
6. Index 扩展方法补全
7. StringAccessor / DatetimeAccessor 下沉 Rust

### P2 — 中期规划

8. Rust 层合并/透视/重塑下沉
9. 分目录组织重构
10. 扩展功能（profile/normalize/detect_outliers）

### P3 — 长期规划

11. 惰性求值 / LazyFrame
12. Arrow 零拷贝互操作
13. 流式处理（分块读取/管道）
14. 更多 IO 格式（ORC/HDF5/XML）
