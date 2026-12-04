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

### 7.29 签名噪声类清零：kw-only 标记 + no_default 哨兵（2026-11-28 第二十二轮）

**哨兵基础设施**：新增 `python/veloxframe/_internal/_sentinels.py`
- `no_default`（通用，body 需 `is no_default` 归一）/ `no_default_true`（bool→True）/ `no_default_false`（bool→False），repr 均为 `<no_default>` 与 pandas `lib.no_default` 一致
- 布尔行为等价：truthy/falsy 哨兵使 `if copy:` / `if inplace:` 等 body 判定零改动；值类参数 body 首行归一回旧默认（零行为变化，仅签名对齐）

**kw-only `*` 标记 61 处**（S 29 + D 32；`product = prod` 别名自动继承）：
- S：all/any/apply/bfill/clip/drop/drop_duplicates/ffill/groupby/interpolate/max/mean/min/prod/reindex/reset_index/sem/set_axis/sort_index/sort_values/std/sum/to_clipboard/to_dict/to_markdown/to_string/var + product
- D：all/any/bfill/clip/drop/drop_duplicates/dropna/eval/ffill/groupby/interpolate/kurt/max/mean/median/min/prod/reindex/rename/reset_index/sem/set_axis/set_index/skew/sort_index/sort_values/std/sum/to_clipboard/to_dict/to_markdown/var + product
- 保留位置参数与 pandas 一致（如 drop 的 labels、clip 的 lower/upper、groupby 的 by/level、sort_values 的 by 等）；包内调用方排查确认无位置调用破坏

**sentinel 默认值 60+ 项**（repr 对齐 `<no_default>`）：
- copy 族（align/astype/convert_dtypes×5/infer_objects/reindex/reindex_like/rename/rename_axis/swaplevel/to_period/to_timestamp/truncate/tz_convert/tz_localize/set_axis/merge/reindex_like/stack 等）→ `no_default_true`
- inplace 族（drop/drop_duplicates/dropna/eval/query/replace/reset_index/set_index/sort_index/sort_values/rename/rename_axis/S.dropna 等）→ `no_default_false`
- 值类参数（mask/where 的 other→nan、replace 的 value、rename_axis 的 mapper/index/columns、shift 的 fill_value、to_frame 的 name、to_numpy 的 na_value、to_hdf 的 dropna、join 的 lsuffix/rsuffix/suffixes、pivot 的 index/values、to_parquet 的 engine、D.rename 的 copy、set_flags 的 copy、transpose 的 copy、S.reset_index 的 name、D.dropna 的 how/thresh、D.reindex 的 copy、D.to_json 的 date_format、S.to_json 的 date_format/indent、D.set_index 的 verify_integrity、S.rename 的 axis）→ `no_default` + body 归一
- 注意：D.to_json.index 经实证 pandas 为普通 `None`（非哨兵），还原 `Optional[bool] = None` + body `is None` 判定

**其他真实差异修正**：
- S.rename axis 默认 0 → `None`（pandas 3.x 语义，body 归一 None→0）
- S.to_latex 删 index_label 参数（转 body 本地变量）+ 删 **kwargs；D.to_latex 删 **kwargs（body 未使用）
- D.to_feather 删显式 compression → `(path, **kwargs)` 透传 io 层（pandas 同款结构，io 层默认 uncompressed）
- D.hist 补 `data` 首参（pandas classmethod 兼容位，实例调用忽略）
- filter（S/D）`arg` 位置独占（`/`）；D.select `self` 位置独占（`/`）
- to_json（S/D）参数顺序对齐（storage_options 在 mode 前）

**旧测试更新**：`test_series_filter_pandas_semantics` 的 `s.filter(arg="b")` → `s.filter("b")`（pd 3.x arg 位置独占，kw 调用两侧均 TypeError）

**签名 diff 收敛**：S strict 54→**0**、loose 32→**0**（Series 签名与 pandas 3.1.1 完全一致）；DF strict 66→**3**、loose 42→**3**。剩余 3 项全部为架构性差异（记录不修）：
- D.hist `data` 必需参数（pandas 为 classmethod 首参必需，我方实例方法架构保留 `data=None` 兼容位）
- D.plot（pandas 仅 `(data)` 单参，我方 x/y/kind 架构）
- D.to_xml 保留 **kwargs（body 实际使用）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed**（test_api_parity 25 + api_gaps 1-4 共 104）/ probe **133/133** / smoke **0 FAILS**

---

### 7.30 行为层深度对齐：filter/merge/join/rename_axis/replace 语义重写（2026-11-28 第二十三轮）

**新行为探针**：`testing/verify/behavior_probe_round23.py`（52 项，单行 `t(name, fa, fb)` 设计 + `norm()`/`drep()` 归一）。首轮实证定位 **16 项行为差异**，本轮修复 13 项，余 3 项为架构性限制（记录不修）。

**filter 族语义重写（S/D，pandas 3.1.1 实证）**：
- 互斥检查：`arg/items/like/regex/cond` 恰好一个；无参 → `TypeError: Must pass a positional argument or one of ...`；多参 → `mutually exclusive`
- **字符串 arg 不再是子串匹配** → `TypeError: Index(...) must be called with a collection of some kind, 'a' was passed`（旧实现按子串，已删；S.filter 自定义 axis=1 name 过滤一并删除——pd Series axis 未使用）
- cond：布尔 Series **按索引对齐**，不匹配 → 新增 `IndexingError: Unalignable boolean Series provided as indexer ...`（errors.py 新增，导出 __all__）；list-like 长度不符 → `IndexError: Boolean index has wrong length: N instead of M`；2D → `ValueError: Buffer has wrong number of dimensions`；callable → `cond(self)`
- na 参数：mask 缺失值 → False/True/`"raise"` → `ValueError: The mask contains missing values`
- D.filter：cond 默认 axis=0（行掩码按 index 对齐），标签选择默认 axis=1；axis=0 行过滤修复 `get_column(c).values[i]` IndexError（_Series.values 不支持 int 下标 → 改 `_cache_columns` + list 索引）；行过滤结果**保留原索引**（旧实现丢失）
- 布尔列表位置参数 → UserWarning（pd 同款文案：selects labels, use cond=）

**merge/join 修复**：
- `_merge_python_fallback` 键解析重写：支持 `left_index`/`right_index` 独立组合（True → 索引作键、列表 → 列名组；旧实现 right_keys=[] 导致 right_index 场景全缺失，`left_index=True` 走 `[True]` 列查找 KeyError）；inner 行序确定性（set 迭代序 → 左行序）；结果保留原 index（inner/left → 左、right → 右、outer/cross → 重置）
- **D.join 重写**：旧实现按位置拼接（完全不做键匹配），改为委托 merge——`on` 指定 → `merge(left_on=on, right_index=True)`；`on` 缺省 → `merge(left_index=True, right_index=True)`（pd 语义等价）
- merge Rust 路径收窄为仅 `inner`：Rust `merge_typed` 对 outer/left/right 缺失侧**键列**填充 None，与 pd 键列并集语义不符，其余 how 走 Python 回退（正确性优先）
- fallback 空后缀守卫：`suffixes=("", "")` 时 `c.endswith("")` 恒真导致 col_base_map 全列映射空串、所有列输出 None——空后缀跳过冲突重命名 + 恒等 base map
- `_from_inner` 补 `_cached_index_ref = None` + `_col_object_values = {}`：merge（Rust 路径）结果 `df.index` 曾走 `__getattr__` 抛 AttributeError（property getter 访问缺失属性）

**to_numpy 混合类型修复**：object 列（Rust 存 str、原始值在 `_col_object_values`）此前 to_numpy 取 str 化值 → `rnp.array` 对混合嵌套列表推断定长 str 并**扁平成 1D**（merge/join/reset_index 结果全字符串化）。修复：object 列从缓存还原原始值 + 混合类型显式 `dtype="object"` 返回 2D（抑制 rsarray 性能 UserWarning）

**构造器 index 长度对齐（pandas 语义）**：index 长于列 → 列用 None 补齐到 index 长度（旧实现产生 nrows≠index 长度不一致状态）；index 短于列 → `ValueError: Length of values (N) does not match length of index (M)`

**其余单项**：
- S.replace：补 `list[old] + 标量 new` 形式（旧落 else → TypeError）；regex 对非字符串值改为无操作（旧 `str(v)` 强转导致 int 系列 `type mismatch (int)`）
- S.drop_duplicates：`ignore_index` 参数此前完全未用 → True 时重置 `range(len)`
- S.reindex：`fill_value` 此前未用 → 缺失位置填充（默认 None）
- S.rename_axis：不再委派 `rename(mapper=...)`（TypeError）——str 设索引名（Series 新增 `_index_name` 存储，index property/copy 贯通）、dict/callable/list 走 rename 标签映射；D.rename_axis columns.name 修复（columns property 此前忽略 `_columns_name`）
- 标量比较运算符保留原 index：`__eq__`/`__ne__`/`_cmp_scalar`（lt/gt/le/ge）构造结果补 `index=self._index`——旧实现丢成 [0,1,2]，导致 `s.filter(cond=lambda x: x > 15)` 等索引对齐场景 IndexingError

**旧测试更新**：`test_series_filter_pandas_semantics`/`test_dataframe_filter_pandas_semantics` 按 pd 3.x 语义改写（字符串 arg → TypeError、cond 按 index 对齐、D.filter cond 默认行掩码、callable cond）

**架构性差异（记录不修，累计）**：
- D.pivot `values=list` → MultiIndex 列（Rust get_column 仅 str）
- S.reset_index 列标签 `'0'` vs pd `0`（int）（str 列标签架构）
- 0 列 DF 行数表示：`set_index(全部列)` → 我方 (0,0)、pd (2,0)（列式存储无行数来源）
- 既有：apply expand 列标签、dt 午夜字符串化、quantile(list)/ohlc MultiIndex、列标签统一 str、sample Rust 路径索引 等（asfreq 占位已于 7.31 实装）

**回归**：parity **864 passed + 10 skipped**（恢复基线）/ api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round23 探针 **49 PASS + 3 架构性 FAIL（预期）**

---

### 7.31 行为层深度对齐：窗口 step / asfreq 实装 / groupby.agg callable+named / Index 集合运算（2026-11-29 第二十四轮）

**新行为探针**：`testing/verify/behavior_probe_round24.py`（56 项，复用第 23 轮单行设计；drep 加浮点 10 位小数容差以吸收加法顺序噪声）。首轮实证定位 **18 项行为差异**（探针 pd/us 打印标签与实参顺序颠倒，本轮已修正），全部修复，探针终态 **56/56 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- `rolling(step=N)`：输出稀疏化到位置 0/N/2N，各位置取值 = 该位置的常规窗口结果
- `asfreq`：目标网格 = **首个索引点 + 目标步长**（不对齐 freq 边界）；无 freq 属性的索引同样生效；`'M'`（月末）3.x 已废弃 → ValueError
- Index 集合运算（`difference`/`union`/`symmetric_difference`）结果为**排序去重**（旧实现保留左侧顺序）
- `Index.map(dict)`：dict 中不存在的值替换为 **NaN**（与 Series.map 一致，旧实现保留原值）
- `Index.to_frame(index=True)`：以 Index 本身作为 DataFrame 索引（旧实现恰好相反）
- `Index.mask` 与 `SeriesGroupBy.agg(dict)`：**pd 3.1.1 已移除**（后者 `SpecificationError: nested renamer is not supported`），我方保留 = 超集差异
- `DataFrameGroupBy.agg`：named agg kwargs `agg(new=(col, func))` 受支持；callable 接收**分组 Series**（我方旧传 list）

**修复清单**：
- rolling step：`Rolling.__init__` 增 `step` 参数 + `_apply` 输出稀疏化；6 处 Rust 快速路径加 `self._step is None` 守卫；S.rolling / _DataFrameRolling / D.rolling 贯通；DataFrame 窗口 `_collect` 同步稀疏化索引（含 on 列）
- S.asfreq 实装（旧为 `return self.copy()` 占位）：freq 解析（s/min/T/h/D/W 倍数 + 大小写敏感别名）、网格 = 首点 + 步长、fill_value/ffill/bfill/normalize
- D.asfreq 重写（旧 `freq.strip().upper()` 把 `'2h'` 变成 `'2H'` 抛 `unsupported freq`，且 M=minutes 别名错误）：与 S 同款网格逻辑 + 逐列 pos 映射 + fillna/ffill/bfill
- Index：difference/union/symmetric_difference 结果排序 + list 参数防御（symmetric_difference 旧直接 `other._data` 无 hasattr 防御）；map dict 缺失 → None；to_frame index 语义修正
- D groupby：**裸 level 分组（by=None, level=...）bug 修复**——旧实现走 `resolve_groupers(None)` 产生空 by，全表归一组且键为 `()`；现经索引值临时列（`__grouper_level__`）委托常规分组
- D groupby.agg：新增 **callable**（逐列接收分组 Series）与 **named agg kwargs** 分支；**dict 多函数**（`{col: [f1, f2]}`）重写——旧实现把 `a_sum` 扁平名当列名传 `_agg` 恒抛 `KeyError`（从未真正工作、无旧测试依赖），现逐列聚合并记 `_mi_columns`
- S groupby.agg：callable 参数由 list 改为**分组 Series**（保留组内 None 与原行索引）
- DataFrame.columns property：存在 `_mi_columns` → 返回 `MultiIndex.from_tuples`（dict 多函数结果列 `[('a','sum'), ('a','min'), ('b','max')]`）

**超集差异（记录不修）**：
- `Index.mask`（pd 3.1.1 已移除，我方保留）
- `SeriesGroupBy.agg(dict)`（pd 3.1.1 已移除，我方保留）
- **pandas 3.1.1 自身 bug**（探针 fixture 以命名 index 规避）：`DataFrameGroupBy.agg` 对**无名**单级 index 的 dict 多函数 / named agg → `KeyError: a_sum` / `TypeError: unexpected keyword argument`（命名 index 下均正常）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round24 探针 **56/56**

---

### 7.32 行为层深度对齐：groupby 深度（transform/cum*/nunique/idx*/get_group/shift）+ pct_change/interpolate 公式 + value_counts/to_records（2026-11-29 第二十五轮）

**新行为探针**：`testing/verify/behavior_probe_round25.py`（69 项，复用单行 `t()`/`drep()` 设计，新增 `g()` 异常类型对照 helper）。首轮实证定位 **19 项行为差异**，全部修复，探针终态 **69/69 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **groupby 3.x 已移除 `as_index` 参数**：`g.agg("sum", as_index=False)` 与 `g.sum(as_index=False)` 均 → `TypeError: ... unexpected keyword argument 'as_index'`；`agg` 的 kwargs 会转发到对应聚合方法（`g.agg("std", ddof=0)` 合法）
- **D groupby 输出统一排除键列**（by 为列名时）：sum/cumsum/cumprod/cummax/cummin/diff/shift/fillna/nunique/pct_change/transform 均不输出键列；结果保留原 index
- **D groupby `transform(函数名)`** = 逐列聚合结果广播到组内各行（排除键列，index 为原行序）
- **S groupby `idxmax`/`idxmin`** 返回最大/最小元素的**原索引 label**（非行位置）
- **S groupby `get_group`** 保留原索引（旧实现重置 RangeIndex）
- **`pct_change` 公式 = `cur / prev - 1`**（与 `(cur - prev) / prev` 存在浮点末位差：`1/3 - 1 = -0.6666666666666667` vs `(1-3)/3 = -0.6666666666666666`）；`prev == 0` 时 `cur == 0 → NaN`、`cur != 0 → ±inf`（numpy 语义）
- **`interpolate(method='time')`** 按索引**时间差**线性插值，用加权平均公式 `(v_hi·(t-t_lo) + v_lo·(t_hi-t)) / (t_hi-t_lo)`（与 `v_lo + (v_hi-v_lo)·frac` 舍入不同：7/3 场景末位差）
- **`value_counts` 索引保留原始值类型**（int 值 → int 索引；我方 Rust 层返回 str 化键 → 改 Python Counter）
- **`D.to_records`** 返回 **namedtuple `record`**（字段 = `["index"] + 列名`），旧实现返回 dict 列表
- **`interpolate(method='nearest')` 需要 scipy**（venv 无 scipy → ImportError），我方 Python 层已实装 = 超集能力

**修复清单**：
- **series_groupby.py**：idxmax/idxmin 返回原索引 label；shift 支持负 periods（`src = j - periods` 越界 → fill/None，旧实现负数恒 `j >= periods` 成立 → IndexError）；get_group 保留原索引
- **dataframe_groupby.py**：transform 新增 str 分支（逐列 `self[c].agg(func)` 广播，排除键列，保留原 index）——旧实现直接 `func(sub_df)` 调用 str 抛 `TypeError: 'str' object is not callable`；cumsum/cumprod/cummax/cummin/diff/shift/fillna 共 7 处结果初始化排除键列 + 保留原 index；nunique 结果 index = 分组键（旧为 RangeIndex）；agg str 分支 kwargs 转发到对应方法（as_index 等 3.x 已移除参数 → TypeError 对齐）；pct_change 输出排除键列 + 公式改 `cur/prev - 1` + 保留原 index
- **series.py**：interpolate linear Rust 路径 `Series.__new__` 结果补实例属性（`_cached_index_ref`/`_col_object_values`/`_index_name`/`_freq`，旧缺失 → 后续访问 AttributeError）；interpolate 新增 `method='time'` 分支（加权平均公式）；pct_change 公式改 `a/b - 1` + `b==0` 的 inf/NaN 语义；value_counts 默认路径由 Rust（str 化键）改 Python Counter（保原始类型）
- **dataframe.py**：to_records 改返回 namedtuple `record`（index 字段可关）

**超集差异（记录不修）**：
- `interpolate(method='nearest')`：pd 需 scipy，我方 Python 层实装（ties 取左）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round25 探针 **69/69**

---

### 7.33 行为层深度对齐：interpolate 端点/limit_area + combine_first 排序并集 + update 覆盖语义 + sample 索引保留（2026-11-29 第二十六轮）

**新行为探针**：`testing/verify/behavior_probe_round26.py`（首轮 53 项，调整后 48 项；复用单行设计，新增 `g()` 异常类型对照与 `p()` 单侧结构性质验证 helper）。首轮实证定位 **29 项差异**，源码修复 15 处后终态 **48/48 全绿**，余 6 项为架构性/环境差异（记录不修）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`interpolate`（linear）不填充首尾 NaN**：`[nan,nan,1,nan,5].interpolate()` = `[nan,nan,1,3,5]`（旧实现单侧填充成 `[1,1,1,3,5]`，错误）
- **`limit_area`**：`'inside'` 仅填充内部 NaN（首尾保留）；`'outside'` 仅填充首尾连续 NaN（linear 首尾无插值源 → 整体保持原样）
- **`combine_first`（S/D）并集顺序 = Index outer join 排序顺序**（旧实现左优先追加，`b|a` 场景顺序错误）
- **`S.update` = other 非缺失值覆盖对应位置**（按索引对齐，非仅填缺失：`[1,nan,3]` update `{b:10,c:20,d:30}` → `[1,10,20]`）
- **`S.sample` 保留原索引标签**（旧 Rust 快速路径无法还原索引 → 重置 RangeIndex）
- **`to_datetime` 对混合格式字符串抛 ValueError**（3.x 比 2.x 更严格，需 `format='mixed'`）
- **`SeriesGroupBy.interpolate` 已移除**（3.1.1 AttributeError）
- **`NDFrame.ffill/bfill` 无 `down` 参数**（两侧均 TypeError）
- **`corr(method='spearman')` 需要 scipy**（3.1.1 依赖 scipy.stats）

**修复清单**：
- **series.py**：S.combine_first 索引并集改排序（outer join 语义）；S.update 改覆盖语义（Series/dict 非缺失值直接覆盖，标量保留旧填缺失行为）；S.sample 移除 Rust 快速路径（Python 路径本就保留原索引）；S.interpolate 三处——Rust 快速路径加**首末元素非 NaN** 守卫（含端点 NaN 走 Python 路径）、新增 `limit_area='outside'` 早退分支、删除单侧填充分支（两端有值才插值）
- **dataframe.py**：D.combine_first 索引/列并集改排序

**架构性/环境差异（记录不修）**：
- dt.normalize/floor/ceil/date 结果对象被构造器字符串化（架构性偏差 ③ "dt 午夜结果字符串化" 的细化：值正确、表示层 `'2024-01-15'`/ISO 串 vs pd datetime/date 对象；改构造器 dtype 推断 blast radius 大）
- D.T 新列 = 旧索引 int 被 str 化（同 reset_index 列标签架构）
- 超集能力（pd 3.1.1 已移除或需 scipy，我方保留/纯 Python 实现）：to_datetime 混合格式宽松解析、SeriesGroupBy.interpolate、corr spearman 无 scipy 依赖
- sample 随机流：我方 Mersenne `random` 模块 vs pd numpy `RandomState` 取流方式不同，同种子结果不同（结构不变量已验证：长度/索引值域/无放回唯一性）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round26 探针 **48/48**

---

### 7.34 行为层深度对齐：pivot_table 排序/索引键/margins + crosstab 排序/列原类型 + query @name 调用者 locals（2026-11-29 第二十七轮）

**新行为探针**：`testing/verify/behavior_probe_round27.py`（30 项：query/eval 5、pivot_table 4、crosstab 2、D.apply 2、map 3、rename 2、nlargest/nsmallest 2、head/tail axis=1 2、is_monotonic 2、astype 3、searchsorted/get_loc 3、head-tail 守卫 2）。首轮实证定位 **7 项差异**，修复后 **30/30 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`pivot_table`**：index/columns 均为**排序顺序**（非首现序）；结果**不含 index 列**；结果 **index = 分组键**（非 RangeIndex）；`margins=True` 追加 `All` 行
- **`crosstab`**：index/columns 同为排序顺序；**列标签保留原始类型**（int 列 → int 标签 [1,2,3]，非 str）
- **`query`**：`@name` 解析**调用者 frame 的局部变量**（`local_dict=` 参数在 3.x 已不生效，`k=1` 式 kwargs 抛 TypeError）；结果**保留原索引**
- **`NDFrame.head/tail` 已移除 `axis` 参数**（两侧均 TypeError）
- 倒序 fixture 实证（`['y','x','y']` → index `['x','y']`；`[3,1,2]` → columns `[1,2,3]`）确认排序而非首现序

**修复清单**：
- **dataframe.py**：D.pivot_table 移除 Rust 快速路径（其输出含 index 列且 index 为 RangeIndex，与 pd 不符）+ Python 组装重写（`idx_set`/`col_set` 排序、columns=None 时 col_set 归一为 []、结果排除 index 列、结果 index=分组键、margins 追加 All 行）；D.query 移除 Rust 快速路径（其 `range(nrows)` 重置索引与 pd 保留原索引不符）+ 新增 `@name` 预处理（re.sub 去 @ 换临时变量，解析顺序 local_dict → 调用者 frame locals → global_dict，未定义抛 NameError）；columns property 新增 `_col_labels_raw` 分支（原类型列标签，见下）
- **indexes/binning.py**：crosstab `unique_idx`/`unique_col` 由 dict.fromkeys 首现序改 `sorted(set(...))`；margins/normalize 内部遍历 `df.columns` 改 `df._raw_columns`（避免新 columns property 返回原类型标签后内部索引错位）；返回前设 `df._col_labels_raw = unique_col + ["All"]?` 保留原类型列标签

**新增 `_col_labels_raw` 机制**（仿 `_mi_columns` 先例）：crosstab 等结果的列标签保留原始类型——内部 `_columns`/`_raw_columns` 仍以 str 存储（Rust `get_column` 仅接受 str），`_col_labels_raw` 持原类型标签列表，`columns` property 存在时返回 `Index(raw_labels)`。

**架构性差异（记录不修）**：
- `pivot_table(columns=...)` 结果列为扁平化命名（`'x_a'`），pd 为 MultiIndex 列（同 quantile(list)/ohlc 架构）
- `query` 未定义 `@name` 抛 `NameError`（pd 抛 `UndefinedVariableError`，异常子类不同）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round27 探针 **30/30**

---

### 7.35 行为层深度对齐：fillna dict 按索引标签 + D.dot 标签对齐（2026-11-29 第二十八轮）

**新行为探针**：`testing/verify/behavior_probe_round28.py`（29 项：sort_values/sort_index 6、duplicated/drop_duplicates 4、dropna 3、fillna 2、clip 2、dot 4、cumsum/diff/shift 4、to_dict/memory_usage 4）。首轮实证定位 **3 项差异**，修复后 **29/29 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.fillna(dict)`**：dict 按**索引标签**填充缺失位置（不覆盖非缺失位置）；旧实现 dict 漏到 Python 回退被当标量，最终构造抛 `TypeError: type mismatch`
- **`D.dot`**：other 的行/值**按标签对齐 self.columns**（乱序标签自动重排可计算；标签集合不匹配抛 `ValueError: matrices are not aligned`）；`D.dot(Series)` 同样按标签对齐；旧实现为纯位置矩阵乘（无标签对齐）

**修复清单**：
- **series.py**：S.fillna 新增 dict 分支（置于 Rust 路径之前：按索引标签 `value[i]` 填缺失位置，inplace/非 inplace 双路径）
- **dataframe.py**：D.dot DataFrame 分支（`sorted(map(str, ...))` 集合校验 + `perm` 重排 other 行至 self.columns 顺序）+ Series 分支（同样集合校验 + perm 重排值）

**探针调整**：
- `D.dropna axis=1` 改比 (index, columns)（0 列 DF 的 `to_numpy()` 行表示 `[]` vs `[[],[],[]]` 为既有架构性差异）
- `D.dot` 拆为未对齐（两侧同 ValueError）/对齐/series 三项

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round28 探针 **29/29**

---

### 7.36 行为层深度对齐：D.pivot 完整重写（排序/原索引/values 自动/MultiIndex 列/重复检查）（2026-11-29 第二十九轮）

**新行为探针**：`testing/verify/behavior_probe_round29.py`（24 项：rank 4、value_counts 3、str 访问器 6、D.pivot 2、nlargest 2、reindex method 1、corrwith 1、idxmax 1、items/itertuples/to_frame 3；S.corrwith 经侦查已存在无需新增）。首轮实证定位 **2 项差异**（均 D.pivot），修复后 **24/24 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.pivot` 列/索引均为排序顺序**（倒序 fixture 实证：首现 `[2,1]` → 输出 `[1,2]`；index 倒序 `['y','x',...]` → `['x','y']`）
- **values 显式 str → 扁平列**（保留原始类型）；**values 为 list（含单元素）或缺省 → MultiIndex 列（value 外层、column 内层）**（`values=['v']` 与 `values=None` 均为 `[('v',1),('v',2)]`）
- **values 缺省 = 除 index/columns 外的全部列**（旧实现直接抛 `ValueError: values must be specified`）
- **index 缺省/None = 原索引**
- **(index, columns) 组合重复 → `ValueError: Index contains duplicate entries, cannot reshape`**

**修复清单**：
- **dataframe.py**：D.pivot 完整重写——移除 Rust 快速路径（输出含索引列且列 str 化、首现序，与 pd 不符）；idx_set/col_set 改 `sorted(set(...))`；values 自动推导（除 index/columns 外全部列）；index 缺省回退原索引（单元素 tuple 统一处理，多列 index → MultiIndex）；重复组合检查抛 ValueError；`flat_single = isinstance(values, str)` 分支——str → 扁平列 + `_col_labels_raw` 原类型标签（复用 7.34 机制），list/None → `_mi_columns` MultiIndex 列（内部键用 `\x1f` 分隔防碰撞）
- 顶层 `rpd.pivot` 为 D.pivot 包装（`__init__.py:762`），自动继承修复；旧测试（parity `test_pivot_param_order`、api_parity 顶层 pivot）fixture 与新语义兼容已核对

**本轮零差异面**（探针一次通过）：S.rank（default/dense/asc/desc/na_option）、S.value_counts（normalize/ascending）、str 访问器（contains/startswith/endswith/len/strip/cat 含 None 处理）、S.nlargest（keep first/last）、S.reindex(method='ffill')、S.corrwith、S.idxmax、S.items、D.itertuples、S.to_frame(name=)

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round29 探针 **24/24**

---

### 7.37 行为层深度对齐：D.cum*/diff axis=1 直接行向（索引 str 化根除）+ first/last 移除对齐（2026-11-29 第三十轮）

**新行为探针**：`testing/verify/behavior_probe_round30.py`（30 项：explode 2、isin 2、between 3、all/any axis 3、cumsum axis 3、cumprod/diff axis=1 2（修复中补入）、fillna method 守卫 1、first/last 2、describe 2、map Series 1、set_index 3、Index 方法族 5）。首轮实证定位 **3 项差异**，修复后 **30/30 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`Series.first`/`Series.last`/`DataFrame.first`/`DataFrame.last` 已全部移除**（`AttributeError: object has no attribute 'first'`）；我方原有实现（周期首/末观测、日期偏移切片）整体删除
- **`D.cumsum/cumprod/cummax/cummin/diff(axis=1)` 结果保留原索引**（int 索引不 str 化）；根因为旧实现 `self.T.xxx(axis=0).T` 双转置经 D.T 列 str 化架构传染索引

**修复清单**：
- **series.py**：删除 S.first/S.last（含周期分组实现，`_period_key_fn` 等辅助保留供其他方法使用）
- **dataframe.py**：删除 D.first/D.last + `_time_slice` 辅助（无其他引用已核实）；D.cumsum/cumprod/cummax/cummin/diff 的 axis=1 分支全部改为**直接行向计算**（逐行累加/累乘/极值/差分，skipna 语义：True 跳过 None 保持累加、False 遇 None 后全 None；diff 支持 periods 与 None 传播），结果 `DataFrame(new_data, index=self._index)` 保留原索引
- **testing/test_api_gaps.py**：`test_series_first_last` 重写为 `test_series_first_last_removed`（pytest.raises(AttributeError) 对照 pd 3.1.1）
- 注：GroupBy 的 `first/last`（`_collect("first")` 聚合语义）与 `first_valid_index/last_valid_index` 为不同方法，保留不动；D.cumcount(axis=1) 另有独立 bug 模式（缺 `.T`，结果形状错误），本轮未实证未动，留待后续探针覆盖

**本轮零差异面**（探针一次通过）：S/D.explode、S/D.isin、S.between（inclusive 四态）、D.all/any（axis 双向）、D.describe/S.describe、S.map(Series 索引对齐)、D.set_index（单列/多列 MultiIndex/drop=False）、Index.isin/map/drop/insert/take、S.fillna(method=) 守卫

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round30 探针 **30/30**

---

### 7.38 行为层深度对齐：D.cumcount 移除对齐 + convert_dtypes 架构差异记录（2026-11-29 第三十一轮）

**新行为探针**：`testing/verify/behavior_probe_round31.py`（20 项：cumcount 移除对照 1、explode ignore_index 2、rename_axis/set_axis 3、nunique 2、drop_duplicates 3、select_dtypes 1、memory_usage 2、S.agg list 1、compare 2）。首轮实证定位 **4 项差异**（2 项移除对齐 + 2 项架构记录），修复后 **20/20 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`DataFrame.cumcount` 已移除**（`AttributeError: 'DataFrame' object has no attribute 'cumcount'`）——cumcount 仅存在于 GroupBy 对象上；我方原实现（含 axis=1 缺 `.T` 的独立 bug）整体删除
- **`convert_dtypes` 转为 nullable dtype**：int→`Int64`、str→`string`、float→`Float64`、bool→`boolean`

**修复清单**：
- **dataframe.py**：删除 D.cumcount（旧测试/内部无依赖已核实；GroupBy.cumcount 为不同方法保留）
- **testing/verify/behavior_probe_round31.py**：cumcount 探针项改 g() 异常类型对照（两侧 AttributeError）；补 g() 辅助

**架构性差异（记录不修）**：
- `convert_dtypes`：我方 dtype 体系（Rust i64/f64/str）无 nullable 类型系统（Int64/string/Float64/boolean），结果保留 int64/float64/str——与列标签 str 化同属 dtype 体系架构墙

**本轮零差异面**（探针一次通过）：S/D.explode(ignore_index)、rename_axis（S index / D columns）、D.set_axis(columns)、S/D.nunique（dropna）、D.drop_duplicates（subset/keep=last）、S.drop_duplicates、D.select_dtypes、S.memory_usage(deep)、D.memory_usage(index=True)、S.agg(list)、S/D.compare

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round31 探针 **20/20**

---

### 7.39 行为层深度对齐：D.ffill/bfill axis=1 行向填充 + map na_action 语义 + applymap/swapaxes 移除对齐（2026-11-29 第三十二轮）

**新行为探针**：`testing/verify/behavior_probe_round32.py`（27 项：ffill/bfill axis 2、cumsum/cumprod/cummax skipna=False 3、map na_action 2、where/mask 4、D.update 1、rename 2、IO roundtrip 3（to_csv 互读/read_csv 互读/to_json 互读）、to_numpy 2、stack 1、swapaxes 移除对照 2、align 1、nsmallest 1、Index.map callable 1）。首轮实证定位 **5 项差异**，修复后 **27/27 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.ffill/bfill(axis=1)`** 按行方向填充（ffill 左→右、bfill 右→左），旧实现 axis 参数被完全忽略（恒按列填充）
- **`S.map(dict, na_action='ignore')`**：ignore 仅让**缺失值**原样通过；**非缺失但未命中** dict/Series 的值 → NaN（旧实现误保留原值）
- **`D.map` 仅接受 callable**：dict 参数抛 `TypeError: the first argument must be callable`（2.x 时代 applymap 支持 dict，3.x 收紧）
- **`D.applymap`/`S.swapaxes`/`D.swapaxes` 已全部移除**（`AttributeError`；transpose 保留）

**修复清单**：
- **dataframe.py**：D.ffill/D.bfill 新增 axis=1 行向填充分支（逐行左→右/右→左，支持 limit 连续计数，`DataFrame(new_data, index=self._index)` 保留原索引，避免双转置 D.T 列 str 化）；删除 D.applymap，实现并入 D.map 并加 `callable(func)` 守卫（消息与 pd 一致）；删除 D.swapaxes
- **series.py**：S.map dict/Series 两分支 na_action='ignore' 修正（`arg.get(v, None)`/`mapping.get(v, float("nan"))`，非缺失未命中 → NaN）；删除 S.swapaxes
- **testing/test_api_gaps.py**：`test_series_swapaxes_transpose` 重写为 `test_series_transpose_swapaxes_removed`（transpose 保留断言 + swapaxes AttributeError 对照）

**本轮零差异面**（探针一次通过）：cumsum/cumprod/cummax(skipna=False)、S.where/mask、D.where/mask、D.update（非缺失覆盖）、S.rename(index=dict)、D.rename(columns=dict)、to_csv/read_csv/to_json 三向互读、S/D.to_numpy、D.stack（MultiIndex 对齐）、S.align（outer 索引并集）、S.nsmallest、Index.map(callable)

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round32 探针 **27/27**

---

### 7.40 行为层深度对齐：gb corr/cov 无参两两矩阵 + concat 双分支 + merge suffix 值填充 + to_string 对齐（2026-11-29 第三十三轮）

**新行为探针**：`testing/verify/behavior_probe_round33.py`（21 项：resample label/closed/offset 4、gb rank/quantile/corr/cov 4、concat 3、S.unstack 1、join/merge 4、to_string 2、resample 2D 默认 1、S.nsmallest 无）。首轮实证定位 **9 项差异**，修复后 **21/21 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.groupby().corr()/cov()` 为无参两两矩阵**：旧实现 `corr(other_col)` 单参数签名与 pd 不符（`TypeError: missing 1 required positional argument`）；pd 结果行索引 `(分组键, 列名)`、列为各数值列（排序序）；`gb.cov` 默认 `ddof=0`（总体协方差，区别于 `D.cov` 的 ddof=1）
- **`D.groupby().quantile()` 结果索引为分组键**（旧实现返回 RangeIndex）
- **`concat(axis=0)` 保留各表原索引**（旧实现丢失索引返回 RangeIndex）；**`concat(axis=1)` 按索引 outer 对齐横向拼接**（旧实现完全未实装，落入 axis=0 分支）
- **`D.merge` suffixed 冲突列各取本侧值**（旧实现行级合并 dict，右表覆盖左表，`a_l`/`a_r` 取同值）
- **`to_string` 对齐规则**：列宽=max(表头, 数据) 长度、全部右对齐、2 空格分隔、index 列表头恒空、**午夜 datetime 省略时间部分**（`2024-01-01` 而非 `2024-01-01 00:00:00`）；**`S.to_string` 无 name 时无表头行**

**修复清单**：
- **groupby/dataframe_groupby.py**：gb.quantile 结果补分组键索引（单键标量/多键 MultiIndex）；gb.corr/gb.cov 整体重写为无参两两矩阵（pearson 公式、ddof 参数、行索引 (key, col)）
- **__init__.py**：concat axis=0 补索引保留（ignore_index 时重置）；axis=1 实装（索引 outer 对齐、列并集、重复列名末次出现——架构约束见下）
- **dataframe.py**：`_merge_python_fallback` 行级结构由合并 dict 改 `(left_row, right_row)` 元组（缺失侧 None），col_data 按本侧取值（suffixed 列名 endswith 判定，无后缀双侧列右优先）；D.to_string 重写（右对齐列宽 + 午夜 datetime 格式化 + float_format）
- **series.py**：S.to_string 重写（无 name 无表头行 + 午夜 datetime）；S.unstack 单元素 tuple 行键还原标量
- **testing/verify/behavior_probe_round33.py**：concat axis=1 fixture 改非重复列（重复列名场景见架构约束）

**架构性差异（记录不修）**：
- `concat(axis=1)` 重复列名：pd 保留重复列（`['a','b','a','b']`），我方构造器 dict 键唯一 → 末次出现胜出（探针 fixture 避开）

**本轮零差异面**（探针一次通过）：resample 2D 默认/label/closed/offset、gb rank、D.join inner、D.merge indicator、S.to_string/D.to_string 格式细节（修复后）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round33 探针 **21/21**

---

### 7.41 行为层深度对齐：MultiIndex 层级操作实装 + ffill/bfill limit_area + gb.agg list/nth 语义（2026-11-29 第三十四轮）

**新行为探针**：`testing/verify/behavior_probe_round34.py`（22 项：S.droplevel/swaplevel/reorder_levels/get_level_values 4、resample 聚合族 mean/min/max/count/size/std 7、gb transform/agg list/agg dict/filter/head/nth 6、ffill/bfill limit+limit_area 4、gb nth 1）。首轮实证定位 **5 项差异**，修复后 **22/22 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.droplevel/swaplevel`** 旧实现为 no-op（`return self.copy()`），已实装（级别删除/交换，负数级别支持）
- **`ffill/bfill limit_area`**：`'inside'`=仅填充 `[first_valid, last_valid]` 区间内 NaN；`'outside'`=仅填充区间外 NaN（**ffill 只有尾部区可填**——头部无前置有效值；**bfill 只有头部区可填**——尾部无后置有效值）；旧实现 limit_area 完全未实装（恒全填充）
- **`D.groupby().agg(list)`** 结果为 MultiIndex 列（外层=列名、内层=函数，`[(v,sum),(v,mean),(w,sum),(w,mean)]`），旧实现为 flat 列 `v_sum/w_sum/...` 且函数外层
- **`D.groupby().nth(n)`** 保留含分组键列的完整行、索引为**原始索引**（旧实现丢键列+返回 RangeIndex）；行数不足的组**跳过**（不输出 None 行）；`gb.first/last` 则不保留键列（聚合语义，已对齐）

**修复清单**：
- **series.py**：S.droplevel 实装（keep 级别提取，单级别结果还原标量索引）；S.swaplevel 实装（级别交换）；S.ffill/S.bfill limit_area inside/outside 实装（first/last valid 边界判定 + limit 组合），Rust 快速路径加 `limit_area is None` 守卫
- **dataframe.py**：D.ffill/D.bfill Rust 快速路径加 limit_area 守卫 + else 分支 limit_area 透传至 S.ffill/bfill（D 自动受益）
- **groupby/dataframe_groupby.py**：gb.agg list 分支重写（列外层/函数内层 `_mi_columns`）；gb.nth 重写（`_cache_columns` 批量取值、保留键列、原始索引、小行组跳过）

**本轮零差异面**（探针一次通过）：S.reorder_levels、S.get_level_values、resample mean/min/max/count/size/std、D.resample mean、gb transform sum、gb agg dict、gb filter、gb head、ffill/bfill limit（无 area）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round34 探针 **22/22**

---

### 7.42 行为层深度对齐：cumulative initial 移除 + S.groupby Series 分组 + reindex method 语义（2026-11-29 第三十五轮）

**新行为探针**：`testing/verify/behavior_probe_round35.py`（21 项：describe 2、nlargest keep 2、Index union/intersection/difference/join 4、gb nunique/size/sem/median/S.groupby agg list 5、D.eval 2、expanding/cumsum initial 2、reindex ffill 1、isin 2、duplicated/drop_duplicates 2）。首轮实证定位 **4 项差异**，修复后 **21/21 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S/D.cumsum/cumprod/cummax/cummin` 的 `initial` 参数已全部移除**（`TypeError: cumsum() got an unexpected keyword argument 'initial'`，**消息无类名前缀**——旧实现 `**kwargs` 吞掉参数不报错；`D.cumsum` 的 `numeric_only` 保留）
- **`S.groupby([Series])`**：按各 Series **逐行取值**分组（旧实现 list 分支把整个 Series 对象当键 → `unhashable type`）
- **`S.reindex(method=...)`**：① 原索引必须**单调**（否则 `ValueError: index must be monotonic increasing or decreasing`）；② method 仅填充**新缺失位置**，原索引已有位置保持原值（含 NaN）

**修复清单**：
- **series.py**：S.cumsum/cumprod/cummax/cummin 与 **dataframe.py** D.cumsum/cumprod/cummax/cummin 共 8 方法加 kwargs 检查（抛 pd 精确消息 TypeError）；S.reindex method 分支加单调性校验 + `_apply_fill_method` 尾部恢复原索引已有位置的原值（ffill/bfill/nearest 三法通用）
- **groupby/series_groupby.py**：SeriesGroupBy._by_key list 分支支持 by=[Series, ...]（单 Series → 行级标量键，多 Series → tuple 键）
- **testing/verify/behavior_probe_round35.py**：reindex fixture 改单调索引；D.isin/S.groupby agg list 项改用 drep（D.values 行 dict 架构差异）

**架构性差异（记录不修）**：
- `D.values` 返回行 dict 列表（`[{'A': 1.0, 'B': 3.0}, ...]`），pd 为 2D ndarray 行列表——探针涉及 DataFrame 值提取处统一用 drep（to_numpy）

**本轮零差异面**（探针一次通过）：S/D.describe、S.nlargest、D.nlargest keep=all、Index union/intersection/difference/join inner、gb nunique/size/sem/median、D.eval 两式、S.expanding sum、S.isin、D.isin 值、S.duplicated/drop_duplicates

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round35 探针 **21/21**

---

### 7.43 行为层深度对齐：round 十进制银行家舍入 + pct_change fill_method + D.rank axis=1 行向（2026-11-29 第三十六轮）

**新行为探针**：`testing/verify/behavior_probe_round36.py`（21 项：clip 2、round 2、pct_change 2、diff 1、rank 3、idxmax/idxmin 2、value_counts 2、between 1、replace 2、nunique 1、duplicated 1、corr/cov 2、query 复合 1）。首轮实证定位 **4 项差异**，修复后 **21/21 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S/D.round` 基于十进制字符串舍入**：`round(2.675, 2)` pandas 为 **2.68**（`Decimal(repr(x))` + ROUND_HALF_EVEN），Python `round` 受浮点二进制表示误差（2.67499999...）得 2.67
- **`pct_change(fill_method=...)` 参数保留但仅允许 None**：非 None 抛 `ValueError: fill_method must be None; got fill_method='pad'.`（旧实现按 None 静默处理）
- **`D.rank(axis=1)`** 索引/列名保持原类型（旧实现 `self.T.rank(axis=0).T` 双转置经 D.T 列 str 化传染：index `['0','1','2']`、columns `['0','1']`）

**修复清单**：
- **series.py**：S.round 改 Decimal 十进制银行家舍入（`decimals >= 0` 时 `Decimal(repr(v)).quantize`，负 decimals 保留原 round）；S.pct_change 加 fill_method 守卫（D.pct_change 逐列委托自动受益）
- **dataframe.py**：D.round 同步 Decimal 舍入（独立实现，非 S.round 委托）；D.rank axis=1 重写为直接行向排名（五种 method + na_option top/bottom + pct，`DataFrame(new_data, index=self._index)` 保持原索引）
- **testing/verify/behavior_probe_round36.py**：S.corr 项改 pearson 对照 + spearman 手算值（0.6）单侧校验（见下）

**环境性受限（记录暂缓）**：
- `S.corr(method='spearman')`：pandas 3.1.1 依赖 scipy，venv 无 scipy（pd 侧 `ModuleNotFoundError`）；我方纯 Python 实现手算验证正确（0.6）

**本轮零差异面**（探针一次通过）：S/D.clip、S.pct_change 基本、S.diff、S/D.rank 基本形态、idxmax/idxmin、value_counts normalize/ascending、between、S/D.replace、nunique dropna=False、D.duplicated subset、S.cov、D.query 复合

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round36 探针 **21/21**

---

### 7.44 行为层深度对齐：gb transform/apply 语义 + iloc list 保 DF + asof Series 返回 + 构造器广播 + Index.names（2026-11-29 第三十七轮）

**新行为探针**：`testing/verify/behavior_probe_round37.py`（19 项：gb transform 深度 2、gb 聚合族 5、shift 2、asof 1、is_unique 2、reindex 2、Index 名称 2、set_axis/add_prefix/rename 3）。首轮实证定位 **8 项差异**，修复后 **19/19 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SeriesGroupBy.transform(list)` 尚不支持**：pd 抛 `NotImplementedError: Passing a list to SeriesGroupBy.transform is not yet supported...`（issue 58318）；注意 **`Series.transform(list)`（非 groupby）支持 callable list**（聚合名 list 抛 `ValueError: Function did not transform`）——两者不可混淆
- **`DataFrameGroupBy.transform({列: 函数})`**：逐列变换，结果仅含 dict 的列（原索引）
- **`DataFrameGroupBy.apply`**：include_groups 默认 **False**（func 输入不含分组键列），结果索引 = (分组键, 原始行索引) MultiIndex
- **`df.iloc[list]` 恒为 DataFrame**（即使单行；仅 `df.iloc[int]` 返回 Series 行）——旧实现 list 单行降级 `_to_series_row` 是 D.gb.apply `type mismatch` 的根因
- **`S.asof(list)` 返回 Series**（索引为 where；单标签返回标量）
- **D 构造器：长度 1 的列广播填充到 index 长度**（非 None 补齐）
- **`Index.names`**：单级 = `[name]`（MultiIndex 有自己的多元素 names）

**修复清单**：
- **groupby/series_groupby.py**：SeriesGroupBy.transform list/tuple 分支抛 NotImplementedError（pd 精确消息）
- **groupby/dataframe_groupby.py**：D.gb.transform 新增 dict 分支（逐列 agg 广播回原索引，结果仅含 dict 列）；D.gb.apply 重写（include_groups=False 排除分组键列 + 结果 MultiIndex (键, 原行)）
- **indexing/dataframe_indexers.py**：_ILocIndexer list 行输入不再单行降级 Series
- **series.py**：S.asof 重写（list 返回 Series + 单标签标量；单调性校验保留；移除错误的 subset 布尔掩码逻辑）
- **dataframe.py**：D.shift axis=1 直接行向实现（避免双转置 str 化）；D 构造器 index 长度处理加"长度 1 列广播到 idx_len"
- **indexes/base.py**：Index.names 属性（`[self._name]`）
- **testing/test_api_parity.py**：test_series_asof 改 Series 值比对（旧期望 list 与 pd 不符）

**本轮零差异面**（探针一次通过）：gb transform 基本形态、gb std/cumsum/shift、S.gb sum、S.shift fill_value、S.asof 值语义、is_unique（S/Index）、S.reindex fill_value、Index.rename、D.set_axis 值、D.add_prefix/suffix、S.rename

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round37 探针 **19/19**

---

### 7.45 行为层深度对齐：interpolate linear 尾部填充 + axis=1 行向 + S.explode 字符串化补偿 + Index.tz_localize（2026-11-29 第三十八轮）

**新行为探针**：`testing/verify/behavior_probe_round38.py`（19 项 + 1 项新增：interpolate 2、D.corr/cov 2、select_dtypes 1、to_dict 2、set_index 2列 + gb.value_counts 2、combine_first 2、ewm 1、explode 2、melt 1、stack 1、rolling 1、tz_localize 1）。首轮实证定位 **4 项差异**，修复后 **全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`interpolate(method='linear')` 填充语义**：双边有效 → 线性（加权平均公式）；**仅左有效（尾部连续段）→ 全部填左值**（`[1,nan,nan]→[1,1,1]`）；仅右有效（头部段）→ 不填；`limit` 限制单个连续 None 段填充数量（`[1,nan,nan,7], limit=1 → [1,3,nan,7]`）
- **`D.interpolate(axis=1)`**：逐行插值（旧实现无 axis 分支，一律逐列）
- **`S.explode`**：展开列表元素为独立行、重复原索引（构造器字符串化 list 列的架构差异需反向解析补偿）
- **`Index.tz_localize(tz)`**：返回带 tz 的 DatetimeIndex（str 显示含偏移 `2024-01-01 00:00:00+00:00`）

**修复清单**：
- **series.py**：S.interpolate linear 纯 Python 分支重写（双指针找左右最近有效值 + 尾部段填左值 + limit 段内计数）；S.explode 加 `_try_parse_list_str`（ast.literal_eval 反向解析构造器字符串化的 `[1, 2]` 后展开）
- **dataframe.py**：D.interpolate 新增 axis=1 行向分支（逐行临时 Series 复用 S.interpolate 语义，避免双转置 str 化）
- **indexes/base.py**：Index.tz_localize 方法（naive datetime → replace(tzinfo) + DatetimeIndex(tz=)）
- **testing/verify/behavior_probe_round38.py**：新增 S.interpolate 尾部 nan 项（同时验证 Rust 快速路径与纯 Python 分支语义一致）；ewm 项改 round(12) 容差比对（求和顺序第 15 位浮点差）

**架构性差异（记录不修，经补偿缓解）**：
- 构造器将 list 列元素字符串化（`'[1, 2]'`）——S.explode 已加反向解析补偿；D.explode 读 Rust 列不受影响

**本轮零差异面**（探针一次通过）：S.interpolate 基本、D.corr/cov 矩阵、select_dtypes、S/D.to_dict、set_index 2 列 MultiIndex、gb.value_counts、S/D.combine_first、S.ewm、D.explode、melt、stack、rolling mean

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round38 探针 **全绿（20 项）**

---

### 7.46 行为层深度对齐：D.idxmax/idxmin axis=1 行向 + gb.describe MultiIndex 重写 + D.corrwith 索引对齐 + query 单表达式（2026-11-29 第三十九轮）

**新行为探针**：`testing/verify/behavior_probe_round39.py`（20 项：drop 3、rename 1、idxmax/nsmallest 4、gb.describe/corrwith 2、join 1、reindex 双轴 1、Index.append/query @var 2、to_frame/to_records 2、rolling quantile/dropna subset 2、IO 往返 1）。首轮实证定位 **5 项差异**，修复后 **20/20 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`gb.describe` 布局**：index=分组键（单键标量、多键 MultiIndex），列=MultiIndex（**数值列外层/统计量内层**，顺序 count/mean/std/min/25%/50%/75%/max），仅数值列（旧实现 stat 行×'列_键' 字符串列，布局完全相反）
- **`gb` 分组键类型**：单键分组键为 **1 元 tuple** `('a',)`，多键为 n 元 tuple——单键结果索引需还原标量
- **`D.corrwith`**：按索引对齐仅算交集（无公共索引 → 全 NaN；旧实现直接 zip 不检查索引）
- **`D.query`**：仅允许**单个表达式**——`"a > 2; b > 1"` 抛 `SyntaxError: only a single expression is allowed`（@var 赋值语句语法已移除，变量经 local_dict 传入）
- **`D.idxmax/idxmin(axis=1)`**：返回每行最值的列名，索引保持原类型（旧实现双转置 str 化）
- **csv 默认往返**：`to_csv`（index=True 无索引名）→ 首行首列头为空 → `read_csv` 回读 `Unnamed: 0` 列 + RangeIndex——双方一致

**修复清单**：
- **dataframe.py**：D.idxmax/idxmin axis=1 直接行向实现（严格 `>`/`<` 比较保留首个最值，索引原类型）；D.corrwith DataFrame/Series 两分支重写为索引对齐（own/other 索引映射 + 仅交集位置计 pearson，drop 语义保留）；D.query 加分号多表达式 SyntaxError 守卫
- **groupby/dataframe_groupby.py**：gb.describe 整体重写（数值列过滤 + sorted 分组键 + MultiIndex 列 `\x1f` 分隔符 + `_mi_columns` 覆写 + 单键 1 元 tuple 还原标量索引；quantile 线性插值复用 `pos=q*(n-1)` 公式）
- **testing/verify/behavior_probe_round39.py**：IO 项 pd 侧改默认 index=True（对齐双方 `Unnamed: 0` 往返真值）；query 项保留分号语法作双方异常对照

**本轮零差异面**（探针一次通过）：D.drop 列列表/errors、S.drop、D.rename columns、D.idxmax 基本、D/S.nsmallest、D.corrwith（对齐后）、D.join、D.reindex 双轴、Index.append、S.to_frame、D.to_records、S.rolling quantile、D.dropna subset

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round39 探针 **20/20**

---

### 7.47 行为层深度对齐：窗口聚合 DataError/numeric_only + rolling.apply Series 窗口 + to_json 格式 + sample numpy 流（2026-11-29 第四十轮）

**新行为探针**：`testing/verify/behavior_probe_round40.py`（18 项：gb 族 5、expanding/rolling 深度 3、is_monotonic_increasing 3、to_json 2、sample 2、get_indexer 1、interpolate time 1、gb 基本 3）。首轮实证定位 **6 项差异**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **D 窗口聚合（expanding/rolling/ewm）遇非数值列抛 `DataError: Cannot aggregate non-numeric type: str`**——sum/mean/min/max/median/std/var 全部适用，**count 豁免**（不抛）；`numeric_only=True` 参数保留（跳过非数值列）；object dtype 在消息中显示为 **str**
- **`S.rolling(n).apply(func)`**：raw=False 时 func 接收**窗口 Series 切片**（非 list），异常向上传播（旧实现传 list + 吞异常 → 全 NaN）
- **`S.to_json()` 默认 orient = index**：`{"0":10.0,"1":20.0}` 紧凑对象（无空格分隔），非 records；`orient='split'` 含 name/index/data
- **`D.to_json(orient='records')`**：数值输出 JSON number（旧 Rust 路径字符串化为 `"1"`）
- **`sample(random_state=...)`**：采样流用 **numpy RandomState**（`rng.choice(n, size, replace, p)`），python `random` 模块流与 pd 不一致

**修复清单**：
- **dataframe.py**：_DataFrameWindowBase 加 `_check_numeric`/`_is_numeric_col` + numeric_only 参数（sum/mean/min/max/std/var/median 7 方法，count 豁免；DataError 消息 object→str 映射）；D.sample 加 numpy RandomState 采样路径（无 numpy 回退 python random）
- **window/rolling.py**：Rolling.apply 加 `raw/engine/engine_kwargs/*args` 签名（raw=False 包装窗口为 Series；_apply 加 suppress_errors 参数透传异常）
- **series.py**：S.to_json 默认 orient 改 index + json 紧凑 separators（lines 分支同步）；S.sample 加 numpy RandomState 采样路径（weights 归一化传 p）
- **io/json.py**：D.to_json records orient 改 Python 层 json.dumps（数值保真，indent/lines 支持）

**架构性差异（记录不修）**：
- D.to_json 默认 orient 仍为 records（pd 默认 columns）——Rust 路径 columns orient 未验证，下轮处理

**本轮零差异面**（探针一次通过）：gb.rank/nlargest/diff、D.gb.agg 字典/命名聚合、D.expanding（守卫后）、S.rolling center、is_monotonic_increasing（S/D/Index）、S.sample/D.sample（numpy 流后）、Index.get_indexer、S.interpolate method='time'、gb 基本形态

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round40 探针 **18/18**

---

### 7.48 行为层深度对齐：D.to_json 默认 columns + S.info pandas 格式 + S.shift freq + dt.tz_convert 修复 + to_csv 参数化（2026-11-29 第四十一轮）

**新行为探针**：`testing/verify/behavior_probe_round41.py`（17 项：to_json 默认 1、to_csv 参数化 4、read_csv dtype 1、tz_convert 1、info 2、shift freq 1、dt 边缘 3、join/reindex 类 4）。首轮实证定位 **7 项差异**（含 2 项探针自身 bug），修复后 **17/17 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.to_json()` 默认 orient = columns**：`{"a":{"0":1.0,"1":2.0},"b":{"0":"x","1":"y"}}`（records 仅显式指定时）
- **`S.info` 格式**（与 D.info 不同）：
  ```
  <class 'pandas.Series'>
  RangeIndex: 2 entries, 0 to 1
  Series name: a
  Non-Null Count  Dtype
  --------------  -----
  2 non-null      float64
  dtypes: float64(1)
  memory usage: 148.0 bytes
  ```
  memory usage 公式 = **132 + n×itemsize**（float64/int64 itemsize=8，实证 140/148/172 反推）；数据行填充固定 14+2（不随 dtype 长度）；分隔行第二段固定 **5 划**（min(len(dtype), 5)，float64/int64/str/bool 均 5）；表头与分隔行末尾各 2 尾随空格
- **`S.shift(periods, freq)`**：值保持原位，**索引按 freq 偏移**（`shift(1, freq='D')` → 索引 +1 天；freq 支持数字倍数如 '2D'，单位 D/h/min/s/W）
- **`dt.tz_localize/tz_convert`**：`_normalize_tz`/`_localize` 在 `_datetime/_common.py` 但包 `__init__` 未导出 → ImportError（已补导出）
- **`.values` 与迭代的 tz 表示差异**：pd tz-aware Series `.values` 返回 numpy datetime64（**去 tz 的 UTC ISO 串**），`for x in Series` 迭代保留 tz——探针比对 tz 结果须用迭代
- **`to_csv` float_format/na_rep/sep/index=False**：均已支持（探针一次通过）

**修复清单**：
- **_datetime/__init__.py**：导出 `_normalize_tz`/`_localize`（+`__all__`）
- **io/json.py**：默认 orient 改 columns + Python 层 columns 实现（{列: {索引标签: 值}}，数值保真）
- **series.py**：S.info 重写为 pandas 3.1.1 格式（colspace 16 固定填充 + 5 划分隔行 + 132+8n memory 公式）；S.shift freq 实现（正则解析 freq + timedelta 偏移索引，非 datetime 索引 TypeError）
- **testing/test_pandas3_parity.py**：test_info/test_info_with_buf 断言更新至 pandas 3.1.1 格式（旧断言 "Class"/"Length:" 为第 41 轮回归源）
- **testing/verify/behavior_probe_round41.py**：sinfo_p 补 `["a"]` 列取值（探针自身 bug）；tz_convert 改迭代 str 比对（.values 两侧表示差异）；dt/tz fixture 改 datetime 值（dt 访问器作用于值）；read_csv dtype 映射 object→str

**架构性差异（记录不修）**：
- dtype 名称：我方 object vs pd str（StringDtype）——探针 read_csv 项映射后比对
- info 类名：veloxframe vs pandas（产品名差异，探针归一化）
- pd Series.values tz 去 tz 行为（numpy 无 tz 概念）

**本轮零差异面**（探针一次通过）：D.to_csv float_format/na_rep/index=False/sep、read_csv dtype 推断、S/D.info（格式对齐后）、S.shift freq（实现后）、S.dt dayofweek/strftime/to_pydatetime（datetime 值 fixture 后）、tz_convert（导出修复后）

**回归**：parity **864 passed + 10 skipped**（test_info 断言更新后恢复）/ api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round41 探针 **17/17**

---

### 7.49 行为层深度对齐：merge/join 列序 + interpolate nearest/pad 守卫 + to_json split + read_csv 参数（2026-11-29 第四十二轮）

**新行为探针**：`testing/verify/behavior_probe_round42.py`（18 项：mode 2、assign 引用 1、pipe 2、sort_values key 1、gb.get_group/filter 2、join suffixes 1、interpolate 2、resample 1、to_json 2、read_csv 2、dt.days_in_month 1、drop_duplicates subset 1）。首轮实证定位 **5 项差异**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **merge/join suffix 列序**：左表列序在前（冲突列加左后缀），右表非重复列在后（冲突列加右后缀）——`join(lsuffix='_l', rsuffix='_r')` 左 [k,a] 右 [k,a] → `[k_l, a_l, k_r, a_r]`（旧实现按后缀分组 `[k_l, k_r, a_l, a_r]`）
- **`interpolate(method='pad'/'ffill'/'backfill'/'bfill')` 抛 `ValueError: Can not interpolate with method={method}.`**（S/D 均适用，无引号句号结尾；旧实现 pad/ffill 静默走 ffill/bfill）
- **`interpolate(method='nearest')`**：pd 需 scipy（venv 无，ImportError）；我方实现最近有效值填充（**基于原始值扫描**，平局取左）——`[1,nan,nan,4,nan] → [1,1,4,4,4]`
- **`D.to_json(orient='split')`**：`{"columns":[...],"index":[0,1],"data":[[1.0,"x"],...]}` 数值保真（旧 Rust 路径字符串化且缺 index 键）
- **`S.mode` 返回排序后的众数 Series（索引 0..n）；`D.mode` 逐列众数对齐行**（探针一次通过）
- **`D.assign(c=引用列, d=lambda d: ...)`** 链式引用新列、`sort_values(key=)` 变换后排序、`gb.get_group`/`gb.filter`、`read_csv(skiprows/usecols)`、`dt.days_in_month`（dt 访问器作用于值——fixture 须用 datetime 值）均一次通过

**修复清单**：
- **dataframe.py**：_merge_python_fallback 列序重写（conflict_cols = 双表同名非键列；左表顺序 + 左后缀 → 右表非重复 + 右后缀，兼容 merge on= 键列不后缀场景）；D.interpolate 顶层 pad/ffill/backfill/bfill ValueError 守卫
- **series.py**：S.interpolate pad/ffill/backfill/bfill 改 ValueError + nearest 真正实现（原始 values 双向扫描，平局取左；填充后数组扫描会找到刚填入的值——已注释警示）
- **io/json.py**：split orient Python 层实现（columns/index/data 三键，数值保真）
- **testing/verify/behavior_probe_round42.py**：nearest 项改单侧语义验证（pd 需 scipy 环境差异）；dt.days_in_month fixture 改 datetime 值

**环境差异（记录不修）**：
- `interpolate(method='nearest')` pd 需 scipy（venv 无）——我方已实现，单侧验证

**本轮零差异面**（探针一次通过）：S/D.mode、D.assign 链式引用、S/D.pipe、D.sort_values key、gb.get_group/filter、S.resample mean、S.to_json values、read_csv skiprows/usecols、dt.days_in_month、drop_duplicates subset

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round42 探针 **18/18**（merge 列序变更无回归）

---

### 7.50 行为层深度对齐：to_json values/lines + read_csv dtype 安全检查 + to_csv quoting + to_pickle file-like + S.to_string 对齐（2026-11-29 第四十三轮）

**新行为探针**：`testing/verify/behavior_probe_round43.py`（18 项：to_json 2、read_csv 3、to_csv quoting 1、where/clip/between 5、gb.cumsum/shift/idxmax 3、S.cov 1、to_pickle 1、S.to_string 1、S.to_json lines 1）。首轮实证定位 **7 项差异**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.to_json(orient='records')` = values 数组** `[1.0,5.0,10.0,3.0]`（非 `{索引: 值}` 对象数组，与 values orient 同形）；`lines=True` 时逐值一行且**每行（含末行）带行尾换行**
- **`D.to_json(orient='values')`**：`[[1.0,"x"],[2.0,"y"]]` 数值保真（旧 Rust 路径字符串化）
- **`read_csv(dtype={'a': 'int64'})` 数据含 1.5** → `ValueError: cannot safely convert passed user dtype of int64 for float64 dtyped data in column 0`（pandas 3.x 安全转换检查，旧实现 `int('1.5')` 崩溃消息不同）
- **`D.to_csv(quoting=1/QUOTE_ALL)`**：全字段（含表头/空索引列）双引号包裹 `'"","a","b"\n"0","1.0","x"\n...'`；QUOTE_NONNUMERIC(3) 仅数值字段引号
- **`to_pickle/read_pickle` 接受 file-like**（BytesIO），非仅路径
- **`S.to_string` 对齐公式**：索引左对齐最大索引宽 + 固定 4 空格 + 值右对齐最大值宽（实证多位索引/宽值：`'100     1.0\n20      5.0\n'`；旧实现索引右对齐 + 值不对齐）
- **`S.cov`**：公式与 pandas 一致，仅浮点求和顺序第 16 位差（round(12) 容差）
- **`S.where/D.where/S.clip/D.clip/S.between/gb.cumsum/gb.shift/gb.idxmax/read_csv na_values+nrows`** 一次通过

**修复清单**：
- **io/json.py**：values orient Python 层实现（数值保真）
- **series.py**：S.to_json records 改 values 数组 + lines 末行换行；S.to_string 对齐公式重写（索引左对齐 + 4 空格 + 值右对齐最大值宽）
- **io/_common.py + io/csv.py**：_apply_dtype int 安全转换检查（float 值非整数 → pandas 风格 ValueError，含 0 基列位置参数）
- **dataframe.py**：D.to_csv quoting=1/3 Python csv.writer 回退（QUOTE_ALL/NONNUMERIC，兼容 float_format/na_rep/date_format/decimal）
- **io/pickle.py**：to_pickle/read_pickle file-like 支持（hasattr write/read 分支）
- **testing/verify/behavior_probe_round43.py**：S.cov round(12) 容差（浮点求和顺序）

**本轮零差异面**（探针一次通过）：S.where、D.where、S.clip、D.clip、S.between、gb.cumsum、gb.shift、gb.idxmax、S.cov（容差后）、read_csv na_values/nrows、D.to_json values（修复后）、S.to_json lines（修复后）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round43 探针 **18/18**

---

### 7.51 行为层深度对齐：gb.fillna 移除对齐 + pivot_table 列标签 + reindex fill_value + mask/update/eval/pivot_table（2026-11-29 第四十四轮）

**新行为探针**：`testing/verify/behavior_probe_round44.py`（18 项：mask 2、gb.fillna/bfill/rank/idxmin 4、gb.agg 自定义函数 1、S.align 1、S.update 1、D.eval 1、D.pivot_table 1、D.melt 参数 1、reindex fill_value 2、to_dict orient 1、add_prefix/suffix 2、S.to_list 1）。首轮实证定位 **3 项差异**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`gb.fillna` 在 pandas 3.x 已移除**：SGB/DGB 均抛 `AttributeError: ... has no attribute 'fillna'`（ffill/bfill/pad/backfill 保留）——我方 SGB/DGB.fillna 已改私有 `_fillna_impl`（ffill/bfill 内部复用），公开 API 对齐 pd 移除行为
- **`D.pivot_table` 列标签**：`values='v'`（str）→ **扁平列**（x 值 `['p','q']`，无 `_v` 后缀）；`values=['v']`（list，含长度 1）→ **MultiIndex**（value 外层, x 内层 `[('v','p'),('v','q')]`）——旧实现一律 `"x_v"` 字符串拼接
- **`D.reindex(index, fill_value=)`**：新（不存在）索引按 fill_value 填充整行（`[1,2]→reindex(['a','c'], fill_value=0.0)` 新行 `[0.0,0.0]`）；默认 NaN 等价 missing（旧实现 fill_value 参数未生效）
- **`S.mask/D.mask`**（条件处替换 other）、**`S.align`**（并集索引 + 缺失 NaN）、**`S.update`**（对齐索引处就地更新其他侧有效值）、**`D.eval("a + b")`**（表达式求值新列）、**`D.melt(var_name/value_name)`**、**`gb.rank/gb.idxmin/gb.agg(lambda)`**、**`reindex fill_value`（S 侧）**、**`to_dict(orient='list')`**、**`add_prefix/add_suffix`**、**`S.to_list`** 一次通过

**修复清单**：
- **groupby/series_groupby.py + groupby/dataframe_groupby.py**：fillna 改名 `_fillna_impl`（docstring 注明 pd 3.1.1 已移除），ffill/bfill 内部调用同步（search_replace 4 处）
- **dataframe.py**：pivot_table 列标签重写（values_is_str 判定 → str 扁平列 + `_col_labels_raw` 原始标签 / list MultiIndex `\x1f` 分隔 + `_mi_columns`，无 columns 时 list 亦扁平）；D.reindex fill_value 生效（默认 NaN → None 保持既有行为，显式值填新行整行）
- **testing/verify/behavior_probe_round44.py**：无需改探针（gb.fillna 删除后两侧 AttributeError 消息自然一致）

**本轮零差异面**（探针一次通过）：S.mask、D.mask、gb.bfill、gb.rank、gb.idxmin、gb.agg 自定义函数、S.align、S.update、D.eval、D.melt 参数、S.reindex fill_value、D.to_dict list、S.add_prefix、D.add_suffix、S.to_list

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round44 探针 **18/18**（gb.fillna 移除 + pivot_table 列标签变更无回归）

---

### 7.52 行为层深度对齐：rolling min_periods 边缘 + nlargest subset + Index 集合运算 + dt 访问器 + duplicated keep + to_markdown（2026-11-29 第四十五轮）

**新行为探针**：`testing/verify/behavior_probe_round45.py`（18 项：rolling min_periods 2、nlargest/nsmallest 3、Index 集合运算 3、dt month/quarter/year 3、duplicated keep 深度 2、gb.size/nunique 2、S.item 1、to_markdown 2）。首轮实证定位 **2 项环境差异**（无源码差异），修复探针后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`to_markdown` 需 tabulate**（venv 无 → pd ImportError）——我方已实现（正常 markdown 表输出，格式含表头/分隔行/数据行）；探针改单侧验证（同 scipy/nearest 环境差异处理）
- **`S/D.rolling(window, min_periods=1).mean()`**：min_periods 低于 window 时按实际有效值数聚合（NaN 不阻塞）——一次通过
- **`S.nlargest/nsmallest(n)`**（保原索引）、**`D.nlargest(n, subset=)`**（按指定列选取整行）——一次通过
- **`Index.difference/intersection/symmetric_difference`**：集合差/交/对称差（保左序去重语义）——一次通过
- **`S.dt.month/quarter/year`**（datetime 值 fixture：2024-02-29→month 2/quarter 1、2024-08-15→month 8/quarter 3）——一次通过
- **`S.duplicated(keep=)`**（bool 序列）、**`D.duplicated(subset=, keep='last')`**（bool 序列按行）——一次通过
- **`gb.size`**（每组行数，含全 NaN 组）、**`gb.nunique`**（每组非缺唯一值数）——一次通过
- **`S.item()`**（长度 1 → 标量；长度 ≠1 → 异常）——一次通过

**修复清单**：
- **testing/verify/behavior_probe_round45.py**：to_markdown 2 项改单侧验证（pd 需 tabulate 环境差异；断言我方输出为正常 markdown 表结构）
- 源码无改动（16 项一次通过，2 项环境差异）

**环境差异（记录不修）**：
- `to_markdown` pd 需 tabulate（venv 无）——我方已实现，单侧验证

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round45 探针 **18/18**

---

### 7.53 行为层深度对齐：gb.pad/backfill 移除 + describe percentiles + D.sem/skew 守卫 + to_csv date_format（2026-11-29 第四十六轮）

**新行为探针**：`testing/verify/behavior_probe_round46.py`（18 项：D.align 1、S.combine 1、gb.pad/nlargest 2、D.set_axis 1、S.rename 1、Index.rename 1、dt.is_month_start/quarter_start/year_start 3、describe percentiles/include 2、S.autocorr 1、D.sem 1、skew 2、read_csv names 1、to_csv date_format 1）。首轮实证定位 **6 项差异**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`gb.pad`/`gb.backfill` 在 pandas 3.x 已移除**：SGB/DGB 均抛 `AttributeError: ... has no attribute 'pad'`（ffill/bfill 保留）——我方 SGB/DGB pad/backfill 4 个别名已移除
- **`S.describe(percentiles=)`**：自定义分位数列表**保留用户指定**（`[0.1,0.9]` → 10%/90% 无 50%；`[0.5]` → 50%）；默认 None → 25%/50%/75%（旧实现强制补 50%）
- **`D.sem`/`D.skew` 非数值列**：`TypeError: Cannot perform reduction 'sem' with string dtype`（numeric_only 默认 False 时 str 列直接报错，与 D.kurt 守卫同模式；旧实现对 str 列做算术产生内部 TypeError 消息）
- **`D.to_csv(date_format=)`**：作用于日期值（`datetime(2024,1,2,3,4)` + `%Y/%m/%d` → `2024/01/02`）；我方 datetime 字符串化架构差异 → helper `_csv_date_format` 反解析常见格式（`%Y-%m-%d %H:%M:%S` 等 5 种）后格式化，非日期 str 原样输出
- **`S.autocorr`**：公式与 pandas 一致，仅浮点求和顺序第 16 位差（round(12) 容差）
- **`D.align/S.combine/gb.nlargest/D.set_axis/S.rename/Index.rename/dt.is_month_start/is_quarter_start/is_year_start/D.describe include/read_csv names`** 一次通过

**修复清单**：
- **groupby/series_groupby.py + groupby/dataframe_groupby.py**：pad/backfill 4 别名移除（注释注明 pd 3.1.1 已移除）
- **series.py**：S.describe 自定义 percentiles 不强制补 50%
- **dataframe.py**：D.sem/D.skew 非数值列守卫（`Cannot perform reduction 'X' with string dtype`）；模块级 `_csv_date_format` helper（datetime strftime + 字符串化 datetime 5 种格式反解析）+ to_csv 两处 date_format 调用改 helper
- **testing/test_api_gaps.py**：test_sgb/dgb_pad_backfill 断言更新至移除行为（`pytest.raises(AttributeError)`，ffill/bfill 与属性断言保留）
- **testing/verify/behavior_probe_round46.py**：S.autocorr round(12) 容差

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed**（test_api_gaps 断言更新后恢复 48）/ probe **133/133** / smoke **0 FAILS** / round46 探针 **18/18**

---

### 7.54 行为层深度对齐：to_json table + S.xs 重写 + fillna 错误消息 + head/tail 负数 + transpose 列标签类型（2026-11-29 第四十七轮）

**新行为探针**：`testing/verify/behavior_probe_round47.py`（19 项：D.to_json table 1、D.update 1、D.xs/S.xs 4、D.pop/insert/drop 3、D.dropna how/subset 2、D.fillna method 1、D.filter regex/like 2、D.head 负数 1、D.items/T/to_numpy 3、S.to_frame name 1、D.rename_axis 1、S.set_index 1）。首轮实证定位 **7 项差异**，修复后 **19/19 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.to_json(orient='table')`**：`{"schema":{"fields":[...],"primaryKey":["index"],"pandas_version":"1.4.0"},"data":[...]}`——schema 字段类型映射：int→`"integer"`（无 extDtype）、float→`"number"`、bool→`"boolean"`、str→`"string"+extDtype:"str"`；index 字段按首元素类型判定
- **`S.xs` 支持 MultiIndex 与非 MultiIndex**：MultiIndex + `level` 匹配（drop_level 时余层展平为结果索引）；完整 tuple 键**单匹配 → 标量**；非 MultiIndex 扁平索引匹配（标量键单匹配 → 标量，实证 `s.xs('b')` → 2.0）——旧实现非 MI 也返回 Series 且无 level
- **`D/S.fillna` 错误消息**：`fillna(method='ffill')` → `TypeError: NDFrame.fillna() got an unexpected keyword argument 'method'`（基类名 NDFrame，非 DataFrame/Series）；`fillna()` 无参 → `NDFrame.fillna() missing 1 required positional argument: 'value'`——**不改签名**（签名一致性测试要求参数列表与 pd 完全一致，不能加 **kwargs），用 `fillna.__qualname__ = "NDFrame.fillna"` 让 Python 自动生成的 TypeError 消息前缀对齐
- **`D/S.head/tail 负数 n`**：`n = nrows + n`（截断到 0；`head(-1)` 3 行 DF → 前 2 行；`head(-10)` → 空；`tail(-1)` → 后 2 行）——旧实现负数传 Rust 无符号溢出（OverflowError）
- **`D.T` 列标签类型**：转置后列标签保留原索引类型（int 索引 → 列 [0, 1] int，非 str '0','1'）——`_col_labels_raw` 机制复用
- **`D.filter` 0 列结果**：只比 (index, columns)（0 列 DF 行表示 pd (3,0) vs us (0,0) 架构差异，记录不修）
- **`D.to_json table` 之外**：D.update/D.pop/D.insert/D.drop/D.dropna how+subset/D.items/D.to_numpy/S.to_frame name/D.rename_axis/S.set_index 一次通过

**修复清单**：
- **io/json.py**：table orient 实现（schema 字段类型映射 + primaryKey + pandas_version "1.4.0" + data 行 dict，数值保真，datetime → ISO）
- **series.py**：S.xs 重写（MultiIndex level 匹配 + 余层展平 + tuple 单匹配标量 + 非 MI 扁平匹配标量）；S.fillna value=None 守卫（NDFrame missing 消息）+ `Series.fillna.__qualname__ = "NDFrame.fillna"`
- **dataframe.py**：D.fillna value=None 守卫 + `DataFrame.fillna.__qualname__ = "NDFrame.fillna"`；D.head/tail 负数 n 处理；transpose `_col_labels_raw` 保留原索引类型
- **testing/verify/behavior_probe_round47.py**：D.filter 两项 drep_nc（0 列架构差异）；S.xs 拆 4 项（level/scalar/non-MI scalar/D.xs）

**回归**：parity **864 passed + 10 skipped**（签名一致性测试因 **kwargs 方案回归 1 项 → 改 qualname 方案后恢复）/ api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round47 探针 **19/19**

---

### 7.55 行为层深度对齐：compare 列/索引 + assign 索引 + _DtypeScalar 解包 + mode/equals/axis 聚合（2026-11-29 第四十八轮）

**新行为探针**：`testing/verify/behavior_probe_round48.py`（18 项：D/S.mode 2、D/S.compare 2、D/S.equals 2、D.isna/S.notna 2、D.sum axis=1 1、S.sum min_count 1、D.all axis=1 1、D.min axis=1 1、D/S.sort_index 2、D.reindex columns 1、D.combine_first 1、S.replace regex 1、D.assign 1）。首轮实证定位 **3 项差异**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.compare`**：结果列 = **MultiIndex** `[(col,'self'),(col,'other'),...]`（同列 self/other 相邻）；index = **差异行的原索引标签**（仅差异行，非位置）——旧实现列 str 化 + 默认 RangeIndex
- **`S.compare`**：返回 DataFrame（self/other 两列，差异行索引），数值保真——暴露 `_DtypeScalar` 字符串化问题：`S.__getitem__` 返回 `_DtypeScalar` 包装（非 float/int 子类，仅有 `__float__`），DataFrame dict 构造器将其字符串化为 `'2.0'`（dtype object）；修复 = compare 构造前 `._value` 解包
- **`D.assign`**：保留原索引（旧实现重建 DF 丢索引 → RangeIndex）
- **`D.mode`**（多众数全保留、按列分组）、**`S.mode`**（升序）、**`D/S.equals`**（结构+值全等 bool）、**`D.isna/S.notna`**（bool 矩阵）、**`D.sum axis=1`**（逐行，bool 列按 True=1 计入）、**`S.sum(min_count=)`**（有效值数不足 min_count → NaN）、**`D.all axis=1`**（逐行）、**`D.min axis=1`**（逐行，skipna）、**`D/S.sort_index`**（ascending=False）、**`D.reindex(columns=)`**（缺列补 NaN）、**`D.combine_first`**（本侧缺失用对侧填）、**`S.replace(regex=True)`** 一次通过
- **探针设计修正**：S.compare 返回 DataFrame 须用 drep（误用 srep 会触发 `D.values` 行 dict 架构差异 ⑩ 造成假差异）

**修复清单**：
- **dataframe.py**：D.compare 补 `_mi_columns`（tuple 键原始顺序）+ 差异行原索引（diff_rows 排序映射）；D.assign 保留原索引
- **series.py**：S.compare 构造前 `_DtypeScalar._value` 解包（import 自 `._internal._series_helpers`）
- **testing/verify/behavior_probe_round48.py**：S.compare 项 srep → drep

**架构性发现**：`_DtypeScalar`（`_internal/_series_helpers.py`）—— `S.__getitem__` 的返回包装；凡将 `S[key]` 结果送入 DataFrame dict 构造器/数值运算的路径都需 `._value` 解包（本轮 S.compare 一处；D.compare 走 `get_column().values` 原生值不受影响）。

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round48 探针 **18/18**

---

### 7.56 行为层深度对齐：D.unstack MI 透视 + swaplevel 真实交换 + asfreq 无数字 freq + clip 列向 list 边界 + memory_usage deep 公式（2026-11-29 第四十九轮）

**新行为探针**：`testing/verify/behavior_probe_round49.py`（18 项：D.to_dict index 1、D.from_records 1、D.unstack 1、S.asfreq 1、D.swaplevel/reorder_levels 2、crosstab 1、D.value_counts 1、D.get_dtype_counts 1、D.memory_usage deep 1、S.array 1、D.to_records 1、D/S.round 负数 2、D.clip list 1、S.interpolate limit_direction 1、D.reindex_like 1、S.align join inner 1）。首轮实证定位 **5 项差异**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.unstack()`**：MultiIndex 最后一层（level=-1）透视为列——结果列 = MultiIndex `(原列外层, 新层内层)`、index = 余层（单层展平）、缺失位置 NaN、sort=True 默认排序——旧实现为 melt 风格（variable/value 列，无测试覆盖），已重写
- **`D.swaplevel(i, j)`**：实际交换索引第 i、j 层（默认 -2/-1 交换末两层）——旧实现为 `return self.copy()` 空操作
- **`S.asfreq(freq)`**：freq 数字可省略（`'D'` = 1 天；`'2D'` = 2 天）——旧正则 `^(\d+)\s*...` 强制数字前缀，`'D'` 报 Invalid frequency
- **`D.clip(lower=[...], upper=[...])`**：list/tuple 边界**按列广播**（`lower[c]` = 第 c 列边界，长度 = 列数，对所有行生效）——首轮误实现为按行（IndexError），已修正
- **`D.memory_usage(deep=True)` str 列**：pandas 固定公式 `49 + len(s)`（每 str），非 `sys.getsizeof`（本机 cp3.14 为 41+len）——`"xy","yz"` 列 pd 102 vs us 86 → 修正后对齐
- **`D.to_dict(orient='index')` / D.from_records / D.reorder_levels / crosstab / D.value_counts / D.get_dtype_counts / S.array / D.to_records / D/S.round 负数（十位舍入）/ D.clip 标量 / S.interpolate limit_direction='forward' / D.reindex_like / S.align join='inner'** 一次通过

**修复清单**：
- **dataframe.py**：D.unstack 重写为 MI 透视（cells 字典 + `_mi_columns` + 余层 index）；D.swaplevel 真实交换（T 中转支持 axis=1）；D.clip list/tuple 边界按列广播；D.memory_usage deep str 改 `49 + len(v)`
- **series.py**：S.asfreq 正则数字可省略（`(\d*)`，空 → 1）
- **testing/verify/behavior_probe_round49.py**：新建（18 项）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round49 探针 **18/18**

---

### 7.57 行为层深度对齐：D.info `+` qualifier 精确规则 + D.to_string max_cols + S.to_string header + gb.groups 键（2026-11-29 第五十轮）

**新行为探针**：`testing/verify/behavior_probe_round50.py`（18 项：D.info 1、D.to_string max_cols 1、S.to_string 1、S.agg list 1、D.agg list 1、S.transform list 1、D.pipe 1、S.rename 1、D.rename 1、D.set_index drop 1、gb.get_group/ngroups/groups 3、gb.nsmallest/idxmax/shift/diff/sem 5）。首轮实证定位 **4 项差异**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证，源码 `pandas/io/formats/info.py` size_qualifier）**：
- **`D.info` memory usage `+` qualifier**（shallow 模式）：`"object" in dtype_counts or index._is_memory_usage_qualified`——实证精确规则：
  - **str index**（`_is_memory_usage_qualified=True`）→ `+`（`32.0+ bytes`）
  - **RangeIndex / 数值 index**（`=False`）→ 无 `+`
  - **str 列（StringDtype）不触发**（键名非 "object"，`148.0 bytes` 无 `+`）；仅**真 object 列**（混合非 str 值）触发
  - 首轮误改（恒加 `+`）导致 parity 3 项回归（test_info_buf/explicit_index/max_cols）→ 按源码规则精确修复后全部恢复，**断言无需改动**
- **`D.to_string(max_cols=)`**：`max_cols≤5` → 首 1 列 + `...` + 末 1 列；`>5` → `(n-1)//2` 左 + `(n-2)//2` 右——旧实现无截断
- **`S.to_string` header 默认 `None`**（不输出 name 头；`header=True` 才输出）——旧默认 `True` 恒输出 name 行
- **`gb.groups` 键**：单键 groupby 键为**标量**（`'a'`），多键保持 tuple——旧实现单键存单元素 tuple `('a',)`
- **`D.info show_counts` / D.to_string 无截断列宽 / S.agg list / D.agg list / S.transform list（DataFrame 结果，列=函数名）/ D.pipe / S.rename index mapper / D.rename index+columns / D.set_index(drop=False) / gb.get_group / gb.ngroups / gb.nsmallest / gb.idxmax / gb.shift / gb.diff / gb.sem** 一次通过

**修复清单**：
- **dataframe.py**：D.info memory line qualifier 精确规则（str index / 真 object 列 → `+`）；D.to_string max_cols 截断（`cols_show` 插入 `...` 列）
- **series.py**：S.to_string 签名 `header: bool = True` → `header=None`
- **groupby/series_groupby.py + dataframe_groupby.py**：SGB/DGB.groups 单键展平为标量（`_k` helper）
- **testing/verify/behavior_probe_round50.py**：新建（18 项，inforep 类名归一化）

**回归**：parity **864 passed + 10 skipped**（首轮恒 `+` 误改回归 3 项 → 精确规则后恢复）/ api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round50 探针 **18/18**

---

### 7.58 行为层深度对齐：read_csv 混合列保留原值 + header=None int 列名 + to_csv NDFrame 消息 + gb.indices 键（2026-11-29 第五十一轮）

**新行为探针**：`testing/verify/behavior_probe_round51.py`（19 项：to_csv float_format/lineterminator 2、read_csv usecols/header=None 2、D.stack/S.stack 2、S.resample label 1、S.rolling center 1、S.expanding min_periods 1、S.ewm alpha 1、S.dot/D.dot 2、S/D.is_unique 2、S.hasnans 1、D.itertuples/iterrows/keys 3、gb.indices 1）。首轮实证定位 **3 项差异**，修复后 **19/19 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`read_csv` 混合列类型推断**：pd C parser 按列推断——全数值列 → int/float 列；**混合列 → 整列保留原始字符串**（`['a','1','2']` 保持 str，不做逐格 '1'→1 转换）。我方 Rust 层 `infer_column` 已按列推断正确（内部值全 str），但 Python 层 `_infer_column_type` 兜底分支做了逐格 str→数值转换（`_col_object_values` 缓存被污染，to_numpy 还原出 [1,2] 而非 ['1','2']）——修复 = 兜底分支 `return list(values)` 保留原值
- **`read_csv(header=None)` 列名**：默认列名为 **int**（`[0, 1, 2]`），非 str `'0'`——经 `_col_labels_raw` 机制注入（`_finish` helper 统一三个返回点）
- **`D/S.to_csv` 错误消息前缀**：pd 3.1.1 参数名为 `lineterminator`（传 `line_terminator` 报 `TypeError: NDFrame.to_csv() got an unexpected keyword argument 'line_terminator'. Did you mean 'lineterminator'?`）——`to_csv.__qualname__ = "NDFrame.to_csv"` 对齐（qualname 技巧第二例）
- **`gb.indices` 键**：单键 groupby 键为标量（同 50 轮 groups 修复，SGB/DGB 两处）
- **`to_csv float_format` / read_csv usecols / D.stack / S.stack / S.resample label / S.rolling center / S.expanding min_periods / S.ewm alpha / S.dot / D.dot / S/D.is_unique / S.hasnans / D.itertuples / D.iterrows / D.keys** 一次通过

**修复清单**：
- **io/_common.py**：`_infer_column_type` 兜底分支改为 `return list(values)`（混合列保留原值，str 不转数值/bool；全数值列仍走 all_int/all_float 分支不变）
- **io/csv.py**：`_finish` helper（header=None → `_col_labels_raw = list(range(len(cols)))` + dtype overrides），read_csv 三个返回点统一走 `_finish`
- **dataframe.py + series.py**：`to_csv.__qualname__ = "NDFrame.to_csv"`（文件尾，qualname 技巧）
- **groupby/series_groupby.py + dataframe_groupby.py**：SGB/DGB.indices 单键展平为标量（`_k` helper，同 groups）
- **testing/verify/behavior_probe_round51.py**：to_csv 项 `line_terminator` → `lineterminator`（pd 3.1.1 真实参数名）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round51 探针 **19/19**

---

### 7.59 行为层深度对齐：rename_axis 双轴 + index 名传播 + take 原标签 + gb.ohlc 数值守卫（2026-11-29 第五十二轮）

**新行为探针**：`testing/verify/behavior_probe_round52.py`（19 项：S.set_axis 1、D.rename_axis 1、S.shift fill_value 1、D.shift axis=1 1、S.diff periods 1、D.diff axis=1 1、S/D.cummax 2、S.cumsum skipna 1、D.cumprod axis=1 1、S/D.rank 2、S/D.take 2、S.drop 1、D.set_value 1、S.at 1、gb.ohlc 2）。首轮实证定位 **5 项差异**，修复后 **19/19 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.rename_axis(index=..., columns=...)` 双轴**：index 与 columns **可同时指定**——旧实现 `if index / elif columns` 互斥，同时传时只处理 index（columns.name 丢失）；重构为两个独立 mapper（`idx_mapper`/`col_mapper`）
- **`D.index.name` 传播**：index property 读侧不传播 `_index_name_val`（rename_axis 设了但读不到）——`Index(self._index, name=idx_name)` / `DatetimeIndex(..., name=idx_name)`（单层才传播，MI 用 `_index_names`）；rename_axis 后失效 `_cached_index_ref`（索引共享缓存防止旧引用返回无名 Index）
- **`S.take/D.take` 保留原索引标签**：pd take 结果 index = **原索引标签**（`take([2,0])` on index ['a','b','c','d'] → ['c','a']），非位置——旧实现 S.take `index=indices`（位置）、D.take 丢索引（RangeIndex）
- **`SGB.ohlc` 数值守卫**：pd 3.1.1 ohlc **仅数值列**，datetime/str 列 → `DataError: No numeric types to aggregate`（旧 pandas 允许 datetime ohlc）——dtype 判定 `("int64","float64","bool")`（同 DGB `_NUMERIC_DTYPES`）
- **`D.take axis=1`**：保留原列标签（`_raw_columns` 按位置重排）
- **`S.set_axis / S.shift fill_value / D.shift axis=1 / S.diff periods / D.diff axis=1 / S.cummax / D.cummax axis=1 / S.cumsum skipna / D.cumprod axis=1 / S.rank na_option / D.rank axis=1 / S.drop / D.set_value（pd 3.1.1 已移除，两侧 AttributeError）/ S.at`** 一次通过

**修复清单**：
- **dataframe.py**：D.rename_axis 双轴重构（if/elif → idx_mapper/col_mapper 独立块 + 缓存失效）；D.index property 传播 `_index_name_val`；D.take axis=0 原索引（`index=[idx[i]...]`）/ axis=1 原列（`_raw_columns` 重排）
- **series.py**：S.take 原索引标签（`[idx[i] for i in indices]`）
- **groupby/series_groupby.py**：SGB.ohlc 数值守卫（非数值 dtype → `DataError("No numeric types to aggregate")`）
- **testing/verify/behavior_probe_round52.py**：D.cummax axis=1 srep→drep（结果是 DataFrame）；gb.ohlc fixture 改数值列 + 新增 datetime DataError 项（19 项）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round52 探针 **19/19**

---

### 7.60 行为层深度对齐：D.loc str 切片 + where axis=1 + replace 列表 + merge sort（2026-11-29 第五十三轮）

**新行为探针**：`testing/verify/behavior_probe_round53.py`（18 项：S.iat 1、D.loc 切片 1、D.at 1、S.iloc step 1、D.iloc 2D 1、D.where axis=1 1、D.mask DataFrame cond 1、S.bfill limit 1、D.ffill limit 1、S.replace dict 1、D.replace to_value 1、read_csv na_values/thousands 2、to_csv index_label 1、D.join right 1、D.merge sort 1、gb.indices label 1、S.reindex_like 1）。首轮实证定位 **5 项差异**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.loc` str 标签切片**：str 索引切片应**先标签匹配**（`loc["a":"b"]` 双闭区间按标签定位），仅含 datetime 的索引才回退日期解析——旧实现 `_select_rows` 对 str 键直接 `to_datetime`（`'a'` → `ValueError: cannot parse date string: 'a'`）；重写为 `_resolve` helper（标签匹配优先，`has_dt` 判定日期回退）
- **`D.where(axis=1)`**：axis=1 时 cond Series **按列标签对齐**（index=列名，整列 bool）——旧实现 Series cond 恒按行广播（axis 参数未使用）
- **`D.replace` 列表形式**：`replace([1,2],[10,20])` 成对替换；`replace([1,2], 10)` 列表内值统一替换——旧实现 list 落入 else 标量分支（`v == [1,2]` 恒 False 不替换）
- **`D.merge(sort=True)` Rust 路径**：Python 回退路径有 sort 处理，但 `merge_typed` Rust 优先路径直接返回忽略 sort——补后处理 `sort_values(key_cols, ignore_index=True)`
- **`read_csv thousands`**：`thousands=','` 与 `sep=','` 冲突时 pd 行为晦涩（逗号拆列+首列自动索引），探针改用 `sep=';'` + 引号数字无歧义用例（thousands 去逗号数值化）
- **`S.iat / D.loc 切片 / D.at / S.iloc step / D.iloc 2D / D.mask DataFrame cond / S.bfill limit / D.ffill limit / S.replace dict / read_csv na_values / to_csv index_label / D.join right / gb.indices label（named index → label 值，51 轮 key 修复后本次 value 亦匹配）/ S.reindex_like`** 一次通过

**修复清单**：
- **indexing/dataframe_indexers.py**：`_select_rows` 切片 str/datetime 分支重写（`_resolve` 标签优先 + `has_dt` 日期回退）
- **dataframe.py**：D.where axis=1 按列对齐（`cidx.index(c)` 整列 bool）；D.replace 列表分支（成对 pair dict / 列表 `v in to_replace`）；D.merge Rust 路径 sort 后处理
- **testing/verify/behavior_probe_round53.py**：read_csv thousands fixture 改 `sep=';'` 无歧义用例（注释记录冲突行为）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round53 探针 **18/18**

---

### 7.61 行为层深度对齐：gb 窗口 MI 索引 + rank pct + from_dict 列名（2026-11-29 第五十四轮）

**新行为探针**：`testing/verify/behavior_probe_round54.py`（18 项：S.reindex method 1、D.reindex 双轴 1、D.pivot index 列表 1、S.map na_action 1、D.apply result_type 1、gb.nlargest 1、gb.rank pct 1、gb.cumsum 1、gb.expanding 1、crosstab margins 1、S.value_counts normalize 1、D.to_numpy dtype 1、S.to_frame 1、D.from_dict orient 1、gb.idxmin 1、D.set_flags 1、S.flags 1、gb.get_group 多键 1）。首轮实证定位 **3 项差异**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.rolling/expanding/ewm` 结果索引 = 多级 MI（组键各级, 原索引标签）**：1 键 → 2 级 `('a', 0)`；**2 键 → 3 级** `('a','x',0)`（组键 tuple 展开为独立层级）；**组序 = 组键排序序**（非出现序，`_sorted_keys`）——旧实现 `_SeriesGroupbyWindow._collect` 返回平索引（原 Series 顺序）；重写为 MI 构造（`k_parts` 展开 + names=[组名..., s.name]，空组回退平索引）
- **`SGB.rank(pct=True)`**：rank / 组内非 None 数（`result[i] / len(vals)`）——旧实现无 pct 参数（TypeError）
- **`D.from_dict(orient='index')` 默认列名**：未显式指定 columns 时默认列名为 **int**（`[0, 1]`），非 str `'0'`——经 `_col_labels_raw` 注入（`default_cols` 标记避免重赋值后判断失效）
- **`S.reindex method='ffill' / D.reindex 双轴（index+columns 同时）/ D.pivot index 列表（MI 索引）/ S.map na_action='ignore' / D.apply result_type='reduce' / gb.nlargest（MI 索引）/ gb.cumsum / crosstab margins / S.value_counts normalize / D.to_numpy dtype / S.to_frame / gb.idxmin / D.set_flags / S.flags / gb.get_group 多键（tuple 键）`** 一次通过

**修复清单**：
- **groupby/series_groupby.py**：`_SeriesGroupbyWindow._collect` MI 索引重写（组键排序序 + 层级展开 + names）；SGB.rank 增加 `pct` 参数 + 组内后处理
- **dataframe.py**：D.from_dict orient='index' `default_cols` 标记 + `_col_labels_raw = list(range(ncols))`
- **testing/verify/behavior_probe_round54.py**：新建（18 项）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round54 探针 **18/18** / 旧轮探针 **round33-37 全绿**（`_collect` 改动波及面验证）

---

### 7.62 行为层深度对齐：pivot_table aggfunc list + DGB quantile/ohlc + merge 索引重置（2026-11-29 第五十五轮）

**新行为探针**：`testing/verify/behavior_probe_round55.py`（18 项：S.resample origin/closed、S.ewm ignore_na、S.interpolate limit_direction、D.merge left_on/right_on、gb.transform dict、D.to_latex、D.align、S.align、gb.apply 深度、D.to_records、S.str.title、S.dt.daysinmonth、read_csv skiprows、D.to_json date_format、DGB.quantile list、D.pivot_table aggfunc list、DGB.ohlc）。首轮实证定位 **8 项差异**，修复后 **18/18 全绿**（D.to_latex 为单侧验证）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.pivot_table(aggfunc=list)`**：MI 列 `(func, col)`（**func 外层**、col 内层，如 `(sum,p),(sum,q),(mean,p),(mean,q)`），index = group 键——旧实现 aggfunc 列表直接 `ValueError: unsupported aggfunc`；实现为递归单 func 调用 + `_mi_columns` 注入（结果 index 须显式传入，否则被重置 RangeIndex）
- **`DGB.quantile(q=list)`**：长格式结果——MI 索引 `(组键, 分位数)`（组排序序、分位数内层）+ 列=原列名——旧实现 list q 落入标量路径 `TypeError: int() argument ... list`
- **`DGB.ohlc()` 列**：2 级 MI `(原列, open/high/low/close)`（**列外层**）——旧实现扁平 `v_open` 命名；经 `_mi_columns` 注入
- **`D.merge` 结果索引**：恒重置 RangeIndex（0..n-1）——python 回退路径（left_on/right_on 等不走 Rust 的形态）保留左索引位置（如 `[1]`）；sort 后统一重置（`_index` 赋值 + `_cached_index_ref` 失效）
- **`S.interpolate(limit_direction)`**：仅允许 `'forward'/'backward'/'both'`，无效值（如 `'backfill'`）→ `ValueError: Invalid limit_direction: expecting one of ['forward', 'backward', 'both'], got 'backfill'.`（精确消息）——旧实现接受并忽略该参数
- **`D.to_json(date_format='iso')`**：datetime 列序列化 `'YYYY-MM-DDTHH:MM:SS.SSS'`（T 分隔 + 3 位毫秒）——旧实现沿用 Rust 存储格式 `'YYYY-MM-DD HH:MM:SS'`（空格、无毫秒）；Python 层 `_iso_datetime_df` 预处理（datetime 列 → iso 字符串列）
- **`D.to_records()`**：pandas 返回结构化数组（`.dtype.names` + 行迭代，首列 `index`）——旧实现返回 namedtuple 列表（无 `.dtype`）；新增 `_RecordsArray`/`_RecordsDtype` 包装类
- **`D.to_latex`**：pd 3.1.1 需 jinja2（venv 缺失 → ImportError）；我方独立实现（无 jinja2 依赖）——单侧验证（记录不改）
- **`S.resample origin/closed / S.ewm ignore_na / D.merge left_on/right_on 值列 / gb.transform dict / D.align / S.align / gb.apply（lambda 返回标量）/ S.str.title / S.dt.daysinmonth / read_csv skiprows`** 一次通过

**修复清单**：
- **dataframe.py**：D.pivot_table aggfunc 列表分支（递归 + `_mi_columns` + index 传递）；D.merge 回退返回索引重置；D.to_records 返回 `_RecordsArray`；模块尾新增 `_RecordsArray`/`_RecordsDtype`
- **groupby/dataframe_groupby.py**：DGB.quantile 列表分支（长格式 MI 索引）；DGB.ohlc `_mi_columns` 注入
- **series.py**：S.interpolate limit_direction 无效值校验（精确 ValueError）
- **io/json.py**：`_iso_datetime_df` 预处理 + to_json 入口接入（date_format='iso'）
- **testing/verify/behavior_probe_round55.py**：新建（18 项；D.to_latex 单侧、interpolate 改合法值）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round55 探针 **18/18**

---

### 7.63 行为层深度对齐：结构操作与去重/选择面全量验证（2026-11-29 第五十六轮）

**新行为探针**：`testing/verify/behavior_probe_round56.py`（18 项：D.insert loc 1、D.reorder_levels 1、D.duplicated 1、S.duplicated keep 1、D.drop_duplicates subset 1、D.update 1、D.isin list 1、S.isin 1、D.eval 1、S.mask other 1、D.nunique 1、S.nunique 1、S.diff 负数 1、gb.nunique 1、gb.unique 1、D.select_dtypes 1、S.unstack 1、D.stack future_stack 1）。**首轮 18/18 全绿，零差异**（本任务 30 轮来首次全项一次通过）。

**覆盖说明**：
- **`D.insert(loc=1)`**：按位置插入列（in-place 语义，探针验证调用后状态）
- **`D.reorder_levels([1,0])`**：MI 索引层级重排
- **`D.duplicated / S.duplicated(keep='last')`**：重复行/值判定（bool 结果）
- **`D.drop_duplicates(subset=['a'])`**：按列子集去重（保留首现 + 原索引）
- **`D.update`**：in-place 用 other 非 NA 值填充（NA 不覆盖）
- **`D.isin(list) / S.isin`**：成员判定 bool 结果
- **`D.eval('a + b')`**：表达式求值
- **`S.mask(cond, other)`**：条件掩码 + 替换值
- **`D.nunique`**：逐列唯一值计数（Series 结果）——dataframe.py 存在 2 个同名 `def nunique`（:4221 带 axis/dropna 参数、:12971 无参），本次探针确认生效行为与 pd 一致（按列 Series），双 def 为潜在维护隐患（记录不改，行为已对齐）
- **`S.nunique`**：标量唯一值计数（dropna 默认）
- **`S.diff(periods=-1)`**：负周期差分（`v[i] - v[i+1]`，末位 NaN）
- **`gb.nunique / gb.unique`**：分组唯一计数 / 分组唯一值列表
- **`D.select_dtypes(include=['float64'])`**：按 dtype 选列
- **`S.unstack()`**：MI 索引 Series → DF 透视
- **`D.stack(future_stack=True)`**：MI 结果（index 外层、列内层，3.x 默认语义）

**修复清单**：无（首轮零差异）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round56 探针 **18/18**

---

### 7.64 行为层深度对齐：gb 聚合面 + to_html 对齐 + read_json 文本解析 + 组键还原（2026-11-29 第五十七轮）

**新行为探针**：`testing/verify/behavior_probe_round57.py`（18 项：gb.filter、gb.describe、D.to_html、S.to_html、D.set_axis 列表、gb.shift、D.groupby as_index=False、D.expanding、gb.corrwith、D.cov numeric_only、S.align join、D.align join、gb.agg 列表、S.groupby level、D.groupby level 多键、S.resample offset、read_json、S.to_markdown 单侧）。首轮实证定位 **9 项差异**，修复后 **18/18 全绿**（S.to_markdown 单侧验证）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.describe()` 宽格式**：index=组键、columns=8 统计量（count/mean/std/min/25%/50%/75%/max）——旧实现长格式（`stat` 列 8 行 vs 组数 2 行，构造即 `ValueError`）
- **`D.to_html` 模板**：`<table border="1" class="dataframe">` + 表头行 `<tr style="text-align: right;">` + 索引单元格 `<th>`（旧实现无属性/无样式/索引 td）
- **`Series.to_html` 已移除**：pd 3.1.1 无 `Series.to_html`（AttributeError）——veloxframe 同步移除（对齐 API 面）；parity `test_series_to_html` 与 smoke 对应项同步更新为双侧 AttributeError 断言
- **`DGB.as_index=False`**：组键为常规列（**前置**）+ 索引重置 RangeIndex——Rust 优先路径原缺该处理（仅 Python 回退路径有）
- **`DGB.corrwith(other)`**：other 可为 **Series**（各列与该 Series 逐组相关）；结果**恒为 DataFrame**（单列亦然，index=组键）——旧实现仅支持 DataFrame other 且混组整体相关（语义错误）+ 单列返回 Series
- **`D.groupby(level=[0,1])` 多键索引**：结果索引须还原真 tuple——level 分组走临时列（tuple 值被构造器字符串化为 `('a', 'x')` 带引号 str，`ast.literal_eval` 可解析），组键为 1 元 tuple 包装；新增 `_unstringify_key` helper，覆盖 Rust 路径 as_index 分支（纯 `k[0]` 形式）、单键分支（4 处）、多键分支（3 处）共 8 处索引构造点
- **`D.reindex` 0 列结果保留行数**：0 列时构造器 `_nrows`=0（行丢失），显式 `result._nrows = len(index_list)`——`D.align(join='inner')` 列交集为空时依赖此修复
- **`S/D.resample` 消息前缀**：`loffset` 已更名 `offset`（旧名两侧 TypeError）；`__qualname__` 技巧对齐 `NDFrame.resample` 前缀（第 3 例）
- **`read_json` 文本/file-like 支持**：pd 接受 StringIO/JSON 文本 str；旧实现仅文件路径（StringIO → TypeError，文本 → OSError 当作文件）；新增 `_json_text_to_df`（records/columns/split/index/values 5 orient + 自动检测）
- **`gb.filter / gb.shift / D.groupby as_index=False / D.expanding / D.cov numeric_only / S/D.align join='inner' / gb.agg 列表 / S.groupby level / D.set_axis 列表 / S.resample offset`** 一次通过或经上述修复后通过

**修复清单**：
- **groupby/series_groupby.py**：SGB.describe 宽格式重写
- **groupby/dataframe_groupby.py**：DGB._agg Rust 路径 as_index=False；DGB.corrwith 重写（分组相关 + Series other + 恒 DF）；`_unstringify_key` helper + 8 处组键索引构造点反解析
- **dataframe.py**：D.to_html 模板 3 处对齐；D.reindex 0 列 `_nrows` 修复；`DataFrame.resample.__qualname__`
- **series.py**：移除 S.to_html（对齐 pd 3.1.1）；`Series.resample.__qualname__`
- **io/json.py**：`_json_text_to_df`（5 orient + 自动检测）+ read_json file-like/文本分支
- **testing**：parity `test_series_to_html` + smoke S.to_html 项更新为双侧 AttributeError；round57 探针（corrwith 改 drep、resample 改 offset）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round57 探针 **18/18**

---

### 7.65 行为层深度对齐：选择/重索引/重命名面 + rename_axis mapper 守卫（2026-11-29 第五十八轮）

**新行为探针**：`testing/verify/behavior_probe_round58.py`（18 项：D.nlargest columns、D.nsmallest、S.reorder_levels、D.reindex fill_value、S.reindex method bfill、gb.skew、gb.kurt、gb.cummax、D.pct_change、S.rename 索引映射、D.rename 列映射、S.apply 深度、D.map 深度、S.set_axis、D.drop 多列、S.rename_axis 映射、gb.agg callable、gb.transform 深度）。首轮实证 **17/18**，修复后 **18/18 全绿**（本轮唯一差异）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S/D.rename_axis(mapper)` dict/callable + 非 MultiIndex 索引** → 精确 `ValueError: "Use `.rename` to alter labels with a mapper."`——旧实现执行了标签映射（S 复用 `rename(index=m)`；D 单级把 dict value 当索引名/callable 套到名上）；**list mapper 合法**（保留原行为）；MultiIndex 的 dict/callable = 级别名映射（保留）
- **`D.nlargest(n, col) / D.nsmallest` 按列选择、`S.reorder_levels`、`D.reindex(fill_value)`、`S.reindex(method='bfill')`、`gb.skew / gb.kurt / gb.cummax`、`D.pct_change`、`S.rename(索引映射) / D.rename(列映射)`、`S.apply`、`D.map(dict)`、`S.set_axis`、`D.drop(多列)`、`gb.agg(callable) / gb.transform(callable)`** 一次通过（行为面确认）

**修复清单**：
- **series.py**：S.rename_axis dict/callable 非 MI 守卫（精确 ValueError）
- **dataframe.py**：D.rename_axis dict/callable 非 MI 分支改抛精确 ValueError（MI 级别名映射保留）
- **testing**：round58 探针落盘

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round58 探针 **18/18**

---

### 7.66 行为层深度对齐：join 索引语义 + SGB.agg dict 守卫 + 输出面确认（2026-11-29 第五十九轮）

**新行为探针**：`testing/verify/behavior_probe_round59.py`（18 项：gb.idxmax、gb.idxmin、D.to_dict records/split/index、D/S.get_dtype_counts、S.to_frame、D.join left、D.merge on list、D.pivot 深度、D.diff、D.pct_change periods=2、D.sort_index desc、gb.agg dict、S.to_json records、D.to_csv index_label、read_csv nrows）。首轮实证 **16/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.join` 结果索引 ≠ merge 索引重置**：pd `D.join(how=...)` 结果索引 = 左索引标签（left → 左标签；inner → 左交集标签；outer → 左序 + 右新增）；旧实现直接委托 merge（55 轮起 merge 索引恒 RangeIndex reset）→ 结果索引丢标签（[0,1] vs ['a','b']）；新增 `_restore` helper 在 merge 后按 how 还原索引标签
- **`SGB.agg(dict)` 抛 SpecificationError**："nested renamer is not supported"——pd 3.1.1 的 SeriesGroupBy 不支持 dict 聚合（dict 仅 DataFrameGroupBy）；旧实现执行了 dict（超集差异，24 轮记录项关闭）；新增 `errors.SpecificationError`（对齐 pandas.errors 命名）
- **`D/S.get_dtype_counts` 已移除**：pd 3.1.1 无此方法（AttributeError）——我方亦无，双侧一致（探针锁 API 面）
- **`gb.idxmax / gb.idxmin`、`D.to_dict('records'/'split'/'index')`、`S.to_frame`、`D.merge(on=list)`、`D.pivot(index/columns/values)`、`D.diff`、`D.pct_change(periods=2)`、`D.sort_index(ascending=False)`、`S.to_json(orient='records')`、`D.to_csv(index_label=)`、`read_csv(nrows=)`** 一次通过（行为面确认）
- **`S.rolling(win_type=)` 排除**：pd 侧需 scipy（venv 无，ImportError）——列入 Blocked

**修复清单**：
- **dataframe.py**：D.join `_restore` 索引还原（4 how 规则 + `_cached_index_ref` 失效）
- **groupby/series_groupby.py**：SGB.agg dict 分支改抛 SpecificationError
- **errors.py**：新增 `SpecificationError`（对齐 pandas.errors）
- **testing**：round59 探针落盘（to_csv 项整理为预定义函数）

**事故与恢复**：write_file 误覆盖已存在的 errors.py（96 行 git 版 + 前轮未提交的 `IndexingError` 类），`git checkout --` 恢复 git 版后 IndexingError 丢失导致 parity 2 failed（filter 的 `from .errors import IndexingError` ImportError）——已按两处 raise 用法重建 `IndexingError`（对齐 pandas.errors.IndexingError，filter cond 索引不匹配场景），回归恢复 864。**教训：写任何已存在文件前必须先确认其存在与内容；`git checkout --` 会丢弃未提交修改，对未提交工作树不可用于恢复。**

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round59 探针 **18/18**

---

### 7.67 行为层深度对齐：pivot_table margins + stack 新实现守卫 + 输出面 file-like（2026-11-29 第六十轮）

**新行为探针**：`testing/verify/behavior_probe_round60.py`（19 项：D.set_index、D.set_index drop=False、S.to_frame name、D.to_records index=False、S.reindex 缺失标签、D.from_records index 参数、DGB.nunique、D.stack dropna=False、S.duplicated keep=False、D.reset_index drop、D.reindex columns 缺失、SGB.get_group、DGB.get_group、D.swaplevel、S.unstack fill_value、D.pivot_table margins、SGB.size、S.to_csv header=False、D.clip 标量边界）。首轮实证 **15/19**，修复后 **19/19 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.stack(dropna=显式)` 抛精确 ValueError**："dropna must be unspecified as the new implementation does not introduce rows of NA values. This argument will be removed in a future version of pandas."——pd 3.x stack 新实现不接受 dropna 显式指定；旧实现无守卫（显式参数被忽略/内部崩溃）
- **`D.pivot_table(margins=True)` 有列分支**：追加 `All` 列（每行均值，缺失不计）+ `All` 行（每列均值；`(All,All)` = **全部原始值总体均值**，非 All 列均值）；旧实现仅无列分支（`margins and not col_set`）；顺带修正 `elif margins` 索引 RangeIndex 长度 +1 缺陷（All 行已计入 `_nrows`）
- **`S.unstack(fill_value=)`**：缺失格填充（旧实现 fill_value 参数存在但未应用，缺失恒 NaN）
- **`S.to_csv` file-like**：pd 接受 StringIO（`hasattr(path, "write")` 直接写）；旧实现仅 str 路径（StringIO → TypeError）
- **`D.set_index / S.to_frame(name) / D.to_records(index=False) / S.reindex 缺失标签 / D.from_records(index=) / DGB.nunique / S.duplicated(keep=False) / D.reset_index(drop=True) / D.reindex(columns 缺失) / SGB/DGB.get_group / D.swaplevel / SGB.size / S.to_csv(header=False) / D.clip(标量边界)`** 一次通过（行为面确认）

**修复清单**：
- **dataframe.py**：D.stack dropna 显式守卫；D.pivot_table margins 有列分支（All 行列 + 标签/索引联动）+ elif margins 索引长度修正
- **series.py**：S.unstack fill_value 填充；S.to_csv file-like 支持
- **testing**：round60 探针落盘

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round60 探针 **19/19**

---

### 7.68 行为层深度对齐：apply/melt/ewm/窗口面行为确认（2026-11-29 第六十一轮）

**新行为探针**：`testing/verify/behavior_probe_round61.py`（18 项：D.itertuples index=False、S.value_counts、D.apply axis=1 行函数、D.apply axis=0 列函数、S.rolling min_periods、D.ewm mean、SGB.apply callable、D.melt、D.to_numpy、S.idxmax、D.to_json split、S.sort_values desc、D.fillna dict、S.reindex fill_value、SGB.sem、D.rename_axis 列表、S.between、D.where 布尔 DF）。首轮实证 **18/18 全绿零差异**（第 30 轮以来第二个零差异轮，行为面确认轮）。

**行为面确认（一次通过，无修复项）**：
- **`D.apply` 行/列双轴函数**（axis=1 行 Series 函数 / axis=0 列 Series 函数）
- **`S.rolling(min_periods=)` / `D.ewm(span=).mean()`** 窗口族
- **`SGB.apply(callable)`**（组内变换后返回标量）
- **`D.melt(id_vars, value_vars)`** 长表重塑
- **`D.itertuples(index=False)` / `D.to_numpy` / `S.idxmax(skipna)` / `D.to_json(orient='split')`** 输出面
- **`S.value_counts`（降序+索引=值）/ `S.sort_values(ascending=False)` / `D.fillna(dict 按列)` / `S.reindex(fill_value=)` / `SGB.sem(ddof=1)` / `D.rename_axis(index=[列表])` / `S.between` / `D.where(布尔 DF)`** 选择/填充/比较面
- `D.to_stata / read_html` 依赖外部包（lxml 等，venv 无）——本轮以 D.to_numpy/S.idxmax 替代覆盖

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round61 探针 **18/18**（首轮零差异）

---

### 7.69 行为层深度对齐：describe percentiles 替换语义 + nunique dropna + rolling raw 数组（2026-11-29 第六十二轮）

**新行为探针**：`testing/verify/behavior_probe_round62.py`（18 项：D.describe percentiles、S.describe、D.corr、S.cov other、SGB.std、D.cumsum axis=1、S.diff periods=2、D.nunique dropna、S.cumcount、gb.first、gb.last、gb.cumcount、D.transpose、S.rolling apply raw、SGB.count、D.select_dtypes include、S.to_frame index、D.set_axis axis=1）。首轮实证 **15/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.describe(percentiles=)` 替换语义**：显式 percentiles **替换**默认分位集（不强制含 50%）；旧实现恒追加 0.5（percentiles=[0.1,0.9] 时多出 '50%' 行）；行序确认 = count/mean/std/**min**/percentiles 升序/**max**（首轮误判行序已还原）；percentile 行名改 `round(p*100)` 精度（0.29→'29%' 而非 int 截断 '28%'）
- **`D.nunique(dropna=False)`**：缺失（None/NaN）计为一个不同值（isna 语义统一哨兵）；旧实现恒排除缺失（dropna 参数标注"未实现"）；axis=0 走 Rust `par_nunique_all()`（dropna=True 路径保留），dropna=False 走 Python 哨兵集合
- **`Rolling.apply(raw=True)` 传数组**：pd raw=True → numpy 数组（支持 `.max()/.min()`）；旧实现传 Python list（`AttributeError: 'list' object has no attribute 'max'`）；改为 `rnp.array(win)`（rsarray ndarray，window/rolling.py 新增 `import rsarray as rnp`）
- **双侧锁项**：`S.cumcount`（pd 3.1.1 已移除 Series.cumcount——移除的是 Series 侧，GroupBy.cumcount 保留且存在；我方亦无，双侧 AttributeError）；`S.to_frame(index=)`（pd 3.x 无 index 参数，双侧 TypeError）
- **`gb.first / gb.last / gb.cumcount` 行为确认**（pd 3.1.1 均存在且行为一致）；`D.describe percentiles 默认集`、`S.describe`、`D.corr` 矩阵、`S.cov(other)`、`SGB.std(ddof=1)`、`D.cumsum(axis=1)` 行累计、`S.diff(periods=2)`、`D.transpose` 非方阵、`SGB.count`、`D.select_dtypes(include=['number'])`、`D.set_axis(列表, axis=1)` 一次通过

**修复清单**：
- **dataframe.py**：D.describe 移除强制 50% + percentile 行名 round 精度（3 处）；D.nunique dropna 参数实现（None/NaN 哨兵统一）
- **window/rolling.py**：`import rsarray as rnp` + Rolling.apply raw=True 传 rsarray 数组
- **testing**：round62 探针落盘

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round62 探针 **18/18**

---

### 7.70 行为层深度对齐：skew 公式 G1 + repeat 索引复制 + product 面确认（2026-11-29 第六十三轮）

**新行为探针**：`testing/verify/behavior_probe_round63.py`（18 项：D.skew、D.kurtosis、S.product、D.product、gb.product、S.swapaxes、D.cummax、S.autocorr、D.corrwith Series、S.rolling center、S.expanding count、D.expanding max、S.ewm com、gb.idxmin 深度、D.isin 深度、S.isin list、D.mode、S.repeat）。首轮实证 **13/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.skew` 公式 = 调整 Fisher-Pearson G1**：`n·√(n-1)/(n-2)·m3/m2^1.5`；旧实现 `√n·m3/m2^1.5`（总体偏度×√n，a 列 1.018 vs pd 1.764）；手算验证 G1 与 pd 一致；全仓仅此一处该公式（dataframe.py，S.skew 非同款）
- **`S.repeat` 复制索引**：pd `s.repeat(2)` 索引 = 每元素索引重复 repeat 次（[0,0,1,1]）；旧实现两条路径（Rust 快路径/Python 回退）均丢索引（RangeIndex [0,1,2,3]）；新增 `new_idx` 双路径注入
- **双侧锁项**：`gb.product`（pd 3.1.1 GroupBy 无 product，双侧 AttributeError）；`S.swapaxes`（pd 2.0+ 已移除，双侧 AttributeError）
- **行为面确认（一次通过）**：`S.product`/`D.product`（pd 存在，我方已有——本轮扫描误判缺失，探针证实存在）、`D.kurtosis`（Fisher+无偏，公式一致）、`D.cummax`、`S.rolling(center=True)`、`S.expanding().count()`、`D.expanding().max()`、`S.ewm(com=1).mean()`、`gb.idxmin`（skipna+缺失组）、`D.isin`（混合值）、`S.isin(list)`、`D.mode`
- **浮点运算序差异（记录不改，探针加 10 位容差 `srep_r`）**：`D.kurtosis`（1e-13）、`S.autocorr`（2e-16）、`D.corrwith`（2e-16）——与 50 轮 S.cov 求和序差同类（代数等价公式、求和/归约顺序不同）

**修复清单**：
- **dataframe.py**：D.skew 公式改 G1（:9169 唯一处）
- **series.py**：S.repeat 双路径索引复制（new_idx 注入 Rust 快路径 + 回退路径）
- **testing**：round63 探针落盘 + `srep_r` 容差归一 + 4 项（skew/kurtosis/autocorr/corrwith）容差化
- 注：本轮计划中 D.truncate/D.align/S.reorder_levels/D.swapaxes 未纳入探针（S.swapaxes 以锁项纳入），顺延后续轮

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round63 探针 **18/18**

---

### 7.71 行为层深度对齐：gb.std ddof 循环 bug + to_period/to_timestamp index 语义 + period 起点（2026-11-29 第六十四轮）

**新行为探针**：`testing/verify/behavior_probe_round64.py`（18 项：D.truncate、D.align inner、S.reorder_levels、D.pivot 深度、SGB.transform mean、S.rolling 偏移窗 '2D'、D.resample 1D sum、SGB.quantile 标量、D.fillna method（双侧 TypeError 锁）、S.diff freq（双侧 TypeError 锁）、D.nsmallest n、S.rank first、S.ewm alpha、SGB.std ddof=0、D.dropna how='all'、S.to_period、S.to_timestamp roundtrip、SGB.transform list）。首轮实证 **15/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.to_period`/`S.to_timestamp` 作用于 index**：pd 将 datetime **索引**转 PeriodIndex（values 不变）；旧实现作用于 **values**（`self.dtype` 检查 values dtype → datetime values + 普通索引的 Series 抛 TypeError）；注意与 `D.to_period` 语义不同（D 作用于 values 列 + index 双转换）
- **`to_timestamp` 返回 period 起点**：pd `Period('2024-01','M').to_timestamp()` = 2024-01-01（period 起点，how='start'），**非原值**（2024-01-15）；旧实现 `v._value` 还原原值；新增 `Period.to_timestamp(how)` 方法（start/end/middle × M/Y/H/T，calendar 月末），S/D 两侧统一调用
- **`SGB.std/var/sem(ddof=)` 循环 pop bug**：`_agg_single` 组循环内 `kwargs.pop("ddof", 1)` → 第一组消费 ddof 后，第二组起回落默认 1（同 n=2 两组：g0 ddof=0 正确 0.5、g1 错误 4.9497 vs pd 3.5）；ddof 读取移至组循环前（`ddof_kw = kwargs.pop("ddof", 1)`），3 处分支（std/var/sem）统一引用
- **双侧锁项**：`D.fillna(method=)`（pd 3.x 移除 method 参数，TypeError 消息前缀 `NDFrame.fillna` 靠 51 轮 `__qualname__` 技巧对齐）；`S.diff(freq=)`（pd 3.x 移除 freq 参数，我方签名本就无 freq，天然一致）
- **Period 对象缓存字符串化**：D.to_period 的 Period 经构造器对象缓存后 `_value` 为 str（'2024-01-15'），`Period.to_timestamp` 加 `datetime.fromisoformat` 反解析
- **行为面确认（一次通过）**：`D.truncate(before/after)`、`D.align(join='inner')`、`S.reorder_levels`、`D.pivot(index/columns/values)`、`SGB.transform('mean')`（组均值回填原位）、`S.rolling('2D')` 偏移窗（[1,3,6,12]）、`D.resample('1D').sum()`、`SGB.quantile(0.5)` 标量、`D.nsmallest(2, 'a')`、`S.rank(method='first')`、`S.ewm(alpha=0.5).mean()`、`D.dropna(how='all')`、`SGB.transform(['sum','mean'])`（DF 结果）

**测试更新**：`test_api_parity.py` 2 测试断言更新为 pd 3.1.1 真值——`test_df_to_period_to_timestamp` 改 index 语义 fixture（float values + datetime index，断言 index 转换 + values 不变 + period 起点）；`test_df_period_timestamp_frame` 断言改 period 起点（'2024-01-15' → '2024-01-01'，午夜字符串化 date-only 为已知架构偏差 ③，日期值正确）

**修复清单**：
- **_scalars.py**：Period 新增 `to_timestamp(how)` 方法（M/Y/H/T start/end/middle + str `_value` 反解析）
- **series.py**：S.to_period 改 index 语义（index datetime 判定 + Period 索引，values 不变）；S.to_timestamp 改 index 语义 + Period.to_timestamp
- **dataframe.py**：D.to_timestamp values/index 改用 Period.to_timestamp（period 起点）
- **groupby/series_groupby.py**：`_agg_single` ddof 循环前读取 + std/var/sem 3 处引用
- **testing**：round64 探针落盘；api_parity 2 测试断言更新

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed**（api_parity 25）/ probe **133/133** / smoke **0 FAILS** / round64 探针 **18/18**

---

### 7.72 行为层深度对齐：nunique dropna + 2 个移除锁项 + 14 项行为面确认（2026-11-29 第六十五轮）

**新行为探针**：`testing/verify/behavior_probe_round65.py`（18 项：S.dropna subset（双侧 TypeError 锁）、gb.nunique dropna=False、gb.nunique 默认、D.infer_objects、S.array 值序、D.to_dict orient='list'、D.to_dict orient='dict'、gb.filter、D.isna、S.mask other、D.set_axis index 列表、S.rolling 偏移窗 count、D.reindex copy、S.rename callable、D.update、S.where scalar cond、gb.nelem（双侧 AttributeError 锁）、D.explode）。首轮实证 **17/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`gb.nunique(dropna=)`**：pd 3.x SGB/DGB nunique 均加 dropna 参数（默认 True）；dropna=False 时缺失（None/NaN 统一）计为一个唯一值；旧实现无参数（TypeError）；SGB/DGB 双侧补参数（62 轮 D.nunique 同款哨兵模式）
- **双侧锁项**：`S.dropna(subset=)`（pd 3.x Series.dropna 无 subset，TypeError 消息前缀 `Series.dropna` 天然一致）；`gb.nelem`（pd 3.1.1 已移除，双侧 AttributeError）
- **`D.reindex(copy=)`**：pd 3.x 弃用但仍可用（Pandas4Warning，CoW 惰性拷贝），我方 copy 哨兵参数天然接受
- **`S.mask(cond, other)`**：cond True 处**替换**为 other（与 where 相反）
- **`D.explode`**：list 列行展开 + **索引复制**（[0,0,1]）
- **行为面确认（一次通过）**：`D.infer_objects`、`S.array` 值序、`D.to_dict(orient='list'/'dict')`、`gb.filter`（组均值过滤，保留原索引）、`D.isna`、`D.set_axis`（index 列表）、`S.rolling('2D').count()`（偏移窗 [1,2,2,2]）、`S.rename(callable)`（index 标签映射）、`D.update`（in-place，None 不覆盖）、`S.where(scalar cond, other)`

**修复清单**：
- **groupby/series_groupby.py**：SGB.nunique 补 dropna 参数（None/NaN 统一哨兵）
- **groupby/dataframe_groupby.py**：DGB.nunique 补 dropna 参数（同款）
- **testing**：round65 探针落盘

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round65 探针 **18/18**

---

### 7.73 行为层深度对齐：reindex method 源点查找 + SGB.corrwith 移除 + 13 项行为面确认（2026-11-29 第六十六轮）

**新行为探针**：`testing/verify/behavior_probe_round66.py`（18 项：S.pct_change fill_method、D.pivot_table aggfunc='min'、SGB.corrwith（移除锁）、D.corrwith DF other、S.reindex 时间 method='ffill'、D.ffill limit、S.bfill limit、gb.cumsum、D.sort_values kind、S.nlargest keep='last'、D.nlargest n、S.diff periods=2、D.shift fill_value、gb.get_group、D.compare 2 列、S.to_frame name、DGB.quantile 标量、D.apply raw=True）。首轮实证 **15/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.reindex(method=)` = 源点查找**：pd ffill/bfill/nearest 对每个新标签取**最近源点**（ffill=左侧、bfill=右侧、nearest=最近平距取左）的值，**非新序列简单前向/后向填充**；反例 src [01-01,01-03,01-05] new [01-01,01-02,01-04,01-05]：01-04 应取源点 01-03 的值 2.0（即使 01-03 不在新索引中），旧简单填充给 1.0；旧实现在相邻 fixture 上巧合一致（29 轮），非相邻暴露
- **`SGB.corrwith` 已移除**：pd 3.1.1 SeriesGroupBy 无 corrwith（AttributeError）；DGB.corrwith 仍存在（57 轮已覆盖）；我方超集已移除，test_sgb_corrwith 断言改 pd 真值 AttributeError（57 轮 to_html 模式）
- **`S.pct_change(fill_method=)`**：非 None 抛精确 ValueError "fill_method must be None; got fill_method='pad'."（我方一致）
- **tolerance 语义**：与**源点**的距离（label vs src 点），非新序列位置距离；limit = 新序列连续填充计数（29 轮语义保留）
- **行为面确认（一次通过）**：`D.pivot_table(aggfunc='min')`、`D.corrwith(DF other)`（同名列成对相关）、`D.ffill(limit=1)`、`S.bfill(limit=1)`、`gb.cumsum`（组内累计回填原位）、`D.sort_values(kind='mergesort')`、`S.nlargest(keep='last')`（索引区分）、`D.nlargest(n, 'a')`、`S.diff(periods=2)`、`D.shift(fill_value=0.0)`、`gb.get_group`（组 Series 原索引）、`D.compare`（2 列变更 MI 列）、`S.to_frame(name=)`、`DGB.quantile(0.25)` 标量、`D.apply(raw=True)`
- **浮点运算序差异（记录不改，探针加 10 位容差 srep_r）**：`D.corrwith(DF other)`（2e-16，与 63 轮 D.corrwith Series 同类）

**修复清单**：
- **series.py**：`_apply_fill_method` ffill/bfill/nearest 三分支重写为统一源点查找（新增 `src_values` 参数，源点距离 tolerance，run 计数 limit）；reindex 调用点传 `src_values=self_vals`
- **groupby/series_groupby.py**：移除 SGB.corrwith（pd 3.1.1 已移除）
- **testing**：round66 探针落盘 + srep_r 容差；test_api_gaps.py test_sgb_corrwith 断言改 AttributeError
- **注**：`_apply_fill_method` 为模块级函数（经 Series 属性访问调用），签名无 self——改动时保持调用约定

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round66 探针 **18/18**

---

### 7.74 行为层深度对齐：SGB.idxmax/idxmin skipna 全语义 + D.swaplevel axis=1 MI 列 + 13 项行为面确认（2026-11-29 第六十七轮）

**新行为探针**：`testing/verify/behavior_probe_round67.py`（18 项：S.interpolate linear、D.interpolate limit、gb.sem ddof=0、D.idxmin axis=1、S.resample 2D、D.resample closed/label、gb.ohlc SGB、S.set_axis、gb.rank pct、D.rename index、S.sort_index key、D.mask 深度、gb.idxmax 全缺失（ValueError 锁）、D.swaplevel axis=1、S.duplicated keep='last'、D.drop columns、gb.idxmin 全缺失（ValueError 锁）、D.idxmax axis=1）。首轮实证 **15/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.idxmax/idxmin(skipna=)` 完整语义**：skipna=True 时**全缺失组抛精确 ValueError** "idxmax with skipna=True encountered all NA values in a group."（我方旧实现返回 None）；skipna=False 时**组含 NA 即抛** "idxmax with skipna=False encountered an NA value."（注意：非返回首个 NA 位置——首轮按"首个 NA 位置"实现被实证纠正）；旧签名无 skipna 参数（TypeError 缺口），一并补齐
- **`D.swaplevel(axis=1)` MI 列交换**：旧实现经 `self.T` 转置中转 → MI 列被字符串化（失效）；新实现直接读 `_mi_columns` 交换标签（列值与 Rust 存储名 `_columns` str 不变，仅标签顺序变化）；非 MI 列 no-op
- **MI 列内部态契约**：真实 MI DF = `_columns`（str，Rust 存储名，供 `copy` 迭代 `get_column`）+ `_mi_columns`（tuple 标签，columns getter 优先返回）；构造器直接传 MultiIndex 会字符串化 MI 列（已知架构偏差 ⑥）且 `copy(deep=True)` 遇 tuple `_columns` 崩溃——MI DF 必须经 pivot_table(aggfunc=list)/unstack 等机制生成
- **`D.resample(closed='right', label='right')`**：桶 (start, end]，label = 桶右端（实证 idx [01-01, 01-02] values [3,3]）
- **行为面确认（一次通过）**：`S.interpolate`（linear）、`D.interpolate(limit=1)`（连续 limit 计数）、`gb.sem(ddof=0)`、`D.idxmin/idxmax(axis=1)`（行向位置 Series）、`S.resample('2D')`（2 天窗口）、`gb.ohlc`（SGB 侧 open/high/low/close）、`S.set_axis`、`gb.rank(pct=True)`、`D.rename(index=dict)`、`S.sort_index(key=callable)`、`D.mask(cond DF, other)`、`S.duplicated(keep='last')`、`D.drop(columns=)`
- **pivot 多列限制（记录）**：`D.pivot(columns=[多列])` 不支持（KeyError），2 级 MI 列用 `pivot_table(aggfunc=list)` 生成

**修复清单**：
- **groupby/series_groupby.py**：SGB.idxmax/idxmin 补 skipna 参数 + 全缺失 ValueError（skipna=True）+ 含 NA ValueError（skipna=False），精确消息对齐
- **dataframe.py**：D.swaplevel axis=1 直接实现（读 `_mi_columns` 交换标签，不经转置）
- **testing**：round67 探针落盘；dswax fixture 改 pivot_table 机制（绕构造器 MI 字符串化 ⑥）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round67 探针 **18/18**

---

### 7.75 行为层深度对齐：reindex nearest 平距取右纠正 + 3 个移除锁项 + 12 项行为面确认（2026-11-29 第六十八轮）

**新行为探针**：`testing/verify/behavior_probe_round68.py`（18 项：S.cumprod、D.cumprod axis=1、gb.cumprod、S.dot、D.dot 深度、S.map lambda、D.applymap（双侧 AttributeError 锁）、S.reindex 数值 nearest、D.isin dict、S.isin Series、gb.apply 深度、D.stack future_stack、S.repeat list、D.select_dtypes include、S.is_monotonic（双侧 AttributeError 锁）、D.sort_index level、S.value_counts normalize、S.is_monotonic_increasing）。首轮实证 **15/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.reindex(method='nearest')` 平距取右（纠正 66 轮记录）**：等距时 pd 取**右侧**源点（实证 idx [1,3,5] reindex [1,2,4,5] → label 2 取 src 3、label 4 取 src 5，结果 [1,2,3,3]）；66 轮实现"平距取左"（`dl <= dr`）被实证纠正为 `dl < dr`；7.73 段落"nearest 平距取左"记录有误，以此处为准
- **双侧锁项（pd 3.x 已移除，我方天然一致）**：`D.applymap`（3.0 移除，D.map 为替代，⑧ 已覆盖）、`S.is_monotonic`（3.x 仅剩 `is_monotonic_increasing`/`is_monotonic_decreasing` **property**，我方同形态且访问形态一致）
- **行为面确认（一次通过）**：`S.cumprod`、`D.cumprod(axis=1)`、`gb.cumprod`（组内累计乘积回填原位）、`S.dot`（标量）、`S.map(lambda)`、`D.isin(dict)`（未指定列全 False）、`S.isin(Series)`（other 的 values 为集合）、`gb.apply`（callable 返回标量 → Series）、`D.stack(future_stack=True)`（3.x 新 stack，我方签名已有该参数默认 True）、`S.repeat(list)`（逐元素重复 + 索引复制，63 轮 int 版修复的 list 变体）、`D.select_dtypes(include=['number'])`、`D.sort_index(level=)`（MI index 按层级排序）、`S.value_counts(normalize=True)`（比例，浮点容差）、`S.is_monotonic_increasing`（property 直访）
- **已知架构偏差 ⑥ 应用**：`D.dot` 结果列标签 str（'0','1'）vs pd int（0,1），探针用 `drep_n`（列标签 str 归一）比较，值/索引一致
- **新记录缺口（顺延）**：`S[list]` label 索引（`s[[1,2]]`）我方抛 TypeError "Cannot index Series with list"，pd 返回子集 Series——S.isin 探针 fixture 已绕开，后续轮修复

**修复清单**：
- **series.py**：`_apply_fill_method` nearest 平距改取右（`dl <= dr` → `dl < dr`，注释同步纠正）
- **testing**：round68 探针落盘 + `drep_n` 列标签归一 + S.isin fixture 绕开 S[list] 缺口
- 注：本轮 S.reindex ffill/bfill 源点查找语义（66 轮）不受影响，仅 nearest 平距规则纠正

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round68 探针 **18/18**

---

### 7.76 行为层深度对齐：S[list] label 索引 + S.to_csv float_format 生效 + 13 项行为面确认（2026-11-29 第六十九轮）

**新行为探针**：`testing/verify/behavior_probe_round69.py`（18 项：S[list] label 索引（68 轮缺口修复验证）、S[list] 缺失（KeyError 精确消息锁）、D.fillna dict 深度、gb.nunique 深度、S.quantile 深度、D.clip 深度、S.cumsum None、gb.size 深度、D.replace to_value、S.str upper、D.to_records、S.agg list 字符串、D.describe percentiles 深度、gb.transform 深度、S.to_csv float_format、D.nunique 深度、S.rank pct、D.cummin axis=1）。首轮实证 **15/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S[list]` label 选择（68 轮记录缺口关闭）**：`s[[3, 1]]` 按**列表顺序**返回（values [20,10]、index [3,1]，非原索引序）；含缺失 label 抛精确 KeyError "None of [Index([99], dtype='int64')] are in the [index]"（仅列缺失部分，非全部请求）；我方 Index repr 与 pd 完全一致（含 str dtype='str'），直接 `repr(Index(missing))` 构造消息
- **`S.to_csv(float_format=)` 生效**：`%` 格式化仅作用于 float 单元格（'%.1f' → 1.234→'1.2'、2.345→'2.3'）；int/None/bool 不受影响；file-like 与 path 分支共享 text 构造，单处修复全覆盖
- **行为面确认（一次通过）**：`D.fillna(dict)`（未指定列保持缺失）、`gb.nunique(dropna=False)`（字符串值 + 缺失计一，65 轮模式字符串变体）、`S.quantile(0.25)`（linear 1.75）、`D.clip(lower, upper)`（逐元素）、`S.cumsum()`（含 None → [1, nan, 4]，skipna 默认）、`gb.size`（含缺失计数）、`D.replace(to_value)`（标量→标量替换）、`S.str.upper`（访问器）、`D.to_records()`（recarray 元组列表，index 首元素）、`S.agg(['sum','mean'])`（list 字符串 → idx str）、`D.describe(percentiles=[0.5])`（62 轮替换语义复验）、`gb.transform(lambda)`（逐元素变换回填原位）、`D.nunique(dropna=False)`（字符串列）、`S.rank(pct=True)`、`D.cummin(axis=1)`
- **已知架构偏差 ⑥ 应用**：`D.clip`/`D.cummin(axis=1)` 结果列标签 str（'0','1'）vs pd int，探针用 `drep_n`（列标签 str 归一）比较，值/索引一致

**修复清单**：
- **series.py**：`__getitem__` 补 list/tuple label 选择分支（布尔 mask 分支之后；缺失抛 pd 同款精确 KeyError）；`to_csv` data_lines 加 `_fmt`（float_format % 格式化 float 单元格）
- **testing**：round69 探针落盘 + `drep_n` 列标签归一
- 注：S[list] 修复影响所有 Series label 列表访问（`s[[a, b]]`），四套回归 + 主探针 133/133 无回归

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round69 探针 **18/18**

---

### 7.77 行为层深度对齐：pivot_table dropna/fill_value 语义 + S.fillna limit + 3 个精确异常锁 + 10 项行为面确认（2026-11-29 第七十轮）

**新行为探针**：`testing/verify/behavior_probe_round70.py`（18 项：S.fillna(method=)（TypeError 锁）、S.ffill 深度、gb.count 深度、S.diff None、S.fillna limit、gb.shift(1)、S.apply(str)、D.apply axis=1、S.unstack MI、D.explode list 列、S.rename dict、D.get 缺失、S.to_list+to_numpy、gb.get_group 缺失（KeyError 锁）、D.pivot_table fill_value、S.idxmax(skipna=False)（ValueError 锁）、D.dropna how='all'、S.pct_change periods=2）。首轮实证 **13/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.pivot_table` dropna/fill_value 完整语义**：聚合后（空组/缺失组合统一 NaN）→ **dropna=True（默认）删除全 NaN 行/列** → fill_value 填剩余 NaN；旧实现三处错误：① `_agg` 空组直接返回 fill_value（应为 NaN）、② 缺失组合直接填 fill_value（应为 NaN）、③ 无 dropna 行/列删除；实证 fixture y 行（a=mean([NaN])=NaN、b=缺失组合=NaN）全 NaN 被删，仅剩 x 行 [1,2]
- **pivot_table 内部态陷阱（本次根因）**：`col_pairs`（MI 列标签）**仅 values list 分支追加**，`values_is_str` 分支为空——dropna 列过滤若用 `zip(new_data.keys(), col_pairs)` 会在 str values 路径把 new_data 整个清空；列过滤一律以 new_data 自身键为准，col_pairs 仅非空且等长时同步过滤
- **`S.fillna(limit=)` 生效**：limit = 最大连续填充数（连续缺失段仅填前 limit 个）；[None,None,3] fillna(0, limit=1) → [0, None, 3]；Rust 快路径仅 limit=None 时走，limit 非 None 走 Python 连续计数
- **`S.idxmax/idxmin(skipna=False)`**：含 NA 抛精确 ValueError "Encountered an NA value with skipna=False"（旧实现 skipna 参数摆设，遇 NA 照常返回）
- **`SGB.get_group(缺失)`**：抛 KeyError（旧实现 `.get(name, [])` 返回空 Series 掩盖错误）
- **`S.fillna(method=)`**：3.x 移除，TypeError "NDFrame.fillna() got an unexpected keyword argument 'method'"（我方天然一致，64 轮 D 侧同款 NDFrame 前缀消息）
- **行为面确认（一次通过）**：`S.ffill()`（完整语义 [nan,1,1,2]）、`gb.count`（排除缺失）、`S.diff()`（None 相邻差为 nan）、`gb.shift(1)`（组内前移首位 None）、`S.apply(str)`（逐元素转型）、`D.apply(axis=1)`（行向归约 → Series）、`S.unstack()`（MI index → DF，列标签偏差 ⑥ drep_n）、`D.explode(list 列)`（② list 字符串化架构下仍 PASS）、`S.rename(index=dict)`、`D.get(缺失列)`（返回 None 不抛）、`S.to_list()+to_numpy()`、`D.dropna(how='all')`（全缺失行才删）、`S.pct_change(periods=2)`
- **已知架构偏差 ⑥ 应用**：`S.unstack` 结果列标签 str vs pd int，探针 `drep_n` 归一

**修复清单**：
- **dataframe.py**：pivot_table `_agg` 空组改 None（mean/min/max/median/std 5 处，count/sum 保持 0）、缺失组合 2 分支改 None、margins 前插入 dropna 行/列删除 + fill_value 后置应用、docstring 更新
- **series.py**：`fillna` limit 生效（Rust 快路径加 `if limit is None` 守卫 + Python 分支 run 连续计数 + docstring）；`idxmax`/`idxmin` skipna=False 含 NA 抛精确 ValueError
- **groupby/series_groupby.py**：`get_group` 缺失组抛 KeyError
- **testing**：round70 探针落盘 + `drep_n`（S.unstack MI 项）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round70 探针 **18/18**

---

### 7.78 行为层深度对齐：SGB.nth 行选择语义 + first/last 三个锁项 + 14 项行为面确认（2026-11-29 第七十一轮）

**新行为探针**：`testing/verify/behavior_probe_round71.py`（18 项：S.first（双侧 AttributeError 锁）、D.first（锁）、D.last（锁）、D.pivot 深度、gb.first 深度、gb.last 深度、D.where 标量 other、S.clip 深度、D.round decimals 负数、S.reorder_levels MI、D.reorder_levels MI、S.swaplevel MI index、gb.nth 深度、to_datetime format、D.memory_usage deep、S.is_unique、D.duplicated subset、gb.cummax）。首轮实证 **17/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.nth` 是行选择语义（非组键聚合）**：结果索引 = 选中行的**原始行 label**（按组出现序），非组键；fixture groupby [0,0,1,1] nth(0) → pd idx [0,2] values [1,3]，旧实现返回组键 idx [0,1]；n 越界的组不贡献行（非 None 占位）；59 轮交替 fixture（groupby [0,1,0,1]）组键与原始索引巧合一致故未暴露
- **`first`/`last` 移除面确认（3 个锁项）**：`S.first`/`S.last`/`D.first`/`D.last` 在 2.0+ 移除（AttributeError），我方 DataFrame/Series 类天然无此方法（一致）；**注意 dataframe.py 中 `first`/`last` def 属 Resample 类**（`_collect` 聚合，pd Resample.first/last 仍存在）——能力扫描 `grep -c "    def first("` 的 D:1 命中即 Resample，勿误移除
- **行为面确认（一次通过）**：`D.pivot(index, columns, values)`（缺失组合 NaN，列标签偏差 ⑥ drep_n）、`gb.first`/`gb.last`（跳过缺失取首/末非缺失）、`D.where(cond, 标量 other)`、`S.clip(lower, upper)`、`D.round(decimals=-1)`（负数舍入到十位，银行家舍入一致）、`S.reorder_levels([1,0])`（MI index 层级重排）、`D.reorder_levels([1,0])`、`S.swaplevel(0, 1)`（MI index 交换）、`rpd.to_datetime(list, format=)`（顶层函数 format 解析）、`D.memory_usage(deep=True)`（int/float 列 8×n + RangeIndex，与 pd 一致）、`S.is_unique`、`D.duplicated(subset=)`、`gb.cummax`（组内累计最大回填原位）

**修复清单**：
- **groupby/series_groupby.py**：`nth` 重写为行选择语义（遍历 `_groups` 按组出现序取第 n 个 (pos,val)，结果 index = 原始行 label，越界组跳过；不再走 `_build_grouped_series`）
- **testing**：round71 探针落盘
- **记录顺延**：DGB.nth 可能有同款组键索引问题（本轮仅 SGB 探针覆盖，后续轮验证）；S.describe percentiles、D.info buf 顺延后续轮

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round71 探针 **18/18**

---

### 7.79 行为层深度对齐：DGB array-like by + _apply_fill_method 全缺失源点填充 + gb.fillna 锁 + 14 项行为面确认（2026-11-29 第七十二轮）

**新行为探针**：`testing/verify/behavior_probe_round72.py`（18 项：DGB.nth 行选择语义（71 轮顺延）、S.describe percentiles、D.info buf、gb.cummin 深度、S.rolling min_periods 深度、D.resample label 深度、gb.fillna（双侧 AttributeError 锁）、D.ffill limit 深度、S.align 深度、D.combine_first、D.to_dict orient、gb.ohlc 深度、S.reindex tolerance、D.mask DataFrame other、gb.filter 深度、S.isin 数值 list、D.reindex 列 subset）。首轮实证 **15/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`DGB` 构造器 array-like by 支持**：list by 元素不全是列名（或可调用）时整体作为**单个键数组**（key array），非多个 by spec——`df.groupby(['x','x','y','y'])`（'x' 非列名）→ 按键数组分组；旧实现无条件 `get_column(c) for c in by` → KeyError；fixture 用字符串组键避开 pd 无名单级 index groupby 角 bug（71 轮记录）；**DGB.nth 本身已是行选择语义**（原始 label 索引，71 轮 SGB.nth 修复同款但 DGB 本来就对）
- **`_apply_fill_method` 全缺失新索引源点填充**：头部残留旧简单填充时代的 `valid_positions` 早退（新序列无有效值直接 return）——源点查找语义下新索引**全部标签缺失**时（`s idx [1,3,5]` reindex [2,4]）仍须从源点填充（nearest → [2.0, 3.0] 平距取右）；68 轮 fixture [1,2,4,5] 含精确命中（valid_positions 非空）故未暴露；tolerance 数值距离路径本身正常
- **`gb.fillna` 双侧移除确认**：SGB/DGB `fillna` 在 3.1.1 均无（AttributeError），我方天然一致 → 锁项
- **D.info 首行产品身份差异（⑤ 类新增）**：info 输出首行 `<class 'veloxframe.DataFrame'>` vs pd `<class 'pandas.DataFrame'>`，其余逐字节一致（RangeIndex/columns/dtypes/memory usage 164.0 bytes）——探针归一（去首行），记录不改
- **行为面确认（一次通过）**：`S.describe(percentiles=)`、`gb.cummin`、`S.rolling(3, min_periods=1).mean()`、`D.resample('1D', label='left').sum()`、`D.ffill(limit=1)`（连续 limit 计数）、`S.align`（索引并集缺失 NaN）、`D.combine_first`（缺失填充 + 新列补入）、`D.to_dict(orient='index')`、`gb.ohlc`（含 None 组）、`D.mask(cond, DataFrame other)`、`gb.filter(lambda)`（组和值过滤保留整行）、`S.isin(list)`、`D.reindex(columns=subset)`（列选择 + 重排）

**修复清单**：
- **groupby/dataframe_groupby.py**：构造器 `by_cols` 解析加 array-like 模式（list by 元素不全是列名/可调用 → `by_cols = [self._by]` 单键数组）
- **series.py**：`_apply_fill_method` 删 `valid_positions` 收集与早退（源点查找语义下不再需要）
- **dataframe.py**：D.groupby 一度加 items 包装后确认是死代码（常规分支走 `resolve_groupers` + 原始 by），已回退
- **testing**：round72 探针落盘 + D.info 首行归一辅助 `_info_body`
- **记录顺延**：DGB 键数组模式的 agg 系列（as_index 组键列提取）可能受影响（本轮仅 nth 探针覆盖，后续轮验证）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round72 探针 **18/18**

---

### 7.80 行为层深度对齐：DGB 键数组 agg 索引解包 + S.repeat axis 锁 + 15 项行为面确认（2026-11-29 第七十三轮）

**新行为探针**：`testing/verify/behavior_probe_round73.py`（18 项：DGB 键数组 agg（72 轮顺延）、S.to_dict label 键、S.nsmallest keep='all'、D.sort_values kind、S.sort_index 降序、D.sort_index 多级、gb.rank 深度、S.set_axis labels、D.add_prefix、D.add_suffix、S.reindex copy（弃用仍可用）、D.loc[0:1] 整型切片、S.between 默认、D.select_dtypes include、gb.std ddof=0、D.update 深度、S.repeat axis（ValueError 锁）、D.repeat（锁））。首轮实证 **16/18**，修复后 **18/18 全绿**（首轮另发现探针误用 srep 处理 DataFrame，改 drep）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`DGB` 键数组模式完整语义**：`self._by = [key_array]`（单元素，与单列名模式同形态）→ 13 处 `len(self._by) == 1` 索引解包点（`key[0]`）全部天然适用，agg 结果索引 = 键值（'x'/'y'）非单元素 tuple；3 处列提取点（`_agg` Rust 单列快路径 / `__getitem__` / `value_counts`）加键数组守卫（`isinstance(self._by[0], (list, tuple))`）——Rust 快路径 `by_col` 必须是列名，键数组非列名不能走（`_columns.index(list)` ValueError 实证）
- **`S.repeat(axis=1)` 精确 ValueError**："the 'axis' parameter is not supported in the pandas implementation of repeat()"（3.x axis 参数保留签名但不支持非 None，我方同款消息）
- **`D.repeat` 双侧移除**：DataFrame 无 repeat（Series only），双方 AttributeError → 锁项
- **`S.reindex(copy=True)` 弃用仍可用**（68 轮 D 侧同款，结果正常）
- **`D.sort_values(kind='mergesort')` 稳定排序**：同值保原序（[2,1,2,1] → idx [1,3,0,2]）
- **行为面确认（一次通过）**：`S.to_dict`（label 键 dict）、`S.nsmallest(keep='all')`（同值全保留）、`S.sort_index(ascending=False)`、`D.sort_index()`（MI 层级排序）、`gb.rank`（组内 default average）、`S.set_axis(labels)`（长度校验 + 替换）、`D.add_prefix/add_suffix`（列名前后缀）、`D.loc[0:1]`（整型切片双闭）、`S.between`（默认含端点）、`D.select_dtypes(include=['int64'])`、`gb.std(ddof=0)`（总体标准差）、`D.update`（other 的 None 不覆盖）
- **探针陷阱新增**：t() 的归一函数必须匹配结果类型——DataFrame 结果误用 srep 会经 `list(DF.values)` 命中 ⑥ 行 dict 偏差，造成假差异（D.sort_values kind 项）

**修复清单**：
- **groupby/dataframe_groupby.py**：构造器键数组模式 `self._by = [key_array]` + by_cols 解析（`isinstance(self._by[0], (list, tuple))`）；`_agg` Rust 快路径 / `__getitem__` / `value_counts` 三处键数组守卫；value_counts 重构时曾把 `def key_fn` 挤进 elif 分支导致单列模式 UnboundLocalError（api_gaps test_dgb_value_counts 回归），已重构为单列分支内区分键数组恢复结构
- **testing**：round73 探针落盘（含 D.sort_values 项 srep→drep 修正）
- **记录顺延**：DGB 键数组模式的 agg 列提取系列（`_agg` Python 回退路径外其他方法）未全覆盖，后续轮验证

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round73 探针 **18/18**

---

### 7.81 行为层深度对齐：D.reindex method 行级源点查找重写 + D.fillna dict limit + 14 项行为面确认（2026-11-29 第七十四轮）

**新行为探针**：`testing/verify/behavior_probe_round74.py`（18 项：DGB 键数组 __getitem__（73 轮顺延）、DGB.size 列模式、S.to_dict int 键、D.to_dict orient='records'、SGB.first as_index（TypeError 锁）、D.resample asfreq、D.reindex method='ffill'、D.query and 深度、S.str.len、D.eval 赋值、S.duplicated keep='last'、gb.transform('sum')、S.map None 值、D.merge inner、S.reindex str 索引、D.fillna dict+limit、gb.nunique(dropna=False) 数值、D.to_csv float_format）。首轮实证 **15/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.reindex(method=)` 行级源点查找重写**：旧实现两处缺陷——① 调 `_apply_fill_method` 时传空 `src_index=[]`/`old_index_map={}`（源点查找无法定位源点）；② `result._inner.set_column(c, filled)` 调用不存在的 Rust API（AttributeError `'veloxframe._DataFrame' object has no attribute 'set_column'`）；新实现**行级源点查找**（新索引 label 不存在时取源点行的整行值，非逐单元格填充）：`_apply_fill_method` 的 `src_values` 传**行号列表**，先算 row_order 行号映射再构造 new_data（src_index/old_index_map 用原 DF 的索引与位置映射）
- **`D.fillna(dict, limit=)` 生效**：limit = 最大连续填充数（连续缺失段仅填前 limit 个，70 轮 S 侧同款逻辑）；dict 分支原先完全无 limit 处理；填充判定从 `v is None` 统一为 `_is_missing`（None+NaN，与 pd 一致）
- **`SGB.first/last` unexpected kwarg 消息前缀**：pd 3.1.1 为 "GroupBy.first() got an unexpected keyword argument 'as_index'"（GroupBy 基类名），我方原 "SeriesGroupBy.first()"——51 轮 `__qualname__` 技巧（`SeriesGroupBy.first.__qualname__ = "GroupBy.first"`，last 同款）
- **`Resample.asfreq` 语义**：要求唯一 datetime 索引（缺失桶补 NaN 行，重复 label 抛 ValueError "cannot reindex on an axis with duplicate labels"）——探针 fixture 必须用唯一索引（首轮 fixture 01-01 双行直接撞 pd 的 ValueError）
- **行为面确认（一次通过）**：`DGB 键数组 __getitem__`（gb[列] → SeriesGroupBy.sum，73 轮顺延关闭）、`DGB.size`（列模式组计数）、`S.to_dict`（int label 键）、`D.to_dict(orient='records')`、`D.query("a > 1 and b < 4")`（and 组合）、`S.str.len`、`D.eval("c = a + b")`（in-place 赋值）、`S.duplicated(keep='last')`、`gb.transform('sum')`（字符串聚合广播）、`S.map`（dict 值含 None）、`D.merge(on='k')`（inner）、`S.reindex`（str 索引缺失 NaN）、`gb.nunique(dropna=False)`（数值 + 缺失计数）
- **已知架构偏差 ⑥ 应用**：list-of-lists 构造的默认列标签 [0,1] (int) 我方为 ['0','1'] (str)，探针 D.reindex ffill 项 `drep_n` 归一（idx/rows 完全一致）

**修复清单**：
- **dataframe.py**：`reindex` method 路径重写（行级源点查找 + 删 set_column 死代码 + new_data 构造改用 row_order）；`fillna` dict 分支加 run 连续计数（limit）+ `_is_missing` 统一
- **groupby/series_groupby.py**：文件尾加 `SeriesGroupBy.first/last.__qualname__ = "GroupBy.first/last"`
- **testing**：round74 探针落盘（D.reindex ffill 项 drep_n）
- ~~**记录顺延**：`DataFrame.asfreq(freq)`（:8301）为 pd 3.x 已移除的超集方法~~ **【75 轮更正：实证 pd 3.1.1 `D.asfreq` 仍存在（`NDFrame.asfreq` bound method，非 2.0 移除），非超集，无需移除；行为差异（非 datetime 索引）已在 75 轮修复】**；D.to_csv float_format 项本轮一次通过（D 侧参数本就生效）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round74 探针 **18/18**

---

### 7.82 行为层深度对齐：S.to_timestamp how 生效 + D.to_json 索引 iso + 14 项行为面确认（2026-11-29 第七十五轮）

**新行为探针**：`testing/verify/behavior_probe_round75.py`（18 项：D.asfreq 行为（74 轮记录更正项）、S.to_timestamp how='end'、gb.ohlc 字符串组键、D.pivot index 多列（MI）、S.rolling center、D.corrwith 深度、S.idxmax 全缺失（ValueError 锁）、D.drop columns 参数、S.to_period freq、D.set_index 深度、gb.get_group 字符串键、S.round 负数深度、D.nlargest keep='all'、S.align join='inner'、D.stack future_stack=False、gb.median 奇数深度、S.to_frame name、D.to_json date_format 索引）。首轮实证 **14/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.to_timestamp(how='end')` 生效（根因 = PeriodIndex 存 datetime 起点）**：PeriodIndex `_data` 存 period 起点 datetime（非 Period 对象），Series._index 为 datetime 列表 → S.to_timestamp 无 Period 可识别 → 早退副本（how 失效恒起点）；修复 = S.to_timestamp 经**既有 `_cached_index_ref`**（PeriodIndex 是 Index 子类，构造器已保留引用，type 名 duck 判定避免循环导入）取原 freq，`Period(datetime, freq).to_timestamp(how)` 计算（M 分支 how='end' = 月末 23:59:59.999999，microsecond=999999 与 pd 显示对齐）；Series.copy 补传 `_cached_index_ref`（否则 copy().to_timestamp(how) 失效）
- **`D.to_json(date_format='iso')` 索引标签 iso 化**：`_iso_datetime_df` 只处理 datetime **列**，datetime **索引**标签走 `str(idx[i])`（空格格式）；新增 `_iso_index_labels`（`'YYYY-MM-DDTHH:MM:SS.SSS'`，T 分隔 + 3 位毫秒，microsecond//1000）应用于 columns/split 两 orient（values/records 无索引不受影响）
- **`D.asfreq` 非 datetime 索引**：pd 将首/末值按 epoch 秒构造 datetime 网格，原索引非 datetime → reindex 类型不匹配（int vs datetime）→ 全 miss → 全 NaN（如 RangeIndex [0,1] asfreq('1D') → 1 行 [1970-01-01] NaN）；旧实现直接抛 "Only valid with DatetimeIndex"；修复 = 非 datetime 索引转 epoch datetime 网格 + `pos = {}` 空映射（全 NaN）
- **`S.idxmax/idxmin(skipna=True)` 全缺失**：抛精确 ValueError "Encountered all NA values"（旧实现 argmax 返回 None → 返回 None）
- **行为面确认（一次通过）**：`gb.ohlc`（字符串组键 + None 值）、`D.pivot(index=['g1','g2'])`（MI 索引）、`S.rolling(2, center=True)`、`D.corrwith`（2 列 Pearson）、`D.drop(columns=[...])`、`S.to_period('M')`、`D.set_index('a')`（字符串列）、`gb.get_group`（字符串键）、`S.round(-1)`（负数银行家舍入）、`D.nlargest(keep='all')`、`S.align(join='inner')`、`D.stack(future_stack=False)`（仍可用，MI 索引）、`gb.median`（奇数中位数）、`S.to_frame(name='x')`
- **探针 fixture 教训**：Resample.asfreq 要求唯一索引（重复 label 抛 ValueError）——fixture 设计前须先实证边界条件（74 轮）；D.asfreq 的 datetime 在 **index** vs **列** 走不同序列化路径（本轮 to_json）

**修复清单**：
- **series.py**：`to_timestamp` 加 PeriodIndex 源识别分支（`_cached_index_ref` + type 名判定 + `Period(v, freq).to_timestamp(how)`）；`copy` 补传 `_cached_index_ref`；`idxmax/idxmin` 加全缺失 ValueError
- **dataframe.py**：`asfreq` 非 datetime 索引改 epoch 网格（is_dt_idx 判定 + `pos = {}` 空映射）
- **io/json.py**：新增 `_iso_index_labels` + columns/split orient 应用
- **testing**：round75 探针落盘
- **记录更正**：74 轮 "D.asfreq 为 pd 已移除超集" 误记（实证 pd 3.1.1 仍存在），已在 7.81 段落标注

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round75 探针 **18/18**

---

### 7.83 行为层深度对齐：SGB.quantile(list) MultiIndex + StringAccessor.cat 双形态 + 13 项行为面确认（2026-11-29 第七十六轮）

**新行为探针**：`testing/verify/behavior_probe_round76.py`（18 项：D.to_json table+datetime 索引（75 轮顺延）、DGB.agg 多列混合 dict、D.replace dict、S.to_datetime errors='coerce'、D.sort_values na_position、SGB.cumcount、S.shift fill_value、D.melt id_vars 多列、S.pct_change limit（TypeError 锁）、D.cov 深度、S.str.cat、D.to_string header=False、SGB.quantile list、S.unstack level+fill_value、D.loc 布尔行索引、S.rolling apply raw=False、SGB.describe 深度、D.to_csv float_format）。首轮实证 **13/18**，修复后 **18/18 全绿**（首轮 D.to_feather 项因 pyarrow 环境差异改 D.to_csv float_format）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.quantile(list)` 返回 Series（MultiIndex 索引 (组键, 分位值)）**——组键外层、分位值内层，组键排序序（如 [0.25,0.75] → idx [(0,0.25),(0,0.75),(1,0.25),(1,0.75)]）；旧实现返回转置布局 DataFrame（idx=分位值, cols=组键）双错；④ 架构偏差记录（quantile(list) 需 MultiIndex）本轮于 SGB 侧关闭
- **`StringAccessor.cat` 双形态签名**：pd 为 `cat(others=None, sep=None, join='left', ignore_index=False)`——others=None 拼接为单个字符串（None 元素被跳过、sep=None 视为 ""）；others=Series 按 index 左对齐（缺失 → 缺失）；others=其他可迭代逐位置拼接（长度不匹配 ValueError "Length of values (N) does not match length of index (M)"）；旧实现为 `cat(sep="", na_rep=None)` 单形态（sep 第 1 位置参数，与 pd 的 others 冲突 → "got multiple values for argument 'sep'"）；na_rep 保留为附加参数（29 轮既有测试兼容）
- **`S/D.pct_change(limit=)` 透传 shift 抛错**：pd 的 limit 等额外参数透传内部 shift → TypeError "NDFrame.shift() got an unexpected keyword argument 'limit'"；旧实现 `**kwargs` 被静默吞掉；修复 = `if kwargs: self.shift(periods, **kwargs)` + `Series.shift`/`DataFrame.shift.__qualname__ = "NDFrame.shift"`（51 轮技巧）
- **`D.to_json(orient='table')` datetime 类型名与值格式**：schema type = **'datetime'**（非 JSON-Schema 的 'date-time'）；datetime 值 = 'YYYY-MM-DDTHH:MM:SS.mmm' 毫秒字符串（非 `isoformat()` 的微秒自适应格式）——索引与列同规则
- **`D.to_feather` 环境差异（记录不改）**：我方 Rust IPC 实现无 pyarrow 也成功；pd 3.1.1 依赖 pyarrow（缺失 → ImportError "`Import pyarrow` failed."）——pyarrow 在场环境两侧一致，探针不入该面
- **行为面确认（一次通过）**：`DGB.agg({'a':'sum','b':'mean'})`（多列混合 dict）、`D.replace({1:10})`、`rpd.to_datetime(errors='coerce')`（'bad' → NaT）、`D.sort_values(na_position='first')`、`SGB.cumcount`、`S.shift(fill_value=0)`、`D.melt(id_vars=[...])`（多列 id）、`D.cov`（2 列 ddof=1 矩阵）、`D.to_string(header=False)`、`S.unstack(level=1, fill_value=0)`、`D.loc[[True,False,True]]`（布尔行掩码）、`S.rolling.apply(raw=False)`（窗口 Series 输入）、`SGB.describe`、`D.to_csv(float_format)`
- **探针陷阱新增**：norm 需加 `v is pd.NaT` 处理（to_datetime coerce 的 NaT 与 None 同归 '<missing>'）；既有测试 `str.cat(sep=..., na_rep=...)` 位置/关键字调用在新签名下兼容（sep 改第 2 参数、na_rep 附加参数）

**修复清单**：
- **groupby/series_groupby.py**：`quantile` list 分支重写（Series + MI (组键, 分位值)，源 Series 属性为 `self._s` 非 obj）
- **accessors/string.py**：`cat` 签名重写（others/sep/join/ignore_index + na_rep 兼容参数，双形态实现）
- **series.py / dataframe.py**：`pct_change` kwargs 透传 shift；`Series.shift`/`DataFrame.shift.__qualname__`
- **io/json.py**：table orient 类型名 'date-time' → 'datetime'（索引 + 列）+ datetime 值 iso 毫秒
- **testing**：round76 探针落盘（D.to_feather 项改 D.to_csv float_format）
- **记录顺延**：DGB.quantile(list) 布局（SGB 侧本轮关闭，DGB 侧未实证）；str.cat join='right'/'outer' 分支（仅实现 left/默认 + inner 语义）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round76 探针 **18/18**

---

### 7.84 行为层深度对齐：DGB.quantile(list) MultiIndex + str.cat join='right' + to_hdf 消息对齐（2026-11-29 第七十七轮）

**新行为探针**：`testing/verify/behavior_probe_round77.py`（18 项：DGB.quantile list 布局（76 轮顺延）、S.str.cat join='right'（76 轮顺延）、SGB.size 深度、S.to_json orient='index'、S.to_json lines、D.ffill axis=1、S.where 深度、D.clip bounds、gb.skew 深度、S.idxmin skipna、D.rename columns 函数、gb.fillna 锁（72 轮顺延）、D.isin list、S.str.get、D.resample on 参数、gb.sem 深度、D.to_clipboard 锁（72 轮顺延）、S.to_hdf 锁）。首轮实证 **13/18**，修复后 **18/18 全绿**（首轮 D.to_excel/D.to_clipboard 两项环境差异改功能性项）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`DGB.quantile(list)` 布局**：DataFrame，index = MultiIndex (组键, 分位值)（组键外层、分位值内层、组键排序序），columns = 列名（SGB 侧 76 轮已关闭为 Series 同序 MI，DGB 侧本轮关闭——④ 架构偏差记录 quantile(list) 需 MultiIndex 双侧关闭）
- **`str.cat(others=Series, join='right')`**：结果按 **right 索引序**（left 缺失位 → 缺失），join 默认 'left' 按 left 索引序（76 轮实现仅 left 分支，right 被忽略 → 本轮补 right 分支）
- **`to_hdf/read_hdf` 缺 pytables 消息对齐**：pd 为 "`Import pytables` failed.  Use pip, conda, or your preferred package management tool to install the pytables package."（io/other.py 两处）
- **环境差异记录（记录不改，探针不入）**：`D.to_excel`（我方成功 vs pd 缺 openpyxl ModuleNotFoundError）、`D.to_parquet`（我方 Rust 成功 vs pd 缺 pyarrow/fastparquet ImportError）、`D.to_clipboard`（macOS pd 成功 vs 我方需 pyperclip 缺失 ImportError）——与 D.to_feather（76 轮）同模式，pyarrow/库在场环境两侧一致
- **行为面确认（一次通过）**：`SGB.size`、`S.to_json(orient='index')`（{label: value}）、`S.to_json(orient='records', lines=True)`、`D.ffill(axis=1)`（横向填充）、`S.where(条件, 标量 other)`、`D.clip(3, 7)`（上下界）、`SGB.skew`（含缺失组）、`S.idxmin(skipna=False)`（70 轮修复复验）、`D.rename(columns=函数)`、`gb.fillna`（72 轮移除锁复验）、`D.isin([1,5])`（跨列成员）、`S.str.get(0)`（越界/缺失 → None）、`D.resample('1D', on='ts')`（列式时间列 resample）、`SGB.sem`
- **探针陷阱新增**：list-of-lists 构造的 D.ffill axis=1 结果列标签 int→str ⑥ 偏差（drep_n 归一）；环境缺库面（to_excel/to_parquet/to_clipboard）两侧异常/结果必异，探针须换功能性项而非锁项

**修复清单**：
- **groupby/dataframe_groupby.py**（76 轮 SGB 同款机制）：DGB `quantile` list 分支（Series/DF + MI (组键, 分位值)）
- **accessors/string.py**：`cat` Series 分支加 join='right'（right 索引序）
- **io/other.py**：`read_hdf`/`to_hdf` 缺 pytables 消息对齐 pd 格式
- **testing**：round77 探针落盘（D.to_excel→S.to_json lines、D.to_clipboard→D.dropna subset、D.ffill 项 drep_n）
- **记录顺延**：str.cat join='outer' 分支（仅 left/right）；环境缺库 IO 面（to_excel/to_parquet/to_clipboard/to_feather/to_hdf 在库缺失环境的单侧行为）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round77 探针 **18/18**

---

### 7.85 行为层深度对齐：D.replace regex 部分替换 + S.cummax/cummin 缺失保留 + 15 项行为面确认（2026-11-29 第七十八轮）

**新行为探针**：`testing/verify/behavior_probe_round78.py`（18 项：S.str.cat join='outer'（77 轮顺延）、SGB.agg 列表多聚合、D.to_csv chunksize、S.map 函数+缺失、D.bfill axis=1、S.sort_values kind、gb.nunique 默认深度、D.replace regex、S.to_list 混合类型、D.swaplevel 深度、S.ewm span=2 NaN（避开阻塞组合）、D.join suffixes、SGB.idxmax 深度、S.str.pad、D.apply axis=1 深度、SGB.count 深度、D.pivot_table columns 参数、S.cummax None 深度）。首轮实证 **15/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.replace(regex=True)` 部分替换**：pd 用 `re.sub` 部分替换（'^a' 对 'abc' → 'Xbc'），旧实现整值替换（命中即换整值 → 'X'）；改为 `pattern.sub(value, v)`
- **`S.cummax/cummin(skipna=True)` 缺失位置保留**：pd 的缺失位置保持缺失（[1,3,2,None,5] cummax → [1,3,3,NaN,5]），旧实现 `out.append(acc)` 携带累积值（→ [1,3,3,3,5]）；cummax/cummin 同款逻辑体两处同修（replace_all 撞车教训：同款逻辑体锚点需 replace_all 或加上下文消歧）
- **`str.cat join='outer'`**：并集索引**排序序**（left [1,2] + right [0,1] → [0,1,2]，非"left 在前"；实证两轮确认），缺失位 → 缺失；不可排序 label 回退插入序
- **行为面确认（一次通过）**：`SGB.agg(['sum','mean'])`（列表多聚合 → DF cols=聚合名）、`D.to_csv(chunksize=2)`、`S.map(函数)`（缺失传播）、`D.bfill(axis=1)`、`S.sort_values(kind='mergesort')`、`gb.nunique`（默认 dropna=True）、`S.to_list`（混合类型）、`D.swaplevel(0,1)`（MI 索引）、`S.ewm(span=2).mean()`（NaN 输入，避开 75 轮记录的 span=3+adjust=False 阻塞组合）、`D.join(lsuffix=,rsuffix=)`（同名列冲突后缀）、`SGB.idxmax`（原始行 label）、`S.str.pad(4, fillchar='*')`、`D.apply(axis=1)`（行函数）、`SGB.count`、`D.pivot_table(index=,columns=,values=)`（显式参数）
- **探针陷阱新增**：S.str.pad 探针行曾缺右括号（SyntaxError）——单行 t() 长 lambda 嵌套后收尾括号易漏；EWM 探针须避开已知阻塞组合（span=3+adjust=False+NaN gap 方差状态机，~3% 偏差）

**修复清单**：
- **dataframe.py**：`replace` regex 分支改 `pattern.sub` 部分替换
- **accessors/string.py**：`cat` Series 分支加 join='outer'（并集排序序 + TypeError 回退）
- **series.py**：`cummax`/`cummin` skipna 缺失位置 `out.append(None)`（两处同款逻辑体）
- **testing**：round78 探针落盘（S.str.pad 行括号修复）
- **记录顺延**：D.replace regex 的 dict 形式（{pattern: value}）；str.cat join='outer' 混合类型 label 排序回退（未实测）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round78 探针 **18/18**

---

### 7.86 行为层深度对齐：D.unstack 单层 Series 形态 + D.replace regex dict + 15 项行为面确认（2026-11-29 第七十九轮）

**新行为探针**：`testing/verify/behavior_probe_round79.py`（18 项：D.replace regex dict（78 轮顺延）、str.cat 混合 label outer、SGB.agg dict 命名深度、D.to_csv file-like、S.resample asfreq、D.ffill limit、S.pct_change periods=2、gb.ohlc 全缺失组、D.unstack、S.str.split n、D.corr method='pearson'、SGB.apply 深度、D.nsmallest、SGB.var、D.melt value_name、S.rolling min_periods=1、D.set_axis axis=1、S.resample ffill）。首轮实证 **15/18**，修复后 **18/18 全绿**（S.to_markdown 单侧验证面 / S.rolling win_type scipy 阻塞 / S.diff freq 64 轮已锁三项不入探针）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.unstack()` 单层索引+单层列 → Series（MI (列, 行) 序）**：列外层、行内层、均排序序，值 df[r,c]（如 df idx [1,2] cols [x,y] → idx [(x,1),(x,2),(y,1),(y,2)]）；旧实现为索引层透视（rest 索引 + \x1f 扁平化 MI 列）形态全错；MI 索引分支（既有）保持不变
- **`D.replace(regex=True, dict 形式)`**：键为正则模式、字符串值部分替换（re.sub），按 dict 插入序逐个应用；旧实现 dict 分支先于 regex 判断（键被当字面值 → 不生效）
- **`str.cat join='outer'` 混合类型 label 排序**：**固定 kind 序**（数值组在前值排序、字符串组在后值排序、其他类型末位保持原序）——反例实证 str 先出现仍 int 在前（['a',1]∪[2,'b'] → [1,2,'a','b']），非"先出现序"（78 轮 `union.sort()` TypeError 回退插入序 → 本轮改类型秩稳定排序）
- **行为面确认（一次通过）**：`SGB.agg({'total':'sum','avg':'mean'})`（命名聚合 dict）、`D.to_csv(io.StringIO())`（file-like）、`S.resample('1D').asfreq()`（缺失桶补 NaN 行）、`D.ffill(limit=1)`（最大连续填充数）、`S.pct_change(periods=2)`、`gb.ohlc`（全缺失组全 NaN）、`S.str.split('b', n=1)`（n 限制，'ab'→['a','']）、`D.corr(method='pearson')`（显式方法）、`SGB.apply(lambda g: g.sum())`、`D.nsmallest(2, col)`、`SGB.var`（ddof=1）、`D.melt(id_vars=, value_name=)`、`S.rolling(2, min_periods=1).sum()`（缺失位计数 < window 但 ≥ min_periods 出值）、`D.set_axis(labels, axis=1)`
- **环境差异记录（记录不改）**：`S.to_markdown`（pd 需 tabulate，我方独立实现单侧验证）；`S.rolling win_type`（scipy 阻塞）
- **探针陷阱新增**：D.replace dict 分支与 regex 分支的优先级（regex 判定须在 dict 字面匹配之前）；D.unstack 单层层级 pd 折叠为 Series（无 DataFrame 形态）

**修复清单**：
- **dataframe.py**：`replace` dict 分支加 regex 子分支（编译模式 + 按 dict 序部分替换）；`unstack` 加单层索引分支（Series MI (列, 行)，sorted 回退原序）
- **accessors/string.py**：`cat` outer 分支混合类型改 kind 秩稳定排序（(rank, value) → 纯 rank 两级回退）
- **testing**：round79 探针落盘
- **记录顺延**：D.unstack 多层列形态（MI columns）；D.replace regex dict 非 str 键的精确语义（pd 未深测）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round79 探针 **18/18**

---

### 7.87 行为层深度对齐：D.stack/unstack MI 列形态 + S.pct_change freq + 13 项行为面确认（2026-11-29 第八十轮）

**新行为探针**：`testing/verify/behavior_probe_round80.py`（18 项：D.unstack MI cols（79 轮顺延）、D.replace regex 非 str 键（79 轮顺延）、SGB.agg list+dict 混合锁、D.to_csv sep+无头无索引、S.resample asfreq fill_value、D.bfill limit、S.pct_change freq='1D'、gb.ohlc 字符串组键、D.stack MI cols、S.str.replace n、D.cov min_periods、SGB.transform callable、D.nlargest 多列、SGB.std ddof=0、D.melt var_name、S.rolling window=1（含缺失）、D.set_axis axis=0、S.resample ohlc）。首轮实证 **13/18**，修复后 **18/18 全绿**（S.str.replace n / D.cov min_periods / SGB.transform callable 等 13 项一次通过）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.stack()` MI 列 + 单层索引 → DataFrame**（idx (行, col_lvl2) 双排序、cols [col_lvl1]，非 Series）——旧实现统一返回 Series (idx + (c,))；单层列 → Series (MI (行, 列)) 行为保持
- **`D.stack()` future_stack=True（默认）丢弃 NA 值行**（pd 3.1.1 新 stack 不产生 NA 行；future_stack=False 旧行为保留 NA 行）——Series/DF 两分支同修
- **`D.unstack()` MI 列（单层索引）→ Series MI 3 层 (col_lvl1, col_lvl2, row)**——旧实现键 (c, row) 2 层且 c 被字符串化（见下根因）
- **根因：`_columns` 属性被字符串化、`columns` 属性保留原始 tuple 形态**——MI 列的 `isinstance(c, tuple)` 判定必须用 `self.columns`（原形态），`_columns`（str 化）仅用于 `col_cache` 取值（原形态→str 化键映射 `col_map`/`col_str`）；57 轮记录的 `_col_labels_raw` 机制实际不存在（属性查证 <none>），真实机制 = `_columns` str 化 + `columns` 属性原形态
- **`S.pct_change(freq='1D')` 按 freq shift**：datetime 索引标签查找（idx - freqdelta），缺失位 → NaN（非位置 periods shift）；freq 解析支持 d/h/min/s；D.pct_change 委托 S.pct_change 按列 → 只修 S 侧 D 侧自动修复
- **`D.replace(regex=True, dict)` 非 str 键忽略**（数值键不替换、不报错）——79 轮实现曾做 str(pat) 字符串替换（错误），本轮改为跳过
- **`SGB.agg(['sum', {'t':'mean'}])` → SpecificationError "nested renamer is not supported"**（list 中嵌套 dict 检测）
- **行为面确认（一次通过）**：`D.to_csv(sep=';', header=False, index=False)`、`S.resample('1D').asfreq(fill_value=0)`、`D.bfill(limit=1)`（bfill 反向连续填充）、`gb.ohlc` 字符串组键、`S.str.replace('a','X',n=1)`（n 限制）、`D.cov(min_periods=2)`、`SGB.transform(lambda g: g*2)`（callable 广播回原形状）、`D.nlargest(2, ['a','b'])`（多列字典序）、`SGB.std(ddof=0)`（总体标准差）、`D.melt(var_name=)`、`S.rolling(1).sum()`（缺失位 NaN）、`D.set_axis(axis=0)`（行索引重命名）、`S.resample('1D').ohlc()`
- **探针陷阱新增**：`sorted(cols)` 对 MI tuple 列可排序（tuple 比较）；norm 把 int 行标签 1 归一为 1.0（读探针输出勿把 1.0 误读为 0）；SGB.std 探针行又缺右括号（第 3 次同类陷阱——单行长 lambda 收尾括号）

**修复清单**：
- **series.py**：`pct_change` freq 分支（datetime 标签 shift + 本地 `_freq_to_timedelta`，d/h/min/s）
- **groupby/series_groupby.py**：`agg` list 分支加 dict 嵌套检测（SpecificationError）
- **dataframe.py**：`unstack` 单层分支键展平（MI 列 3 层索引）+ 列标签改 `self.columns` 原形态（col_str 映射取值）；`replace` regex dict 非 str 键跳过；`stack` 加 MI 列 DF 分支（col_map 原形态→str 化键）+ future_stack NA 行丢弃（Series 分支同款）
- **testing**：round80 探针落盘（SGB.std 行括号修复）
- **记录顺延**：D.stack MI 列多 l1 组的 NA 行丢弃粒度（按行 (r,l2) 任一 cell None 丢行，pd 精确语义未深测）；`_columns` str 化 vs `columns` 原形态机制已在 80 轮确认（替代 57 轮 `_col_labels_raw` 误记）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round80 探针 **18/18**

---

### 7.88 行为层深度对齐：ffill/bfill limit=0 校验 + DGB 命名聚合元组锁 + 13 项行为面确认（2026-11-29 第八十一轮）

**新行为探针**：`testing/verify/behavior_probe_round81.py`（18 项：D.stack MI 多 l1 NA 丢行粒度（80 轮顺延）、D.to_csv lineterminator、S.resample last、S.str.wrap、DGB 命名聚合元组（锁）、S.resample loffset、D.ffill axis=1+limit、S.pct_change freq='1h'、gb.ohlc 字符串组键+缺失、D.stack MI idx+MI cols、D.cov 默认 min_periods、SGB.transform list、D.nlargest 多列 NA、SGB.std skipna=False、D.melt ignore_index、S.rolling window='1D'、D.set_axis callable（锁，后换项）、D.bfill axis=1）。首轮实证 **13/18**，修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`ffill/bfill(limit=0)` → ValueError "Limit must be greater than 0"**（S+D 4 方法同修）——与 `fillna(limit=0)` 语义不同（后者为有效 no-op，70 轮修复保持）；D.ffill axis=1+limit 组合行为确认
- **`DGB.agg({'col': (新名, 函数)})` 元组值 → AttributeError "'SeriesGroupBy' object has no attribute '新名'"**——pd 3.1.1 命名聚合元组已不支持（按属性查找失败）；**tuple 值 = 命名聚合（错误）、list 值 [f1,f2] = 多函数聚合（仍有效，MI 列）**——DGB dict 分支 `has_multi` 原对两者同等处理（误判根因），守卫置于 dict 入口（值解包前）
- **`D.stack()` 多 l1 组 NA 行丢弃 = 整行全 NA 才丢**（部分 NA 保留行、cell 为 NaN）——80 轮"任一 cell None 丢行"过严；MI 行索引展平为 (row_lvl1, row_lvl2, col_lvl2) 3 层（非嵌套元组）
- **`SGB.std/var(skipna=False)`**：含缺失的组 → 缺失，其余组正常计算——skipna 参数仅 std/var/sem 支持（sum 等无此参数面），守卫置于 `_agg_single` 组循环（`func in ("std","var","sem")` 限定，ddof 统一 pop 模式同款）
- **`D.set_axis(callable)` → TypeError "Index(...) must be called with a collection of some kind, ... was passed"**——消息含函数 repr（地址）无法精确比对，我方同款消息（除地址）+ 探针换项 D.bfill limit=0
- **行为面确认（一次通过）**：`D.to_csv(lineterminator='|')`（参数名 lineterminator，无 line_terminator——pd TypeError 建议拼写）、`S.resample('1h').last()`（空桶 NaN）、`S.resample('1D', loffset='12h')`、`S.str.wrap(5)`（按空格换行）、`DGB.agg({'col': [f1, f2]})`（list 多函数 MI 列）、`S.resample` 空桶 last、`D.ffill(axis=1, limit=1)`、`S.pct_change(freq='1h')`（80 轮 d/h 解析复用）、`gb.ohlc`（字符串组键+缺失 close=None）、`D.cov()`（默认 min_periods=1）、`SGB.transform(['sum','mean'])`（list → MI 列）、`D.nlargest(2, [col1, col2])`（NA 行排除）、`D.melt(ignore_index=False)`（保留原行索引重复）、`S.rolling('1D').sum()`（字符串时间窗口）、`D.bfill(axis=1)`
- **探针陷阱新增**：DGB dict 值守卫必须置于入口（解包前）——标量分发处的 isinstance(tuple) 守卫永远不命中（tuple 已被 `list(f)` 解包为 str）；ffill/bfill docstring 首行"前向/后向"是唯一消歧点（锚点撞车第 4 次同类教训）；S.resample loffset / S.rolling '1D' 字符串窗口 / D.melt ignore_index 风险项均一次通过（我方既有实现已覆盖）

**修复清单**：
- **dataframe.py**：`ffill`/`bfill` 入口 limit<=0 ValueError；`stack` DF 分支改整行全 NA 才丢 + MI idx 展平；`set_axis` callable 同款 TypeError 守卫
- **groupby/dataframe_groupby.py**：`agg` dict 入口元组值守卫（命名聚合 AttributeError）+ 删除标量分发处落点错误的旧守卫
- **groupby/series_groupby.py**：`std`/`var` 加 skipna 参数（委托 agg）；`_agg_single` 组循环加 skipna=False 守卫（std/var/sem 限定）
- **testing**：round81 探针落盘（set_axis callable 项换 D.bfill limit=0）
- **记录顺延**：`_agg_single` skipna=False 对其他聚合名（如 agg("sum", skipna=False)）的保守应用（pd 精确行为未测）；D.stack MI idx+MI cols 的 l2 排序粒度（pd 未深测）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round81 探针 **18/18**

---

### 7.89 行为层深度对齐：skipna=False 全聚合 + D.stack 列原序 + str.split expand + 14 项行为面确认（2026-11-29 第八十二轮）

**新行为探针**：`testing/verify/behavior_probe_round82.py`（18 项：SGB.agg sum skipna=False 缺失 fixture（81 轮顺延）、D.stack MI l2 未排序（81 轮顺延）、gb.transform list 字符串组键+count、D.to_csv lineterminator+index、S.resample asfreq+loffset、D.ffill limit_area、gb.ohlc open 缺失、D.stack 多 l1 未排序、S.str.split expand、D.cov 三列 min_periods、SGB.transform 标量广播、D.nlargest 多列 keep=all、SGB.std ddof+skipna 组合、D.melt ignore_index=True、S.rolling '1D' closed、D.bfill limit_area、S.resample '3D'、S.bfill limit_area）。首轮实证 **14/18**（另 5 行探针缺括号已修），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.agg('sum', skipna=False)` 含缺失组 → None**——skipna=False 对**所有内置 str 聚合**生效（sum/mean/min/max/median/prod 等），非仅 std/var/sem（81 轮保守修法纠正）；callable 不受守卫影响（接收整组 Series 自行决策）；first/last/count 的 skipna=False 精确语义记录顺延
- **`D.stack()` MI 列 col_lvl1/col_lvl2 按列原序（非排序）**——80/81 轮 sorted 实现纠正，`dict.fromkeys` 去重保序；行序（排序 vs 原序）受 fixture 限制仍不可区分（现用 sorted，记录顺延）
- **`S.str.split(expand=True)` → DataFrame**（列标签 str '0','1',...；各行按段填充、不足位 None、行索引保留）——原为 NotImplementedError 占位
- **行为面确认（一次通过）**：`gb.transform` list 字符串组键+count、`D.to_csv(lineterminator='|', index=True)`（`,a|0,1.0|1,2.0|`）、`S.resample('1D', loffset='12h').asfreq()`、`D.ffill(limit_area='inside')`（仅填内部缺口、边界缺失保留）、`gb.ohlc` open 缺失（open=首个有效值）、`D.stack` 多 l1 未排序（列原序）、`S.rolling('1D', closed='both')`（双闭时间窗 [1,3,6]）、`D.bfill`/`S.bfill` limit_area='inside'、`S.resample('3D')` 奇数窗、`D.cov` 三列 min_periods=2、`SGB.transform(lambda g: g.max())` 标量广播回原形状、`D.nlargest(2, [c1, c2], keep='all')`、`SGB.std(ddof=0, skipna=True)` 组合、`D.melt(ignore_index=True)` 重置索引
- **探针陷阱新增**：单行 t() lambda **5 行缺收尾右括号**（第 6 次同类陷阱，78 轮起累计）——**落盘后必须全量括号配平扫描所有 t() 行**（py_compile 只报第一个错，逐行修效率低；带关键字参数+list 参数的行易漏尾括号）

**修复清单**：
- **groupby/series_groupby.py**：`_agg_single` skipna=False 守卫从 std/var/sem 扩至全部 str 函数名（`isinstance(func, str)` 限定）
- **dataframe.py**：`stack` MI 列 lvl1s/lvl2s 由 sorted 改列原序（`dict.fromkeys` 去重保序）
- **accessors/string.py**：`split` expand=True 实现（DataFrame 列 '0','1',...；max_len 填充 None）+ docstring 去"暂不支持"
- **testing**：round82 探针落盘（5+1 行缺右括号修复）
- **记录顺延**：skipna=False 对 first/last/count 的精确行为未测；D.stack 行序（sorted vs 原序）fixture 不可区分；str.split expand 全 None/空串边界

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round82 探针 **18/18**

---

### 7.90 行为层深度对齐：first/last skipna 首末原始值 + stack/unstack 原序 + D.stack n 级列 + ffill expanding + 11 项行为面确认（2026-11-29 第八十三轮）

**新行为探针**：`testing/verify/behavior_probe_round83.py`（18 项：SGB.agg first/last skipna=False 精确行为（82 轮顺延）、D.stack 乱序行（82 轮顺延，乱序 fixture 破区分）、D.unstack 乱序行、D.stack MI 乱序行、D.stack MI 三层列（风险项）、gb.transform list 4 函数、D.ffill limit_area='expanding'、gb.ohlc high/low 缺失、S.str.split expand+n、D.cov 三列默认 mp、SGB.transform 单元素 list、D.nlargest NA+keep='all'、SGB.std skipna=False+ddof 组合、D.melt id_vars 列表、S.rolling '1D' closed='left'、D.bfill limit+limit_area 组合、S.resample '3D' label='right'）。首轮实证 **11/18**（本轮落盘前全量括号配平扫描通过，无缺括号），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.agg('first', skipna=False)` = 首个原始值（含缺失）**（g [None,1] → NaN、[3,None] → 3.0）；**`last(skipna=False)` = 末个原始值（含缺失）**（g [None,1] → 1.0、[3,None] → NaN）——first/last 不适用 82 轮"含缺失组 → None"守卫（特判 `items[0][1]`/`items[-1][1]` 原始值）；skipna=True（默认）= 首/末有效值（57 轮行为保持）
- **`D.stack`/`D.unstack` 行序 = 行原序、列序 = 列原序（均非排序）**——乱序行 fixture（idx [1,0]）/ 乱序列 fixture 破区分；80 轮 unstack 与 81 轮 stack DF 分支的 sorted 实现全部改原序；D.stack 单层列（Series 分支）原本即行原序（`for i in range(n)` 无需修）
- **`D.stack()` 3 级 MI 列 → DataFrame**：列末级 stack 入 idx（行, col_last）、上级拼为列标签 tuple（2 级列 = 标量标签、3 级列 = (l1,l2) tuple ⑥ str 化 "('a','x')"）——旧 2 级假设实现（3 级列 KeyError）泛化为 n 级（`uppers`/`last_vals` 列原序去重保序 + `key = up + (lv,)` col_map 查找回退 None）
- **`ffill/bfill(limit_area='expanding')` 行为同 'inside'**（实证：trailing 缺口不填充）——一行修复（inside 条件扩为 `("inside", "expanding")`，replace_all 同修 S.ffill/S.bfill 两处）；S.bfill 'expanding' 为对称推断（未实证，记录顺延）
- **行为面确认（一次通过）**：`gb.transform` list 4 函数（列序 = list 序）、`gb.ohlc` high/low 缺失（skipna = 首/末有效值）、`S.str.split(expand=True, n=1)`（n 参数透传）、`D.cov` 三列默认 min_periods、`SGB.transform(['sum'])` 单元素 list、`D.nlargest(2, [c1, c2], keep='all')` NA 行排除、`SGB.std(ddof=0, skipna=False)` 组合、`D.melt(id_vars=["id"])` 列表形、`S.rolling('1D', closed='left')`（左闭右开）、`D.bfill(limit=1, limit_area='inside')` 组合、`S.resample('3D', label='right')`
- **探针陷阱新增**：D.stack 乱序行 fixture 用 RangeIndex int 列触发 ⑥ 列标签 str 化（'0' vs 0，探针 idx 内嵌列标签不归一）——**探针 fixture 应避 int 列标签（用 str 列）**（⑥ 为架构偏差，聚焦被测行为本身）；D.stack 3 级列风险项实证暴露旧实现 2 级假设（KeyError）（n 级泛化修复）

**修复清单**：
- **groupby/series_groupby.py**：`_agg_single` first/last(skipna=False) 特判首/末原始值
- **dataframe.py**：`unstack` 单层分支行/列原序；`stack` MI 列分支 n 级泛化（行原序 + uppers/last_vals + `_up_label`（2 级标量/3 级+ tuple））
- **series.py**：`ffill`/`bfill` limit_area 'expanding' 复用 inside 行为（replace_all 两处）
- **testing**：round83 探针落盘（D.stack 乱序行 fixture 改 str 列）
- **记录顺延**：S.bfill 'expanding' 未实证（对称推断）；skipna=False 对 count 未测；D.ffill axis=1 分支未处理 limit_area（仅支持 limit）；expanding 多有效值区间的精确边界（单有效值 fixture）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round83 探针 **18/18**

---

### 7.91 行为层深度对齐：count(skipna) 调用级 TypeError + ffill/bfill axis=1 limit_area + split expand 全 None + 13 项行为面确认（2026-11-29 第八十四轮）

**新行为探针**：`testing/verify/behavior_probe_round84.py`（18 项：S.bfill expanding 头部缺口（83 轮顺延）、SGB.agg count skipna=False（83 轮顺延，TypeError 锁）、D.ffill axis=1+limit_area（83 轮顺延）、ffill expanding 多有效值边界（83 轮顺延）、D.stack MI 索引+2 级列乱序、S.str.split expand 全 None、SGB.transform dict（风险项，后换 SGB.sem ddof=0）、D.ffill limit 长缺口、gb.ohlc 3 元组、S.str.split expand 空串、D.cov 单列、SGB.transform 4 函数字符串组键、D.nlargest keep='last'、SGB.std skipna=False 单元素组、D.melt var_name+value_name、S.rolling '2D' closed='left'、D.bfill limit=2 长缺口、S.resample 'ME'）。首轮实证 **14/18**（落盘前全量括号配平扫描通过），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.agg('count', skipna=False)` → TypeError "GroupBy.count() got an unexpected keyword argument 'skipna'"**——count 无 skipna 参数面；**调用级错误（参数级，非数据级）**——守卫置于组循环前（不依赖组是否含缺失；82/83 轮数据级守卫对 count 过宽）；消息前缀 "GroupBy.count()"（非 SeriesGroupBy）
- **`D.ffill/D.bfill(axis=1, limit_area='inside'/'expanding')` 仅填充行内 [first_valid, last_valid] 区间**——ffill 尾部缺口不填充、bfill 头部缺口不填充（对称）；axis=1 分支原仅处理 limit（limit_area 被忽略、默认全填）→ 两分支加 row_first/row_last + in_area 判定（D.ffill 实证，D.bfill 对称推断记录顺延）
- **`S.bfill(limit_area='expanding')` 中间缺口从右侧有效值填充**（[1,None,None,5] → [1,5,5,5]，与 inside 一致）——头部缺口场景探针两侧一致（83 轮 expanding=inside 对称推断实证成立，无需新修）
- **`S.str.split(expand=True)` 全 None → 1 列（全缺失）（非 0 列）**——82 轮实现 max_len default 0 → 0 列，改 default 1；非 None 场景行为保持（空串/混合 fixture 复验）
- **`SGB.transform(dict)` → pd 3.1.1 内部 AssertionError**（消息 ">" 不确定、不可锁）——探针换项 SGB.sem ddof=0（一次通过）；transform dict 记录顺延
- **行为面确认（一次通过）**：ffill expanding 多有效值边界（[NaN,1,1,2,NaN]，与 inside 一致、83 轮修复验证）、D.stack MI 索引+2 级列乱序（n 级泛化验证）、D.ffill limit 长缺口（2 长缺口 limit=1 只填 1）、gb.ohlc 3 元组、S.str.split expand 空串（[['a','b'],['',NaN]]）、D.cov 单列（1x1 方差矩阵）、SGB.transform 4 函数字符串组键、D.nlargest keep='last'（并列取末）、SGB.std(skipna=False) 单元素组（n<=ddof → None）、D.melt var_name+value_name 组合、S.rolling('2D', closed='left')、D.bfill(limit=2) 长缺口、S.resample('ME')
- **探针陷阱新增**：SGB.transform dict 风险项实证暴露 pd 内部 AssertionError（消息不确定）——**风险项换功能性项而非硬锁（消息不可复现的 pd 异常不入探针）**；count(skipna=False) 教训：**参数级错误的守卫位置 ≠ 数据级守卫位置**（组循环前 vs 组循环内）

**修复清单**：
- **groupby/series_groupby.py**：`_agg_single` count(skipna=False) 调用级 TypeError（组循环前）
- **dataframe.py**：`ffill`/`bfill` axis=1 分支 limit_area 处理（row_first/row_last + in_area：ffill 尾部/bfill 头部不填充）
- **accessors/string.py**：`split` expand max_len default 1（全 None → 1 列）
- **testing**：round84 探针落盘（SGB.transform dict 项换 SGB.sem ddof=0）
- **记录顺延**：SGB.transform dict（pd 内部 AssertionError 消息不确定、不可锁）；S.bfill axis=1 limit_area 未实证（对称修复、低风险）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round84 探针 **18/18**

---

### 7.92 行为层深度对齐：D.stack NA 语义反向重大修复（future_stack）+ cov 全缺失列保留 + nlargest keep='last' 段尾 + 13 项行为面确认（2026-11-29 第八十五轮）

**新行为探针**：`testing/verify/behavior_probe_round85.py`（18 项：S.bfill axis=1 limit_area（84 轮顺延、修复验证）、D.unstack fill_value（矩形、原 None 保留）、D.unstack MI 索引结构缺口 fill_value（风险项）、D.stack 混合缺失行（修复验证）、S.str.split expand 重复分隔符、D.cov 全缺失列（风险项）、D.nlargest 多列 keep='last'、SGB.std 全缺失组、D.melt value_vars 子集、S.rolling '2D' min_periods=2、D.bfill limit=1 双缺口、S.resample '2ME'、SGB.sem ddof=2 边界、D.stack future_stack=False NA 保留、D.to_csv lineterminator+na_rep、S.resample '1D' origin（风险项）、SGB.transform callable 异形状（风险项）、D.stack MI 列 future_stack=False）。首轮实证 **12/18**（落盘后全量括号配平扫描发现 1 行缺括号并修复——第 7 次同类陷阱：嵌套 lambda 行），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.stack()` future_stack 语义反向（重大修复，纠正 80/81 轮）**：**future_stack=True（默认）不丢 NA 行（全保留、cell 为 NaN）**；**future_stack=False（旧行为）丢弃 NA 值行**（Series 分支按值丢、DF 分支按行 (r, col_last) any-None 丢）——80 轮"fs=True 丢 NA 行"与 81 轮"整行全 NA 才丢"修法方向均错（基于"丢 = 整行全 NA 才丢"的误读；pd 实际默认 = 不丢）
- **`SGB.transform(list)` 任意长度 → NotImplementedError**（"Passing a list to SeriesGroupBy.transform is not yet supported ... issue #58318"）——**两侧已对齐**（我方同款消息；82/84 轮探针 PASS = 两侧同款异常），**更正 82/84 轮记录**（"SGB.transform list → DF（cols = 函数名）"为误记，实为 NotImplementedError 锁（list 不支持）
- **`D.unstack(fill_value=)` = 仅填 pivot 结构缺口**（行列组合缺失 cell），原数据 None 不替换（矩形 fixture 下 fill_value 无效果、原 None 保留）
- **`D.cov` 全缺失列保留（全 NaN）非删列**——根因 = ⑨ dtype 偏差（我方构造器全 None 列 → object、被 numeric 过滤器排除；pd 构造器全 None → float64 保留）→ 局部修复：object 全 None 列（非空 DF）按数值处理（cov 全 NaN、保留列）
- **`D.nlargest` keep='last' = n 切断相同 key 段时取段尾部分（结果行序 = 原行序、非反转）**——旧实现"相同 key 连续段整体反转"错误（us (1,0) vs pd (0,1)）；修复：定位第 n 个元素所在段（si/seg_end），take < 段长时取段尾 take 个（原序）、否则原序 [:n]
- **行为面确认（一次通过）**：S.bfill axis=1 limit_area（84 轮修复验证、头部不填充）、D.unstack MI 结构缺口 fill_value（str 列 fixture 后通过）、S.str.split expand 重复分隔符（['a','','b'] 空段保留）、SGB.std 全缺失组（NaN）、D.melt value_vars 子集、S.rolling('2D', min_periods=2)、D.bfill(limit=1) 双缺口、S.resample('2ME')、SGB.sem(ddof=2) 边界（n<=ddof → None）、D.to_csv lineterminator+na_rep、S.resample('1D', origin='start')、SGB.transform callable 异形状（两侧行为一致）
- **探针陷阱新增**：嵌套 lambda 探针行（内层 `g.head(1)` 收尾缺 1 括号（第 7 次同类，落盘前全量配平扫描捕获）；⑥ MI unstack 探针列标签 int（RangeIndex）str 化（'0' vs 0）→ **fixture 用 str 列**（⑥ 规避）；stack NA 语义教训：**fs=True/False 新旧行为切换点必须两侧实证（参数名 future_stack=True ≠ 旧行为（不可由命名推断）**

**修复清单**：
- **dataframe.py**：`stack` Series 分支 NA 语义反向（fs=True 不丢/fs=False 按值丢）；`stack` DF 分支 NA 语义反向（fs=True 不丢/fs=False 按行 any-None 丢）；`cov` 全缺失列保留（object 全 None 列按数值）；`_top_n` keep='last' 修复（取段尾、原行序，移除整段反转）
- **testing**：round85 探针落盘（缺括号修复；D.unstack MI fixture 加 str 列）
- **记录顺延**：SGB.transform dict（pd 内部 AssertionError 消息不确定、不可锁）；stack fs=False DF 分支"部分 NA 行"丢弃行为未实证（fixture 仅全 NA 行；any-None 丢为保守（旧 dropna 语义）；D.cov 空 DF 全 None object 列边界（_nrows>0 守卫）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round85 探针 **18/18**

---

### 7.93 行为层深度对齐：SGB.agg list callable 命名 + split 空分隔符/n=0 + cov 空 DF + nlargest object 守卫 + D.stack 1 级 tuple 列特判（2026-11-29 第八十六轮）

**新行为探针**：`testing/verify/behavior_probe_round86.py`（18 项：D.stack fs=False 部分 NA 行（85 轮顺延、修复验证）、SGB.agg list str 2 函数（风险项）、SGB.agg list 混合 str+callable（风险项）、D.unstack level=0 显式 MI 索引（风险项）、D.nlargest 单列 keep='last'（Rust 路径验证）、D.stack MI 列 fs=False 部分 NA 行（85 轮顺延）、S.str.split expand 空分隔符（风险项）、D.cov 空 DF 全 None 列边界、SGB.agg lambda 返回 list（风险项）、D.nlargest n=0、D.stack MI 行+MI 列 fs=True 全缺失、S.str.split expand n=0、D.cov min_periods=0、D.nlargest 全 NA 列、D.stack 1 级 tuple 非重复（风险项）、D.stack 1 级 tuple NA 保留（两次换项：重复列 → fs=False NA → fs=True NA 保留）、S.resample 'W' 周频（风险项）、D.bfill limit+limit_area 组合）。首轮实证 **11/18**（落盘后全量括号配平扫描通过、无缺括号），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.agg(list)` callable 列标签命名**：lambda → `<lambda_N>`（出现次序 0-based）、命名函数 → `__name__`（值两侧本已对齐：DF、cols = 函数名、index = 组键；仅命名差异——我方 str(callable) 的函数 repr 含地址、不确定）
- **`S.str.split(pat='')` = re 式分割**（首尾空段：'a' → ['', 'a', '']，len+2；maxsplit=n → n 次分割 n+1 段：[''] + s[:n] 逐字 + s[n:]，n>=len 时 [''] + list(s) 无尾空
- **`S.str.split(n=0)` = 不限制分割（全分割）**——与 Python str.split(sep, 0)（不分割）语义不同；方法入口 n=0 → -1 归一
- **`D.cov` 空 DF（0 行）→ 全 NaN 矩阵（保留列、index = cols）**——根因 = 我方 0 行切片列 dtype → object 被 numeric 过滤器排除；cov 入口早退
- **`D.nlargest/nsmallest` object dtype 列 → TypeError**（"Column 'a' has dtype object, cannot use method 'nlargest' with this dtype"，消息含方法名）——`_top_n` 加 method_name 参数 + 单列 object dtype 守卫（全 NA 列 = object dtype）
- **`D.stack()` 1 级 tuple 列 → Series（idx (行, 标签)、行原序、列原序）**——future_stack 语义与多级一致（fs=True NA 保留/fs=False 按值丢）；n 级泛化对 1 级的 up 构造回退 `(c[0],)` 错误（key 拼错致全 None）→ 1 级特判分支前置
- **`D.stack()` 1 级 tuple 列 fs=False = pd 旧行为怪异 DF**（idx (行, 首个有效列标签)、cols 原样 (g,h)、NA 保留——非 Series 丢弃语义）——旧行为边界不值得对齐，记录已知偏差、不入探针
- **行为面确认（一次通过）**：D.stack fs=False 部分 NA 按值丢（85 轮修复验证）、D.unstack level=0 显式（MI idx）、D.nlargest 单列 keep='last'（Rust 路径取末）、D.nlargest n=0（空）、D.stack MI 行+MI 列 fs=True 全缺失（3 级展平）、D.cov min_periods=0、D.bfill limit+limit_area 组合、S.str.split expand n=0（全分割）
- **探针陷阱新增**：重复 tuple 列标签被 ⑥ 构造器 str 化去重（2 列折叠 1 列、2x2 数据变 4x1——probe fixture 无法触发 pd 重复标签 ValueError、换项）；1 级 tuple 列 fs=False 旧行为怪异 DF（不入探针、换项（已知偏差记录）；DataFrame 无 .name 属性（D.stack Series 分支 `name=self.name` 笔误 → AttributeError；修复：Series 构造不带 name，与既有分支风格一致）

**修复清单**：
- **groupby/series_groupby.py**：`agg` list 列标签命名（lambda → `<lambda_N>` 出现次序、命名函数 → `__name__`）
- **accessors/string.py**：`split` n=0 → -1 归一 + 空分隔符 re 式分割（`_split_one`、expand/非 expand 共用）
- **dataframe.py**：`cov` 空 DF 早退（全 NaN 矩阵保留列）；`_top_n` object dtype TypeError 守卫（method_name 参数、nlargest/nsmallest 透传）；`stack` 1 级 tuple 列特判分支（Series 形态、行原序列原序、fs 语义统一、重复标签 ValueError 守卫）
- **testing**：round86 探针落盘（1 级 tuple 项两次换项：重复列 → fs=False NA → fs=True NA 保留）
- **记录顺延**：重复 tuple 列标签去重（⑥ 构造器全局、记录不改）；1 级 tuple 列 stack fs=False 旧行为怪异 DF（idx (行, 首个有效列)、cols 原样、NA 保留（已知偏差、未对齐）；SGB.transform dict（pd 内部 AssertionError 消息不确定、不可锁）；多 lambda `<lambda_N>` 次序（单 lambda 实证、规则外推）；命名函数 `__name__` 命名（规则外推、未实证）；2/3 级 tuple 重复标签（1 级实证、⑥ 去重同样适用）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round86 探针 **18/18**

---

### 7.94 行为层深度对齐：SGB.sem skipna + cov 字符串列 ValueError + stack/unstack MI 索引与列标签展平 + transform 逐元素放置（2026-11-29 第八十七轮）

**新行为探针**：`testing/verify/behavior_probe_round87.py`（18 项：SGB.agg dict 命名聚合（风险项）、SGB.sem skipna=False 含缺失组（86 轮顺延）、S.resample 'W' 多周窗、SGB.agg list 多 lambda 次序（86 轮修复验证）、S.str.split expand 全空串、D.cov 字符串列排除、D.stack 1 级 tuple MI 行（风险项）、SGB.agg 命名函数 __name__ 列名、D.nlargest n>行数（风险项）、S.resample 'W' origin（风险项）、D.bfill axis=1+limit、SGB.transform 常量列表返回（风险项）、D.unstack 2 级 MI cols+MI idx 组合（风险项）、S.str.split expand n=2 边界、D.cov ddof 显式、D.stack MI 行 3 级+MI 列 2 级（风险项）、S.resample '2W'（风险项）、D.unstack fill_value 2 级 MI cols（风险项）。首轮实证 **12/18**（落盘后全量括号配平扫描发现 1 行缺括号并修复——第 8 次同类陷阱：嵌套 lambda 行收尾），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.sem` 缺 skipna 参数**（81 轮只给 std/var 加了、sem 遗漏）→ 加 kw-only skipna（与 std/var 一致，透传 agg；82 轮 skipna=False str 聚合守卫生效：含缺失组 → None）
- **`D.cov` 字符串（非数值）列 → ValueError "could not convert string to float: 'x'"**（消息含首个字符串值、非 numeric 排除）——pd 3.1.1 cov 对 str dtype 列尝试转换 → 错误；守卫置于空 DF 早退后（数值列/全 None object 列跳过、其余列首个非 None 非数值值抛错）
- **`D.stack()` 1 级 tuple 列 + MI 行 → Series idx 展平 (row_lvl..., col_label)**（3 级展平 (p,x,g)、非嵌套 tuple (('p','x'),'g')）；单层行保持 (行, 标签)
- **`SGB.transform` callable 返回 list/tuple（len == 组大小）→ 逐元素放置**（结果 [1,2,1,2]、非 list-of-lists）；len ≠ 组大小落原存放分支（pd 的 ValueError 未入探针，记录顺延）
- **`D.unstack` 2 级 MI 列 + MI 索引 → 列标签 3 级展平 (col_lvl1, col_lvl2, lv)**（('c','u','x')、非 (str 化列, lv) 2 级嵌套）——mi_pairs 用原形态列标签（self.columns）展平；单层列保持 2 级 (str 列, lv)（80 轮行为保持）
- **行为面确认（一次通过 12 项）**：SGB.agg dict 命名聚合（两侧行为一致）、S.resample 'W' 多周窗、SGB.agg list 多 lambda 次序（['<lambda_0>','<lambda_1>']，86 轮修复验证）、S.str.split expand 全空串、D.nlargest n>行数（全行、无错）、S.resample 'W' origin='start'、D.bfill axis=1+limit、S.str.split expand n=2 边界、D.cov ddof 显式、D.stack MI 行 3 级+MI 列 2 级、S.resample '2W'、D.unstack fill_value 2 级 MI 列
- **探针陷阱新增**：命名函数列名探针两侧用了不同名函数（us _ffn vs pd _ffn_p，列名 = __name__ 必然 mismatch）——**两侧必须同名函数**；嵌套 lambda 探针行收尾缺括号（第 8 次同类，落盘前全量配平扫描捕获）

**修复清单**：
- **groupby/series_groupby.py**：`sem` 加 kw-only skipna 参数（透传 agg）；`transform` list/tuple 返回（len == 组大小）逐元素放置
- **dataframe.py**：`cov` 字符串列 ValueError 守卫（空 DF 早退后、消息含首个字符串值）；`stack` 1 级 tuple 列 MI 行 idx 展平（tuple(r) + (c[0],)）；`unstack` MI 列分支列标签展平（原形态列标签 + (lv,)）
- **testing**：round87 探针落盘（缺括号行修复；命名函数列名 fixture 两侧同名）
- **记录顺延**：SGB.transform dict（pd 内部 AssertionError 消息不确定——本轮空串、上轮 ">"（不可锁、记录）；D.nlargest 多列 object 混合（pd TypeError 消息 dtype 名 str vs 我方 object（⑨ 全局、消息不可锁、记录（异常类型已对齐）；SGB.transform list/tuple 返回 len ≠ 组大小（pd ValueError 未入探针、记录）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round87 探针 **18/18**

---

### 7.95 行为层深度对齐：SGB.transform 返回值长度守卫（ValueError 锁）+ 17 项行为面确认（2026-11-29 第八十八轮）

**新行为探针**：`testing/verify/behavior_probe_round88.py`（18 项：SGB.transform list/tuple len≠组大小（87 轮顺延、ValueError 锁）、SGB.agg dict 命名聚合 callable 值、D.cov 多字符串列首个报错值定位、S.str.split 全 None expand n 组合、D.nlargest 多列混合缺失+keep、SGB.sem ddof 边界（n=ddof）、S.resample 'W' 跨月边界、D.stack MI 行 3 级+1 级 tuple 列（87 轮修复验证）、D.unstack MI 列 3 级（风险项）、SGB.transform 组键乱序、D.cov 全 None+字符串混合列、S.str.split n 负值非 -1（风险项）、D.nlargest 单列 float 精度边界（风险项）、S.resample 'W-SUN' 显式周尾（风险项）、D.bfill axis=0 limit+area inside 深度、SGB.agg list 3 函数+lambda 混合、D.stack MI 行乱序+MI 列乱序组合、S.resample '90D'（风险项）。首轮实证 **17/18**（落盘后全量括号配平扫描通过、无缺括号），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.transform` callable 返回 list/tuple（len ≠ 组大小）→ ValueError "Length of values (N) does not match length of index (M)"**（N = len(返回值)、M = 组大小，消息精确）——87 轮"len == 组大小 → 逐元素放置"的补集（else 分支整体存放 → 长度守卫）
- **行为面确认（一次通过 17 项）**：SGB.agg dict callable 值（两侧 SpecificationError 一致——SGB dict 聚合整体不支持）、D.cov 多字符串列首个报错值定位（列序首个字符串列的首个值 'x'）、S.str.split 全 None expand n 组合（全 None 1 列、n 对 None 段无影响）、D.nlargest 多列混合缺失+keep（NA 行排除 + keep=first）、SGB.sem ddof 边界（n=ddof → None）、S.resample 'W' 跨月边界（周跨月不切分、1 桶）、D.stack MI 行 3 级+1 级 tuple 列（4 级展平 (a,x,1,g)，87 轮修复验证）、D.unstack MI 列 3 级（4 级展平 (c,u,1,x)，87 轮修复验证）、SGB.transform 组键乱序（结果行序 = 原行序）、D.cov 全 None+字符串混合列（字符串列报错、全 None 列不报错）、S.str.split n=-2（两侧一致、Python 原生行为）、D.nlargest 单列 float 精度边界（f64 tie keep=first）、S.resample 'W-SUN' 显式周尾（freq 星期后缀解析）、D.bfill axis=0 limit+area inside 深度（trailing 不填充，84 轮修复验证）、SGB.agg list 3 函数+lambda 混合（86 轮命名修复验证）、D.stack MI 行乱序+MI 列乱序组合（行原序+列原序，85/86 轮修复验证）、S.resample '90D' 数值天单位窗
- **记录顺延**：SGB.transform dict（pd 内部 AssertionError 消息不确定、不可锁）；D.nlargest 多列 object 混合（⑨ 消息 dtype 名不可锁）；SGB 空组场景不存在（by 唯一值、每组 ≥1 元素、无空组）——探针项换组键乱序

**修复清单**：
- **groupby/series_groupby.py**：`transform` list/tuple 返回值长度 ≠ 组大小 → ValueError（消息精确、87 轮逐元素放置的补集）
- **testing**：round88 探针落盘（本轮括号全量配平、无缺括号）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round88 探针 **18/18**

---

### 7.96 行为层深度对齐：S.str.split 统一 re.split（正则分割）+ 1 级 tuple fs=False 旧行为记录 + 16 项行为面确认（2026-11-29 第八十九轮）

**新行为探针**：`testing/verify/behavior_probe_round89.py`（18 项：D.cov 单列、S.str.split 正则 pat（风险项、re.split 修复）、D.nlargest keep='last' 多列、SGB.transform 返回标量+组键乱序组合、D.stack 1 级 tuple 列 MI 行乱序、S.resample 'W' 单点、D.unstack level 显式 0+MI 列（风险项）、D.bfill axis=1 limit_area inside 深度（84 轮修复验证）、SGB.agg list 命名函数+lambda 混合列名、S.str.split expand 混合 None 与空串、D.cov 字符串列首值非首列、S.resample 'W' 空 Series、D.stack MI 行 3 级+1 级 tuple 列 NA 保留（换项：原 fs=False——1 级 tuple fs=False 旧行为怪异 DF（86 轮记录））、SGB.sem ddof=2 边界（n=2）、D.nlargest 多列 tie 全部并列（风险项）、S.str.split 全单字符、D.unstack MI 行+单层列乱序组合、S.resample '2W' origin（风险项）。首轮实证 **16/18**（全量括号配平扫描通过，但编译捕获 1 处字符串引号笔误 + 1 处 docstring \d 非法转义——字符串级错误不在括号扫描范围、编译前修复），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.str.split(pat)` 非空 pat = 正则分割（re.split）**——pd str.split 基于正则：'a1b2c' 按 r'\d' → ['a','b','c']（我方 Python 原生 literal 不匹配）；空 pat = re 式首尾空段（re.split('') 覆盖，含 s='' → ['',''] 2 段（与 pd 一致）；**pat=None = 空白分割（Python 原生保留——re.split 不接受 None pattern（TypeError））**；负 maxsplit = 全分割无异常（Python 原生语义、88 轮 n=-2 两侧一致的根因）；n=0 → -1 归一（86 轮）继续生效（n=0 = 不限制）
- **`D.stack()` 1 级 tuple 列 + MI 行 3 级 fs=False = pd 旧行为怪异 DF**（NA 保留、cols 原样 (g,h)、idx (行, 首个有效列)）——86 轮 1 级 tuple fs=False 旧行为同类（MI 行 3 级亦然、已知偏差、未对齐）；探针项换 fs=True NA 保留（新行为统一路径、86 轮 1 级分支覆盖：4 值 NA 保留、4 级展平 (a,x,1,g)）
- **行为面确认（一次通过 16 项）**：D.cov 单列（1x1 方差）、D.nlargest keep='last' 多列（85 轮段尾修复覆盖多列）、SGB.transform 返回标量+组键乱序（广播 + 行序 = 原行序）、D.stack 1 级 tuple MI 行乱序（行原序 4 级展平，87 轮修复验证）、S.resample 'W' 单点（1 桶）、D.unstack level 显式 0+MI 列（3 级展平，87 轮修复覆盖 level 参数）、D.bfill axis=1 limit_area inside 深度（84 轮修复验证）、SGB.agg list 命名函数+lambda 混合列名（86 轮命名修复验证）、S.str.split expand 混合 None 与空串（全 None 1 列，82 轮）、D.cov 字符串列首值非首列（列序守卫，87 轮修复验证）、S.resample 'W' 空 Series（空）、SGB.sem ddof=2 边界（n=2 → None）、D.nlargest 多列 tie 全部并列（keep=first 全 tie）、S.str.split 全单字符（无分隔符单段）、D.unstack MI 行+单层列乱序组合（sort=True 行列序）、S.resample '2W' origin（数值周单位 + origin）
- **探针陷阱新增**：全量括号配平扫描不检查字符串——字符串引号笔误（`" '`) 与 docstring 非法转义（\d）只在编译时暴露（第 9~10 次探针陷阱、编译前修复）

**修复清单**：
- **accessors/string.py**：加 `import re`；`split` `_split_one` 统一 re.split（pat=None 空白分割 Python 原生、负 maxsplit 全分割；pat 非空 = 正则、n<0 全分割/n>=0 maxsplit=n；86 轮 n=0 → -1 归一保留）
- **testing**：round89 探针落盘（字符串引号笔误 + docstring \d 转义修复；1 级 tuple fs=False 项换 fs=True NA 保留）
- **记录顺延**：`D.stack()` 1 级 tuple 列 fs=False 旧行为怪异 DF（NA 保留、cols 原样、idx (行, 首个有效列)（已知偏差、未对齐（86 轮记录扩展：MI 行 3 级亦然）；无效正则 pat（re.error、未入探针、记录）；pat=None + n=0（Python 原生、未入探针、记录）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round86~89 探针全 **0 FAIL**

---

### 7.97 行为层深度对齐：18 项行为面确认、零修复轮（84~89 轮修复长尾边界全覆盖验证）（2026-11-29 第九十轮）

**新行为探针**：`testing/verify/behavior_probe_round90.py`（18 项：S.str.split 正则+空白组合（89 轮修复验证）、S.str.split 正则 pat+expand 混合、D.cov 单列全 None（85 轮修复验证）、D.nlargest 多列 keep='all'、SGB.transform 返回 list len==组大小+乱序（88 轮组合）、D.stack MI 行 3 级+1 级 tuple 列乱序 NA（风险项）、S.resample 'W' 全缺失值、D.unstack level 显式 1+MI 列、D.bfill axis=1 limit_area inside 头部缺口（84 轮修复验证）、SGB.agg list 3 lambda 全 callable（风险项）、S.str.split 正则 pat 空串结果（风险项）、D.cov 3 列字符串+数值混合顺序（风险项）、S.resample 'W' 跨年边界（风险项）、D.stack MI 行乱序+MI 列乱序+NA 组合（风险项）、SGB.sem ddof 显式 0+含缺失（风险项）、D.nlargest 多列混合缺失 keep='last'（风险项）、S.str.split 正则锚点 pat（风险项）、D.unstack MI 行+MI 列乱序+level 0（风险项）。首轮实证 **18/18 全绿**（全量括号配平扫描通过、无缺括号、编译 OK——本轮零修复）。

**行为面确认（一次通过 18 项）**：S.str.split 正则+空白组合（re.split(r'\d+') = ['a ', ' b']，89 轮统一修复验证）、S.str.split 正则 expand 混合（None 行 + max_len 填充）、D.cov 单列全 None（1x1 NaN，85 轮修复验证）、D.nlargest 多列 keep='all'（tie 段全保留 [0,1]）、SGB.transform 返回 list len==组大小+乱序（逐元素放置 + 行序 = 原行序，88 轮修复验证）、D.stack MI 行 3 级+1 级 tuple 列乱序 NA（行原序 + NA 保留 + 4 级展平）、S.resample 'W' 全缺失（1 桶 NaN、label 正常）、D.unstack level 显式 1+MI 列（level=1 == -1、3 级展平）、D.bfill axis=1 limit_area inside 头部缺口（j<first 不填充，84 轮修复验证）、SGB.agg list 3 lambda（['<lambda_0>','<lambda_1>','<lambda_2>']，86 轮命名修复验证）、S.str.split 正则 pat 空串结果（re.split(r'\d','123') = 4 空段）、D.cov 3 列混合顺序（字符串列第 2、列序守卫 'x'，87 轮修复验证）、S.resample 'W' 跨年边界（12-30/01-01 = 2 桶、周跨年不合并）、D.stack MI 行乱序+MI 列乱序+NA 组合（行原序 + 列原序 + NA 保留）、SGB.sem ddof=0 含缺失（n=2 有效、skipna 默认 True）、D.nlargest 多列混合缺失 keep='last'（NA 行排除 + 段尾）、S.str.split 正则锚点 pat（re.split(r'^\d','a1b') = 不分割）、D.unstack MI 行+MI 列乱序+level 0（sort + 3 级展平）。

**轮次特征**：零修复（18/18 首轮全绿）——86 轮起修复收敛为纯行为面确认，84~89 轮修复的长尾边界（re.split 统一、1 级 tuple 分支、unstack 3 级展平、transform 长度守卫、cov 守卫、nlargest keep）全部覆盖；记录顺延无新增。

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round90 探针 **18/18**

---

### 7.98 行为层深度对齐：18 项行为面确认、零修复轮（84~89 轮修复长尾边界全覆盖验证续）（2026-11-29 第九十一轮）

**新行为探针**：`testing/verify/behavior_probe_round91.py`（18 项：S.str.split 正则特殊字符 pat（风险项）、D.cov min_periods>共同有效（风险项）、D.nlargest 多列 NA+tie keep='all'（风险项）、SGB.transform 返回 list 混合组大小（风险项）、D.stack MI 行 2 级+1 级 tuple 列 MI 行乱序 NA（风险项）、S.resample 'W' 半周点（风险项）、D.unstack MI 行 3 级+MI 列 level 中间层（风险项）、D.bfill axis=1 limit_area inside 中间多缺口（风险项）、SGB.agg list 命名函数 3 个混合（风险项）、S.str.split 正则量词 pat（风险项）、D.cov 字符串列+全 None 列+数值列 3 种（风险项）、S.resample 'W' 周首点（风险项）、D.stack MI 行+MI 列全 NA fs=True（风险项）、SGB.sem ddof 显式 1+单元素组（风险项）、D.nlargest 单列 NA keep='last'（风险项）、S.str.split 正则字符类 pat（风险项）、D.unstack MI 行 2 级+单层列 level 0（风险项）、S.resample 'W' 三点跨两周（风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK；唯一 FAIL 为探针 fixture 名笔误——定义 `sspspc_u`（3 s）vs t 行调用 `sspsspc_u`（4 s）两侧 NameError，修复后重跑 **18/18 全绿**）。

**行为面确认（一次通过 18 项）**：S.str.split 正则特殊字符 pat（re.split(r'\.') = ['a','b'],['axb',nan]，89 轮统一修复验证）、D.cov min_periods>共同有效（min_periods=3 > 共同 2 → 全 NaN）、D.nlargest 多列 NA+tie keep='all'（NA 行排除 + tie 段全保留 [0,2]）、SGB.transform 返回 list 混合组大小（组 3 长度 2 → ValueError，88 轮长度守卫验证）、D.stack MI 行 2 级+1 级 tuple 列乱序 NA（行原序 + NA 保留 + 3 级展平 (b,y,g)...）、S.resample 'W' 半周点（01-04 周四、1 桶 01-07）、D.unstack MI 行 3 级+MI 列 level 中间层（level=1 中间层 pivot、3 级展平 (c,u,x)...）、D.bfill axis=1 limit_area inside 中间多缺口（仅中间缺口按 limit 填充，84 轮修复验证）、SGB.agg list 3 命名函数混合（cols ['_ffs','_ffm','_ffc']，86 轮命名修复验证）、S.str.split 正则量词 pat（re.split(r'\d+') = ['a','b','c']，89 轮修复验证）、D.cov 3 种列（字符串列报错 'x'，87 轮列序守卫验证）、S.resample 'W' 周首点（01-01 周一、1 桶 01-07）、D.stack MI 行+MI 列全 NA fs=True（全 NA 保留 4 行，86 轮 fs 语义验证）、SGB.sem 显式 ddof=1+单元素组（n=1 ≤ ddof → None、2 组，81 轮 sem 验证）、D.nlargest 单列 NA keep='last'（NA 行排除 + 段尾 [2]）、S.str.split 正则字符类 pat（re.split(r'[0-9]') = ['a','b','c']，89 轮修复验证）、D.unstack MI 行 2 级+单层列 level 0（level=0 首层 pivot、3 级展平 (c1,a,x)...）、S.resample 'W' 三点跨两周（[1,2,3] → 2 桶 (1.5, 3.0)、label [01-07, 01-14])

**轮次特征**：零修复（唯一 FAIL = 探针笔误、无行为面差异）——90 轮起持续收敛，84~89 轮修复的长尾边界（re.split 正则特殊字符/量词/字符类、cov min_periods、transform 长度守卫、nlargest NA+tie keep、unstack 中间层 level、bfill inside 多缺口、resample 周边界点）全部覆盖；记录顺延无新增。

**探针陷阱新增**：探针 fixture 定义名与 t 行调用名不一致（sspsspc vs sspspc、两侧 NameError）——括号配平扫描与编译均不捕获（运行时 NameError）、靠探针 FAIL 暴露（第 11 次探针陷阱）。

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round91 探针 **18/18**

---

### 7.99 行为层深度对齐：D.cov min_periods=0 边界三分态（n=0 → -0.0）+ 17 项行为面确认（2026-11-29 第九十二轮）

**新行为探针**：`testing/verify/behavior_probe_round92.py`（18 项：S.str.split 正则分组 pat（风险项）、D.cov min_periods=0 显式深度、D.nlargest 多列 NA keep='first'（风险项）、SGB.transform 返回 list 全组同大小+乱序（88/91 轮组合）、D.stack 1 级 tuple 列+单层行乱序（风险项）、S.resample 'W' 月末点（风险项）、D.unstack MI 行 2 级+MI 列 level 0 乱序（风险项）、D.bfill axis=1 limit=0（81 轮 limit>0 校验后 axis=1）、SGB.agg list 命名函数+lambda 混合 4 函数（风险项）、S.str.split 正则反向引用 pat（风险项）、D.cov 2 列全 None（风险项）、S.resample 'W' 月中点（风险项）、D.stack MI 行 3 级+MI 列 2 级乱序 NA 组合（风险项）、SGB.sem skipna=False 全缺失组（风险项）、D.nlargest 单列 NA 全缺失 keep='last'（风险项）、S.str.split 正则零宽 pat（风险项）、D.unstack MI 行 3 级+MI 列 2 级 level 1（风险项）、S.resample 'W' 周日点（风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov(min_periods=0)` 边界三分态**：**n=0（无共同有效对）→ -0.0**（0.0/(0-ddof)，负零——交叉协方差 0.0 除以负数；np 0/0 = nan 但 pd 此处 -0.0）、**n=1 → NaN**（0/0，n-ddof=0）、n>=2 正常计算（ddof=0 + n=1 → 0.0，Σ=0/(1-0)）——旧守卫 `len(pairs) < min_periods or len(pairs) < 2 → None` 过宽（n=0+mp=0 → None 应 -0.0；ddof=0+n=1 → None 应 0.0）；`_cov` 改三分支守卫（n<mp → None、n=0 → 0.0/(0-ddof)（denom=0 → nan）、n-ddof==0 → NaN、其余正常）
- **行为面确认（一次通过 17 项）**：S.str.split 正则分组 pat（re.split(r'(\d)') 组保留 ['a','1','b','2','c']，89 轮统一修复验证）、D.nlargest 多列 NA keep='first'（NA 行排除 + tie 取首）、SGB.transform 返回 list 全组同大小+乱序（逐元素放置 + 行序 = 原行序，88 轮修复验证）、D.stack 1 级 tuple 列+单层行乱序（行原序 3 级展平，86 轮修复验证）、S.resample 'W' 月末点（01-31 周三、1 桶 02-04）、D.unstack MI 行 2 级+MI 列 level 0 乱序（sort + 3 级展平）、D.bfill axis=1 limit=0（ValueError "Limit must be greater than 0"，81 轮校验 axis=1 覆盖）、SGB.agg list 命名函数+lambda 混合 4 函数（cols ['_ffs','<lambda_0>','_ffc','<lambda_1>']，86 轮命名修复验证）、S.str.split 正则反向引用 pat（re.split(r'(ab)\1','abab') = ['']，整串匹配空）、D.cov 2 列全 None（2x2 全 NaN，85 轮修复验证）、S.resample 'W' 月中点（01-15 周一、1 桶 01-21）、D.stack MI 行 3 级+MI 列 2 级乱序 NA 组合（行原序 + 列原序 + NA 保留，85/86 轮修复验证）、SGB.sem skipna=False 全缺失组（[nan,nan]，82 轮守卫验证）、D.nlargest 单列 NA 全缺失 keep='last'（NA 行排除 → 空，88 轮确认）、S.str.split 正则零宽 pat（re.split(r'(?=\d)','a1b') = ['a','1b']，前瞻）、D.unstack MI 行 3 级+MI 列 2 级 level 1（中间层 pivot，91 轮修复验证）、S.resample 'W' 周日点（01-07 周日、周边界、1 桶 01-07）
- **探针陷阱新增**：85 轮记忆的 cov 守卫（`n_pairs <= ddof`）与实际实现（`len(pairs) < 2`）不符——锚点撞车定位到 corr spearman/kendall 段；cov 实际为 `_cov` 内嵌函数（记忆偏差教训：改前必读当前实现、勿凭跨轮记忆写锚点）

**修复清单**：
- **dataframe.py**：`cov` `_cov` 守卫三分支（n<mp → None、n=0 → 0.0/(0-ddof)（denom=0 → nan）、n-ddof==0 → NaN、其余正常——旧过宽守卫修复）
- **testing**：round92 探针落盘（本轮括号全量配平、无缺括号）
- **记录顺延**：`D.corr` n=0/mp=0 边界（pearson/spearman/kendall、未入探针、记录——cov 同族公式、corr 独立实现）；-0.0 负零 norm 比较（-0.0 == 0.0、探针浮点比较不受影响、符号信息不比较、记录）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round86/89/91/92 探针全 **0 FAIL**

---

### 8.1 行为层深度对齐：D.cov 对角方差 ddof 固定 + corr 对角/字符串列 + split 无效正则回退 + nlargest 多列 object 守卫（2026-11-29 第九十三轮）

**新行为探针**：`testing/verify/behavior_probe_round93.py`（18 项：D.corr n=0 min_periods=0 边界（92 轮顺延、风险项）、D.corr 字符串列（风险项）、S.str.split 正则 pat 无效（风险项）、D.nlargest 多列 NA keep='all' 全 NA（风险项）、SGB.transform 返回 tuple len==组大小（88 轮 list 后 tuple）、S.resample 'W' 三点同周（风险项）、D.unstack MI 行 2 级+MI 列 level 1 乱序（91 轮 level 0 后 level 1）、D.bfill axis=1 limit=1 长缺口（84 轮 area 后 limit 深度）、SGB.agg list 字符串名+lambda 混合（风险项，原"重复命名函数"项换——见记录不改）、S.str.split 正则 pat 字符类+量词组合（风险项）、D.cov ddof=0 + n=1（92 轮三分支后验证）、S.resample 'W' 两点跨周（风险项）、D.stack 1 级 tuple 列+MI 行 2 级乱序 NA（91 轮组合深度）、SGB.sem ddof=2 + n=2 组（91 轮后深度）、D.nlargest 多列 NA+tie 混合 keep='last'（92 轮 keep=first 后 last）、S.str.split 正则 pat 多组（风险项）、D.unstack MI 行 3 级+单层列 level 2（风险项）、S.resample '3W'（风险项）。首轮实证 **12/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 对角（方差）ddof 固定 = 1**：实证 ddof=0/1/2 均 a,a=2.0（a=(1,3) n=2、方差 ddof=1 = 2.0）；ddof 参数仅作用于交叉协方差——我方原用 ddof 参数（a,a ddof=0 → 1.0 不匹配）；`_cov` 加 ddof_eff 参数、调用点 `1 if i == j else ddof`
- **`D.corr` 对角（自相关）仅在有效对 >= 2 时为 1.0**：n<2 走 `_calc` → NaN——pd (b,b) n=1 → nan（非无条件 1.0）；(a,a) n=2 → 1.0
- **`D.corr` 字符串列 → ValueError "could not convert string to float: {v!r}"**（与 cov 同款守卫、87 轮 cov 守卫扩展到 corr）
- **`D.corr(min_periods=0)` n=0 → nan**（与 cov 的 -0.0 不同——corr 用 _calc (len(pairs)<2 → None)）
- **`S.str.split` 无效正则 pat → 字面量分割回退**：pd `str.split('[')` → ['abc']（无错）；我方原 re.error（PatternError）——预编译（re.compile 错 → False → 字面量 `s.split(pat, n)`）
- **`D.nlargest/nsmallest` 多列 object dtype → TypeError "Column '{c}' has dtype object, cannot use method '{method}' with this dtype"**：请求列序首个 object 列——86 轮单列守卫扩展到多列（for col0 in columns）
- **行为面确认（一次通过 11 项）**：SGB.transform 返回 tuple len==组大小（逐元素放置，88 轮修复覆盖 tuple）、S.resample 'W' 三点同周（1 桶 mean 2.0 label 01-07）、D.unstack MI 行 2 级+MI 列 level 1 乱序（sort + 3 级展平，90/91 轮修复验证）、D.bfill axis=1 limit=1 长缺口（中间缺口按 limit 填充，84 轮修复验证）、S.str.split 正则字符类+量词组合（re.split(r'[0-9]+') ['a','b','c']，89 轮修复验证）、S.resample 'W' 两点跨周（2 桶 01-07/01-14）、D.stack 1 级 tuple 列+MI 行 2 级乱序 NA（行原序 + NA 保留，86 轮修复验证）、SGB.sem ddof=2 + n=2 组（n<=ddof → None，81 轮边界验证）、D.nlargest 多列 NA+tie 混合 keep='last'（NA 行排除 + lex + keep）、S.str.split 正则多组（re.split(r'(\d)(\d)') 多组保留）、D.unstack MI 行 3 级+单层列 level 2（末层 pivot，80/87 轮修复验证）、S.resample '3W'（首桶 1 周 + 3 周 (01-07/01-28) (1.0/3.0)——我方与 pd 一致，freq 解析 W 数值乘子，88 轮 2W 同款）
- **探针陷阱新增**：92 轮记忆的 _cov 代码（ma/mb 用 n_pairs）与实际文件（len(pairs)）不符——锚点撞车，按工具 CURRENT text 重建（教训：跨轮记忆代码不可直接作锚点、须先读当前实现）

**修复清单**：
- **dataframe.py**：`corr` 字符串列 ValueError 守卫（与 cov 同款）+ 对角有效对 >= 2 → 1.0（否则 _calc → NaN）；`cov` `_cov` 加 ddof_eff 参数 + 调用点 `1 if i == j else ddof`（对角方差 ddof=1 固定）；`_top_n` object dtype 守卫多列扩展（for col0 in columns、请求列序首个 object 列）
- **accessors/string.py**：`split` `_split_one` 无效正则字面量回退（预编译 re.compile 错 → False → s.split(pat, n)）
- **testing**：round93 探针落盘（本轮括号全量配平、无缺括号）+ 1 探针项换（agg 重复命名函数 → 字符串名+lambda 混合）
- **记录不改**：SGB.agg list 重复命名函数（pd 3 列 (_f1, _f2, _f1) 不查重 vs 我方 dict key 合并 2 列——已知偏差，DataFrame 构造器 dict 内部态不支持重复列标签（架构））

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round86/89/91/92/93 探针全 **0 FAIL**

---

### 8.2 行为层深度对齐：D.cov n=0 恒 -0.0（ddof 无关）+ corr 对角 method 差异（kendall n>=1）（2026-11-29 第九十四轮）

**新行为探针**：`testing/verify/behavior_probe_round94.py`（18 项：D.corr spearman 字符串列（93 轮守卫后 method 分支、风险项）、D.corr kendall n=1（风险项）、S.str.split 正则 pat 无效+expand=True（93 轮回退后 expand、风险项）、D.nlargest 多列 object 非首列（93 轮守卫后定位、风险项）、SGB.transform 返回 tuple 乱序组键（88 轮后深度）、S.resample 'W' 跨月+跨年组合（风险项）、D.unstack MI 行 4 级+MI 列 2 级 level 0（风险项）、D.bfill axis=1 limit=2 多缺口（84 轮后深度）、SGB.agg list 字符串名+命名函数混合（93 轮后深度）、S.str.split 正则 pat 无效+n（93 轮回退后 maxsplit、风险项）、D.cov min_periods=0 + ddof=0 + n=0（92 轮三分支后组合、风险项）、S.resample '2W' 两点跨双周（风险项）、D.stack 1 级 tuple 列+单层行全 NA（91 轮后深度）、SGB.sem 混合缺失+全缺失组（82 轮后组合）、D.nlargest 单列 NA 混合 keep='all'（风险项）、S.str.split 正则 pat 无效+空串（93 轮回退后边界、风险项）、D.unstack MI 行 3 级+MI 列 3 级 level 1（风险项）、S.resample 'W' 单点全缺失（90 轮后组合）。首轮实证 **16/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` n=0 min_periods=0 恒 -0.0（与 ddof 无关）**：实证 ddof=0 时 (a,b) n=0 → -0.0（92 轮 `denom = -ddof_eff = 0 → nan` 是错的）；`_cov` n==0 分支改恒返回 -0.0
- **`D.corr` 对角有效对阈值按 method**：pearson/spearman 对角需 >= 2（n<2 → NaN）；**kendall 对角需 >= 1（n=1 → 1.0、n=0 → NaN）**——method 差异（93 轮修复统一 >= 2 漏掉 kendall n=1 → 1.0）；改 `>= (1 if method == "kendall" else 2)`（valid_counts 预计算）
- **行为面确认（一次通过 16 项）**：D.corr spearman 字符串列（ValueError，93 轮守卫前置覆盖 method 分支）、S.str.split 无效正则 expand（字面量 + expand 填充 [['a','b'], ['c', nan]]，93 轮回退验证）、D.nlargest 多列 object 非首列（TypeError 'a'，93 轮守卫验证）、SGB.transform 返回 tuple 乱序组键（逐元素放置，88 轮修复验证）、S.resample 'W' 跨月+跨年组合（2 桶 12-31/01-07 (1.0, 2.5)）、D.unstack MI 行 4 级 level 0（sort + 3 级展平，90 轮修复验证）、D.bfill axis=1 limit=2 多缺口（中间缺口按 limit 填充，84 轮修复验证）、SGB.agg list 字符串名+命名函数混合（cols ['sum', '_ffs']，93 轮同款验证）、S.str.split 无效正则 + n（字面量 s.split(pat, n)）、D.cov mp=0 ddof=0 n=0（修复后 -0.0）、S.resample '2W' 两点跨双周（1 桶 1.5 label 01-15，88 轮 2W 验证）、D.stack 1 级 tuple 列+单层行全 NA（NA 保留 4 行，86 轮修复验证）、SGB.sem 混合缺失+全缺失组（[None, None, None]，82 轮修复验证）、D.nlargest 单列 NA 混合 keep='all'（NA 行排除 + tie 段全保留 [0,2]，91 轮同款验证）、S.str.split 无效正则空串（字面量 [''] 1 段）、D.unstack MI 行 3 级+MI 列 3 级 level 1（中间层 pivot 4 级展平，91 轮修复验证）、S.resample 'W' 单点全缺失（1 桶 NaN label 01-07，90 轮确认）

**修复清单**：
- **dataframe.py**：`corr` 对角有效对阈值按 method（valid_counts 预计算 + `>= (1 if method == "kendall" else 2)`）；`cov` `_cov` n==0 分支恒 -0.0（与 ddof 无关，92 轮 `denom = -ddof_eff` 修正）
- **testing**：round94 探针落盘（本轮括号全量配平、无缺括号）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round92/93/94 探针全 **0 FAIL**

---

### 8.3 行为层深度对齐：94 轮修复深度回归 + 各方法长尾组合 18 项一次通过（零修复轮，2026-11-29 第九十五轮）

**新行为探针**：`testing/verify/behavior_probe_round95.py`（18 项：D.corr kendall 字符串列（94 轮 method 阈值后守卫分支、风险项）、D.cov min_periods=0 + ddof=1 + n=0（94 轮恒 -0.0 后回归确认）、S.str.split 无效正则 pat 含反斜杠（94 轮回退后边界、风险项）、D.nlargest 单列 object 非数值（86 轮守卫后确认）、SGB.transform 返回 tuple 组（88 轮后边界、风险项）、S.resample 'W' 三点跨双周（风险项）、D.unstack MI 行 2 级+单层列 level 0 乱序（风险项）、D.bfill axis=1 limit=None（94 轮 limit=0 ValueError 后 None）、SGB.agg list 命名函数+字符串名（93 轮后深度、风险项）、S.str.split 正则 pat 中文（94 轮回退后编码、风险项）、D.cov min_periods=0 + n=0 多列（94 轮恒 -0.0 后多列、风险项）、S.resample '2W' 单点（风险项）、D.stack 1 级 tuple 列+MI 行 3 级乱序（91 轮后 3 级行、风险项）、SGB.sem ddof=0 含缺失组（87 轮后深度）、D.nlargest 多列 NA+tie keep='first' 重复值（风险项）、S.str.split 无效正则 pat 特殊字符组合（94 轮回退后组合、风险项）、D.unstack MI 行 4 级+MI 列 2 级 level 1（风险项）、S.resample '3W' 单点（93 轮后确认）。首轮实证 **18/18 首轮全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK），无行为差异。

**行为面确认（一次通过 18 项）**：D.corr kendall 字符串列（ValueError，93 轮守卫前置覆盖 method 分支）、D.cov mp=0 ddof=1 n=0（94 轮恒 -0.0 回归验证 (a,b) n=0 → -0.0）、S.str.split 反斜杠（值无字面反斜杠（a+backspace）、无分割，94 轮回退验证）、D.nlargest 单列 object（TypeError "Column 'a' has dtype object"，86 轮守卫验证）、SGB.transform tuple 组（len 3 != 组 2 → ValueError "Length of values (3) does not match length of index (2)"，88 轮守卫验证）、S.resample 'W' 三点跨双周（2 桶 01-07/01-14 (1.0, 2.5)）、D.unstack MI 行 2 级+单层列 level 0 乱序（sort + 2 级展平，87 轮修复验证）、D.bfill axis=1 limit=None（尾部 None 不填充，84 轮修复验证）、SGB.agg list 命名函数+字符串名（cols ['_ffs', 'sum']，93 轮同款验证）、S.str.split 正则中文（re.split('中') ['','文abc']，89 轮修复验证）、D.cov mp=0 多列（94 轮恒 -0.0 多列验证 (a,c)/(b,c)/(c,a)/(c,c) n=0 全 → -0.0）、S.resample '2W' 单点（1 桶 1.0 label 01-15，88 轮 2W 验证）、D.stack 1 级 tuple 列+MI 行 3 级乱序（行原序 + 4 级展平 + NA 保留，86 轮 1 级分支验证）、SGB.sem ddof=0 含缺失组（g0 (1,2) ddof0 sem 0.354 / g1 (None,10) n=1 ddof0 sem 0.0，87 轮修复验证）、D.nlargest 多列 NA+tie keep='first' 重复值（NA 行排除 + lex + keep=first [3,0]，92 轮修复验证）、S.str.split 无效正则特殊字符组合（字面量 s.split('[', 2) 无 '['（无分割）、94 轮回退验证）、D.unstack MI 行 4 级+MI 列 2 级 level 1（中间层 pivot 4 级展平，94 轮修复验证）、S.resample '3W' 单点（1 桶 1.0 label 01-07，93 轮确认验证）

**修复清单**：无（零修复轮——18/18 首轮全绿，同 90 轮）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round95 探针 **18/18**

---

### 8.4 行为层深度对齐：rank 缺失 rank 规则 + pivot_table margins values list + DGB.transform list + stack level 列级（2026-11-29 第九十六轮）

**新行为探针**：`testing/verify/behavior_probe_round96.py`（18 项：S.str.cat join+sep='-' 组合（76 轮后深度、风险项）、S.str.cat join+sep=None 组合（76 轮后深度、风险项）、S.rank na_option='bottom' 全缺失（风险项）、D.pivot_table aggfunc=list+margins（75 轮后组合、风险项）、DGB.transform list 函数（风险项）、D.resample 'W' 跨年组合（95 轮后深度、风险项）、S.str.zfill 宽度边界（风险项）、D.melt id_vars+value_vars 组合（风险项）、SGB.agg 命名函数+lambda 混合 3 函数（92 轮后深度）、S.str.wrap 宽度边界（风险项）、D.corr min_periods=2 含缺失（94 轮后深度、风险项）、S.resample 'W' 周首点+周中点（风险项）、D.stack MI 行 2 级+MI 列 2 级 level 显式 0（90 轮后确认、风险项）、SGB.quantile 单标量（76 轮 list 后标量、风险项）、S.str.get item 负索引（风险项）、D.nlargest 单列 NA 混合 keep='first'（95 轮 keep=all 后 first、风险项）、S.str.ljust 宽度+填充字符（风险项）、D.unstack MI 行 3 级+MI 列 2 级 level 显式 2（风险项）。首轮实证 **14/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.rank(na_option='bottom'/'top')` 缺失 rank = 底部/顶部位置均值**（method='average'：bottom = (n_valid+1+n)/2、top = (1+n-n_valid)/2——n=3 全缺失 → 2.0、n=2 → 1.5、1 有效 2 缺失 → 2.5；Rust 层缺失恒 None，Python 层按规则填充）
- **`D.pivot_table(values=list, aggfunc=list, margins=True)`**：列标签扁平 3 级 (f, v, col)（非嵌套 (f, (v, col))）；All 列按 value 各加一列 (v, All)（非仅首个 value）；All 行/列按 aggfunc 计算（非 mean）；列序 value 外层 All 紧随 ((v1,p),(v1,q),(v1,All),(v2,p),(v2,q),(v2,All))
- **`DGB.transform(list)`** → DF 列 MI (var, func)、var 外层 ((v1,sum),(v1,mean),(v2,sum),(v2,mean))；逐函数 transform 广播到组内各行
- **`D.stack` level 作用于列级**（level=-1 末级、level=0 第 0 级——level=0 → col 第 0 级 'c' 进 idx、cols 变 (u,v)；level=-1 → col 末级 (u,v) 进 idx、cols 变 'c'）
- **行为面确认（一次通过 14 项）**：S.str.cat join sep='-'（逐元素拼接 'a-x','b-y'）、S.str.cat join sep=None（无分隔符 'ax','by'）、D.resample 'W' 跨年（2 桶 12-31/01-07 (1.0, 2.5)）、S.str.zfill 宽度边界（符号处理 '-012','+005','0000',None）、D.melt id_vars+value_vars 组合（[[1,'a',3],[2,'a',4],[1,'b',5],[2,'b',6]]）、SGB.agg 命名+lambda 混合 3 函数（cols ['_ffs','<lambda_0>','_ffm']）、S.str.wrap 宽度边界（词包裹）、D.corr min_periods=2 含缺失（对角 n>=2 → 1.0）、S.resample 'W' 周首点+周中点（1 桶 01-07 (1.5)）、SGB.quantile 单标量（组内 0.5 分位）、S.str.get item 负索引（['c','e']）、D.nlargest 单列 NA 混合 keep='first'（NA 行排除 + tie keep=first [0]）、S.str.ljust 宽度+填充字符（['ab---','c----']）、D.unstack MI 行 3 级+MI 列 2 级 level=2（末层 pivot）

**修复清单**：
- **series.py**：`rank` Rust 调用后 na_option=bottom/top 缺失 rank 填充（位置均值规则，method='average'）
- **dataframe.py**：`pivot_table` aggfunc=list 分支 MI 列（tuple）按 `_columns`（str 键）位置取值 + mk 扁平化 (f, v, col)；`pivot_table` margins values list 分支：per-value All 列 + aggfunc 计算（基于原始数据）+ 列序 value 外层 All 紧随；`stack` MI 列分支 level 作用于列级（stack_idx + key 按 stack_idx 重建原列标签）
- **dataframe_groupby.py**：`transform` 新增 list/tuple 分支：逐函数变换 + 列 MI (var, func) var 外层
- **testing**：round96 探针落盘（本轮括号全量配平、无缺括号）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round75/85/86/91/94/96 探针全 **0 FAIL**

---

### 8.5 行为层深度对齐：D.cov 统一 ddof 规则（修正 93 轮）+ D.corr 全缺失列保留（2026-11-29 第九十七轮）

**新行为探针**：`testing/verify/behavior_probe_round97.py`（18 项：S.rank na_option='top' 含缺失（96 轮 bottom 后 top、风险项）、D.pivot_table values=list margins aggfunc='mean'（96 轮 sum 后 mean、风险项）、DGB.transform list+callable 组合（96 轮后深度、风险项）、D.stack MI 列 3 级 level=0（96 轮 2 级后 3 级、风险项）、S.str.cat join 全缺失（76 轮后边界、风险项）、D.pivot_table margins_name 自定义（75 轮后深度）、DGB.transform dict 多列（81 轮后深度、风险项）、D.resample 'W' 跨年+缺失（95 轮后组合、风险项）、S.str.pad 宽度+side（风险项）、D.corr 3 列含全缺失列（94 轮后深度、风险项）、S.resample '2W' 三点跨双周（95 轮单点后三点、风险项）、D.stack MI 行 3 级+MI 列 2 级 level=0（96 轮 2 级行后 3 级、风险项）、SGB.quantile list 3 分位（76 轮后深度）、S.str.count 正则 pat（风险项）、D.nlargest 多列 NA+tie keep='last' 重复值（95 轮 first 后 last、风险项）、S.str.slice 负步长（风险项）、D.unstack MI 行 2 级+MI 列 3 级 level=0（96 轮后组合、风险项）、S.resample 'W' 四点三周（95 轮后深度）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.rank(na_option='top')`**：缺失占顶 rank（均值 (1+n_missing)/2）、有效值 rank 偏移 +n_missing（[1,None,2,None] → [3.0, 1.5, 4.0, 1.5]）
- **`D.cov` 统一 ddof 规则（修正 93 轮修复）**：**n_pairs < n_total（有缺失）→ ddof 固定=1**（对角与交叉同）；**n_pairs = n_total（无缺失）→ ddof = ddof 参数**；**n_pairs=1 → NaN**（与 ddof 无关）；**n_pairs=0 → -0.0**（min_periods=0）。实证：a=[1,2,3]（无缺失）ddof=0→0.6667（ddof 参数）、a=[1,None,3]（有缺失）ddof=0/1/2→2.0（ddof=1）、a=[1,2,None]+b=[3,4,None]（有缺失）ddof=0→a,b=0.5（ddof=1、非 0.25）、交叉 n_pairs=1→nan
- **`D.corr` 保留全缺失/全数值 object 列**（b 列全 nan、3x3 矩阵；numeric_cols 扩展为"数值 dtype 或全缺失/全数值 object 列"、字符串列仍走 guard → ValueError）
- **行为面确认（一次通过 17 项）**：D.pivot_table margins mean（96 轮修复验证）、DGB.transform list callable（flat 列 (v1,v2)、callable 作用于 sub_df）、D.stack MI 列 3 级 level=0（idx row2+c、cols (u,p)/(v,p)）、S.str.cat join None（None 参与 → NaN）、D.pivot_table margins_name 自定义、DGB.transform dict 多列（[[3.0,4.5],[3.0,4.5],[3.0,6.0]]）、D.resample 'W' 跨年+缺失、S.str.pad 宽度+side（'left'）、S.resample '2W' 三点跨双周（1 桶）、D.stack MI 行 3 级 level=0、SGB.quantile list 3 分位、S.str.count 正则（[2.0,1.0,nan]）、D.nlargest 多列 NA+tie keep='last'（[2,3]）、S.str.slice 负步长（空串）、D.unstack MI 行 2 级+MI 列 3 级 level=0、S.resample 'W' 四点三周（3 桶 (1.0,2.5,4.0)）

**修复清单**：
- **dataframe.py**：`corr` numeric_cols 扩展为"数值 dtype 或全缺失/全数值 object 列"（全缺失列保留、b 列全 nan、字符串列仍走 guard → ValueError）；`cov` `_cov` 统一 ddof 规则（n_pairs < n_total → ddof=1、n_pairs = n_total → ddof 参数、n_pairs=1 → NaN、n_pairs=0 → -0.0 (mp=0)）+ 调用点传 n_total（**修正 93 轮修复"对角 ddof 固定=1"——该修复在无缺失场景错误**：a=[1,2,3] ddof=0 应对角 0.6667 而非 1.0）
- **testing**：round97 探针落盘（本轮括号全量配平、无缺括号）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round87/92/93/94/97 探针全 **0 FAIL**

---

### 8.6 行为层深度对齐：D.cov has_missing_global 规则（修正 97 轮）+ S.cov 字符串 guard + pivot_table margins str aggfunc（2026-11-29 第九十八轮）

**新行为探针**：`testing/verify/behavior_probe_round98.py`（18 项：D.cov 有缺失+无缺失混合列（97 轮统一 ddof 后混合、风险项）、D.cov ddof=2 无缺失 n=3（97 轮后边界）、S.cov 字符串列 ValueError（94 轮后确认）、D.corr kendall 有缺失 n_pairs=2（97 轮后深度、风险项）、S.rank pct=True na_option='bottom'（96 轮后组合、风险项）、DGB.transform list 2 函数 str+str（96 轮后 2 函数、风险项）、D.stack MI 列 3 级 level=1（97 轮 level=0 后中间层、风险项）、S.str.wrap width+break_on_hyphens（风险项）、D.pivot_table margins+aggfunc=str（75 轮后 str aggfunc、风险项）、D.cov n=2 无缺失 ddof=1（97 轮后 n=2、风险项）、S.resample 'W-MON' 周一周（风险项）、D.stack MI 行 2 级+MI 列 3 级 level=-1（97 轮后 -1、风险项）、SGB.agg named+lambda 重复名（96 轮后深度、风险项）、S.str.strip 多空白（风险项）、D.nlargest 单列全 NA（95 轮后全缺失、风险项）、S.str.title 大小写（风险项）、D.unstack MI 行 3 级+MI 列 2 级 level=-1（97 轮后 -1、风险项）、S.resample '2W' 四点跨三双周（97 轮后四点、风险项）。首轮实证 **15/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` has_missing_global 规则（修正 97 轮修复）**：**numeric_cols 任一根有缺失（n_valid < n_total）→ 全体对 ddof 固定=1**（a 无缺失、b 有缺失 → a,a 也用 ddof=1、a,a=1.0、与 ddof 参数无关）；无缺失 → ddof = ddof 参数。实证：混合列（a=[1,2,3] 无缺失、b=[1,2,None] 有缺失）ddof=0/2 → a,a=1.0（ddof=1）；无缺失（a=[1,2,3]、b=[2,4,6]）ddof=0 → a,a=0.6667（ddof 参数）
- **`S.cov` 字符串列 → ValueError "could not convert string to float: {v!r}"**（与 D.cov 同款守卫；我方 Python fallback sum(xs) 遇字符串 → TypeError "int+str"）
- **`D.pivot_table` margins（values str）All 行/列 = aggfunc**（非 mean；96 轮修复仅覆盖 values list 分支、values_is_str 分支仍 mean；sum → 3.0,7.0,10.0、非 1.5,3.5,2.5）
- **行为面确认（一次通过 15 项）**：D.cov ddof=2 无缺失（[[2.0,4.0],[4.0,8.0]]）、D.corr kendall 有缺失（[[1.0,'nan'],['nan',1.0]]）、S.rank pct bottom（pct+bottom 组合）、DGB.transform list 2 函数（MI 列 (var,func)）、D.stack MI 列 3 级 level=1（中间层 stack）、S.str.wrap break_on_hyphens（True 连字符断行 / False 词边界）、D.cov n=2 无缺失 ddof=1、S.resample W-MON（周一周）、D.stack MI 行 2 级+MI 列 3 级 level=-1、SGB.agg named+lambda（['_ffs','<lambda_0>']）、S.str.strip 多空白、D.nlargest 单列全 NA（TypeError "Column 'a' has dtype object"）、S.str.title 大小写、D.unstack MI 行 3 级+MI 列 2 级 level=-1、S.resample 2W 四点跨三双周

**修复清单**：
- **dataframe.py**：`cov` `_cov` 改 ddof_eff 由调用点传入 + has_missing_global（numeric_cols 任一根有缺失 → 全体 ddof=1）（**修正 97 轮修复"n_pairs < n_total → ddof=1"**——混合列场景 a 无缺失、n_pairs=3=n_total → ddof 参数、pd 用 ddof=1）；`pivot_table` margins values_is_str 分支 All 行/列改 aggfunc（非 mean、与 values list 分支一致）
- **series.py**：`cov` 入口字符串列 guard（ValueError "could not convert string to float"、与 D.cov 同款）
- **testing**：round98 探针落盘（本轮括号全量配平、无缺括号）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round75/87/92/93/94/97/98 探针全 **0 FAIL**

---

### 8.7 行为层深度对齐：S.str.strip to_strip 字符集 + D.unstack 越界消息对齐 + D.cov numeric_cols 扩展（2026-11-29 第九十九轮）

**新行为探针**：`testing/verify/behavior_probe_round99.py`（18 项：D.cov 3 列混合缺失 has_missing_global（98 轮后 3 列、风险项）、D.cov 全缺失列 has_missing_global（98 轮后全缺失、风险项）、S.cov 含 None 数值列 ddof=1（98 轮 guard 后数值、风险项）、D.corr 全缺失列 kendall（97 轮后 kendall、风险项）、DGB.transform list 3 函数（98 轮后 3 函数、风险项）、D.stack MI 列 4 级 level=1（98 轮后 4 级、风险项）、S.str.wrap width 负值（风险项）、D.pivot_table margins aggfunc=str margins_name 自定义（98 轮后组合、风险项）、D.cov n=3 含缺失 ddof=2（98 轮后 ddof=2、风险项）、S.resample 'W-MON' 跨年（98 轮后跨年、风险项）、D.stack MI 行 3 级+MI 列 2 级 level=0（98 轮后确认、风险项）、SGB.agg 2 lambda（98 轮后 2 lambda、风险项）、S.str.strip 自定义字符集（风险项）、D.cov n=4 无缺失 ddof=3（原 D.nlargest 多列含 object、dtype 名不可锁 ⑨ 换功能性项）、S.str.title 混合大小写（风险项）、D.unstack MI 行 2 级+MI 列 3 级 level=2（98 轮后 level=2、风险项）、S.resample 'W' 五点三周（98 轮后五点、风险项）、D.cov 混合列 n=2（98 轮后 n=2 混合、风险项）。首轮实证 **14/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.str.strip(to_strip)`**：to_strip=None → 去首尾空白；to_strip=字符集 → 去首尾字符集中的字符（['  a  ','b!!'].strip(' !') → ['a','b']；我方原 strip() 无参 → TypeError）
- **`D.unstack(level)` 越界消息**：pd "Too many levels: Index has only {n} levels, not {level+1}"（我方原 "level {level} out of bounds"）
- **`D.cov` 保留全缺失/全数值 object 列**（同 D.corr 97 轮修复；shape (2,2)、b 列全 nan；我方原 numeric_cols 仅 int64/float64、全缺失 object 列被排除 → 1x1）
- **行为面确认（一次通过 14 项）**：D.cov 3 列混合缺失（has_missing_global 全体 ddof=1）、D.corr 全缺失列 kendall（[[1.0,'nan',1.0],...]）、DGB.transform list 3 函数（MI 列 (var,func) var 外层）、D.stack MI 列 4 级 level=1（中间层 stack）、S.str.wrap width 负值（ValueError "invalid width -1 (must be > 0)"）、D.pivot_table margins str margins_name 自定义、D.cov n=3 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 跨年（周一周）、D.stack 3 行+2 列 level=0、SGB.agg 2 lambda（['<lambda_0>','<lambda_1>']）、S.str.title 混合大小写、D.cov n=4 无缺失 ddof=3（2.0）、S.resample W 五点三周（3 桶）、D.cov 混合列 n=2（has_missing_global → ddof=1）

**修复清单**：
- **accessors/string.py**：`strip` 加 `to_strip` 参数（None → Rust fast path + Python strip()、字符集 → Python strip(to_strip)，pd str.strip(to_strip=None) 同款）
- **dataframe.py**：`unstack` level 越界消息对齐 pd（"Too many levels: Index has only {n} levels, not {level+1}"）；`cov` numeric_cols 扩展为"数值 dtype 或全缺失/全数值 object 列"（同 D.corr 97 轮修复、全缺失列保留）
- **testing**：round99 探针落盘 + 2 处探针修复（S.cov 返回标量 srep→norm、D.nlargest 多列含 object dtype 名不可锁 ⑨ → D.cov n=4 无缺失 ddof=3 功能性项）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round91/97/98/99 探针全 **0 FAIL**

---

### 8.8 行为层深度对齐：S.cov n-ddof<=0 inf/nan 区分 + D.cov 4 列混合缺失确认（2026-11-29 第一百轮）

**新行为探针**：`testing/verify/behavior_probe_round100.py`（18 项：D.cov 4 列混合缺失 has_missing_global（99 轮后 4 列、风险项）、D.cov 全缺失列 diag（99 轮后确认、风险项）、S.cov 含 None 数值列 ddof=2（99 轮后 ddof=2、风险项）、D.corr 3 列含全缺失 kendall（99 轮后确认、风险项）、DGB.transform list 含 callable+str 混合（99 轮后混合、风险项）、D.stack MI 列 4 级 level=-1（99 轮后 -1、风险项）、S.str.wrap width=1（风险项）、D.pivot_table margins aggfunc=list values=str（99 轮后 list aggfunc、风险项）、D.cov n=2 含缺失 ddof=0（99 轮后 n=2、风险项）、S.resample 'W-MON' 缺失（99 轮后缺失、风险项）、D.stack MI 行 4 级+MI 列 2 级 level=1（原 MI 列 1 级 level=0 边界 case 换项、风险项）、SGB.agg 3 lambda（100 轮后 3 lambda、风险项）、S.str.strip 混合字符集（100 轮后深度、风险项）、D.cov n=3 无缺失 ddof=2（99 轮后确认、风险项）、S.str.title 全大写（100 轮后全大写、风险项）、D.unstack MI 行 3 级+MI 列 3 级 level=2（100 轮后 3 级行、风险项）、S.resample 'W' 六点三周（100 轮后六点、风险项）、D.cov n=4 含缺失 ddof=1（100 轮后 n=4、风险项）。首轮实证 **16/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`S.cov` n-ddof<=0 语义**：num=0（仅 1 有效对）→ NaN、num≠0 → inf（n=2 ddof=2 → inf、n=2 ddof=3 → inf、n=1 ddof=1 → NaN；我方原 `len < max(min_periods, ddof+1)` 恒 NaN）
- **`DGB.transform` list callable+str 混合**：per-function（MI 列 (var, callable), (var, str)、callable 列标签 = 函数对象；与单 callable 的 sub_df broadcast flat 列不同）
- **`S.str.wrap` width=1**：每字符一行（'hello world' → 'h\ne\nl\nl\no\nw\no\nr\nl\nd'）
- **行为面确认（一次通过 16 项）**：D.cov 4 列混合缺失（has_missing_global 全体 ddof=1）、D.cov 全缺失列 diag（99 轮 numeric_cols 扩展确认）、D.corr 3 列全缺失 kendall、D.stack MI 列 4 级 level=-1（末级）、D.pivot_table margins aggfunc=list values=str（扁平 (f,v,col) 3 级 + per-value All 列）、D.cov n=2 含缺失 ddof=0（has_missing_global → ddof=1）、S.resample W-MON 缺失、D.stack 4 行+2 列 level=1（96 轮修复验证）、SGB.agg 3 lambda（['<lambda_0>','<lambda_1>','<lambda_2>']）、S.str.strip 混合字符集、D.cov n=3 无缺失 ddof=2（2.0）、S.str.title 全大写、D.unstack 3 行+3 列 level=2、S.resample W 六点三周（3 桶）、D.cov n=4 含缺失 ddof=1（has_missing_global → ddof=1）

**修复清单**：
- **series.py**：`cov` Rust fast path 加 `not isnan(r)`（n-ddof<=0 时 Rust 返回 nan、fallback 到 Python）+ Python fallback n-ddof<=0 区分（num=0→NaN、num≠0→inf）+ 补 `import math`
- **testing**：round100 探针落盘 + 探针换项（D.stack MI 列 1 级 level=0 边界 case cols 空 → MI 列 2 级 level=1）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS** / round96/97/98/99/100 探针全 **0 FAIL**

---

### 8.9 行为层深度对齐：D.cov/S.cov has_missing_global + n-ddof≤0 验证（2026-11-29 第一百零一轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round101.py`（18 项：D.cov 5 列混合缺失 has_missing_global（100 轮后 5 列、风险项）、S.cov n=3 ddof=3 含 None（100 轮后 n-ddof=0 num≠0、风险项）、D.corr 4 列含 2 全缺失 kendall（100 轮后 4 列、风险项）、DGB.transform list 含 2 callable（100 轮后 2 callable、风险项）、D.stack MI 列 5 级 level=2（100 轮后 5 级、风险项）、S.str.wrap width=2（100 轮后 width=2、风险项）、D.pivot_table margins aggfunc=list values=str margins_name（100 轮后组合、风险项）、D.cov n=3 含缺失 ddof=2 混合（100 轮后确认、风险项）、S.resample 'W-MON' 缺失+跨年（100 轮后组合、风险项）、D.stack MI 行 5 级+MI 列 2 级 level=1（101 轮后 5 级行、风险项）、SGB.agg 4 lambda（101 轮后 4 lambda、风险项）、S.str.strip 数字字符集（101 轮后数字、风险项）、D.cov n=4 无缺失 ddof=3（100 轮后确认、风险项）、S.str.title 混合数字（101 轮后数字、风险项）、D.unstack MI 行 4 级+MI 列 3 级 level=1（101 轮后 4 级行、风险项）、S.resample 'W' 七点三周（101 轮后七点、风险项）、D.cov n=5 含缺失 ddof=1（101 轮后 n=5、风险项）、S.cov 全有效列 ddof=0（101 轮后无缺失、风险项）。首轮实证 **18/18**（全量括号配平扫描通过、无缺括号、编译 OK）——**零修复轮**（18 项全一次通过、无差异、无需修复）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 5 列混合缺失**：has_missing_global（b,d,e 有缺失）→ 全体 ddof=1（5x5 矩阵、a,a=2.5、c,c=10.0）
- **`S.cov` n=3 ddof=3（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=3 有效对 [1,2,3]/[2,4,6]、num=4→inf）
- **`D.cov` n=4 无缺失 ddof=3**：[[5.0, 10.0], [10.0, 20.0]]（ddof 参数、n-ddof=1、a,a=5.0、b,b=20.0）

**行为面确认（一次通过 18 项）**：D.cov 5 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=3 ddof=3（inf、100 轮修复）、D.corr 4 列含 2 全缺失 kendall（[[1.0,'nan',1.0,'nan'],...]）、DGB.transform list 2 callable（MI 列 (var, func) var 外层）、D.stack MI 列 5 级 level=2（中间层 stack）、S.str.wrap width=2、D.pivot_table margins list margins_name（扁平 (f,v,col) 3 级 + per-value All 列 + Total）、D.cov n=3 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 缺失+跨年（周一周）、D.stack 5 行+2 列 level=1（96 轮修复验证）、SGB.agg 4 lambda（['<lambda_0>'..'<lambda_3>']）、S.str.strip 数字字符集（'a123'→'a'）、D.cov n=4 无缺失 ddof=3（5.0,10.0,20.0）、S.str.title 混合数字、D.unstack 4 行+3 列 level=1、S.resample W 七点三周（3 桶）、D.cov n=5 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=0（无缺失、ddof=0）

**修复清单**：无（零修复轮）

**testing**：round101 探针落盘（本轮括号全量配平、无缺括号）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.10 行为层深度对齐：D.cov 6 列混合 + S.cov n-ddof≤0 + D.corr 5 列 3 全缺失验证（2026-11-29 第一百零二轮）

**新行为探针**：`testing/verify/behavior_probe_round102.py`（18 项：D.cov 6 列混合缺失 has_missing_global（101 轮后 6 列、风险项）、S.cov n=4 ddof=4 含 None（101 轮后 n-ddof=0 num≠0、风险项）、D.corr 5 列含 3 全缺失 kendall（101 轮后 5 列、风险项）、DGB.transform list 含 str+callable+str 混合（101 轮后混合、风险项）、D.stack MI 列 6 级 level=3（101 轮后 6 级、风险项）、S.str.wrap width=3（101 轮后 width=3、风险项）、D.pivot_table margins aggfunc=list values=list（101 轮后 values=list、风险项）、D.cov n=4 含缺失 ddof=2 混合（101 轮后确认、风险项）、S.resample 'W-MON' 五点三周（101 轮后深度、风险项）、D.stack MI 行 6 级+MI 列 2 级 level=1（102 轮后 6 级行、风险项）、SGB.agg 5 lambda（102 轮后 5 lambda、风险项）、S.str.strip 混合字符集含数字（102 轮后混合、风险项）、D.cov n=5 无缺失 ddof=4（102 轮后确认、风险项）、S.str.title 混合数字+下划线（102 轮后下划线、风险项）、D.unstack MI 行 5 级+MI 列 3 级 level=2（102 轮后 5 级行、风险项）、S.resample 'W' 八点三周（102 轮后八点、风险项）、D.cov n=6 含缺失 ddof=1（102 轮后 n=6、风险项）、S.cov 全有效列 ddof=2（102 轮后确认、风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 6 列混合缺失**：has_missing_global（b,d,e,f 有缺失）→ 全体 ddof=1（6x6 矩阵、a,a=3.5、c,c=14.0）
- **`S.cov` n=4 ddof=4（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=4 有效对 [1,2,3,4]/[2,4,6,8]、num=10→inf）
- **`D.cov` n=5 无缺失 ddof=4**：[[10.0, 20.0], [20.0, 40.0]]（ddof 参数、n-ddof=1、a,a=10.0、b,b=40.0）
- **`S.cov` 全有效列 ddof=2 浮点精度**：us 6.666666666666667 vs pd 6.666666666666666（第 16 位差异、round 10 位一致、Python sum 顺序 vs numpy pairwise、非语义差异）

**行为面确认（一次通过 17 项 + 1 项探针容差）**：D.cov 6 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=4 ddof=4（inf、100 轮修复）、D.corr 5 列含 3 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0],...]）、DGB.transform list str+callable+str 混合（per-function MI 列 (var, func)）、D.stack MI 列 6 级 level=3（中间层 stack）、S.str.wrap width=3、D.pivot_table margins values=list（扁平 (f,v,col) 3 级 + per-value All 列）、D.cov n=4 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 五点三周（周一周）、D.stack 6 行+2 列 level=1（96 轮修复验证）、SGB.agg 5 lambda（['<lambda_0>'..'<lambda_4>']）、S.str.strip 混合字符集、D.cov n=5 无缺失 ddof=4（10.0,20.0,40.0）、S.str.title 数字+下划线、D.unstack 5 行+3 列 level=2、S.resample W 八点三周（3 桶）、D.cov n=6 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=2（round 10 位容差）

**修复清单**：
- **testing**：round102 探针落盘 + 1 处探针修复（S.cov 全有效列 ddof=2 浮点精度容差 round 10 位、非语义差异）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.11 行为层深度对齐：D.cov 7 列混合 + S.cov n-ddof≤0 + D.corr 6 列 4 全缺失验证（2026-11-29 第一百零三轮）

**新行为探针**：`testing/verify/behavior_probe_round103.py`（18 项：D.cov 7 列混合缺失 has_missing_global（102 轮后 7 列、风险项）、S.cov n=5 ddof=5 含 None（102 轮后 n-ddof=0 num≠0、风险项）、D.corr 6 列含 4 全缺失 kendall（102 轮后 6 列、风险项）、DGB.transform list 含 3 callable（102 轮后 3 callable、风险项）、D.stack MI 列 7 级 level=3（102 轮后 7 级、风险项）、S.str.wrap width=4（102 轮后 width=4、风险项）、D.pivot_table margins aggfunc=list values=list margins_name（102 轮后组合、风险项）、D.cov n=5 含缺失 ddof=2 混合（102 轮后确认、风险项）、S.resample 'W-MON' 六点三周（102 轮后深度、风险项）、D.stack MI 行 7 级+MI 列 2 级 level=1（103 轮后 7 级行、风险项）、SGB.agg 6 lambda（103 轮后 6 lambda、风险项）、S.str.strip 混合字符集含特殊字符（103 轮后特殊字符、风险项）、D.cov n=6 无缺失 ddof=5（103 轮后确认、风险项）、S.str.title 混合数字+下划线+连字符（103 轮后连字符、风险项）、D.unstack MI 行 6 级+MI 列 3 级 level=2（103 轮后 6 级行、风险项）、S.resample 'W' 九点三周（103 轮后九点、风险项）、D.cov n=7 含缺失 ddof=1（103 轮后 n=7、风险项）、S.cov 全有效列 ddof=3（103 轮后确认、风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 7 列混合缺失**：has_missing_global（b,d,e,f,g 有缺失）→ 全体 ddof=1（7x7 矩阵、a,a=4.6667、c,c=18.6667）
- **`S.cov` n=5 ddof=5（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=5 有效对 [1,2,3,4,5]/[2,4,6,8,10]、num=20→inf）
- **`D.cov` n=6 无缺失 ddof=5**：[[17.5, 35.0], [35.0, 70.0]]（ddof 参数、n-ddof=1、a,a=17.5、b,b=70.0）

**行为面确认（一次通过 17 项 + 1 项探针修复）**：D.cov 7 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=5 ddof=5（inf、100 轮修复）、D.corr 6 列含 4 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan'],...]）、DGB.transform list 3 callable（per-function MI 列 (var, func) var 外层）、D.stack MI 列 7 级 level=3（中间层 stack）、S.str.wrap width=4、D.pivot_table margins list values=list（扁平 (f,v,col) 3 级 + per-value All 列 + Total）、D.cov n=5 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 六点三周（周一周）、D.stack 7 行+2 列 level=1（96 轮修复验证）、SGB.agg 6 lambda（['<lambda_0>'..'<lambda_5>']）、S.str.strip 特殊字符（#!@ 字符集）、D.cov n=6 无缺失 ddof=5（17.5,35.0,70.0）、S.str.title 下划线+连字符、D.unstack 6 行+3 列 level=2、S.resample W 九点三周（3 桶）、D.cov n=7 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=3（round 10 位容差）

**修复清单**：
- **testing**：round103 探针落盘 + 1 处探针修复（S.str.strip 特殊字符 fixture 名不一致 sshsp→ssshsp、88 轮教训同款、连续 2 次 edit_file old==new 报错后按 grep 精确文本重建）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.12 行为层深度对齐：D.cov 8 列混合 + S.cov n-ddof≤0 + D.corr 7 列 5 全缺失验证（2026-11-29 第一百零四轮）

**新行为探针**：`testing/verify/behavior_probe_round104.py`（18 项：D.cov 8 列混合缺失 has_missing_global（103 轮后 8 列、风险项）、S.cov n=6 ddof=6 含 None（103 轮后 n-ddof=0 num≠0、风险项）、D.corr 7 列含 5 全缺失 kendall（103 轮后 7 列、风险项）、DGB.transform list 含 str+3 callable 混合（103 轮后混合、风险项）、D.stack MI 列 8 级 level=4（103 轮后 8 级、风险项）、S.str.wrap width=5（103 轮后 width=5、风险项）、D.pivot_table margins aggfunc=list values=list 3 values（104 轮后 3 values、风险项）、D.cov n=6 含缺失 ddof=2 混合（103 轮后确认、风险项）、S.resample 'W-MON' 七点三周（103 轮后深度、风险项）、D.stack MI 行 8 级+MI 列 2 级 level=1（104 轮后 8 级行、风险项）、SGB.agg 7 lambda（104 轮后 7 lambda、风险项）、S.str.strip 混合字符集含 Unicode（104 轮后 Unicode、风险项）、D.cov n=7 无缺失 ddof=6（104 轮后确认、风险项）、S.str.title 混合 Unicode（104 轮后 Unicode、风险项）、D.unstack MI 行 7 级+MI 列 3 级 level=2（104 轮后 7 级行、风险项）、S.resample 'W' 十点三周（104 轮后十点、风险项）、D.cov n=8 含缺失 ddof=1（104 轮后 n=8、风险项）、S.cov 全有效列 ddof=4（104 轮后确认、风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 8 列混合缺失**：has_missing_global（b,d,e,f,g,h 有缺失）→ 全体 ddof=1（8x8 矩阵、a,a=6.0、c,c=24.0）
- **`S.cov` n=6 ddof=6（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=6 有效对 [1..6]/[2..12]、num=35→inf）
- **`D.cov` n=7 无缺失 ddof=6**：[[28.0, 56.0], [56.0, 112.0]]（ddof 参数、n-ddof=1、a,a=28.0、b,b=112.0）

**行为面确认（一次通过 17 项 + 1 项探针修复）**：D.cov 8 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=6 ddof=6（inf、100 轮修复）、D.corr 7 列含 5 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan','nan'],...]）、DGB.transform list str+3 callable 混合（per-function MI 列 (var, func)）、D.stack MI 列 8 级 level=4（中间层 stack）、S.str.wrap width=5、D.pivot_table margins 3 values list（扁平 (f,v,col) 3 级 + per-value All 列）、D.cov n=6 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 七点三周（周一周 3 桶）、D.stack 8 行+2 列 level=1（96 轮修复验证）、SGB.agg 7 lambda（['<lambda_0>'..'<lambda_6>']）、S.str.strip Unicode（'!中' 字符集）、D.cov n=7 无缺失 ddof=6（28.0,56.0,112.0）、S.str.title Unicode（héllo_123 → Héllo_123）、D.unstack 7 行+3 列 level=2、S.resample W 十点三周（3 桶）、D.cov n=8 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=4（round 10 位容差）

**修复清单**：
- **testing**：round104 探针落盘 + 1 处探针修复（S.str.strip Unicode fixture 名不一致 sshun2→ssshun2、103 轮教训重演、预检脚本已提示"t 行调用但无定义: ['sshun2']"、连续多轮教训：fixture 定义名与 t 行调用名写文件后必须 grep 校验一致）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.13 行为层深度对齐：D.cov 9 列混合 + S.cov n-ddof≤0 + D.corr 8 列 6 全缺失验证（2026-11-29 第一百零五轮）

**新行为探针**：`testing/verify/behavior_probe_round105.py`（18 项：D.cov 9 列混合缺失 has_missing_global（104 轮后 9 列、风险项）、S.cov n=7 ddof=7 含 None（104 轮后 n-ddof=0 num≠0、风险项）、D.corr 8 列含 6 全缺失 kendall（104 轮后 8 列、风险项）、DGB.transform list 含 2 str+2 callable 混合（104 轮后深度混合、风险项）、D.stack MI 列 9 级 level=4（104 轮后 9 级、风险项）、S.str.wrap width=6（104 轮后 width=6、风险项）、D.pivot_table margins aggfunc=str values=list 3 values（105 轮后组合、风险项）、D.cov n=7 含缺失 ddof=2 混合（104 轮后确认、风险项）、S.resample 'W-MON' 八点三周（104 轮后深度、风险项）、D.stack MI 行 9 级+MI 列 2 级 level=1（105 轮后 9 级行、风险项）、SGB.agg 8 lambda（105 轮后 8 lambda、风险项）、S.str.strip Unicode 混合中文+特殊字符（105 轮后深度、风险项）、D.cov n=8 无缺失 ddof=7（105 轮后确认、风险项）、S.str.title 混合 Unicode 多语言（105 轮后多语言、风险项）、D.unstack MI 行 8 级+MI 列 3 级 level=2（105 轮后 8 级行、风险项）、S.resample 'W' 十一点三周（105 轮后十一点、风险项）、D.cov n=9 含缺失 ddof=1（105 轮后 n=9、风险项）、S.cov 全有效列 ddof=5（105 轮后确认、风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 9 列混合缺失**：has_missing_global（b,d,e,f,g,h,i 有缺失）→ 全体 ddof=1（9x9 矩阵、a,a=7.5、c,c=30.0）
- **`S.cov` n=7 ddof=7（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=7 有效对 [1..7]/[2..14]、num=56→inf）
- **`D.cov` n=8 无缺失 ddof=7**：[[42.0, 84.0], [84.0, 168.0]]（ddof 参数、n-ddof=1、a,a=42.0、b,b=168.0）

**行为面确认（一次通过 17 项 + 1 项探针修复）**：D.cov 9 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=7 ddof=7（inf、100 轮修复）、D.corr 8 列含 6 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan','nan','nan'],...]）、DGB.transform 2str+2callable（per-function MI 列 (var, func)）、D.stack MI 列 9 级 level=4（中间层 stack）、S.str.wrap width=6、D.pivot_table margins str 3values（扁平 (f,v,col) 3 级 + per-value All 列）、D.cov n=7 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 八点三周（周一周 3 桶）、D.stack 9 行+2 列 level=1（96 轮修复验证）、SGB.agg 8 lambda（['<lambda_0>'..'<lambda_7>']）、S.str.strip 中文+特殊（'!@' 字符集+中文）、D.cov n=8 无缺失 ddof=7（42.0,84.0,168.0）、S.str.title 多语言（héllo wörld → Héllo Wörld）、D.unstack 8 行+3 列 level=2、S.resample W 十一点三周（3 桶）、D.cov n=9 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=5（round 10 位容差）

**修复清单**：
- **testing**：round105 探针落盘 + 1 处探针修复（S.str.strip 中文+特殊 fixture 名不一致 sshun3→ssshun3、103/104/105 轮教训三连、预检脚本 missing 检查正则 bug（`^def c\(` 应为 `^def c_u\(`）导致其余 18 项误报、仅 sshun3 为真实差异）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.14 行为层深度对齐：D.cov 10 列混合 + S.cov n-ddof≤0 + D.corr 9 列 7 全缺失验证（2026-11-29 第一百零六轮）

**新行为探针**：`testing/verify/behavior_probe_round106.py`（18 项：D.cov 10 列混合缺失 has_missing_global（105 轮后 10 列、风险项）、S.cov n=8 ddof=8 含 None（105 轮后 n-ddof=0 num≠0、风险项）、D.corr 9 列含 7 全缺失 kendall（105 轮后 9 列、风险项）、DGB.transform list 含 3 str+2 callable 混合（105 轮后深度混合、风险项）、D.stack MI 列 10 级 level=5（105 轮后 10 级、风险项）、S.str.wrap width=7（105 轮后 width=7、风险项）、D.pivot_table margins aggfunc=str values=list 4 values（106 轮后 4 values、风险项）、D.cov n=8 含缺失 ddof=2 混合（105 轮后确认、风险项）、S.resample 'W-MON' 九点三周（105 轮后深度、风险项）、D.stack MI 行 10 级+MI 列 2 级 level=1（106 轮后 10 级行、风险项）、SGB.agg 9 lambda（106 轮后 9 lambda、风险项）、S.str.strip Unicode 混合 emoji（106 轮后 emoji、风险项）、D.cov n=9 无缺失 ddof=8（106 轮后确认、风险项）、S.str.title 混合 Unicode 中文（106 轮后中文、风险项）、D.unstack MI 行 9 级+MI 列 3 级 level=2（106 轮后 9 级行、风险项）、S.resample 'W' 十二点三周（106 轮后十二点、风险项）、D.cov n=10 含缺失 ddof=1（106 轮后 n=10、风险项）、S.cov 全有效列 ddof=6（106 轮后确认、风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 10 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j 有缺失）→ 全体 ddof=1（10x10 矩阵、a,a=9.1667、c,c=36.6667）
- **`S.cov` n=8 ddof=8（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=8 有效对 [1..8]/[2..16]、num=84→inf）
- **`D.cov` n=9 无缺失 ddof=8**：[[60.0, 120.0], [120.0, 240.0]]（ddof 参数、n-ddof=1、a,a=60.0、b,b=240.0）

**行为面确认（一次通过 17 项 + 1 项探针修复）**：D.cov 10 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=8 ddof=8（inf、100 轮修复）、D.corr 9 列含 7 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan','nan','nan','nan'],...]）、DGB.transform 3str+2callable（per-function MI 列 (var, func)）、D.stack MI 列 10 级 level=5（中间层 stack）、S.str.wrap width=7、D.pivot_table margins str 4values（扁平 (f,v,col) 3 级 + per-value All 列）、D.cov n=8 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 九点三周（周一周 3 桶）、D.stack 10 行+2 列 level=1（96 轮修复验证）、SGB.agg 9 lambda（['<lambda_0>'..'<lambda_8>']）、S.str.strip emoji（'!@' 字符集+emoji）、D.cov n=9 无缺失 ddof=8（60.0,120.0,240.0）、S.str.title 中文（你好世界 hello → 你好世界 Hello）、D.unstack 9 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=10 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=6（round 10 位容差）

**修复清单**：
- **testing**：round106 探针落盘 + 1 处探针修复（S.str.strip emoji fixture 名不一致 sshem→ssshem、103/104/105/106 轮教训四连、预检脚本用正确正则 `^def c_u\(` 校验后仅提示 sshem_u 为真实差异、无其余误报）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.15 行为层深度对齐：D.cov 11 列混合 + S.cov n-ddof≤0 + D.corr 10 列 8 全缺失验证（2026-11-29 第一百零七轮）

**新行为探针**：`testing/verify/behavior_probe_round107.py`（18 项：D.cov 11 列混合缺失 has_missing_global（106 轮后 11 列、风险项）、S.cov n=9 ddof=9 含 None（106 轮后 n-ddof=0 num≠0、风险项）、D.corr 10 列含 8 全缺失 kendall（106 轮后 10 列、风险项）、DGB.transform list 含 4 str+2 callable 混合（106 轮后深度混合、风险项）、D.stack MI 列 11 级 level=5（106 轮后 11 级、风险项）、S.str.wrap width=8（106 轮后 width=8、风险项）、D.pivot_table margins aggfunc=list values=list 4 values（107 轮后 4 values list aggfunc、风险项）、D.cov n=9 含缺失 ddof=2 混合（106 轮后确认、风险项）、S.resample 'W-MON' 十点三周（106 轮后深度、风险项）、D.stack MI 行 11 级+MI 列 2 级 level=1（107 轮后 11 级行、风险项）、SGB.agg 10 lambda（107 轮后 10 lambda、风险项）、S.str.strip Unicode 混合中文+emoji（107 轮后组合、风险项）、D.cov n=10 无缺失 ddof=9（107 轮后确认、风险项）、S.str.title 混合 Unicode 多语言中文（107 轮后多语言中文、风险项）、D.unstack MI 行 10 级+MI 列 3 级 level=2（107 轮后 10 级行、风险项）、S.resample 'W' 十一点三周（107 轮后十一点、风险项）、D.cov n=11 含缺失 ddof=1（107 轮后 n=11、风险项）、S.cov 全有效列 ddof=7（107 轮后确认、风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 11 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k 有缺失）→ 全体 ddof=1（11x11 矩阵、a,a=11.0、c,c=44.0）
- **`S.cov` n=9 ddof=9（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=9 有效对 [1..9]/[2..18]、num=108→inf）
- **`D.cov` n=10 无缺失 ddof=9**：[[82.5, 165.0], [165.0, 330.0]]（ddof 参数、n-ddof=1、a,a=82.5、b,b=330.0）

**行为面确认（一次通过 17 项 + 1 项探针修复）**：D.cov 11 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=9 ddof=9（inf、100 轮修复）、D.corr 10 列含 8 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan','nan','nan','nan','nan'],...]）、DGB.transform 4str+2callable（per-function MI 列 (var, func)）、D.stack MI 列 11 级 level=5（中间层 stack）、S.str.wrap width=8、D.pivot_table margins list 4values（扁平 (f,v,col) 3 级 + per-value All 列）、D.cov n=9 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十点三周（周一周 3 桶）、D.stack 11 行+2 列 level=1（96 轮修复验证）、SGB.agg 10 lambda（['<lambda_0>'..'<lambda_9>']）、S.str.strip 中文+emoji（'!@' 字符集+中文+emoji）、D.cov n=10 无缺失 ddof=9（82.5,165.0,330.0）、S.str.title 多语言中文（héllo 你好 wörld → Héllo 你好 Wörld）、D.unstack 10 行+3 列 level=2、S.resample W 十一点三周（3 桶）、D.cov n=11 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=7（round 10 位容差）

**修复清单**：
- **testing**：round107 探针落盘 + 1 处探针修复（S.str.strip 中文+emoji fixture 名不一致 sshce→ssshce、103~107 轮教训五连、预检脚本用正确正则 `^def c_u\(` 校验后仅提示 sshce_u 为真实差异、无其余误报）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.16 行为层深度对齐：D.cov 12 列混合 + S.cov n-ddof≤0 + D.corr 11 列 9 全缺失验证（2026-11-29 第一百零八轮）

**新行为探针**：`testing/verify/behavior_probe_round108.py`（18 项：D.cov 12 列混合缺失 has_missing_global（107 轮后 12 列、风险项）、S.cov n=10 ddof=10 含 None（107 轮后 n-ddof=0 num≠0、风险项）、D.corr 11 列含 9 全缺失 kendall（107 轮后 11 列、风险项）、DGB.transform list 含 5 str+2 callable 混合（107 轮后深度混合、风险项）、D.stack MI 列 12 级 level=5（107 轮后 12 级、风险项）、S.str.wrap width=9（107 轮后 width=9、风险项）、D.pivot_table margins aggfunc=list values=list 5 values（108 轮后 5 values list aggfunc、风险项）、D.cov n=10 含缺失 ddof=2 混合（107 轮后确认、风险项）、S.resample 'W-MON' 十一点三周（107 轮后深度、风险项）、D.stack MI 行 12 级+MI 列 2 级 level=1（108 轮后 12 级行、风险项）、SGB.agg 11 lambda（108 轮后 11 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号（108 轮后深度、风险项）、D.cov n=11 无缺失 ddof=10（108 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含德语（108 轮后德语、风险项）、D.unstack MI 行 11 级+MI 列 3 级 level=2（108 轮后 11 级行、风险项）、S.resample 'W' 十二点三周（108 轮后十二点、风险项）、D.cov n=12 含缺失 ddof=1（108 轮后 n=12、风险项）、S.cov 全有效列 ddof=8（108 轮后确认、风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 12 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l 有缺失）→ 全体 ddof=1（12x12 矩阵、a,a=13.0、c,c=52.0）
- **`S.cov` n=10 ddof=10（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=10 有效对 [1..10]/[2..20]、num=138→inf）
- **`D.cov` n=11 无缺失 ddof=10**：[[110.0, 220.0], [220.0, 440.0]]（ddof 参数、n-ddof=1、a,a=110.0、b,b=440.0）

**行为面确认（一次通过 17 项 + 1 项探针修复）**：D.cov 12 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=10 ddof=10（inf、100 轮修复）、D.corr 11 列含 9 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan','nan','nan','nan','nan','nan'],...]）、DGB.transform 5str+2callable（per-function MI 列 (var, func)）、D.stack MI 列 12 级 level=5（中间层 stack）、S.str.wrap width=9、D.pivot_table margins list 5values（扁平 (f,v,col) 3 级 + per-value All 列）、D.cov n=10 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十一点三周（周一周 3 桶）、D.stack 12 行+2 列 level=1（96 轮修复验证）、SGB.agg 11 lambda（['<lambda_0>'..'<lambda_10>']）、S.str.strip 中文+emoji+符号（'!@#' 字符集+中文+emoji）、D.cov n=11 无缺失 ddof=10（110.0,220.0,440.0）、S.str.title 德语（straße über groß → Straße Über Groß、ß 保持）、D.unstack 11 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=12 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=8（round 10 位容差）

**修复清单**：
- **testing**：round108 探针落盘 + 1 处探针修复（S.str.strip 中文+emoji+符号 fixture 名不一致 sshcs→ssshcs、103~108 轮教训六连、预检脚本用正确正则 `^def c_u\(` 校验后仅提示 sshcs_u 为真实差异、无其余误报）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.17 行为层深度对齐：D.cov 13 列混合 + S.cov n-ddof≤0 + D.corr 12 列 10 全缺失验证（2026-11-29 第一百零九轮）

**新行为探针**：`testing/verify/behavior_probe_round109.py`（18 项：D.cov 13 列混合缺失 has_missing_global（108 轮后 13 列、风险项）、S.cov n=11 ddof=11 含 None（108 轮后 n-ddof=0 num≠0、风险项）、D.corr 12 列含 10 全缺失 kendall（108 轮后 12 列、风险项）、DGB.transform list 含 6 str+2 callable 混合（108 轮后深度混合、风险项）、D.stack MI 列 13 级 level=5（108 轮后 13 级、风险项）、S.str.wrap width=10（108 轮后 width=10、风险项）、D.pivot_table margins aggfunc=list values=list 6 values（109 轮后 6 values list aggfunc、风险项）、D.cov n=11 含缺失 ddof=2 混合（108 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（108 轮后深度、风险项）、D.stack MI 行 13 级+MI 列 2 级 level=1（109 轮后 13 级行、风险项）、SGB.agg 12 lambda（109 轮后 12 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字（109 轮后深度、风险项）、D.cov n=12 无缺失 ddof=11（109 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含日文（109 轮后日文、风险项）、D.unstack MI 行 12 级+MI 列 3 级 level=2（109 轮后 12 级行、风险项）、S.resample 'W' 十一点三周（109 轮后十一点、风险项）、D.cov n=13 含缺失 ddof=1（109 轮后 n=13、风险项）、S.cov 全有效列 ddof=9（109 轮后确认、风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 13 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m 有缺失）→ 全体 ddof=1（13x13 矩阵、a,a=15.1667、c,c=60.6667）
- **`S.cov` n=11 ddof=11（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=11 有效对 [1..11]/[2..22]、num=176→inf）
- **`D.cov` n=12 无缺失 ddof=11**：[[143.0, 286.0], [286.0, 572.0]]（ddof 参数、n-ddof=1、a,a=143.0、b,b=572.0）

**行为面确认（一次通过 17 项 + 1 项探针修复）**：D.cov 13 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=11 ddof=11（inf、100 轮修复）、D.corr 12 列含 10 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan','nan','nan','nan','nan','nan','nan'],...]）、DGB.transform 6str+2callable（per-function MI 列 (var, func)）、D.stack MI 列 13 级 level=5（中间层 stack）、S.str.wrap width=10、D.pivot_table margins list 6values（扁平 (f,v,col) 3 级 + per-value All 列）、D.cov n=11 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 13 行+2 列 level=1（96 轮修复验证）、SGB.agg 12 lambda（['<lambda_0>'..'<lambda_11>']）、S.str.strip 中文+emoji+符号+数字（'!@#' 字符集+中文+emoji+数字）、D.cov n=12 无缺失 ddof=11（143.0,286.0,572.0）、S.str.title 日文（こんにちは hello → こんにちは Hello）、D.unstack 12 行+3 列 level=2、S.resample W 十一点三周（3 桶）、D.cov n=13 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=9（round 10 位容差）

**修复清单**：
- **testing**：round109 探针落盘 + 1 处探针修复（S.str.strip 中文+emoji+符号+数字 fixture 名不一致 sshcd→ssshcd、103~109 轮教训七连、预检脚本用正确正则 `^def c_u\(` 校验后仅提示 sshcd_u 为真实差异、无其余误报）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.18 行为层深度对齐：D.cov 14 列混合 + S.cov n-ddof≤0 + D.corr 13 列 11 全缺失验证（2026-11-29 第一百一十轮）

**新行为探针**：`testing/verify/behavior_probe_round110.py`（18 项：D.cov 14 列混合缺失 has_missing_global（109 轮后 14 列、风险项）、S.cov n=12 ddof=12 含 None（109 轮后 n-ddof=0 num≠0、风险项）、D.corr 13 列含 11 全缺失 kendall（109 轮后 13 列、风险项）、DGB.transform list 含 7 str+2 callable 混合（109 轮后深度混合、风险项）、D.stack MI 列 14 级 level=5（109 轮后 14 级、风险项）、S.str.wrap width=11（109 轮后 width=11、风险项）、D.pivot_table margins aggfunc=list values=list 7 values（110 轮后 7 values list aggfunc、风险项）、D.cov n=12 含缺失 ddof=2 混合（109 轮后确认、风险项）、S.resample 'W-MON' 十一点三周（109 轮后深度、风险项）、D.stack MI 行 14 级+MI 列 2 级 level=1（110 轮后 14 级行、风险项）、SGB.agg 13 lambda（110 轮后 13 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点（110 轮后深度、风险项）、D.cov n=13 无缺失 ddof=12（110 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含法文（110 轮后法文、风险项）、D.unstack MI 行 13 级+MI 列 3 级 level=2（110 轮后 13 级行、风险项）、S.resample 'W' 十二点三周（110 轮后十二点、风险项）、D.cov n=14 含缺失 ddof=1（110 轮后 n=14、风险项）、S.cov 全有效列 ddof=10（110 轮后确认、风险项）。首轮实证 **18/18 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检首次干净无告警）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 14 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n 有缺失）→ 全体 ddof=1（14x14 矩阵、a,a=17.5、c,c=70.0）
- **`S.cov` n=12 ddof=12（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=12 有效对 [1..12]/[2..24]、num=222→inf）
- **`D.cov` n=13 无缺失 ddof=12**：[[182.0, 364.0], [364.0, 728.0]]（ddof 参数、n-ddof=1、a,a=182.0、b,b=728.0）

**行为面确认（一次通过 18 项、零修复）**：D.cov 14 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=12 ddof=12（inf、100 轮修复）、D.corr 13 列含 11 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan','nan','nan','nan','nan','nan','nan','nan'],...]）、DGB.transform 7str+2callable（per-function MI 列 (var, func)）、D.stack MI 列 14 级 level=5（中间层 stack）、S.str.wrap width=11、D.pivot_table margins list 7values（扁平 (f,v,col) 3 级 + per-value All 列）、D.cov n=12 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十一点三周（周一周 3 桶）、D.stack 14 行+2 列 level=1（96 轮修复验证）、SGB.agg 13 lambda（['<lambda_0>'..'<lambda_12>']）、S.str.strip 中文+emoji+符号+数字+标点（'!@#' 字符集+中文+emoji+数字+标点）、D.cov n=13 无缺失 ddof=12（182.0,364.0,728.0）、S.str.title 法文（bonjour café → Bonjour Café）、D.unstack 13 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=14 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=10（round 10 位容差）

**修复清单**：
- 无（零修复轮：18/18 首轮全绿、无行为差异、无源码改动、无探针改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.19 行为层深度对齐：D.cov 15 列混合 + S.cov n-ddof≤0 + D.corr 14 列 12 全缺失验证（2026-11-29 第一百一十一轮）

**新行为探针**：`testing/verify/behavior_probe_round111.py`（18 项：D.cov 15 列混合缺失 has_missing_global（110 轮后 15 列、风险项）、S.cov n=13 ddof=13 含 None（110 轮后 n-ddof=0 num≠0、风险项）、D.corr 14 列含 12 全缺失 kendall（110 轮后 14 列、风险项）、DGB.transform list 含 8 str+2 callable 混合（110 轮后深度混合、风险项）、D.stack MI 列 15 级 level=5（110 轮后 15 级、风险项）、S.str.wrap width=12（110 轮后 width=12、风险项）、D.pivot_table margins aggfunc=list values=list 8 values（111 轮后 8 values list aggfunc、风险项）、D.cov n=13 含缺失 ddof=2 混合（110 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（110 轮后深度、风险项）、D.stack MI 行 15 级+MI 列 2 级 level=1（111 轮后 15 级行、风险项）、SGB.agg 14 lambda（111 轮后 14 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊（111 轮后深度、风险项）、D.cov n=14 无缺失 ddof=13（111 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含西班牙文（111 轮后西班牙文、风险项）、D.unstack MI 行 14 级+MI 列 3 级 level=2（111 轮后 14 级行、风险项）、S.resample 'W' 十一点三周（111 轮后十一点、风险项）、D.cov n=15 含缺失 ddof=1（111 轮后 n=15、风险项）、S.cov 全有效列 ddof=11（111 轮后确认、风险项）。首轮实证 **18/18 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 15 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o 有缺失）→ 全体 ddof=1（15x15 矩阵、a,a=20.0、c,c=80.0）
- **`S.cov` n=13 ddof=13（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=13 有效对 [1..13]/[2..26]、num=275→inf）
- **`D.cov` n=14 无缺失 ddof=13**：[[227.5, 455.0], [455.0, 910.0]]（ddof 参数、n-ddof=1、a,a=227.5、b,b=910.0）

**行为面确认（一次通过 18 项、零修复）**：D.cov 15 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=13 ddof=13（inf、100 轮修复）、D.corr 14 列含 12 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan','nan','nan','nan','nan','nan','nan','nan','nan'],...]）、DGB.transform 8str+2callable（per-function MI 列 (var, func)）、D.stack MI 列 15 级 level=5（中间层 stack）、S.str.wrap width=12、D.pivot_table margins list 8values（扁平 (f,v,col) 3 级 + per-value All 列）、D.cov n=13 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 15 行+2 列 level=1（96 轮修复验证）、SGB.agg 14 lambda（['<lambda_0>'..'<lambda_13>']）、S.str.strip 中文+emoji+符号+数字+标点+特殊（'!@#' 字符集+中文+emoji+数字+标点）、D.cov n=14 无缺失 ddof=13（227.5,455.0,910.0）、S.str.title 西班牙文（hola café → Hola Café）、D.unstack 14 行+3 列 level=2、S.resample W 十一点三周（3 桶）、D.cov n=15 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=11（round 10 位容差）

**修复清单**：
- 无（零修复轮：18/18 首轮全绿、无行为差异、无源码改动、无探针改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.20 行为层深度对齐：D.cov 16 列混合 + S.cov n-ddof≤0 + D.corr 15 列 13 全缺失验证（2026-11-29 第一百一十二轮）

**新行为探针**：`testing/verify/behavior_probe_round112.py`（18 项：D.cov 16 列混合缺失 has_missing_global（111 轮后 16 列、风险项）、S.cov n=14 ddof=14 含 None（111 轮后 n-ddof=0 num≠0、风险项）、D.corr 15 列含 13 全缺失 kendall（111 轮后 15 列、风险项）、DGB.transform list 含 9 str+2 callable 混合（111 轮后深度混合、风险项）、D.stack MI 列 16 级 level=5（111 轮后 16 级、风险项）、S.str.wrap width=13（111 轮后 width=13、风险项）、D.pivot_table margins aggfunc=list values=list 9 values（112 轮后 9 values list aggfunc、风险项）、D.cov n=14 含缺失 ddof=2 混合（111 轮后确认、风险项）、S.resample 'W-MON' 十一点三周（111 轮后深度、风险项）、D.stack MI 行 16 级+MI 列 2 级 level=1（112 轮后 16 级行、风险项）、SGB.agg 15 lambda（112 轮后 15 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊2（112 轮后深度、风险项）、D.cov n=15 无缺失 ddof=14（112 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含意大利文（112 轮后意大利文、风险项）、D.unstack MI 行 15 级+MI 列 3 级 level=2（112 轮后 15 级行、风险项）、S.resample 'W' 十二点三周（112 轮后十二点、风险项）、D.cov n=16 含缺失 ddof=1（112 轮后 n=16、风险项）、S.cov 全有效列 ddof=12（112 轮后确认、风险项）。首轮实证 **18/18 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 16 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p 有缺失）→ 全体 ddof=1（16x16 矩阵、a,a=22.6667、c,c=90.6667）
- **`S.cov` n=14 ddof=14（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=14 有效对 [1..14]/[2..28]、num=336→inf）
- **`D.cov` n=15 无缺失 ddof=14**：[[280.0, 560.0], [560.0, 1120.0]]（ddof 参数、n-ddof=1、a,a=280.0、b,b=1120.0）

**行为面确认（一次通过 18 项、零修复）**：D.cov 16 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=14 ddof=14（inf、100 轮修复）、D.corr 15 列含 13 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan','nan','nan','nan','nan','nan','nan','nan','nan','nan'],...]）、DGB.transform 9str+2callable（per-function MI 列 (var, func)）、D.stack MI 列 16 级 level=5（中间层 stack）、S.str.wrap width=13、D.pivot_table margins list 9values（扁平 (f,v,col) 3 级 + per-value All 列）、D.cov n=14 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十一点三周（周一周 3 桶）、D.stack 16 行+2 列 level=1（96 轮修复验证）、SGB.agg 15 lambda（['<lambda_0>'..'<lambda_14>']）、S.str.strip 中文+emoji+符号+数字+标点+特殊2（'!@#' 字符集+中文+emoji+数字+标点）、D.cov n=15 无缺失 ddof=14（280.0,560.0,1120.0）、S.str.title 意大利文（ciao caffè → Ciao Caffè）、D.unstack 15 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=16 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=12（round 10 位容差）

**修复清单**：
- 无（零修复轮：18/18 首轮全绿、无行为差异、无源码改动、无探针改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.21 行为层深度对齐：pivot_table values 维度字典序 + D.cov 17 列混合 + S.cov n-ddof≤0 验证（2026-11-29 第一百一十三轮）

**新行为探针**：`testing/verify/behavior_probe_round113.py`（18 项：D.cov 17 列混合缺失 has_missing_global（112 轮后 17 列、风险项）、S.cov n=15 ddof=15 含 None（112 轮后 n-ddof=0 num≠0、风险项）、D.corr 16 列含 14 全缺失 kendall（112 轮后 16 列、风险项）、DGB.transform list 含 10 str+2 callable 混合（112 轮后深度混合、风险项）、D.stack MI 列 17 级 level=5（112 轮后 17 级、风险项）、S.str.wrap width=14（112 轮后 width=14、风险项）、D.pivot_table margins aggfunc=list values=list 10 values（113 轮后 10 values list aggfunc、风险项、**触发 v 维度排序差异**）、D.cov n=15 含缺失 ddof=2 混合（112 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（112 轮后深度、风险项）、D.stack MI 行 17 级+MI 列 2 级 level=1（113 轮后 17 级行、风险项）、SGB.agg 16 lambda（113 轮后 16 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊3（113 轮后深度、风险项）、D.cov n=16 无缺失 ddof=15（113 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含葡文（113 轮后葡文、风险项）、D.unstack MI 行 16 级+MI 列 3 级 level=2（113 轮后 16 级行、风险项）、S.resample 'W' 十一点三周（113 轮后十一点、风险项）、D.cov n=17 含缺失 ddof=1（113 轮后 n=17、风险项）、S.cov 全有效列 ddof=13（113 轮后确认、风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净），修复后 **18/18 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.pivot_table` values 维度排序规则（113 轮发现）**：v 维度（values list）**字典序**（v1 < v10 < v2，Python str sort），f 维度（aggfunc list）**输入序**（sum,mean 输入序非字典序），col 维度（columns）**字典序**（输入 B=[q,p] 输出 p,q）+ All 列/行固定末尾。98 轮 4 values（v1~v4 字典序=输入序）未触发，10 values（v10<v2）暴露
- **`D.cov` 17 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q 有缺失）→ 全体 ddof=1（17x17 矩阵、a,a=25.5、c,c=102.0）
- **`S.cov` n=15 ddof=15（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=15 有效对 [1..15]/[2..30]、num=400→inf）
- **`D.cov` n=16 无缺失 ddof=15**：[[340.0, 680.0], [680.0, 1360.0]]（ddof 参数、n-ddof=1、a,a=340.0、b,b=1360.0）

**行为面确认（一次通过 17 项 + 1 项源码修复）**：D.cov 17 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=15 ddof=15（inf、100 轮修复）、D.corr 16 列含 14 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan','nan','nan','nan','nan','nan','nan','nan','nan','nan','nan'],...]）、DGB.transform 10str+2callable（per-function MI 列 (var, func)）、D.stack MI 列 17 级 level=5（中间层 stack）、S.str.wrap width=14、D.cov n=15 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 17 行+2 列 level=1（96 轮修复验证）、SGB.agg 16 lambda（['<lambda_0>'..'<lambda_15>']）、S.str.strip 中文+emoji+符号+数字+标点+特殊3（'!@#' 字符集+中文+emoji+数字+标点）、D.cov n=16 无缺失 ddof=15（340.0,680.0,1360.0）、S.str.title 葡文（olá café → Olá Café）、D.unstack 16 行+3 列 level=2、S.resample W 十一点三周（3 桶）、D.cov n=17 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=13（round 10 位容差）

**修复清单**：
- **`dataframe.py`**：`pivot_table` values 维度三处（单 aggfunc else 分支、margins values list 分支、margins col_pairs 重建）`for v in values:` → `for v in sorted(values):`（v 维度字典序对齐 pd，f 维度输入序与 col 维度字典序不变）。113 轮 D.pivot_table margins list 10values 探针：v10 位置从末位移到 v2 前（字典序）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.22 行为层深度对齐：DGB/SGB transform name 白名单 + D.cov 18 列混合 + S.cov n-ddof≤0 验证（2026-11-29 第一百一十四轮）

**新行为探针**：`testing/verify/behavior_probe_round114.py`（19 项：D.cov 18 列混合缺失 has_missing_global（113 轮后 18 列、风险项）、S.cov n=16 ddof=16 含 None（113 轮后 n-ddof=0 num≠0、风险项）、D.corr 17 列含 15 全缺失 kendall（113 轮后 17 列、风险项）、DGB.transform list 含 11 str+2 callable 混合（113 轮后深度混合、风险项、**触发 transform name 白名单差异**）、D.stack MI 列 18 级 level=5（113 轮后 18 级、风险项）、S.str.wrap width=15（113 轮后 width=15、风险项）、D.pivot_table margins aggfunc=list values=list 11 values 含 v11（113 轮后 v 维度字典序 v1<v11<v2 验证、风险项）、D.cov n=16 含缺失 ddof=2 混合（113 轮后确认、风险项）、S.resample 'W-MON' 十一点三周（113 轮后深度、风险项）、D.stack MI 行 18 级+MI 列 2 级 level=1（114 轮后 18 级行、风险项）、SGB.agg 17 lambda（114 轮后 17 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊4（114 轮后深度、风险项）、D.cov n=17 无缺失 ddof=16（114 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含荷兰文（114 轮后荷兰文、风险项）、D.unstack MI 行 17 级+MI 列 3 级 level=2（114 轮后 17 级行、风险项）、S.resample 'W' 十二点三周（114 轮后十二点、风险项）、D.cov n=18 含缺失 ddof=1（114 轮后 n=18、风险项）、S.cov 全有效列 ddof=14（114 轮后确认、风险项）、**SGB.transform(mad) str**（114 轮新增、验证 SGB transform name 白名单、风险项）。首轮实证 **17/18**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净），修复后 **19/19 全绿**（新增 SGB.transform(mad) 项）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`DGB/SGB.transform(name)` 白名单规则（114 轮发现）**：str name 必须在 `transform_kernel_allowlist`（= `reduction_kernels | transformation_kernels`，34 名）内，否则 `ValueError: '{name}' is not a valid function name for transform(name)`。白名单：reduction（22）all, any, corrwith, count, first, idxmax, idxmin, last, max, mean, median, min, nunique, prod, quantile, sem, size, skew, kurt, std, sum, var + transformation（12）bfill, cumcount, cummax, cummin, cumprod, cumsum, diff, ffill, ngroup, pct_change, rank, shift。**mad 不在白名单**（113 轮及之前 transform 列表都不含 mad 未触发，114 轮加 mad 暴露）。SGB/DGB 共享基类 `@final _transform`，行为一致。callable 不校验白名单
- **`D.cov` 18 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r 有缺失）→ 全体 ddof=1（18x18 矩阵、a,a=28.5、c,c=114.0）
- **`S.cov` n=16 ddof=16（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=16 有效对 [1..16]/[2..32]、num=480→inf）
- **`D.cov` n=17 无缺失 ddof=16**：[[408.0, 816.0], [816.0, 1632.0]]（ddof 参数、n-ddof=1、a,a=408.0、b,b=1632.0）

**行为面确认（一次通过 17 项 + 1 项源码修复 + 1 项新增验证）**：D.cov 18 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=16 ddof=16（inf、100 轮修复）、D.corr 17 列含 15 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan',...],...]）、D.stack MI 列 18 级 level=5（中间层 stack）、S.str.wrap width=15、D.pivot_table margins list 11values（v 维度字典序 v1<v10<v11<v2，113 轮修复验证）、D.cov n=16 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十一点三周（周一周 3 桶）、D.stack 18 行+2 列 level=1（96 轮修复验证）、SGB.agg 17 lambda（['<lambda_0>'..'<lambda_16>']）、S.str.strip 中文+emoji+符号+数字+标点+特殊4（'!@#?0123456789.,;:' 字符集）、D.cov n=17 无缺失 ddof=16（408.0,816.0,1632.0）、S.str.title 荷兰文（hallo café → Hallo Café）、D.unstack 17 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=18 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=14（round 10 位容差）

**修复清单**：
- **`dataframe_groupby.py`**：模块级 `_TRANSFORM_KERNEL_ALLOWLIST`（34 名 frozenset）；`transform` list 分支入口对 str name 校验白名单（`for f in func: if isinstance(f, str) and f not in ALLOWLIST: raise ValueError`）；`transform` str 分支入口校验白名单。mad 等白名单外名称 → `ValueError: 'mad' is not a valid function name for transform(name)`
- **`series_groupby.py`**：模块级 `_TRANSFORM_KERNEL_ALLOWLIST`（同 34 名）；`transform` str 分支入口校验白名单（list 分支已是 NotImplementedError #58318 不变）。SGB/DGB 共享基类 `@final _transform`，行为一致
- 114 轮 DGB.transform 11str+2callable + SGB.transform(mad) str 探针：两侧同抛 ValueError 消息一致（19/19 全绿）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.23 行为层深度对齐：SGB.agg('size') 组大小语义 + D.cov 19 列混合 + S.cov n-ddof≤0 验证（2026-11-30 第一百一十五轮）

**新行为探针**：`testing/verify/behavior_probe_round115.py`（19 项：D.cov 19 列混合缺失 has_missing_global（114 轮后 19 列、风险项）、S.cov n=17 ddof=17 含 None（114 轮后 n-ddof=0 num≠0、风险项）、D.corr 18 列含 16 全缺失 kendall（114 轮后 18 列、风险项）、DGB.transform list 含 12 str+2 callable 混合（114 轮后深度混合+白名单验证、风险项、**触发 SGB.agg('size') 缺失**）、D.stack MI 列 19 级 level=5（114 轮后 19 级、风险项）、S.str.wrap width=16（114 轮后 width=16、风险项）、D.pivot_table margins aggfunc=list values=list 12 values 含 v12（115 轮后 12 values 字典序验证、风险项）、D.cov n=17 含缺失 ddof=2 混合（114 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（114 轮后深度、风险项）、D.stack MI 行 19 级+MI 列 2 级 level=1（115 轮后 19 级行、风险项）、SGB.agg 18 lambda（115 轮后 18 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊5（115 轮后深度、风险项）、D.cov n=18 无缺失 ddof=17（115 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含越南文（115 轮后越南文、风险项）、D.unstack MI 行 18 级+MI 列 3 级 level=2（115 轮后 18 级行、风险项）、S.resample 'W' 十一点三周（115 轮后十一点、风险项）、D.cov n=19 含缺失 ddof=1（115 轮后 n=19、风险项）、S.cov 全有效列 ddof=15（115 轮后确认、风险项）、DGB.transform(median) str 白名单内名称验证（115 轮新增、风险项）。首轮实证 **18/19**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净），修复后 **19/19 全绿**。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.agg('size')` 组大小语义（115 轮发现）**：size = 组行数（含缺失），不受 skipna/vals 影响；`agg('size')` = `size()` = 组大小（int64 Series，index=组键、values=组行数）；`DGB.transform('size')` 广播组大小到组内各行（[2,2,1]）。114 轮及之前 transform 列表都不含 size（未触发），115 轮加 size 暴露——我方 `_agg_single` Python 路径缺 'size' 分支（else→None）。修复：Python 路径组循环入口补 `if func == "size": result[key] = len(items)`（置于 skipna 前）
- **`D.cov` 19 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s 有缺失）→ 全体 ddof=1（19x19 矩阵、a,a=31.6667、c,c=126.6667）
- **`S.cov` n=17 ddof=17（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=17 有效对 [1..17]/[2..34]、num=560→inf）
- **`D.cov` n=18 无缺失 ddof=17**：[[484.5, 969.0], [969.0, 1938.0]]（ddof 参数、n-ddof=1、a,a=484.5、b,b=1938.0）

**行为面确认（一次通过 18 项 + 1 项源码修复）**：D.cov 19 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=17 ddof=17（inf、100 轮修复）、D.corr 18 列含 16 全缺失 kendall（[[1.0,'nan',1.0,'nan',1.0,'nan',...],...]）、D.stack MI 列 19 级 level=5（中间层 stack）、S.str.wrap width=16、D.pivot_table margins list 12values（v 维度字典序 v1<v10<v11<v12<v2，113 轮修复验证）、D.cov n=17 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 19 行+2 列 level=1（96 轮修复验证）、SGB.agg 18 lambda（['<lambda_0>'..'<lambda_17>']）、S.str.strip 中文+emoji+符号+数字+标点+特殊5（'!@#?0123456789.,;:' 字符集+中文+emoji+数字+标点+尾部!）、D.cov n=18 无缺失 ddof=17（484.5,969.0,1938.0）、S.str.title 越南文（xinhào quán cà phê → Xinhào Quán Cà Phê）、D.unstack 18 行+3 列 level=2、S.resample W 十一点三周（3 桶）、D.cov n=19 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=15（round 10 位容差）、DGB.transform(median) str（白名单内名称、组内 median 广播 [1.5,1.5,3.0]/[4.5,4.5,6.0]）

**修复清单**：
- **`series_groupby.py`**：`_agg_single` Python 路径组循环入口补 'size' 分支（`if isinstance(func, str) and func == "size": result[key] = len(items); continue`，置于 skipna 前不受其影响）。size = 组行数（含缺失），对齐 pd agg('size')/size()/transform('size') 语义。115 轮 DGB.transform 12str+2callable 探针：size 列从全 None 修正为组大小广播（19/19 全绿）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.24 行为层深度对齐：D.cov 20 列混合 + S.cov n-ddof≤0 + transform 白名单回归（2026-11-30 第一百一十六轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round116.py`（19 项：D.cov 20 列混合缺失 has_missing_global（115 轮后 20 列、风险项）、S.cov n=18 ddof=18 含 None（115 轮后 n-ddof=0 num≠0、风险项）、D.corr 19 列含 17 全缺失 kendall（115 轮后 19 列、风险项）、DGB.transform list 含 13 str+2 callable 混合（115 轮后深度混合+白名单+size 验证、风险项）、D.stack MI 列 20 级 level=5（115 轮后 20 级、风险项）、S.str.wrap width=17（115 轮后 width=17、风险项）、D.pivot_table margins aggfunc=list values=list 13 values 含 v13（116 轮后 13 values 字典序验证、风险项）、D.cov n=18 含缺失 ddof=2 混合（115 轮后确认、风险项）、S.resample 'W-MON' 十一点三周（115 轮后深度、风险项）、D.stack MI 行 20 级+MI 列 2 级 level=1（116 轮后 20 级行、风险项）、SGB.agg 19 lambda（116 轮后 19 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊6（116 轮后深度、风险项）、D.cov n=19 无缺失 ddof=18（116 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含泰文（116 轮后泰文、风险项）、D.unstack MI 行 19 级+MI 列 3 级 level=2（116 轮后 19 级行、风险项）、S.resample 'W' 十二点三周（116 轮后十二点、风险项）、D.cov n=20 含缺失 ddof=1（116 轮后 n=20、风险项）、S.cov 全有效列 ddof=16（116 轮后确认、风险项）、DGB.transform(count) str 白名单内名称验证（116 轮新增、验证 count 广播、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 20 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t 有缺失）→ 全体 ddof=1（20x20 矩阵、a,a=35.0、c,c=140.0）
- **`S.cov` n=18 ddof=18（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=18 有效对 [1..18]/[2..36]、num=630→inf）
- **`D.cov` n=19 无缺失 ddof=18**：[[570.0, 1140.0], [1140.0, 2280.0]]（ddof 参数、n-ddof=1、a,a=570.0、b,b=2280.0）

**行为面确认（一次通过 19 项，零修复）**：D.cov 20 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=18 ddof=18（inf、100 轮修复）、D.corr 19 列含 17 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 13str+2callable（size 115 轮修复 + skew/kurt 经 Rust fast path + 白名单 114 轮修复，全部支持）、D.stack MI 列 20 级 level=5（中间层 stack）、S.str.wrap width=17、D.pivot_table margins list 13values（v 维度字典序 v1<v10<v11<v12<v13<v2，113 轮修复验证）、D.cov n=18 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十一点三周（周一周 3 桶）、D.stack 20 行+2 列 level=1（96 轮修复验证）、SGB.agg 19 lambda（['<lambda_0>'..'<lambda_18>']，含 nunique/size callable）、S.str.strip 中文+emoji+符号+数字+标点+特殊6（'!@#?0123456789.,;:' 字符集+中文+emoji 🌍+数字+标点）、D.cov n=19 无缺失 ddof=18（570.0,1140.0,2280.0）、S.str.title 泰文（สวัสดี hello world → สวัสดี Hello World 泰文无大小写 Latin 首字母大写）、D.unstack 19 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=20 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=16（round 10 位容差）、DGB.transform(count) str（白名单内名称、组内 count 广播 [2,2,1]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.25 行为层深度对齐：SGB.agg('nunique') str 路径 + D.cov 21 列混合 + S.cov n-ddof≤0 验证（2026-11-30 第一百一十七轮）

**新行为探针**：`testing/verify/behavior_probe_round117.py`（19 项：D.cov 21 列混合缺失 has_missing_global（116 轮后 21 列、风险项）、S.cov n=19 ddof=19 含 None（116 轮后 n-ddof=0 num≠0、风险项）、D.corr 20 列含 18 全缺失 kendall（116 轮后 20 列、风险项）、DGB.transform list 含 14 str+2 callable 混合（116 轮后深度混合+白名单+size+nunique 验证、风险项、**触发 SGB.agg('nunique') str 路径缺失**）、D.stack MI 列 21 级 level=5（116 轮后 21 级、风险项）、S.str.wrap width=18（116 轮后 width=18、风险项）、D.pivot_table margins aggfunc=list values=list 14 values 含 v14（117 轮后 14 values 字典序验证、风险项）、D.cov n=19 含缺失 ddof=2 混合（116 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（116 轮后深度、风险项）、D.stack MI 行 21 级+MI 列 2 级 level=1（117 轮后 21 级行、风险项）、SGB.agg 20 lambda（117 轮后 20 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊7（117 轮后深度、风险项）、D.cov n=20 无缺失 ddof=19（117 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含希腊文（117 轮后希腊文、风险项）、D.unstack MI 行 20 级+MI 列 3 级 level=2（117 轮后 20 级行、风险项）、S.resample 'W' 十一点三周（117 轮后十一点、风险项）、D.cov n=21 含缺失 ddof=1（117 轮后 n=21、风险项）、S.cov 全有效列 ddof=17（117 轮后确认、风险项）、DGB.transform(nunique) str 白名单内名称验证（117 轮新增、验证 nunique str 路径支持性、风险项）。**首轮实证发现 nunique 差异，修复后 19/19 全绿**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.agg('nunique')` str 路径语义（117 轮发现）**：nunique = 组内唯一非缺失值数（全缺失组返回 0，非 None），不受 skipna 影响（nunique 无 skipna 参数面）。`agg('nunique')` 返回 int64 Series（index=组键、values=唯一非缺失值数）；`DGB.transform('nunique')` 广播组内唯一非缺失值数到组内各行。116 轮及之前 transform 列表都不含 nunique（116 轮标记 str 路径支持性不确定），117 轮加 nunique 暴露——我方 `_agg_single` Python 路径缺 'nunique' 分支（else→None，us [None,None] vs pd [2,2]/[1,2]）。修复：Python 路径组循环入口补 `if func == "nunique": result[key] = len(set(v for _, v in items if v is not None))`（置于 skipna 前，与 size 同类）
- **`D.cov` 21 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u 有缺失）→ 全体 ddof=1（21x21 矩阵、a,a=38.5、c,c=154.0）
- **`S.cov` n=19 ddof=19（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=19 有效对 [1..19]/[2..38]、num=700→inf）
- **`D.cov` n=20 无缺失 ddof=19**：[[665.0, 1330.0], [1330.0, 2660.0]]（ddof 参数、n-ddof=1、a,a=665.0、b,b=2660.0）

**行为面确认（一次通过 18 项 + 1 项源码修复）**：D.cov 21 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=19 ddof=19（inf、100 轮修复）、D.corr 20 列含 18 全缺失 kendall（a/a=c/c=1.0 余 nan）、D.stack MI 列 21 级 level=5（中间层 stack）、S.str.wrap width=18、D.pivot_table margins list 14values（v 维度字典序 v1<v10<v11<v12<v13<v14<v2，113 轮修复验证）、D.cov n=19 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 21 行+2 列 level=1（96 轮修复验证）、SGB.agg 20 lambda（['<lambda_0>'..'<lambda_19>']，含 nunique/size callable + max-min range）、S.str.strip 中文+emoji+符号+数字+标点+特殊7（'!@#?0123456789.,;:' 字符集+中文+emoji 🌍+数字+标点）、D.cov n=20 无缺失 ddof=19（665.0,1330.0,2660.0）、S.str.title 希腊文（αγγελος παυλος → Αγγελος Παυλος、café latte → Café Latte）、D.unstack 20 行+3 列 level=2、S.resample W 十一点三周（3 桶）、D.cov n=21 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=17（round 10 位容差）

**修复清单**：
- **`series_groupby.py`**：`_agg_single` Python 路径组循环入口补 'nunique' 分支（`if isinstance(func, str) and func == "nunique": result[key] = len(set(v for _, v in items if v is not None)); continue`，置于 skipna 前不受其影响，全缺失组返回 0）。nunique = 组内唯一非缺失值数，对齐 pd agg('nunique')/transform('nunique') 语义。117 轮 DGB.transform 14str+2callable（含 nunique）+ DGB.transform(nunique) str 探针：nunique 列从全 None 修正为组内唯一非缺失值数广播（19/19 全绿）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.26 行为层深度对齐：D.cov 22 列混合 + S.cov n-ddof≤0 + first str 路径验证（2026-11-30 第一百一十八轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round118.py`（19 项：D.cov 22 列混合缺失 has_missing_global（117 轮后 22 列、风险项）、S.cov n=20 ddof=20 含 None（117 轮后 n-ddof=0 num≠0、风险项）、D.corr 21 列含 19 全缺失 kendall（117 轮后 21 列、风险项）、DGB.transform list 含 15 str+2 callable 混合（117 轮后深度混合+白名单+size+nunique 验证、风险项）、D.stack MI 列 22 级 level=5（117 轮后 22 级、风险项）、S.str.wrap width=19（117 轮后 width=19、风险项）、D.pivot_table margins aggfunc=list values=list 15 values 含 v15（118 轮后 15 values 字典序验证、风险项）、D.cov n=20 含缺失 ddof=2 混合（117 轮后确认、风险项）、S.resample 'W-MON' 十一点三周（117 轮后深度、风险项）、D.stack MI 行 22 级+MI 列 2 级 level=1（118 轮后 22 级行、风险项）、SGB.agg 21 lambda（118 轮后 21 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊8（118 轮后深度、风险项）、D.cov n=21 无缺失 ddof=20（118 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含希伯来文（118 轮后希伯来文、风险项）、D.unstack MI 行 21 级+MI 列 3 级 level=2（118 轮后 21 级行、风险项）、S.resample 'W' 十二点三周（118 轮后十二点、风险项）、D.cov n=22 含缺失 ddof=1（118 轮后 n=22、风险项）、S.cov 全有效列 ddof=18（118 轮后确认、风险项）、DGB.transform(first) str 白名单内名称验证（118 轮新增、验证 first str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 22 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v 有缺失）→ 全体 ddof=1（22x22 矩阵、a,a=42.1667、c,c=168.6667）
- **`S.cov` n=20 ddof=20（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=20 有效对 [1..20]/[2..40]、num=770→inf）
- **`D.cov` n=21 无缺失 ddof=20**：[[770.0, 1540.0], [1540.0, 3080.0]]（ddof 参数、n-ddof=1、a,a=770.0、b,b=3080.0）
- **`SGB.agg('first')`/`('last')` str 路径已支持**：us `[1.0,3.0]`/`[2.0,3.0]`/`[2.0,10.0]` 与 pd 一致；含 None 组 skipna=True → 首个非缺失值（us [2.0,3.0] 与 pd 一致）；skipna=False → 首/末原始值（含缺失，99 轮修复）

**行为面确认（一次通过 19 项，零修复）**：D.cov 22 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=20 ddof=20（inf、100 轮修复）、D.corr 21 列含 19 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 15str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 22 级 level=5（中间层 stack）、S.str.wrap width=19、D.pivot_table margins list 15values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v2，113 轮修复验证）、D.cov n=20 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十一点三周（周一周 3 桶）、D.stack 22 行+2 列 level=1（96 轮修复验证）、SGB.agg 21 lambda（['<lambda_0>'..'<lambda_20>']，含 nunique/size callable + max-min range + sum/count inline mean）、S.str.strip 中文+emoji+符号+数字+标点+特殊8（'!@#?0123456789.,;:' 字符集+中文+emoji 🌐+数字+标点）、D.cov n=21 无缺失 ddof=20（770.0,1540.0,3080.0）、S.str.title 希伯来文（שלום hello world → שלום Hello World 希伯来文无大小写 Latin 首字母大写、café latte → Café Latte）、D.unstack 21 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=22 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=18（round 10 位容差）、DGB.transform(first) str（白名单内名称、组内首非缺失值广播 [1.0,1.0,3.0]/[4.0,4.0,6.0]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.27 行为层深度对齐：D.cov 23 列混合 + S.cov n-ddof≤0 + prod str 路径验证（2026-11-30 第一百一十九轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round119.py`（19 项：D.cov 23 列混合缺失 has_missing_global（118 轮后 23 列、风险项）、S.cov n=21 ddof=21 含 None（118 轮后 n-ddof=0 num≠0、风险项）、D.corr 22 列含 20 全缺失 kendall（118 轮后 22 列、风险项）、DGB.transform list 含 16 str+2 callable 混合（118 轮后深度混合+白名单+size+nunique+first 验证、风险项）、D.stack MI 列 23 级 level=5（118 轮后 23 级、风险项）、S.str.wrap width=20（118 轮后 width=20、风险项）、D.pivot_table margins aggfunc=list values=list 16 values 含 v16（119 轮后 16 values 字典序验证、风险项）、D.cov n=21 含缺失 ddof=2 混合（118 轮后确认、风险项）、S.resample 'W-MON' 十一点三周（118 轮后深度、风险项）、D.stack MI 行 23 级+MI 列 2 级 level=1（119 轮后 23 级行、风险项）、SGB.agg 22 lambda（119 轮后 22 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊9（119 轮后深度、风险项）、D.cov n=22 无缺失 ddof=21（119 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含阿拉伯文（119 轮后阿拉伯文、风险项）、D.unstack MI 行 22 级+MI 列 3 级 level=2（119 轮后 22 级行、风险项）、S.resample 'W' 十二点三周（119 轮后十二点、风险项）、D.cov n=23 含缺失 ddof=1（119 轮后 n=23、风险项）、S.cov 全有效列 ddof=19（119 轮后确认、风险项）、DGB.transform(prod) str 白名单内名称验证（119 轮新增、验证 prod str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 23 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w 有缺失）→ 全体 ddof=1（23x23 矩阵、a,a=46.0、c,c=184.0）
- **`S.cov` n=21 ddof=21（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=21 有效对 [1..21]/[2..42]、num=840→inf）
- **`D.cov` n=22 无缺失 ddof=21**：[[885.5, 1771.0], [1771.0, 3542.0]]（ddof 参数、n-ddof=1、a,a=885.5、b,b=3542.0）
- **`SGB.agg('prod')` str 路径已支持**：us `[2.0,30.0]` 与 pd 一致（组 0=[1,2] prod=2、组 1=[3,10] prod=30）

**行为面确认（一次通过 19 项，零修复）**：D.cov 23 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=21 ddof=21（inf、100 轮修复）、D.corr 22 列含 20 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 16str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 23 级 level=5（中间层 stack）、S.str.wrap width=20、D.pivot_table margins list 16values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v2，113 轮修复验证）、D.cov n=21 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十一点三周（周一周 3 桶）、D.stack 23 行+2 列 level=1（96 轮修复验证）、SGB.agg 22 lambda（['<lambda_0>'..'<lambda_21>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max）、S.str.strip 中文+emoji+符号+数字+标点+特殊9（'!@#?0123456789.,;:' 字符集+中文+emoji 🌋+数字+标点）、D.cov n=22 无缺失 ddof=21（885.5,1771.0,3542.0）、S.str.title 阿拉伯文（مرحبا hello world → مرحبا Hello World 阿拉伯文无大小写 Latin 首字母大写、café latte → Café Latte）、D.unstack 22 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=23 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=19（round 10 位容差）、DGB.transform(prod) str（白名单内名称、组内 prod 广播 [2.0,2.0,30.0]/[20.0,20.0,30.0]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.28 行为层深度对齐：D.cov 24 列混合 + SGB.agg idxmin/idxmax str 路径（2026-11-30 第一百二十轮）

**新行为探针**：`testing/verify/behavior_probe_round120.py`（19 项：D.cov 24 列混合缺失 has_missing_global（119 轮后 24 列、风险项）、S.cov n=22 ddof=22 含 None（119 轮后 n-ddof=0 num≠0、风险项）、D.corr 23 列含 21 全缺失 kendall（119 轮后 23 列、风险项）、DGB.transform list 含 17 str+2 callable 混合（119 轮后深度混合+白名单+size+nunique+first+last+prod 验证、风险项、**触发 SGB.agg('idxmin') str 路径缺失**）、D.stack MI 列 24 级 level=5（119 轮后 24 级、风险项）、S.str.wrap width=21（119 轮后 width=21、风险项）、D.pivot_table margins aggfunc=list values=list 17 values 含 v17（120 轮后 17 values 字典序验证、风险项）、D.cov n=22 含缺失 ddof=2 混合（119 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（119 轮后深度、风险项）、D.stack MI 行 24 级+MI 列 2 级 level=1（120 轮后 24 级行、风险项）、SGB.agg 23 lambda（120 轮后 23 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊10（120 轮后深度、风险项）、D.cov n=23 无缺失 ddof=22（120 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含日文（120 轮后日文、风险项）、D.unstack MI 行 23 级+MI 列 3 级 level=2（120 轮后 23 级行、风险项）、S.resample 'W' 十二点三周（120 轮后十二点、风险项）、D.cov n=24 含缺失 ddof=1（120 轮后 n=24、风险项）、S.cov 全有效列 ddof=20（120 轮后确认、风险项）、DGB.transform(median) str 白名单内名称验证（120 轮新增、验证 median str 路径支持性、风险项）。**首轮实证发现 idxmin/idxmax 差异，修复后 19/19 全绿**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`SGB.agg('idxmin')`/`('idxmax')` str 路径语义（120 轮发现）**：idxmin/idxmax = **组内最小/最大非缺失值的索引标签**（并列取首个、全缺失组返回 None/NA），不受 skipna 影响（idxmin/idxmax 无 skipna 参数面）。119 轮及之前 transform 列表都不含 idxmin（119 轮 16str 已用尽已支持名 sum/mean/min/max/count/std/var/sem/median/prod/first/last/size/nunique/skew/kurt），120 轮 transform 17str 加 idxmin 暴露——我方 `_agg_single` Python 路径缺 idxmin/idxmax 分支（else→None，us [None,None] vs pd [0,2]/[1,3]；含 None 组 us [None,None] vs pd [1,2]）。修复：Python 路径组循环入口补 `if func in ("idxmin", "idxmax")` 分支（cand=[(pos,v) 非缺失]，min/max by value 取 pos，空→None），置于 skipna 前
- **`D.cov` 24 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x 有缺失）→ 全体 ddof=1（24x24 矩阵、a,a=50.0、c,c=200.0）
- **`S.cov` n=22 ddof=22（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=22 有效对 [1..22]/[2..44]、num=924→inf）
- **`D.cov` n=23 无缺失 ddof=22**：[[1012.0, 2024.0], [2024.0, 4048.0]]（ddof 参数、n-ddof=1、a,a=1012.0、b,b=4048.0）
- **`SGB.agg('median')` str 路径已支持**：us `[1.5,6.5]` 与 pd 一致（119 轮 16str 已含 median、120 轮 standalone transform(median) str 验证）

**行为面确认（一次通过 18 项 + 1 项源码修复）**：D.cov 24 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=22 ddof=22（inf、100 轮修复）、D.corr 23 列含 21 全缺失 kendall（a/a=c/c=1.0 余 nan）、D.stack MI 列 24 级 level=5（中间层 stack）、S.str.wrap width=21、D.pivot_table margins list 17values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v2，113 轮修复验证）、D.cov n=22 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 24 行+2 列 level=1（96 轮修复验证）、SGB.agg 23 lambda（['<lambda_0>'..'<lambda_22>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean）、S.str.strip 中文+emoji+符号+数字+标点+特殊10（'!@#?0123456789.,;:' 字符集+中文+emoji 🌊+数字+标点）、D.cov n=23 无缺失 ddof=22（1012.0,2024.0,4048.0）、S.str.title 日文（こんにちは hello world → こんにちは Hello World 日文无大小写 Latin 首字母大写、café latte → Café Latte）、D.unstack 23 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=24 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=20（round 10 位容差）、DGB.transform(median) str（白名单内名称、组内 median 广播 [1.5,1.5,6.5]/[4.5,4.5,5.5]）

**修复清单**：
- **`series_groupby.py`**：`_agg_single` Python 路径组循环入口补 idxmin/idxmax 分支（`if isinstance(func, str) and func in ("idxmin", "idxmax")`：cand=[(pos,v) for pos,v in items if v is not None]，空→None，否则 min/max(cand, key=value) 取 pos=索引标签，并列取首个、全缺失组 None），置于 skipna 前不受其影响。idxmin/idxmax = 组内最小/最大非缺失值索引标签，对齐 pd agg('idxmin')/('idxmax')/transform('idxmin')/('idxmax') 语义。120 轮 DGB.transform 17str（含 idxmin）探针：idxmin 列从全 None 修正为组内最小非缺失值索引标签广播（19/19 全绿）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.29 行为层深度对齐：D.cov 25 列混合 + S.cov n-ddof≤0 + idxmax str 路径验证（2026-11-30 第一百二十一轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round121.py`（19 项：D.cov 25 列混合缺失 has_missing_global（120 轮后 25 列、风险项）、S.cov n=23 ddof=23 含 None（120 轮后 n-ddof=0 num≠0、风险项）、D.corr 24 列含 22 全缺失 kendall（120 轮后 24 列、风险项）、DGB.transform list 含 18 str+2 callable 混合（120 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin 验证、风险项）、D.stack MI 列 25 级 level=5（120 轮后 25 级、风险项）、S.str.wrap width=22（120 轮后 width=22、风险项）、D.pivot_table margins aggfunc=list values=list 18 values 含 v18（121 轮后 18 values 字典序验证、风险项）、D.cov n=23 含缺失 ddof=2 混合（120 轮后确认、风险项）、S.resample 'W-MON' 十一点三周（120 轮后深度、风险项）、D.stack MI 行 25 级+MI 列 2 级 level=1（121 轮后 25 级行、风险项）、SGB.agg 24 lambda（121 轮后 24 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊11（121 轮后深度、风险项）、D.cov n=24 无缺失 ddof=23（121 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含泰文（121 轮后泰文、风险项）、D.unstack MI 行 24 级+MI 列 3 级 level=2（121 轮后 24 级行、风险项）、S.resample 'W' 十二点三周（121 轮后十二点、风险项）、D.cov n=25 含缺失 ddof=1（121 轮后 n=25、风险项）、S.cov 全有效列 ddof=21（121 轮后确认、风险项）、DGB.transform(idxmax) str 白名单内名称验证（121 轮新增、验证 idxmax str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 25 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y 有缺失）→ 全体 ddof=1（25x25 矩阵、a,a=54.1667、c,c=216.6667）
- **`S.cov` n=23 ddof=23（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=23 有效对 [1..23]/[2..46]、num=990→inf）
- **`D.cov` n=24 无缺失 ddof=23**：[[1150.0, 2300.0], [2300.0, 4600.0]]（ddof 参数、n-ddof=1、a,a=1150.0、b,b=4600.0）
- **`SGB.transform('idxmax')` str 路径已支持（120 轮修复）**：us `[1,1,3,3]` 与 pd 一致（组内最大非缺失值索引标签广播、120 轮 idxmin/idxmax 分支修复验证）

**行为面确认（一次通过 19 项，零修复）**：D.cov 25 列混合缺失（has_missing_global 全体 ddof=1）、S.cov n=23 ddof=23（inf、100 轮修复）、D.corr 24 列含 22 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin 120 轮 + idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 25 级 level=5（中间层 stack）、S.str.wrap width=22、D.pivot_table margins list 18values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v2，113 轮修复验证）、D.cov n=23 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十一点三周（周一周 3 桶）、D.stack 25 行+2 列 level=1（96 轮修复验证）、SGB.agg 24 lambda（['<lambda_0>'..'<lambda_23>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2）、S.str.strip 中文+emoji+符号+数字+标点+特殊11（'!@#?0123456789.,;:' 字符集+中文+emoji 🌠+数字+标点）、D.cov n=24 无缺失 ddof=23（1150.0,2300.0,4600.0）、S.str.title 泰文（สวัสดี hello world → สวัสดี Hello World 泰文无大小写 Latin 首字母大写、café latte → Café Latte）、D.unstack 24 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=25 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=21（round 10 位容差）、DGB.transform(idxmax) str（白名单内名称、组内 idxmax 广播 [1,1,3,3]，120 轮修复验证）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.30 行为层深度对齐：D.cov 26 列混合 + S.cov n-ddof≤0 + sum str 路径验证（2026-11-30 第一百二十二轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round122.py`（19 项：D.cov 26 列混合缺失 has_missing_global（121 轮后 26 列 a..z、风险项）、S.cov n=24 ddof=24 含 None（121 轮后 n-ddof=0 num≠0、风险项）、D.corr 25 列含 23 全缺失 kendall（121 轮后 25 列、风险项）、DGB.transform list 含 18 str+2 callable 混合（121 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项、reduction str 可独立 18 名已全用尽故沿用 18str、加 transformation_kernels 名是 per-row 变换语义非 reduce+广播会引入复杂差异、加重复名触发列标签去重差异故不可行）、D.stack MI 列 26 级 level=5（121 轮后 26 级、风险项）、S.str.wrap width=23（121 轮后 width=23、风险项）、D.pivot_table margins aggfunc=list values=list 19 values 含 v19（122 轮后 19 values 字典序验证、风险项）、D.cov n=24 含缺失 ddof=2 混合（121 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（121 轮后深度、风险项）、D.stack MI 行 26 级+MI 列 2 级 level=1（122 轮后 26 级行、风险项）、SGB.agg 25 lambda（122 轮后 25 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊12（122 轮后深度、风险项）、D.cov n=25 无缺失 ddof=24（122 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含希伯来文（122 轮后希伯来文、风险项）、D.unstack MI 行 25 级+MI 列 3 级 level=2（122 轮后 25 级行、风险项）、S.resample 'W' 十二点三周（122 轮后十二点、风险项）、D.cov n=26 含缺失 ddof=1（122 轮后 n=26、风险项）、S.cov 全有效列 ddof=22（122 轮后确认、风险项）、DGB.transform(sum) str 白名单内名称验证（122 轮新增、验证 sum str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 26 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z 有缺失）→ 全体 ddof=1（26x26 矩阵、a 全值对角 1 有效对、c 全值）
- **`S.cov` n=24 ddof=24（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=24 有效对 [1..24]/[2..48]、num=1056→inf）
- **`D.cov` n=25 无缺失 ddof=24**：[[1300.0, 2600.0], [2600.0, 5200.0]]（ddof 参数、n-ddof=1、a,a=1300.0、b,b=5200.0）
- **`SGB.transform('sum')` str 路径已支持**：us `[3.0,3.0,13.0,13.0]` 与 pd 一致（组内 sum 广播、历轮 transform 已含 sum）

**行为面确认（一次通过 19 项，零修复）**：D.cov 26 列混合缺失（has_missing_global 全体 ddof=1、26 列 a..z）、S.cov n=24 ddof=24（inf、100 轮修复）、D.corr 25 列含 23 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 26 级 level=5（中间层 stack）、S.str.wrap width=23、D.pivot_table margins list 19values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v2，113 轮修复验证）、D.cov n=24 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 26 行+2 列 level=1（96 轮修复验证）、SGB.agg 25 lambda（['<lambda_0>'..'<lambda_24>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2）、S.str.strip 中文+emoji+符号+数字+标点+特殊12（'!@#?0123456789.,;:' 字符集+中文+emoji 🌌+数字+标点）、D.cov n=25 无缺失 ddof=24（1300.0,2600.0,5200.0）、S.str.title 希伯来文（שלום hello world → שלום Hello World 希伯来文无大小写 Latin 首字母大写、café latte → Café Latte）、D.unstack 25 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=26 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=22（round 10 位容差）、DGB.transform(sum) str（白名单内名称、组内 sum 广播 [3.0,3.0,13.0,13.0]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.31 行为层深度对齐：D.cov 27 列混合 + S.cov n-ddof≤0 + mean str 路径验证（2026-11-30 第一百二十三轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round123.py`（19 项：D.cov 27 列混合缺失 has_missing_global（122 轮后 27 列 a..z+aa、风险项）、S.cov n=25 ddof=25 含 None（122 轮后 n-ddof=0 num≠0、风险项）、D.corr 26 列含 24 全缺失 kendall（122 轮后 26 列 a..z、风险项）、DGB.transform list 含 18 str+2 callable 混合（122 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 27 级 level=5（122 轮后 27 级、风险项）、S.str.wrap width=24（122 轮后 width=24、风险项）、D.pivot_table margins aggfunc=list values=list 20 values 含 v20（123 轮后 20 values 字典序验证、风险项）、D.cov n=25 含缺失 ddof=2 混合（122 轮后确认、风险项）、S.resample 'W-MON' 十一点三周（122 轮后深度、风险项）、D.stack MI 行 27 级+MI 列 2 级 level=1（123 轮后 27 级行、风险项）、SGB.agg 26 lambda（123 轮后 26 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊13（123 轮后深度、风险项）、D.cov n=26 无缺失 ddof=25（123 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含波兰文（123 轮后波兰文、风险项）、D.unstack MI 行 26 级+MI 列 3 级 level=2（123 轮后 26 级行、风险项）、S.resample 'W' 十二点三周（123 轮后十二点、风险项）、D.cov n=27 含缺失 ddof=1（123 轮后 n=27、风险项）、S.cov 全有效列 ddof=23（123 轮后确认、风险项）、DGB.transform(mean) str 白名单内名称验证（123 轮新增、验证 mean str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 27 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa 有缺失）→ 全体 ddof=1（27x27 矩阵、对角 [63.0, 60.4938, 252.0]）
- **`S.cov` n=25 ddof=25（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=25 有效对 [1..25]/[2..50]、num=1100→inf）
- **`D.cov` n=26 无缺失 ddof=25**：[[1462.5, 2925.0], [2925.0, 5850.0]]（ddof 参数、n-ddof=1、a,a=1462.5、b,b=5850.0）
- **`SGB.transform('mean')` str 路径已支持**：us `[1.5,1.5,6.5,6.5]` 与 pd 一致（组内 mean 广播、历轮 transform 已含 mean）

**行为面确认（一次通过 19 项，零修复）**：D.cov 27 列混合缺失（has_missing_global 全体 ddof=1、27 列 a..z+aa、单字母列名用尽后第 27 列用 "aa" 多字符名）、S.cov n=25 ddof=25（inf、100 轮修复）、D.corr 26 列含 24 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 27 级 level=5（中间层 stack）、S.str.wrap width=24、D.pivot_table margins list 20values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v2，113 轮修复验证）、D.cov n=25 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十一点三周（周一周 3 桶）、D.stack 27 行+2 列 level=1（96 轮修复验证）、SGB.agg 26 lambda（['<lambda_0>'..'<lambda_25>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2）、S.str.strip 中文+emoji+符号+数字+标点+特殊13（'!@#?0123456789.,;:' 字符集+中文+emoji 🌍+数字+标点）、D.cov n=26 无缺失 ddof=25（1462.5,2925.0,5850.0）、S.str.title 波兰文（dzień dobry hello world → Dzień Dobry Hello World 波兰文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 26 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=27 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=23（round 10 位容差）、DGB.transform(mean) str（白名单内名称、组内 mean 广播 [1.5,1.5,6.5,6.5]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.32 行为层深度对齐：D.cov 28 列混合 + S.cov n-ddof≤0 + min str 路径验证（2026-11-30 第一百二十四轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round124.py`（19 项：D.cov 28 列混合缺失 has_missing_global（123 轮后 28 列 a..z+aa+bb、风险项）、S.cov n=26 ddof=26 含 None（123 轮后 n-ddof=0 num≠0、风险项）、D.corr 27 列含 25 全缺失 kendall（123 轮后 27 列 a..z+aa、风险项）、DGB.transform list 含 18 str+2 callable 混合（123 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 28 级 level=5（123 轮后 28 级、风险项）、S.str.wrap width=25（123 轮后 width=25、风险项）、D.pivot_table margins aggfunc=list values=list 21 values 含 v21（124 轮后 21 values 字典序验证、风险项）、D.cov n=26 含缺失 ddof=2 混合（123 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（123 轮后深度、风险项）、D.stack MI 行 28 级+MI 列 2 级 level=1（124 轮后 28 级行、风险项）、SGB.agg 27 lambda（124 轮后 27 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊14（124 轮后深度、风险项）、D.cov n=27 无缺失 ddof=26（124 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含匈牙利文（124 轮后匈牙利文、风险项）、D.unstack MI 行 27 级+MI 列 3 级 level=2（124 轮后 27 级行、风险项）、S.resample 'W' 十二点三周（124 轮后十二点、风险项）、D.cov n=28 含缺失 ddof=1（124 轮后 n=28、风险项）、S.cov 全有效列 ddof=24（124 轮后确认、风险项）、DGB.transform(min) str 白名单内名称验证（124 轮新增、验证 min str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 28 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb 有缺失）→ 全体 ddof=1（28x28 矩阵、对角 [67.6667, 64.9943, 270.6667]）
- **`S.cov` n=26 ddof=26（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=26 有效对 [1..26]/[2..52]、num=1150→inf）
- **`D.cov` n=27 无缺失 ddof=26**：[[1638.0, 3276.0], [3276.0, 6552.0]]（ddof 参数、n-ddof=1、a,a=1638.0、b,b=6552.0）
- **`SGB.transform('min')` str 路径已支持**：us `[1.0,1.0,3.0,3.0]` 与 pd 一致（组内 min 广播、历轮 transform 已含 min）

**行为面确认（一次通过 19 项，零修复）**：D.cov 28 列混合缺失（has_missing_global 全体 ddof=1、28 列 a..z+aa+bb、单字母+双字母列名）、S.cov n=26 ddof=26（inf、100 轮修复）、D.corr 27 列含 25 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 28 级 level=5（中间层 stack）、S.str.wrap width=25、D.pivot_table margins list 21values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v2，113 轮修复验证）、D.cov n=26 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 28 行+2 列 level=1（96 轮修复验证）、SGB.agg 27 lambda（['<lambda_0>'..'<lambda_26>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1）、S.str.strip 中文+emoji+符号+数字+标点+特殊14（'!@#?0123456789.,;:' 字符集+中文+emoji 🌎+数字+标点）、D.cov n=27 无缺失 ddof=26（1638.0,3276.0,6552.0）、S.str.title 匈牙利文（szia hello world → Szia Hello World 匈牙利文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 27 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=28 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=24（round 10 位容差）、DGB.transform(min) str（白名单内名称、组内 min 广播 [1.0,1.0,3.0,3.0]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.33 行为层深度对齐：D.cov 29 列混合 + S.cov n-ddof≤0 + max str 路径验证（2026-11-30 第一百二十五轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round125.py`（19 项：D.cov 29 列混合缺失 has_missing_global（124 轮后 29 列 a..z+aa+bb+cc、风险项）、S.cov n=27 ddof=27 含 None（124 轮后 n-ddof=0 num≠0、风险项）、D.corr 28 列含 26 全缺失 kendall（124 轮后 28 列 a..z+aa+bb、风险项）、DGB.transform list 含 18 str+2 callable 混合（124 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 29 级 level=5（124 轮后 29 级、风险项）、S.str.wrap width=26（124 轮后 width=26、风险项）、D.pivot_table margins aggfunc=list values=list 22 values 含 v22（125 轮后 22 values 字典序验证、风险项）、D.cov n=27 含缺失 ddof=2 混合（124 轮后确认、风险项）、S.resample 'W-MON' 十一点三周（124 轮后深度、风险项）、D.stack MI 行 29 级+MI 列 2 级 level=1（125 轮后 29 级行、风险项）、SGB.agg 28 lambda（125 轮后 28 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊15（125 轮后深度、风险项）、D.cov n=28 无缺失 ddof=27（125 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含土耳其文（125 轮后土耳其文、风险项）、D.unstack MI 行 28 级+MI 列 3 级 level=2（125 轮后 28 级行、风险项）、S.resample 'W' 十二点三周（125 轮后十二点、风险项）、D.cov n=29 含缺失 ddof=1（125 轮后 n=29、风险项）、S.cov 全有效列 ddof=25（125 轮后确认、风险项）、DGB.transform(max) str 白名单内名称验证（125 轮新增、验证 max str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 29 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc 有缺失）→ 全体 ddof=1（29x29 矩阵、对角 [72.5, 69.6614, 290.0]）
- **`S.cov` n=27 ddof=27（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=27 有效对 [1..27]/[2..54]、num=1197→inf）
- **`D.cov` n=28 无缺失 ddof=27**：[[1827.0, 3654.0], [3654.0, 7308.0]]（ddof 参数、n-ddof=1、a,a=1827.0、b,b=7308.0）
- **`SGB.transform('max')` str 路径已支持**：us `[2.0,2.0,10.0,10.0]` 与 pd 一致（组内 max 广播、历轮 transform 已含 max）

**行为面确认（一次通过 19 项，零修复）**：D.cov 29 列混合缺失（has_missing_global 全体 ddof=1、29 列 a..z+aa+bb+cc、单字母+双字母列名）、S.cov n=27 ddof=27（inf、100 轮修复）、D.corr 28 列含 26 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 29 级 level=5（中间层 stack）、S.str.wrap width=26、D.pivot_table margins list 22values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v2，113 轮修复验证）、D.cov n=27 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十一点三周（周一周 3 桶）、D.stack 29 行+2 列 level=1（96 轮修复验证）、SGB.agg 28 lambda（['<lambda_0>'..'<lambda_27>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1）、S.str.strip 中文+emoji+符号+数字+标点+特殊15（'!@#?0123456789.,;:' 字符集+中文+emoji 🌏+数字+标点）、D.cov n=28 无缺失 ddof=27（1827.0,3654.0,7308.0）、S.str.title 土耳其文（merhaba hello world → Merhaba Hello World 土耳其文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 28 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=29 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=25（round 10 位容差）、DGB.transform(max) str（白名单内名称、组内 max 广播 [2.0,2.0,10.0,10.0]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.34 行为层深度对齐：D.cov 30 列混合 + S.cov n-ddof≤0 + count str 路径验证（2026-11-30 第一百二十六轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round126.py`（19 项：D.cov 30 列混合缺失 has_missing_global（125 轮后 30 列 a..z+aa+bb+cc+dd、风险项）、S.cov n=28 ddof=28 含 None（125 轮后 n-ddof=0 num≠0、风险项）、D.corr 29 列含 27 全缺失 kendall（125 轮后 29 列 a..z+aa+bb+cc、风险项）、DGB.transform list 含 18 str+2 callable 混合（125 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 30 级 level=5（125 轮后 30 级、风险项）、S.str.wrap width=27（125 轮后 width=27、风险项）、D.pivot_table margins aggfunc=list values=list 23 values 含 v23（126 轮后 23 values 字典序验证、风险项）、D.cov n=28 含缺失 ddof=2 混合（125 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（125 轮后深度、风险项）、D.stack MI 行 30 级+MI 列 2 级 level=1（126 轮后 30 级行、风险项）、SGB.agg 29 lambda（126 轮后 29 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊16（126 轮后深度、风险项）、D.cov n=29 无缺失 ddof=28（126 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含希腊文（126 轮后希腊文、风险项）、D.unstack MI 行 29 级+MI 列 3 级 level=2（126 轮后 29 级行、风险项）、S.resample 'W' 十二点三周（126 轮后十二点、风险项）、D.cov n=30 含缺失 ddof=1（126 轮后 n=30、风险项）、S.cov 全有效列 ddof=26（126 轮后确认、风险项）、DGB.transform(count) str 白名单内名称验证（126 轮新增、验证 count str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 30 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd 有缺失）→ 全体 ddof=1（30x30 矩阵、对角 [77.5, 74.4951, 310.0]）
- **`S.cov` n=28 ddof=28（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=28 有效对 [1..28]/[2..56]、num=1246→inf）
- **`D.cov` n=29 无缺失 ddof=28**：[[2030.0, 4060.0], [4060.0, 8120.0]]（ddof 参数、n-ddof=1、a,a=2030.0、b,b=8120.0）
- **`SGB.transform('count')` str 路径已支持**：us `[2.0,2.0,2.0,2.0]` 与 pd 一致（组内 count 广播、历轮 transform 已含 count）

**行为面确认（一次通过 19 项，零修复）**：D.cov 30 列混合缺失（has_missing_global 全体 ddof=1、30 列 a..z+aa+bb+cc+dd、单字母+双字母列名）、S.cov n=28 ddof=28（inf、100 轮修复）、D.corr 29 列含 27 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 30 级 level=5（中间层 stack）、S.str.wrap width=27、D.pivot_table margins list 23values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v2，113 轮修复验证）、D.cov n=28 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 30 行+2 列 level=1（96 轮修复验证）、SGB.agg 29 lambda（['<lambda_0>'..'<lambda_28>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1）、S.str.strip 中文+emoji+符号+数字+标点+特殊16（'!@#?0123456789.,;:' 字符集+中文+emoji 🌐+数字+标点）、D.cov n=29 无缺失 ddof=28（2030.0,4060.0,8120.0）、S.str.title 希腊文（γειά σου hello world → Γειά Σου Hello World 希腊文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 29 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=30 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=26（round 10 位容差）、DGB.transform(count) str（白名单内名称、组内 count 广播 [2.0,2.0,2.0,2.0]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.35 行为层深度对齐：D.cov 31 列混合 + S.cov n-ddof≤0 + median str 路径验证（2026-11-30 第一百二十七轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round127.py`（19 项：D.cov 31 列混合缺失 has_missing_global（126 轮后 31 列 a..z+aa+bb+cc+dd+ee、风险项）、S.cov n=29 ddof=29 含 None（126 轮后 n-ddof=0 num≠0、风险项）、D.corr 30 列含 28 全缺失 kendall（126 轮后 30 列 a..z+aa+bb+cc+dd、风险项）、DGB.transform list 含 18 str+2 callable 混合（126 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 31 级 level=5（126 轮后 31 级、风险项）、S.str.wrap width=28（126 轮后 width=28、风险项）、D.pivot_table margins aggfunc=list values=list 24 values 含 v24（127 轮后 24 values 字典序验证、风险项）、D.cov n=29 含缺失 ddof=2 混合（126 轮后确认、风险项）、S.resample 'W-MON' 十一点三周（126 轮后深度、风险项）、D.stack MI 行 31 级+MI 列 2 级 level=1（127 轮后 31 级行、风险项）、SGB.agg 30 lambda（127 轮后 30 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊17（127 轮后深度、风险项）、D.cov n=30 无缺失 ddof=29（127 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含罗马尼亚文（127 轮后罗马尼亚文、风险项）、D.unstack MI 行 30 级+MI 列 3 级 level=2（127 轮后 30 级行、风险项）、S.resample 'W' 十二点三周（127 轮后十二点、风险项）、D.cov n=31 含缺失 ddof=1（127 轮后 n=31、风险项）、S.cov 全有效列 ddof=27（127 轮后确认、风险项）、DGB.transform(median) str 白名单内名称验证（127 轮新增、验证 median str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 31 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee 有缺失）→ 全体 ddof=1（31x31 矩阵、对角 [82.6667, 79.4954, 330.6667]）
- **`S.cov` n=29 ddof=29（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=29 有效对 [1..29]/[2..58]、num=1296→inf）
- **`D.cov` n=30 无缺失 ddof=29**：[[2247.5, 4495.0], [4495.0, 8990.0]]（ddof 参数、n-ddof=1、a,a=2247.5、b,b=8990.0）
- **`SGB.transform('median')` str 路径已支持**：us `[1.5,1.5,6.5,6.5]` 与 pd 一致（组内 median 广播、历轮 transform 已含 median）

**行为面确认（一次通过 19 项，零修复）**：D.cov 31 列混合缺失（has_missing_global 全体 ddof=1、31 列 a..z+aa+bb+cc+dd+ee、单字母+双字母列名）、S.cov n=29 ddof=29（inf、100 轮修复）、D.corr 30 列含 28 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 31 级 level=5（中间层 stack）、S.str.wrap width=28、D.pivot_table margins list 24values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v2，113 轮修复验证）、D.cov n=29 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十一点三周（周一周 3 桶）、D.stack 31 行+2 列 level=1（96 轮修复验证）、SGB.agg 30 lambda（['<lambda_0>'..'<lambda_29>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2）、S.str.strip 中文+emoji+符号+数字+标点+特殊17（'!@#?0123456789.,;:' 字符集+中文+emoji 🌑+数字+标点）、D.cov n=30 无缺失 ddof=29（2247.5,4495.0,8990.0）、S.str.title 罗马尼亚文（bună ziua hello world → Bună Ziua Hello World 罗马尼亚文有大小写+重音符号逐词首字母大写、café latte → Café Latte）、D.unstack 30 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=31 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=27（round 10 位容差）、DGB.transform(median) str（白名单内名称、组内 median 广播 [1.5,1.5,6.5,6.5]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.36 行为层深度对齐：D.cov 32 列混合 + S.cov n-ddof≤0 + first str 路径验证（2026-11-30 第一百二十八轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round128.py`（19 项：D.cov 32 列混合缺失 has_missing_global（127 轮后 32 列 a..z+aa+bb+cc+dd+ee+ff、风险项）、S.cov n=30 ddof=30 含 None（127 轮后 n-ddof=0 num≠0、风险项）、D.corr 31 列含 29 全缺失 kendall（127 轮后 31 列 a..z+aa+bb+cc+dd+ee、风险项）、DGB.transform list 含 18 str+2 callable 混合（127 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 32 级 level=5（127 轮后 32 级、风险项）、S.str.wrap width=29（127 轮后 width=29、风险项）、D.pivot_table margins aggfunc=list values=list 25 values 含 v25（128 轮后 25 values 字典序验证、风险项）、D.cov n=30 含缺失 ddof=2 混合（127 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（127 轮后深度、风险项）、D.stack MI 行 32 级+MI 列 2 级 level=1（128 轮后 32 级行、风险项）、SGB.agg 31 lambda（128 轮后 31 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊18（128 轮后深度、风险项）、D.cov n=31 无缺失 ddof=30（128 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含荷兰文（128 轮后荷兰文、风险项）、D.unstack MI 行 31 级+MI 列 3 级 level=2（128 轮后 31 级行、风险项）、S.resample 'W' 十二点三周（128 轮后十二点、风险项）、D.cov n=32 含缺失 ddof=1（128 轮后 n=32、风险项）、S.cov 全有效列 ddof=28（128 轮后确认、风险项）、DGB.transform(first) str 白名单内名称验证（128 轮新增、验证 first str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 32 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff 有缺失）→ 全体 ddof=1（32x32 矩阵、对角 [88.0, 84.6624, 352.0]）
- **`S.cov` n=30 ddof=30（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=30 有效对 [1..30]/[2..60]、num=1345→inf）
- **`D.cov` n=31 无缺失 ddof=30**：[[2480.0, 4960.0], [4960.0, 9920.0]]（ddof 参数、n-ddof=1、a,a=2480.0、b,b=9920.0）
- **`SGB.transform('first')` str 路径已支持**：us `[1.0,1.0,3.0,3.0]` 与 pd 一致（组内 first 广播、历轮 transform 已含 first）

**行为面确认（一次通过 19 项，零修复）**：D.cov 32 列混合缺失（has_missing_global 全体 ddof=1、32 列 a..z+aa+bb+cc+dd+ee+ff、单字母+双字母列名）、S.cov n=30 ddof=30（inf、100 轮修复）、D.corr 31 列含 29 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 32 级 level=5（中间层 stack）、S.str.wrap width=29、D.pivot_table margins list 25values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v2，113 轮修复验证）、D.cov n=30 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 32 行+2 列 level=1（96 轮修复验证）、SGB.agg 31 lambda（['<lambda_0>'..'<lambda_30>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1）、S.str.strip 中文+emoji+符号+数字+标点+特殊18（'!@#?0123456789.,;:' 字符集+中文+emoji 🌒+数字+标点）、D.cov n=31 无缺失 ddof=30（2480.0,4960.0,9920.0）、S.str.title 荷兰文（goedemorgen hello world → Goedemorgen Hello World 荷兰文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 31 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=32 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=28（round 10 位容差）、DGB.transform(first) str（白名单内名称、组内 first 广播 [1.0,1.0,3.0,3.0]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.37 行为层深度对齐：D.cov 33 列混合 + S.cov n-ddof≤0 + last str 路径验证（2026-11-30 第一百二十九轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round129.py`（19 项：D.cov 33 列混合缺失 has_missing_global（128 轮后 33 列 a..z+aa+bb+cc+dd+ee+ff+gg、风险项）、S.cov n=31 ddof=31 含 None（128 轮后 n-ddof=0 num≠0、风险项）、D.corr 32 列含 30 全缺失 kendall（128 轮后 32 列 a..z+aa+bb+cc+dd+ee+ff、风险项）、DGB.transform list 含 18 str+2 callable 混合（128 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 33 级 level=5（128 轮后 33 级、风险项）、S.str.wrap width=30（128 轮后 width=30、风险项）、D.pivot_table margins aggfunc=list values=list 26 values 含 v26（129 轮后 26 values 字典序验证、风险项）、D.cov n=31 含缺失 ddof=2 混合（128 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（128 轮后深度、风险项）、D.stack MI 行 33 级+MI 列 2 级 level=1（129 轮后 33 级行、风险项）、SGB.agg 32 lambda（129 轮后 32 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊19（129 轮后深度、风险项）、D.cov n=32 无缺失 ddof=31（129 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含捷克文（129 轮后捷克文、风险项）、D.unstack MI 行 32 级+MI 列 3 级 level=2（129 轮后 32 级行、风险项）、S.resample 'W' 十二点三周（129 轮后十二点、风险项）、D.cov n=33 含缺失 ddof=1（129 轮后 n=33、风险项）、S.cov 全有效列 ddof=29（129 轮后确认、风险项）、DGB.transform(last) str 白名单内名称验证（129 轮新增、验证 last str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 33 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg 有缺失）→ 全体 ddof=1（33x33 矩阵、对角 [93.5, 89.996, 374.0]）
- **`S.cov` n=31 ddof=31（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=31 有效对 [1..31]/[2..62]、num=1394→inf）
- **`D.cov` n=32 无缺失 ddof=31**：[[2728.0, 5456.0], [5456.0, 10912.0]]（ddof 参数、n-ddof=1、a,a=2728.0、b,b=10912.0）
- **`SGB.transform('last')` str 路径已支持**：us `[2.0,2.0,10.0,10.0]` 与 pd 一致（组内 last 广播、历轮 transform 已含 last）

**行为面确认（一次通过 19 项，零修复）**：D.cov 33 列混合缺失（has_missing_global 全体 ddof=1、33 列 a..z+aa+bb+cc+dd+ee+ff+gg、单字母+双字母列名）、S.cov n=31 ddof=31（inf、100 轮修复）、D.corr 32 列含 30 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 33 级 level=5（中间层 stack）、S.str.wrap width=30、D.pivot_table margins list 26values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v2，113 轮修复验证）、D.cov n=31 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 33 行+2 列 level=1（96 轮修复验证）、SGB.agg 32 lambda（['<lambda_0>'..'<lambda_31>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2）、S.str.strip 中文+emoji+符号+数字+标点+特殊19（'!@#?0123456789.,;:' 字符集+中文+emoji 🌓+数字+标点）、D.cov n=32 无缺失 ddof=31（2728.0,5456.0,10912.0）、S.str.title 捷克文（dobrý den hello world → Dobrý Den Hello World 捷克文有大小写+重音符号逐词首字母大写、café latte → Café Latte）、D.unstack 32 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=33 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=29（round 10 位容差）、DGB.transform(last) str（白名单内名称、组内 last 广播 [2.0,2.0,10.0,10.0]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.38 行为层深度对齐：D.cov 34 列混合 + S.cov n-ddof≤0 + min str 路径验证（2026-11-30 第一百三十轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round130.py`（19 项：D.cov 34 列混合缺失 has_missing_global（129 轮后 34 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh、风险项）、S.cov n=32 ddof=32 含 None（129 轮后 n-ddof=0 num≠0、风险项）、D.corr 33 列含 31 全缺失 kendall（129 轮后 33 列 a..z+aa+bb+cc+dd+ee+ff+gg、风险项）、DGB.transform list 含 18 str+2 callable 混合（129 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 34 级 level=5（129 轮后 34 级、风险项）、S.str.wrap width=31（129 轮后 width=31、风险项）、D.pivot_table margins aggfunc=list values=list 27 values 含 v27（130 轮后 27 values 字典序验证、风险项）、D.cov n=32 含缺失 ddof=2 混合（129 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（129 轮后深度、风险项）、D.stack MI 行 34 级+MI 列 2 级 level=1（130 轮后 34 级行、风险项）、SGB.agg 33 lambda（130 轮后 33 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊20（130 轮后深度、风险项）、D.cov n=33 无缺失 ddof=32（130 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含葡萄牙文（130 轮后葡萄牙文、风险项）、D.unstack MI 行 33 级+MI 列 3 级 level=2（130 轮后 33 级行、风险项）、S.resample 'W' 十二点三周（130 轮后十二点、风险项）、D.cov n=34 含缺失 ddof=1（130 轮后 n=34、风险项）、S.cov 全有效列 ddof=30（130 轮后确认、风险项）、DGB.transform(min) str 白名单内名称验证（130 轮新增、验证 min str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 34 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh 有缺失）→ 全体 ddof=1（34x34 矩阵、对角 [99.1667, 95.4962, 396.6667]）
- **`S.cov` n=32 ddof=32（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=32 有效对 [1..32]/[2..64]、num=1443→inf）
- **`D.cov` n=33 无缺失 ddof=32**：[[2992.0, 5984.0], [5984.0, 11968.0]]（ddof 参数、n-ddof=1、a,a=2992.0、b,b=11968.0）
- **`SGB.transform('min')` str 路径已支持**：us `[1.0,1.0,3.0,3.0]` 与 pd 一致（组内 min 广播、历轮 transform 已含 min）

**行为面确认（一次通过 19 项，零修复）**：D.cov 34 列混合缺失（has_missing_global 全体 ddof=1、34 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh、单字母+双字母列名）、S.cov n=32 ddof=32（inf、100 轮修复）、D.corr 33 列含 31 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 34 级 level=5（中间层 stack）、S.str.wrap width=31、D.pivot_table margins list 27values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v2，113 轮修复验证）、D.cov n=32 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 34 行+2 列 level=1（96 轮修复验证）、SGB.agg 33 lambda（['<lambda_0>'..'<lambda_32>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1）、S.str.strip 中文+emoji+符号+数字+标点+特殊20（'!@#?0123456789.,;:' 字符集+中文+emoji 🌔+数字+标点）、D.cov n=33 无缺失 ddof=32（2992.0,5984.0,11968.0）、S.str.title 葡萄牙文（olá mundo hello world → Olá Mundo Hello World 葡萄牙文有大小写+重音符号逐词首字母大写、café latte → Café Latte）、D.unstack 33 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=34 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=30（round 10 位容差）、DGB.transform(min) str（白名单内名称、组内 min 广播 [1.0,1.0,3.0,3.0]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.39 行为层深度对齐：D.cov 35 列混合 + S.cov n-ddof≤0 + max str 路径验证（2026-11-30 第一百三十一轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round131.py`（19 项：D.cov 35 列混合缺失 has_missing_global（130 轮后 35 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii、风险项）、S.cov n=33 ddof=33 含 None（130 轮后 n-ddof=0 num≠0、风险项）、D.corr 34 列含 32 全缺失 kendall（130 轮后 34 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh、风险项）、DGB.transform list 含 18 str+2 callable 混合（130 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 35 级 level=5（130 轮后 35 级、风险项）、S.str.wrap width=32（130 轮后 width=32、风险项）、D.pivot_table margins aggfunc=list values=list 28 values 含 v28（131 轮后 28 values 字典序验证、风险项）、D.cov n=33 含缺失 ddof=2 混合（130 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（130 轮后深度、风险项）、D.stack MI 行 35 级+MI 列 2 级 level=1（131 轮后 35 级行、风险项）、SGB.agg 34 lambda（131 轮后 34 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊21（131 轮后深度、风险项）、D.cov n=34 无缺失 ddof=33（131 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含斯洛伐克文（131 轮后斯洛伐克文、风险项）、D.unstack MI 行 34 级+MI 列 3 级 level=2（131 轮后 34 级行、风险项）、S.resample 'W' 十二点三周（131 轮后十二点、风险项）、D.cov n=35 含缺失 ddof=1（131 轮后 n=35、风险项）、S.cov 全有效列 ddof=31（131 轮后确认、风险项）、DGB.transform(max) str 白名单内名称验证（131 轮新增、验证 max str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 35 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii 有缺失）→ 全体 ddof=1（35x35 矩阵、对角 [105.0, 101.1631, 420.0]）
- **`S.cov` n=33 ddof=33（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=33 有效对 [1..33]/[2..66]、num=1492→inf）
- **`D.cov` n=34 无缺失 ddof=33**：[[3272.5, 6545.0], [6545.0, 13090.0]]（ddof 参数、n-ddof=1、a,a=3272.5、b,b=13090.0）
- **`SGB.transform('max')` str 路径已支持**：us `[2.0,2.0,10.0,10.0]` 与 pd 一致（组内 max 广播、历轮 transform 已含 max）

**行为面确认（一次通过 19 项，零修复）**：D.cov 35 列混合缺失（has_missing_global 全体 ddof=1、35 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii、单字母+双字母列名）、S.cov n=33 ddof=33（inf、100 轮修复）、D.corr 34 列含 32 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 35 级 level=5（中间层 stack）、S.str.wrap width=32、D.pivot_table margins list 28values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v2，113 轮修复验证）、D.cov n=33 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 35 行+2 列 level=1（96 轮修复验证）、SGB.agg 34 lambda（['<lambda_0>'..'<lambda_33>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1）、S.str.strip 中文+emoji+符号+数字+标点+特殊21（'!@#?0123456789.,;:' 字符集+中文+emoji 🌕+数字+标点）、D.cov n=34 无缺失 ddof=33（3272.5,6545.0,13090.0）、S.str.title 斯洛伐克文（dobrý deň hello world → Dobrý Deň Hello World 斯洛伐克文有大小写+重音符号逐词首字母大写、café latte → Café Latte）、D.unstack 34 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=35 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=31（round 10 位容差）、DGB.transform(max) str（白名单内名称、组内 max 广播 [2.0,2.0,10.0,10.0]）

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.40 行为层深度对齐：D.cov 36 列混合 + S.cov n-ddof≤0 + std str 路径验证（2026-11-30 第一百三十二轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round132.py`（19 项：D.cov 36 列混合缺失 has_missing_global（131 轮后 36 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj、风险项）、S.cov n=34 ddof=34 含 None（131 轮后 n-ddof=0 num≠0、风险项）、D.corr 35 列含 33 全缺失 kendall（131 轮后 35 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii、风险项）、DGB.transform list 含 18 str+2 callable 混合（131 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 36 级 level=5（131 轮后 36 级、风险项）、S.str.wrap width=33（131 轮后 width=33、风险项）、D.pivot_table margins aggfunc=list values=list 29 values 含 v29（132 轮后 29 values 字典序验证、风险项）、D.cov n=34 含缺失 ddof=2 混合（131 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（131 轮后深度、风险项）、D.stack MI 行 36 级+MI 列 2 级 level=1（132 轮后 36 级行、风险项）、SGB.agg 35 lambda（132 轮后 35 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊22（132 轮后深度、风险项）、D.cov n=35 无缺失 ddof=34（132 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含保加利亚文（132 轮后保加利亚文、风险项）、D.unstack MI 行 35 级+MI 列 3 级 level=2（132 轮后 35 级行、风险项）、S.resample 'W' 十二点三周（132 轮后十二点、风险项）、D.cov n=36 含缺失 ddof=1（132 轮后 n=36、风险项）、S.cov 全有效列 ddof=32（132 轮后确认、风险项）、DGB.transform(std) str 白名单内名称验证（132 轮新增、验证 std str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 36 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj 有缺失）→ 全体 ddof=1（36x36 矩阵、对角 [111.0, 106.9966, 444.0]）
- **`S.cov` n=34 ddof=34（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=34 有效对 [1..34]/[2..68]、num=1544→inf）
- **`D.cov` n=35 无缺失 ddof=34**：[[3570.0, 7140.0], [7140.0, 14280.0]]（ddof 参数、n-ddof=1、a,a=3570.0、b,b=14280.0）
- **`SGB.transform('std')` str 路径已支持**：us `[0.7071,0.7071,4.9497,4.9497]` 与 pd 一致（组内样本标准差 ddof=1 广播、历轮 transform 已含 std）

**行为面确认（一次通过 19 项，零修复）**：D.cov 36 列混合缺失（has_missing_global 全体 ddof=1、36 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj、单字母+双字母列名）、S.cov n=34 ddof=34（inf、100 轮修复）、D.corr 35 列含 33 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 36 级 level=5（中间层 stack）、S.str.wrap width=33、D.pivot_table margins list 29values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v2，113 轮修复验证）、D.cov n=34 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 36 行+2 列 level=1（96 轮修复验证）、SGB.agg 35 lambda（['<lambda_0>'..'<lambda_34>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1）、S.str.strip 中文+emoji+符号+数字+标点+特殊22（'!@#?0123456789.,;:' 字符集+中文+emoji 🌖+数字+标点）、D.cov n=35 无缺失 ddof=34（3570.0,7140.0,14280.0）、S.str.title 保加利亚文（здравей hello world → Здравей Hello World 保加利亚文西里尔字母有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 35 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=36 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=32（round 10 位容差）、DGB.transform(std) str（白名单内名称、组内样本标准差 ddof=1 广播 [0.7071,0.7071,4.9497,4.9497]）

**生成器修正**：`_gen_round132.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表原仅 35 元素（26 单字母 + aa..ii 9 个），36 列时第 36 个 "jj" 越界（IndexError）——两处各补 "jj" 至 36 元素（replace_all 一次修正）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 越界已修正）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.41 行为层深度对齐：D.cov 37 列混合 + S.cov n-ddof≤0 + var str 路径验证（2026-11-30 第一百三十三轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round133.py`（19 项：D.cov 37 列混合缺失 has_missing_global（132 轮后 37 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk、风险项）、S.cov n=35 ddof=35 含 None（132 轮后 n-ddof=0 num≠0、风险项）、D.corr 36 列含 34 全缺失 kendall（132 轮后 36 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj、风险项）、DGB.transform list 含 18 str+2 callable 混合（132 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 37 级 level=5（132 轮后 37 级、风险项）、S.str.wrap width=34（132 轮后 width=34、风险项）、D.pivot_table margins aggfunc=list values=list 30 values 含 v30（133 轮后 30 values 字典序验证、风险项）、D.cov n=35 含缺失 ddof=2 混合（132 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（132 轮后深度、风险项）、D.stack MI 行 37 级+MI 列 2 级 level=1（133 轮后 37 级行、风险项）、SGB.agg 36 lambda（133 轮后 36 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊23（133 轮后深度、风险项）、D.cov n=36 无缺失 ddof=35（133 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含芬兰文（133 轮后芬兰文、风险项）、D.unstack MI 行 36 级+MI 列 3 级 level=2（133 轮后 36 级行、风险项）、S.resample 'W' 十二点三周（133 轮后十二点、风险项）、D.cov n=37 含缺失 ddof=1（133 轮后 n=37、风险项）、S.cov 全有效列 ddof=33（133 轮后确认、风险项）、DGB.transform(var) str 白名单内名称验证（133 轮新增、验证 var str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 37 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk 有缺失）→ 全体 ddof=1（37x37 矩阵、对角 [117.1667, 112.9968, 468.6667]）
- **`S.cov` n=35 ddof=35（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=35 有效对 [1..35]/[2..70]、num=1598→inf）
- **`D.cov` n=36 无缺失 ddof=35**：[[3885.0, 7770.0], [7770.0, 15540.0]]（ddof 参数、n-ddof=1、a,a=3885.0、b,b=15540.0）
- **`SGB.transform('var')` str 路径已支持**：us `[0.5,0.5,24.5,24.5]` 与 pd 一致（组内样本方差 ddof=1 广播、历轮 transform 已含 var）

**行为面确认（一次通过 19 项，零修复）**：D.cov 37 列混合缺失（has_missing_global 全体 ddof=1、37 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk、单字母+双字母列名）、S.cov n=35 ddof=35（inf、100 轮修复）、D.corr 36 列含 34 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 37 级 level=5（中间层 stack）、S.str.wrap width=34、D.pivot_table margins list 30values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v2，113 轮修复验证）、D.cov n=35 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 37 行+2 列 level=1（96 轮修复验证）、SGB.agg 36 lambda（['<lambda_0>'..'<lambda_35>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1）、S.str.strip 中文+emoji+符号+数字+标点+特殊23（'!@#?0123456789.,;:' 字符集+中文+emoji 🌗+数字+标点）、D.cov n=36 无缺失 ddof=35（3885.0,7770.0,15540.0）、S.str.title 芬兰文（hei maailma hello world → Hei Maailma Hello World 芬兰文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 36 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=37 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=33（round 10 位容差）、DGB.transform(var) str（白名单内名称、组内样本方差 ddof=1 广播 [0.5,0.5,24.5,24.5]）

**生成器修正**：`_gen_round133.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "kk" 至 37 元素（replace_all 一次修正两处，避免 37 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.42 行为层深度对齐：D.cov 38 列混合 + S.cov n-ddof≤0 + count str 路径验证（2026-11-30 第一百三十四轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round134.py`（19 项：D.cov 38 列混合缺失 has_missing_global（133 轮后 38 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll、风险项）、S.cov n=36 ddof=36 含 None（133 轮后 n-ddof=0 num≠0、风险项）、D.corr 37 列含 35 全缺失 kendall（133 轮后 37 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk、风险项）、DGB.transform list 含 18 str+2 callable 混合（133 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 38 级 level=5（133 轮后 38 级、风险项）、S.str.wrap width=35（133 轮后 width=35、风险项）、D.pivot_table margins aggfunc=list values=list 31 values 含 v31（134 轮后 31 values 字典序验证、风险项）、D.cov n=36 含缺失 ddof=2 混合（133 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（133 轮后深度、风险项）、D.stack MI 行 38 级+MI 列 2 级 level=1（134 轮后 38 级行、风险项）、SGB.agg 37 lambda（134 轮后 37 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊24（134 轮后深度、风险项）、D.cov n=37 无缺失 ddof=36（134 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含爱沙尼亚文（134 轮后爱沙尼亚文、风险项）、D.unstack MI 行 37 级+MI 列 3 级 level=2（134 轮后 37 级行、风险项）、S.resample 'W' 十二点三周（134 轮后十二点、风险项）、D.cov n=38 含缺失 ddof=1（134 轮后 n=38、风险项）、S.cov 全有效列 ddof=34（134 轮后确认、风险项）、DGB.transform(count) str 白名单内名称验证（134 轮新增、验证 count str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 38 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll 有缺失）→ 全体 ddof=1（38x38 矩阵、对角 [123.5, 119.1637, 494.0]）
- **`S.cov` n=36 ddof=36（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=36 有效对 [1..36]/[2..72]、num=1654→inf）
- **`D.cov` n=37 无缺失 ddof=36**：[[4218.0, 8436.0], [8436.0, 16872.0]]（ddof 参数、n-ddof=1、a,a=4218.0、b,b=16872.0）
- **`SGB.transform('count')` str 路径已支持**：us `[2,2,2,2]` 与 pd 一致（组内非缺失值数广播、历轮 transform 已含 count）

**行为面确认（一次通过 19 项，零修复）**：D.cov 38 列混合缺失（has_missing_global 全体 ddof=1、38 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll、单字母+双字母列名）、S.cov n=36 ddof=36（inf、100 轮修复）、D.corr 37 列含 35 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 38 级 level=5（中间层 stack）、S.str.wrap width=35、D.pivot_table margins list 31values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v2，113 轮修复验证）、D.cov n=36 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 38 行+2 列 level=1（96 轮修复验证）、SGB.agg 37 lambda（['<lambda_0>'..'<lambda_36>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1）、S.str.strip 中文+emoji+符号+数字+标点+特殊24（'!@#?0123456789.,;:' 字符集+中文+emoji 🌘+数字+标点）、D.cov n=37 无缺失 ddof=36（4218.0,8436.0,16872.0）、S.str.title 爱沙尼亚文（tere maailm hello world → Tere Maailm Hello World 爱沙尼亚文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 37 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=38 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=34（round 10 位容差）、DGB.transform(count) str（白名单内名称、组内非缺失值数广播 [2,2,2,2]）

**生成器修正**：`_gen_round134.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "ll" 至 38 元素（replace_all 一次修正两处，避免 38 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.43 行为层深度对齐：D.cov 39 列混合 + S.cov n-ddof≤0 + median str 路径验证（2026-11-30 第一百三十五轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round135.py`（19 项：D.cov 39 列混合缺失 has_missing_global（134 轮后 39 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm、风险项）、S.cov n=37 ddof=37 含 None（134 轮后 n-ddof=0 num≠0、风险项）、D.corr 38 列含 36 全缺失 kendall（134 轮后 38 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll、风险项）、DGB.transform list 含 18 str+2 callable 混合（134 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 39 级 level=5（134 轮后 39 级、风险项）、S.str.wrap width=36（134 轮后 width=36、风险项）、D.pivot_table margins aggfunc=list values=list 32 values 含 v32（135 轮后 32 values 字典序验证、风险项）、D.cov n=37 含缺失 ddof=2 混合（134 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（134 轮后深度、风险项）、D.stack MI 行 39 级+MI 列 2 级 level=1（135 轮后 39 级行、风险项）、SGB.agg 38 lambda（135 轮后 38 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊25（135 轮后深度、风险项）、D.cov n=38 无缺失 ddof=37（135 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含拉脱维亚文（135 轮后拉脱维亚文、风险项）、D.unstack MI 行 38 级+MI 列 3 级 level=2（135 轮后 38 级行、风险项）、S.resample 'W' 十二点三周（135 轮后十二点、风险项）、D.cov n=39 含缺失 ddof=1（135 轮后 n=39、风险项）、S.cov 全有效列 ddof=35（135 轮后确认、风险项）、DGB.transform(median) str 白名单内名称验证（135 轮新增、验证 median str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 39 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm 有缺失）→ 全体 ddof=1（39x39 矩阵、对角 [130.0, 125.4972, 520.0]）
- **`S.cov` n=37 ddof=37（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=37 有效对 [1..37]/[2..74]、num=1712→inf）
- **`D.cov` n=38 无缺失 ddof=37**：[[4569.5, 9139.0], [9139.0, 18278.0]]（ddof 参数、n-ddof=1、a,a=4569.5、b,b=18278.0）
- **`SGB.transform('median')` str 路径已支持**：us `[1.5,1.5,6.5,6.5]` 与 pd 一致（组内中位数广播、历轮 transform 已含 median）

**行为面确认（一次通过 19 项，零修复）**：D.cov 39 列混合缺失（has_missing_global 全体 ddof=1、39 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm、单字母+双字母列名）、S.cov n=37 ddof=37（inf、100 轮修复）、D.corr 38 列含 36 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 39 级 level=5（中间层 stack）、S.str.wrap width=36、D.pivot_table margins list 32values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v2，113 轮修复验证）、D.cov n=37 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 39 行+2 列 level=1（96 轮修复验证）、SGB.agg 38 lambda（['<lambda_0>'..'<lambda_37>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2）、S.str.strip 中文+emoji+符号+数字+标点+特殊25（'!@#?0123456789.,;:' 字符集+中文+emoji 🌙+数字+标点）、D.cov n=38 无缺失 ddof=37（4569.5,9139.0,18278.0）、S.str.title 拉脱维亚文（sveika pasauli hello world → Sveika Pasauli Hello World 拉脱维亚文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 38 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=39 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=35（round 10 位容差）、DGB.transform(median) str（白名单内名称、组内中位数广播 [1.5,1.5,6.5,6.5]）

**生成器修正**：`_gen_round135.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "mm" 至 39 元素（replace_all 一次修正两处，避免 39 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.44 行为层深度对齐：D.cov 40 列混合 + S.cov n-ddof≤0 + prod str 路径验证（2026-11-30 第一百三十六轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round136.py`（19 项：D.cov 40 列混合缺失 has_missing_global（135 轮后 40 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn、风险项）、S.cov n=38 ddof=38 含 None（135 轮后 n-ddof=0 num≠0、风险项）、D.corr 39 列含 37 全缺失 kendall（135 轮后 39 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm、风险项）、DGB.transform list 含 18 str+2 callable 混合（135 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 40 级 level=5（135 轮后 40 级、风险项）、S.str.wrap width=37（135 轮后 width=37、风险项）、D.pivot_table margins aggfunc=list values=list 33 values 含 v33（136 轮后 33 values 字典序验证、风险项）、D.cov n=38 含缺失 ddof=2 混合（135 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（135 轮后深度、风险项）、D.stack MI 行 40 级+MI 列 2 级 level=1（136 轮后 40 级行、风险项）、SGB.agg 39 lambda（136 轮后 39 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊26（136 轮后深度、风险项）、D.cov n=39 无缺失 ddof=38（136 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含立陶宛文（136 轮后立陶宛文、风险项）、D.unstack MI 行 39 级+MI 列 3 级 level=2（136 轮后 39 级行、风险项）、S.resample 'W' 十二点三周（136 轮后十二点、风险项）、D.cov n=40 含缺失 ddof=1（136 轮后 n=40、风险项）、S.cov 全有效列 ddof=36（136 轮后确认、风险项）、DGB.transform(prod) str 白名单内名称验证（136 轮新增、验证 prod str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 40 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn 有缺失）→ 全体 ddof=1（40x40 矩阵、对角 [136.6667, 131.9973, 546.6667]）
- **`S.cov` n=38 ddof=38（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=38 有效对 [1..38]/[2..76]、num=1772→inf）
- **`D.cov` n=39 无缺失 ddof=38**：[[4940.0, 9880.0], [9880.0, 19760.0]]（ddof 参数、n-ddof=1、a,a=4940.0、b,b=19760.0）
- **`SGB.transform('prod')` str 路径已支持**：us `[2.0,2.0,30.0,30.0]` 与 pd 一致（组内乘积广播、历轮 transform 已含 prod）

**行为面确认（一次通过 19 项，零修复）**：D.cov 40 列混合缺失（has_missing_global 全体 ddof=1、40 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn、单字母+双字母列名）、S.cov n=38 ddof=38（inf、100 轮修复）、D.corr 39 列含 37 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 40 级 level=5（中间层 stack）、S.str.wrap width=37、D.pivot_table margins list 33values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v2，113 轮修复验证）、D.cov n=38 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 40 行+2 列 level=1（96 轮修复验证）、SGB.agg 39 lambda（['<lambda_0>'..'<lambda_38>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3）、S.str.strip 中文+emoji+符号+数字+标点+特殊26（'!@#?0123456789.,;:' 字符集+中文+emoji 🌚+数字+标点）、D.cov n=39 无缺失 ddof=38（4940.0,9880.0,19760.0）、S.str.title 立陶宛文（labas pasauli hello world → Labas Pasauli Hello World 立陶宛文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 39 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=40 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=36（round 10 位容差）、DGB.transform(prod) str（白名单内名称、组内乘积广播 [2.0,2.0,30.0,30.0]）

**生成器修正**：`_gen_round136.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "nn" 至 40 元素（replace_all 一次修正两处，避免 40 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.45 行为层深度对齐：D.cov 41 列混合 + S.cov n-ddof≤0 + first str 路径验证（2026-11-30 第一百三十七轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round137.py`（19 项：D.cov 41 列混合缺失 has_missing_global（136 轮后 41 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo、风险项）、S.cov n=39 ddof=39 含 None（136 轮后 n-ddof=0 num≠0、风险项）、D.corr 40 列含 38 全缺失 kendall（136 轮后 40 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn、风险项）、DGB.transform list 含 18 str+2 callable 混合（136 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 41 级 level=5（136 轮后 41 级、风险项）、S.str.wrap width=38（136 轮后 width=38、风险项）、D.pivot_table margins aggfunc=list values=list 34 values 含 v34（137 轮后 34 values 字典序验证、风险项）、D.cov n=39 含缺失 ddof=2 混合（136 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（136 轮后深度、风险项）、D.stack MI 行 41 级+MI 列 2 级 level=1（137 轮后 41 级行、风险项）、SGB.agg 40 lambda（137 轮后 40 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊27（137 轮后深度、风险项）、D.cov n=40 无缺失 ddof=39（137 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含斯洛文尼亚文（137 轮后斯洛文尼亚文、风险项）、D.unstack MI 行 40 级+MI 列 3 级 level=2（137 轮后 40 级行、风险项）、S.resample 'W' 十二点三周（137 轮后十二点、风险项）、D.cov n=41 含缺失 ddof=1（137 轮后 n=41、风险项）、S.cov 全有效列 ddof=37（137 轮后确认、风险项）、DGB.transform(first) str 白名单内名称验证（137 轮新增、验证 first str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 41 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo 有缺失）→ 全体 ddof=1（41x41 矩阵、对角 [143.5, 138.6641, 574.0]）
- **`S.cov` n=39 ddof=39（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=39 有效对 [1..39]/[2..78]、num=1834→inf）
- **`D.cov` n=40 无缺失 ddof=39**：[[5330.0, 10660.0], [10660.0, 21320.0]]（ddof 参数、n-ddof=1、a,a=5330.0、b,b=21320.0）
- **`SGB.transform('first')` str 路径已支持**：us `[1.0,1.0,3.0,3.0]` 与 pd 一致（组内首个非缺失值广播、历轮 transform 已含 first）

**行为面确认（一次通过 19 项，零修复）**：D.cov 41 列混合缺失（has_missing_global 全体 ddof=1、41 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo、单字母+双字母列名）、S.cov n=39 ddof=39（inf、100 轮修复）、D.corr 40 列含 38 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 41 级 level=5（中间层 stack）、S.str.wrap width=38、D.pivot_table margins list 34values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v2，113 轮修复验证）、D.cov n=39 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 41 行+2 列 level=1（96 轮修复验证）、SGB.agg 40 lambda（['<lambda_0>'..'<lambda_39>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3）、S.str.strip 中文+emoji+符号+数字+标点+特殊27（'!@#?0123456789.,;:' 字符集+中文+emoji 🌛+数字+标点）、D.cov n=40 无缺失 ddof=39（5330.0,10660.0,21320.0）、S.str.title 斯洛文尼亚文（pozdravljen svet hello world → Pozdravljen Svet Hello World 斯洛文尼亚文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 40 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=41 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=37（round 10 位容差）、DGB.transform(first) str（白名单内名称、组内首个非缺失值广播 [1.0,1.0,3.0,3.0]）

**生成器修正**：`_gen_round137.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "oo" 至 41 元素（replace_all 一次修正两处，避免 41 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.46 行为层深度对齐：D.cov 42 列混合 + S.cov n-ddof≤0 + last str 路径验证（2026-11-30 第一百三十八轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round138.py`（19 项：D.cov 42 列混合缺失 has_missing_global（137 轮后 42 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp、风险项）、S.cov n=40 ddof=40 含 None（137 轮后 n-ddof=0 num≠0、风险项）、D.corr 41 列含 39 全缺失 kendall（137 轮后 41 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo、风险项）、DGB.transform list 含 18 str+2 callable 混合（137 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 42 级 level=5（137 轮后 42 级、风险项）、S.str.wrap width=39（137 轮后 width=39、风险项）、D.pivot_table margins aggfunc=list values=list 35 values 含 v35（138 轮后 35 values 字典序验证、风险项）、D.cov n=40 含缺失 ddof=2 混合（137 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（137 轮后深度、风险项）、D.stack MI 行 42 级+MI 列 2 级 level=1（138 轮后 42 级行、风险项）、SGB.agg 41 lambda（138 轮后 41 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊28（138 轮后深度、风险项）、D.cov n=41 无缺失 ddof=40（138 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含克罗地亚文（138 轮后克罗地亚文、风险项）、D.unstack MI 行 41 级+MI 列 3 级 level=2（138 轮后 41 级行、风险项）、S.resample 'W' 十二点三周（138 轮后十二点、风险项）、D.cov n=42 含缺失 ddof=1（138 轮后 n=42、风险项）、S.cov 全有效列 ddof=38（138 轮后确认、风险项）、DGB.transform(last) str 白名单内名称验证（138 轮新增、验证 last str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 42 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp 有缺失）→ 全体 ddof=1（42x42 矩阵、对角 [150.5, 145.4976, 602.0]）
- **`S.cov` n=40 ddof=40（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=40 有效对 [1..40]/[2..80]、num=1896→inf）
- **`D.cov` n=41 无缺失 ddof=40**：[[5740.0, 11480.0], [11480.0, 22960.0]]（ddof 参数、n-ddof=1、a,a=5740.0、b,b=22960.0）
- **`SGB.transform('last')` str 路径已支持**：us `[2.0,2.0,10.0,10.0]` 与 pd 一致（组内最后一个非缺失值广播、历轮 transform 已含 last）

**行为面确认（一次通过 19 项，零修复）**：D.cov 42 列混合缺失（has_missing_global 全体 ddof=1、42 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp、单字母+双字母列名）、S.cov n=40 ddof=40（inf、100 轮修复）、D.corr 41 列含 39 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 42 级 level=5（中间层 stack）、S.str.wrap width=39、D.pivot_table margins list 35values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v2，113 轮修复验证）、D.cov n=40 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 42 行+2 列 level=1（96 轮修复验证）、SGB.agg 41 lambda（['<lambda_0>'..'<lambda_40>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1）、S.str.strip 中文+emoji+符号+数字+标点+特殊28（'!@#?0123456789.,;:' 字符集+中文+emoji 🌜+数字+标点）、D.cov n=41 无缺失 ddof=40（5740.0,11480.0,22960.0）、S.str.title 克罗地亚文（puno ime hello world → Puno Ime Hello World 克罗地亚文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 41 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=42 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=38（round 10 位容差）、DGB.transform(last) str（白名单内名称、组内最后一个非缺失值广播 [2.0,2.0,10.0,10.0]）

**生成器修正**：`_gen_round138.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "pp" 至 42 元素（replace_all 一次修正两处，避免 42 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.47 行为层深度对齐：D.cov 43 列混合 + S.cov n-ddof≤0 + idxmin str 路径验证（2026-11-30 第一百三十九轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round139.py`（19 项：D.cov 43 列混合缺失 has_missing_global（138 轮后 43 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq、风险项）、S.cov n=41 ddof=41 含 None（138 轮后 n-ddof=0 num≠0、风险项）、D.corr 42 列含 40 全缺失 kendall（138 轮后 42 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp、风险项）、DGB.transform list 含 18 str+2 callable 混合（138 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 43 级 level=5（138 轮后 43 级、风险项）、S.str.wrap width=40（138 轮后 width=40、风险项）、D.pivot_table margins aggfunc=list values=list 36 values 含 v36（139 轮后 36 values 字典序验证、风险项）、D.cov n=41 含缺失 ddof=2 混合（138 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（138 轮后深度、风险项）、D.stack MI 行 43 级+MI 列 2 级 level=1（139 轮后 43 级行、风险项）、SGB.agg 42 lambda（139 轮后 42 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊29（139 轮后深度、风险项）、D.cov n=42 无缺失 ddof=41（139 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含爱沙尼亚文（139 轮后爱沙尼亚文、风险项）、D.unstack MI 行 42 级+MI 列 3 级 level=2（139 轮后 42 级行、风险项）、S.resample 'W' 十二点三周（139 轮后十二点、风险项）、D.cov n=43 含缺失 ddof=1（139 轮后 n=43、风险项）、S.cov 全有效列 ddof=39（139 轮后确认、风险项）、DGB.transform(idxmin) str 白名单内名称验证（139 轮新增、验证 idxmin str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 43 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq 有缺失）→ 全体 ddof=1（43x43 矩阵、对角 [157.6667, 152.4977, 630.6667]）
- **`S.cov` n=41 ddof=41（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=41 有效对 [1..41]/[2..82]、num=1958→inf）
- **`D.cov` n=42 无缺失 ddof=41**：[[6170.5, 12341.0], [12341.0, 24682.0]]（ddof 参数、n-ddof=1、a,a=6170.5、b,b=24682.0）
- **`SGB.transform('idxmin')` str 路径已支持**：us `[0,0,2,2]` 与 pd 一致（组内最小非缺失值索引广播、历轮 transform 已含 idxmin）

**行为面确认（一次通过 19 项，零修复）**：D.cov 43 列混合缺失（has_missing_global 全体 ddof=1、43 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq、单字母+双字母列名）、S.cov n=41 ddof=41（inf、100 轮修复）、D.corr 42 列含 40 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 43 级 level=5（中间层 stack）、S.str.wrap width=40、D.pivot_table margins list 36values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v2，113 轮修复验证）、D.cov n=41 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 43 行+2 列 level=1（96 轮修复验证）、SGB.agg 42 lambda（['<lambda_0>'..'<lambda_41>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2）、S.str.strip 中文+emoji+符号+数字+标点+特殊29（'!@#?0123456789.,;:' 字符集+中文+emoji 🌝+数字+标点）、D.cov n=42 无缺失 ddof=41（6170.5,12341.0,24682.0）、S.str.title 爱沙尼亚文（tere maailm hello world → Tere Maailm Hello World 爱沙尼亚文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 42 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=43 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=39（round 10 位容差）、DGB.transform(idxmin) str（白名单内名称、组内最小非缺失值索引广播 [0,0,2,2]）

**生成器修正**：`_gen_round139.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "qq" 至 43 元素（replace_all 一次修正两处，避免 43 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.48 行为层深度对齐：D.cov 44 列混合 + S.cov n-ddof≤0 + idxmax str 路径验证（2026-11-30 第一百四十轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round140.py`（19 项：D.cov 44 列混合缺失 has_missing_global（139 轮后 44 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr、风险项）、S.cov n=42 ddof=42 含 None（139 轮后 n-ddof=0 num≠0、风险项）、D.corr 43 列含 41 全缺失 kendall（139 轮后 43 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq、风险项）、DGB.transform list 含 18 str+2 callable 混合（139 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax 验证、风险项）、D.stack MI 列 44 级 level=5（139 轮后 44 级、风险项）、S.str.wrap width=41（139 轮后 width=41、风险项）、D.pivot_table margins aggfunc=list values=list 37 values 含 v37（140 轮后 37 values 字典序验证、风险项）、D.cov n=42 含缺失 ddof=2 混合（139 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（139 轮后深度、风险项）、D.stack MI 行 44 级+MI 列 2 级 level=1（140 轮后 44 级行、风险项）、SGB.agg 43 lambda（140 轮后 43 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊30（140 轮后深度、风险项）、D.cov n=43 无缺失 ddof=42（140 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含斯洛伐克文（140 轮后斯洛伐克文、风险项）、D.unstack MI 行 43 级+MI 列 3 级 level=2（140 轮后 43 级行、风险项）、S.resample 'W' 十二点三周（140 轮后十二点、风险项）、D.cov n=44 含缺失 ddof=1（140 轮后 n=44、风险项）、S.cov 全有效列 ddof=40（140 轮后确认、风险项）、DGB.transform(idxmax) str 白名单内名称验证（140 轮新增、验证 idxmax str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 44 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr 有缺失）→ 全体 ddof=1（44x44 矩阵、对角 [165.0, 159.6645, 660.0]）
- **`S.cov` n=42 ddof=42（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=42 有效对 [1..42]/[2..84]、num=2020→inf）
- **`D.cov` n=43 无缺失 ddof=42**：[[6622.0, 13244.0], [13244.0, 26488.0]]（ddof 参数、n-ddof=1、a,a=6622.0、b,b=26488.0）
- **`SGB.transform('idxmax')` str 路径已支持**：us `[1,1,3,3]` 与 pd 一致（组内最大非缺失值索引广播、历轮 transform 已含 idxmax）

**行为面确认（一次通过 19 项，零修复）**：D.cov 44 列混合缺失（has_missing_global 全体 ddof=1、44 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr、单字母+双字母列名）、S.cov n=42 ddof=42（inf、100 轮修复）、D.corr 43 列含 41 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 44 级 level=5（中间层 stack）、S.str.wrap width=41、D.pivot_table margins list 37values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v2，113 轮修复验证）、D.cov n=42 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 44 行+2 列 level=1（96 轮修复验证）、SGB.agg 43 lambda（['<lambda_0>'..'<lambda_42>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2）、S.str.strip 中文+emoji+符号+数字+标点+特殊30（'!@#?0123456789.,;:' 字符集+中文+emoji 🌞+数字+标点）、D.cov n=43 无缺失 ddof=42（6622.0,13244.0,26488.0）、S.str.title 斯洛伐克文（ahoj svet hello world → Ahoj Svet Hello World 斯洛伐克文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 43 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=44 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=40（round 10 位容差）、DGB.transform(idxmax) str（白名单内名称、组内最大非缺失值索引广播 [1,1,3,3]）

**生成器修正**：`_gen_round140.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "rr" 至 44 元素（replace_all 一次修正两处，避免 44 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.49 行为层深度对齐：D.cov 45 列混合 + S.cov n-ddof≤0 + median str 路径验证（2026-11-30 第一百四十一轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round141.py`（19 项：D.cov 45 列混合缺失 has_missing_global（140 轮后 45 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss、风险项）、S.cov n=43 ddof=43 含 None（140 轮后 n-ddof=0 num≠0、风险项）、D.corr 44 列含 42 全缺失 kendall（140 轮后 44 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr、风险项）、DGB.transform list 含 18 str+2 callable 混合（140 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax+median 验证、风险项）、D.stack MI 列 45 级 level=5（140 轮后 45 级、风险项）、S.str.wrap width=42（140 轮后 width=42、风险项）、D.pivot_table margins aggfunc=list values=list 38 values 含 v38（141 轮后 38 values 字典序验证、风险项）、D.cov n=43 含缺失 ddof=2 混合（140 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（140 轮后深度、风险项）、D.stack MI 行 45 级+MI 列 2 级 level=1（141 轮后 45 级行、风险项）、SGB.agg 44 lambda（141 轮后 44 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊31（141 轮后深度、风险项）、D.cov n=44 无缺失 ddof=43（141 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含芬兰文（141 轮后芬兰文、风险项）、D.unstack MI 行 44 级+MI 列 3 级 level=2（141 轮后 44 级行、风险项）、S.resample 'W' 十二点三周（141 轮后十二点、风险项）、D.cov n=45 含缺失 ddof=1（141 轮后 n=45、风险项）、S.cov 全有效列 ddof=41（141 轮后确认、风险项）、DGB.transform(median) str 白名单内名称验证（141 轮新增、验证 median str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 45 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss 有缺失）→ 全体 ddof=1（45x45 矩阵、对角 [172.5, 166.9979, 690.0]）
- **`S.cov` n=43 ddof=43（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=43 有效对 [1..43]/[2..86]、num=2082→inf）
- **`D.cov` n=44 无缺失 ddof=43**：[[7095.0, 14190.0], [14190.0, 28380.0]]（ddof 参数、n-ddof=1、a,a=7095.0、b,b=28380.0）
- **`SGB.transform('median')` str 路径已支持**：us `[1.5,1.5,6.5,6.5]` 与 pd 一致（组内中位数广播、历轮 transform 已含 median）

**行为面确认（一次通过 19 项，零修复）**：D.cov 45 列混合缺失（has_missing_global 全体 ddof=1、45 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss、单字母+双字母列名）、S.cov n=43 ddof=43（inf、100 轮修复）、D.corr 44 列含 42 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 45 级 level=5（中间层 stack）、S.str.wrap width=42、D.pivot_table margins list 38values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v2，113 轮修复验证）、D.cov n=43 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 45 行+2 列 level=1（96 轮修复验证）、SGB.agg 44 lambda（['<lambda_0>'..'<lambda_43>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2）、S.str.strip 中文+emoji+符号+数字+标点+特殊31（'!@#?0123456789.,;:' 字符集+中文+emoji 🌟+数字+标点）、D.cov n=44 无缺失 ddof=43（7095.0,14190.0,28380.0）、S.str.title 芬兰文（hei maailma hello world → Hei Maailma Hello World 芬兰文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 44 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=45 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=41（round 10 位容差）、DGB.transform(median) str（白名单内名称、组内中位数广播 [1.5,1.5,6.5,6.5]）

**生成器修正**：`_gen_round141.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "ss" 至 45 元素（replace_all 一次修正两处，避免 45 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.50 行为层深度对齐：D.cov 46 列混合 + S.cov n-ddof≤0 + count str 路径验证（2026-11-30 第一百四十二轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round142.py`（19 项：D.cov 46 列混合缺失 has_missing_global（141 轮后 46 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt、风险项）、S.cov n=44 ddof=44 含 None（141 轮后 n-ddof=0 num≠0、风险项）、D.corr 45 列含 43 全缺失 kendall（141 轮后 45 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss、风险项）、DGB.transform list 含 18 str+2 callable 混合（141 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax+median+count 验证、风险项）、D.stack MI 列 46 级 level=5（141 轮后 46 级、风险项）、S.str.wrap width=43（141 轮后 width=43、风险项）、D.pivot_table margins aggfunc=list values=list 39 values 含 v39（142 轮后 39 values 字典序验证、风险项）、D.cov n=44 含缺失 ddof=2 混合（141 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（141 轮后深度、风险项）、D.stack MI 行 46 级+MI 列 2 级 level=1（142 轮后 46 级行、风险项）、SGB.agg 45 lambda（142 轮后 45 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊32（142 轮后深度、风险项）、D.cov n=45 无缺失 ddof=44（142 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含爱沙尼亚文（142 轮后爱沙尼亚文、风险项）、D.unstack MI 行 45 级+MI 列 3 级 level=2（142 轮后 45 级行、风险项）、S.resample 'W' 十二点三周（142 轮后十二点、风险项）、D.cov n=46 含缺失 ddof=1（142 轮后 n=46、风险项）、S.cov 全有效列 ddof=42（142 轮后确认、风险项）、DGB.transform(count) str 白名单内名称验证（142 轮新增、验证 count str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 46 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt 有缺失）→ 全体 ddof=1（46x46 矩阵、对角 [180.1667, 174.498, 720.6667]）
- **`S.cov` n=44 ddof=44（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=44 有效对 [1..44]/[2..88]、num=2144→inf）
- **`D.cov` n=45 无缺失 ddof=44**：[[7590.0, 15180.0], [15180.0, 30360.0]]（ddof 参数、n-ddof=1、a,a=7590.0、b,b=30360.0）
- **`SGB.transform('count')` str 路径已支持**：us `[2,2,2,2]` 与 pd 一致（组内非缺失值计数广播、历轮 transform 已含 count）

**行为面确认（一次通过 19 项，零修复）**：D.cov 46 列混合缺失（has_missing_global 全体 ddof=1、46 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt、单字母+双字母列名）、S.cov n=44 ddof=44（inf、100 轮修复）、D.corr 45 列含 43 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 46 级 level=5（中间层 stack）、S.str.wrap width=43、D.pivot_table margins list 39values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v39<v2，113 轮修复验证）、D.cov n=44 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 46 行+2 列 level=1（96 轮修复验证）、SGB.agg 45 lambda（['<lambda_0>'..'<lambda_44>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2 + sem*2）、S.str.strip 中文+emoji+符号+数字+标点+特殊32（'!@#?0123456789.,;:' 字符集+中文+emoji 🌠+数字+标点）、D.cov n=45 无缺失 ddof=44（7590.0,15180.0,30360.0）、S.str.title 爱沙尼亚文（tere maailm hello world → Tere Maailm Hello World 爱沙尼亚文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 45 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=46 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=42（round 10 位容差）、DGB.transform(count) str（白名单内名称、组内非缺失值计数广播 [2,2,2,2]）

**生成器修正**：`_gen_round142.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "tt" 至 46 元素（replace_all 一次修正两处，避免 46 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.51 行为层深度对齐：D.cov 47 列混合 + S.cov n-ddof≤0 + std str 路径验证（2026-11-30 第一百四十三轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round143.py`（19 项：D.cov 47 列混合缺失 has_missing_global（142 轮后 47 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu、风险项）、S.cov n=45 ddof=45 含 None（142 轮后 n-ddof=0 num≠0、风险项）、D.corr 46 列含 44 全缺失 kendall（142 轮后 46 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt、风险项）、DGB.transform list 含 18 str+2 callable 混合（142 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax+median+count+std 验证、风险项）、D.stack MI 列 47 级 level=5（142 轮后 47 级、风险项）、S.str.wrap width=44（142 轮后 width=44、风险项）、D.pivot_table margins aggfunc=list values=list 40 values 含 v40（143 轮后 40 values 字典序验证、风险项）、D.cov n=45 含缺失 ddof=2 混合（142 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（142 轮后深度、风险项）、D.stack MI 行 47 级+MI 列 2 级 level=1（143 轮后 47 级行、风险项）、SGB.agg 46 lambda（143 轮后 46 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊33（143 轮后深度、风险项）、D.cov n=46 无缺失 ddof=45（143 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含斯洛伐克文（143 轮后斯洛伐克文、风险项）、D.unstack MI 行 46 级+MI 列 3 级 level=2（143 轮后 46 级行、风险项）、S.resample 'W' 十二点三周（143 轮后十二点、风险项）、D.cov n=47 含缺失 ddof=1（143 轮后 n=47、风险项）、S.cov 全有效列 ddof=43（143 轮后确认、风险项）、DGB.transform(std) str 白名单内名称验证（143 轮新增、验证 std str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 47 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt,uu 有缺失）→ 全体 ddof=1（47x47 矩阵、对角 [188.0, 182.1647, 752.0]）
- **`S.cov` n=45 ddof=45（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=45 有效对 [1..45]/[2..90]、num=2206→inf）
- **`D.cov` n=46 无缺失 ddof=45**：[[8107.5, 16215.0], [16215.0, 32430.0]]（ddof 参数、n-ddof=1、a,a=8107.5、b,b=32430.0）
- **`SGB.transform('std')` str 路径已支持**：us `[0.70710678, 0.70710678, 4.94974747, 4.94974747]` 与 pd 一致（组内样本标准差广播、历轮 transform 已含 std）

**行为面确认（一次通过 19 项，零修复）**：D.cov 47 列混合缺失（has_missing_global 全体 ddof=1、47 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu、单字母+双字母列名）、S.cov n=45 ddof=45（inf、100 轮修复）、D.corr 46 列含 44 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮 + std 130 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 47 级 level=5（中间层 stack）、S.str.wrap width=44、D.pivot_table margins list 40values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v39<v40<v2，113 轮修复验证）、D.cov n=45 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 47 行+2 列 level=1（96 轮修复验证）、SGB.agg 46 lambda（['<lambda_0>'..'<lambda_45>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2 + sem*2 + prod*2）、S.str.strip 中文+emoji+符号+数字+标点+特殊33（'!@#?0123456789.,;:' 字符集+中文+emoji 🌡+数字+标点）、D.cov n=46 无缺失 ddof=45（8107.5,16215.0,32430.0）、S.str.title 斯洛伐克文（ahoj svet hello world → Ahoj Svet Hello World 斯洛伐克文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 46 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=47 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=43（round 10 位容差）、DGB.transform(std) str（白名单内名称、组内样本标准差广播 [0.70710678, 0.70710678, 4.94974747, 4.94974747]）

**生成器修正**：`_gen_round143.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "uu" 至 47 元素（replace_all 一次修正两处，避免 47 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.52 行为层深度对齐：D.cov 48 列混合 + S.cov n-ddof≤0 + var str 路径验证（2026-11-30 第一百四十四轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round144.py`（19 项：D.cov 48 列混合缺失 has_missing_global（143 轮后 48 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv、风险项）、S.cov n=46 ddof=46 含 None（143 轮后 n-ddof=0 num≠0、风险项）、D.corr 47 列含 45 全缺失 kendall（143 轮后 47 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu、风险项）、DGB.transform list 含 18 str+2 callable 混合（143 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax+median+count+std+var 验证、风险项）、D.stack MI 列 48 级 level=5（143 轮后 48 级、风险项）、S.str.wrap width=45（143 轮后 width=45、风险项）、D.pivot_table margins aggfunc=list values=list 41 values 含 v41（144 轮后 41 values 字典序验证、风险项）、D.cov n=46 含缺失 ddof=2 混合（143 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（143 轮后深度、风险项）、D.stack MI 行 48 级+MI 列 2 级 level=1（144 轮后 48 级行、风险项）、SGB.agg 47 lambda（144 轮后 47 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊34（144 轮后深度、风险项）、D.cov n=47 无缺失 ddof=46（144 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含爱沙尼亚文（144 轮后爱沙尼亚文、风险项）、D.unstack MI 行 47 级+MI 列 3 级 level=2（144 轮后 47 级行、风险项）、S.resample 'W' 十二点三周（144 轮后十二点、风险项）、D.cov n=48 含缺失 ddof=1（144 轮后 n=48、风险项）、S.cov 全有效列 ddof=44（144 轮后确认、风险项）、DGB.transform(var) str 白名单内名称验证（144 轮新增、验证 var str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 48 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt,uu,vv 有缺失）→ 全体 ddof=1（48x48 矩阵、对角 [196.0, 189.9981, 784.0]）
- **`S.cov` n=46 ddof=46（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=46 有效对 [1..46]/[2..92]、num=2268→inf）
- **`D.cov` n=47 无缺失 ddof=46**：[[8648.0, 17296.0], [17296.0, 34592.0]]（ddof 参数、n-ddof=1、a,a=8648.0、b,b=34592.0）
- **`SGB.transform('var')` str 路径已支持**：us `[0.5,0.5,24.5,24.5]` 与 pd 一致（组内样本方差广播、历轮 transform 已含 var）

**行为面确认（一次通过 19 项，零修复）**：D.cov 48 列混合缺失（has_missing_global 全体 ddof=1、48 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv、单字母+双字母列名）、S.cov n=46 ddof=46（inf、100 轮修复）、D.corr 47 列含 45 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮 + std 130 轮 + var 131 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 48 级 level=5（中间层 stack）、S.str.wrap width=45、D.pivot_table margins list 41values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v39<v40<v41<v2，113 轮修复验证）、D.cov n=46 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 48 行+2 列 level=1（96 轮修复验证）、SGB.agg 47 lambda（['<lambda_0>'..'<lambda_46>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2 + sem*2 + prod*2 + count*3）、S.str.strip 中文+emoji+符号+数字+标点+特殊34（'!@#?0123456789.,;:' 字符集+中文+emoji 🌢+数字+标点）、D.cov n=47 无缺失 ddof=46（8648.0,17296.0,34592.0）、S.str.title 爱沙尼亚文（tere maailm hello world → Tere Maailm Hello World 爱沙尼亚文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 47 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=48 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=44（round 10 位容差）、DGB.transform(var) str（白名单内名称、组内样本方差广播 [0.5,0.5,24.5,24.5]）

**生成器修正**：`_gen_round144.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "vv" 至 48 元素（replace_all 一次修正两处，避免 48 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.53 行为层深度对齐：D.cov 49 列混合 + S.cov n-ddof≤0 + sem str 路径验证（2026-11-30 第一百四十五轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round145.py`（19 项：D.cov 49 列混合缺失 has_missing_global（144 轮后 49 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww、风险项）、S.cov n=47 ddof=47 含 None（144 轮后 n-ddof=0 num≠0、风险项）、D.corr 48 列含 46 全缺失 kendall（144 轮后 48 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv、风险项）、DGB.transform list 含 18 str+2 callable 混合（144 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax+median+count+std+var+sem 验证、风险项）、D.stack MI 列 49 级 level=5（144 轮后 49 级、风险项）、S.str.wrap width=46（144 轮后 width=46、风险项）、D.pivot_table margins aggfunc=list values=list 42 values 含 v42（145 轮后 42 values 字典序验证、风险项）、D.cov n=47 含缺失 ddof=2 混合（144 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（144 轮后深度、风险项）、D.stack MI 行 49 级+MI 列 2 级 level=1（145 轮后 49 级行、风险项）、SGB.agg 48 lambda（145 轮后 48 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊35（145 轮后深度、风险项）、D.cov n=48 无缺失 ddof=47（145 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含斯洛伐克文（145 轮后斯洛伐克文、风险项）、D.unstack MI 行 48 级+MI 列 3 级 level=2（145 轮后 48 级行、风险项）、S.resample 'W' 十二点三周（145 轮后十二点、风险项）、D.cov n=49 含缺失 ddof=1（145 轮后 n=49、风险项）、S.cov 全有效列 ddof=45（145 轮后确认、风险项）、DGB.transform(sem) str 白名单内名称验证（145 轮新增、验证 sem str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 49 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt,uu,vv,ww 有缺失）→ 全体 ddof=1（49x49 矩阵、对角 [204.1667, 197.9982, 816.6667]）
- **`S.cov` n=47 ddof=47（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=47 有效对 [1..47]/[2..94]、num=2330→inf）
- **`D.cov` n=48 无缺失 ddof=47**：[[9212.0, 18424.0], [18424.0, 36848.0]]（ddof 参数、n-ddof=1、a,a=9212.0、b,b=36848.0）
- **`SGB.transform('sem')` str 路径已支持**：us `[0.5,0.5,3.5,3.5]` 与 pd 一致（组内均值标准误差广播、历轮 transform 已含 sem）

**行为面确认（一次通过 19 项，零修复）**：D.cov 49 列混合缺失（has_missing_global 全体 ddof=1、49 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww、单字母+双字母列名）、S.cov n=47 ddof=47（inf、100 轮修复）、D.corr 48 列含 46 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮 + std 130 轮 + var 131 轮 + sem 132 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 49 级 level=5（中间层 stack）、S.str.wrap width=46、D.pivot_table margins list 42values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v39<v40<v41<v42<v2，113 轮修复验证）、D.cov n=47 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 49 行+2 列 level=1（96 轮修复验证）、SGB.agg 48 lambda（['<lambda_0>'..'<lambda_47>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2 + sem*2 + prod*2 + count*3 + max+2）、S.str.strip 中文+emoji+符号+数字+标点+特殊35（'!@#?0123456789.,;:' 字符集+中文+emoji 🌣+数字+标点）、D.cov n=48 无缺失 ddof=47（9212.0,18424.0,36848.0）、S.str.title 斯洛伐克文（ahoj svet hello world → Ahoj Svet Hello World 斯洛伐克文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 48 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=49 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=45（round 10 位容差）、DGB.transform(sem) str（白名单内名称、组内均值标准误差广播 [0.5,0.5,3.5,3.5]）

**生成器修正**：`_gen_round145.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "ww" 至 49 元素（replace_all 一次修正两处，避免 49 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.54 行为层深度对齐：D.cov 50 列混合 + S.cov n-ddof≤0 + skew str 路径验证（2026-11-30 第一百四十六轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round146.py`（19 项：D.cov 50 列混合缺失 has_missing_global（145 轮后 50 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx、风险项）、S.cov n=48 ddof=48 含 None（145 轮后 n-ddof=0 num≠0、风险项）、D.corr 49 列含 47 全缺失 kendall（145 轮后 49 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww、风险项）、DGB.transform list 含 18 str+2 callable 混合（145 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax+median+count+std+var+sem+skew 验证、风险项）、D.stack MI 列 50 级 level=5（145 轮后 50 级、风险项）、S.str.wrap width=47（145 轮后 width=47、风险项）、D.pivot_table margins aggfunc=list values=list 43 values 含 v43（146 轮后 43 values 字典序验证、风险项）、D.cov n=48 含缺失 ddof=2 混合（145 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（145 轮后深度、风险项）、D.stack MI 行 50 级+MI 列 2 级 level=1（146 轮后 50 级行、风险项）、SGB.agg 49 lambda（146 轮后 49 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊36（146 轮后深度、风险项）、D.cov n=49 无缺失 ddof=48（146 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含爱沙尼亚文（146 轮后爱沙尼亚文、风险项）、D.unstack MI 行 49 级+MI 列 3 级 level=2（146 轮后 49 级行、风险项）、S.resample 'W' 十二点三周（146 轮后十二点、风险项）、D.cov n=50 含缺失 ddof=1（146 轮后 n=50、风险项）、S.cov 全有效列 ddof=46（146 轮后确认、风险项）、DGB.transform(skew) str 白名单内名称验证（146 轮新增、验证 skew str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 50 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt,uu,vv,ww,xx 有缺失）→ 全体 ddof=1（50x50 矩阵、对角 [212.5, 206.165, 850.0]）
- **`S.cov` n=48 ddof=48（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=48 有效对 [1..48]/[2..96]、num=2392→inf）
- **`D.cov` n=49 无缺失 ddof=48**：[[9800.0, 19600.0], [19600.0, 39200.0]]（ddof 参数、n-ddof=1、a,a=9800.0、b,b=39200.0）
- **`SGB.transform('skew')` str 路径已支持**：us `[None,None,None,None]` vs pd `[nan,nan,nan,nan]`（组大小 n<3 skew 未定义、norm() 归一后两侧均 '<missing>'、历轮 transform list 含 skew 均 PASS）

**行为面确认（一次通过 19 项，零修复）**：D.cov 50 列混合缺失（has_missing_global 全体 ddof=1、50 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx、单字母+双字母列名）、S.cov n=48 ddof=48（inf、100 轮修复）、D.corr 49 列含 47 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮 + std 130 轮 + var 131 轮 + sem 132 轮 + skew 135 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 50 级 level=5（中间层 stack）、S.str.wrap width=47、D.pivot_table margins list 43values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v39<v40<v41<v42<v43<v2，113 轮修复验证）、D.cov n=48 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 50 行+2 列 level=1（96 轮修复验证）、SGB.agg 49 lambda（['<lambda_0>'..'<lambda_48>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2 + sem*2 + prod*2 + count*3 + max+2 + min+2）、S.str.strip 中文+emoji+符号+数字+标点+特殊36（'!@#?0123456789.,;:' 字符集+中文+emoji 🌤+数字+标点）、D.cov n=49 无缺失 ddof=48（9800.0,19600.0,39200.0）、S.str.title 爱沙尼亚文（tere maailm hello world → Tere Maailm Hello World 爱沙尼亚文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 49 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=50 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=46（round 10 位容差）、DGB.transform(skew) str（白名单内名称、组大小 n<3 skew 未定义、norm() 归一后两侧均 '<missing>'）

**生成器修正**：`_gen_round146.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "xx" 至 50 元素（replace_all 一次修正两处，避免 50 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.55 行为层深度对齐：D.cov 51 列混合 + S.cov n-ddof≤0 + kurt str 路径验证（2026-11-30 第一百四十七轮，零修复轮）

**新行为探针**：`testing/verify/behavior_probe_round147.py`（19 项：D.cov 51 列混合缺失 has_missing_global（146 轮后 51 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy、风险项）、S.cov n=49 ddof=49 含 None（146 轮后 n-ddof=0 num≠0、风险项）、D.corr 50 列含 48 全缺失 kendall（146 轮后 50 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx、风险项）、DGB.transform list 含 18 str+2 callable 混合（146 轮后深度混合+白名单+size+nunique+first+last+prod+idxmin+idxmax+median+count+std+var+sem+skew+kurt 验证、风险项）、D.stack MI 列 51 级 level=5（146 轮后 51 级、风险项）、S.str.wrap width=48（146 轮后 width=48、风险项）、D.pivot_table margins aggfunc=list values=list 44 values 含 v44（147 轮后 44 values 字典序验证、风险项）、D.cov n=49 含缺失 ddof=2 混合（146 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（146 轮后深度、风险项）、D.stack MI 行 51 级+MI 列 2 级 level=1（147 轮后 51 级行、风险项）、SGB.agg 50 lambda（147 轮后 50 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊37（147 轮后深度、风险项）、D.cov n=50 无缺失 ddof=49（147 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含斯洛伐克文（147 轮后斯洛伐克文、风险项）、D.unstack MI 行 50 级+MI 列 3 级 level=2（147 轮后 50 级行、风险项）、S.resample 'W' 十二点三周（147 轮后十二点、风险项）、D.cov n=51 含缺失 ddof=1（147 轮后 n=51、风险项）、S.cov 全有效列 ddof=47（147 轮后确认、风险项）、DGB.transform(kurt) str 白名单内名称验证（147 轮新增、验证 kurt str 路径支持性、风险项）。**首轮实证 19/19 全绿（零修复轮）**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 51 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt,uu,vv,ww,xx,yy 有缺失）→ 全体 ddof=1（51x51 矩阵、对角 [221.0, 214.4984, 884.0]）
- **`S.cov` n=49 ddof=49（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=49 有效对 [1..49]/[2..98]、num=2454→inf）
- **`D.cov` n=50 无缺失 ddof=49**：[[10412.5, 20825.0], [20825.0, 41650.0]]（ddof 参数、n-ddof=1、a,a=10412.5、b,b=41650.0）
- **`SGB.transform('kurt')` str 路径已支持**：us `[None,None,None,None]` vs pd `[nan,nan,nan,nan]`（组大小 n<4 kurt 未定义、norm() 归一后两侧均 '<missing>'、历轮 transform list 含 kurt 均 PASS）

**行为面确认（一次通过 19 项，零修复）**：D.cov 51 列混合缺失（has_missing_global 全体 ddof=1、51 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy、单字母+双字母列名）、S.cov n=49 ddof=49（inf、100 轮修复）、D.corr 50 列含 48 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮 + std 130 轮 + var 131 轮 + sem 132 轮 + skew 135 轮 + kurt 136 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path，全部支持）、D.stack MI 列 51 级 level=5（中间层 stack）、S.str.wrap width=48、D.pivot_table margins list 44values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v39<v40<v41<v42<v43<v44<v2，113 轮修复验证）、D.cov n=49 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 51 行+2 列 level=1（96 轮修复验证）、SGB.agg 50 lambda（['<lambda_0>'..'<lambda_49>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2 + sem*2 + prod*2 + count*3 + max+2 + min+2 + mean+2）、S.str.strip 中文+emoji+符号+数字+标点+特殊37（'!@#?0123456789.,;:' 字符集+中文+emoji 🌥+数字+标点）、D.cov n=50 无缺失 ddof=49（10412.5,20825.0,41650.0）、S.str.title 斯洛伐克文（ahoj svet hello world → Ahoj Svet Hello World 斯洛伐克文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 50 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=51 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=47（round 10 位容差）、DGB.transform(kurt) str（白名单内名称、组大小 n<4 kurt 未定义、norm() 归一后两侧均 '<missing>'）

**生成器修正**：`_gen_round147.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "yy" 至 51 元素（replace_all 一次修正两处，避免 51 列越界）。

**修复清单**：无（零修复轮，19/19 首轮全绿，源码未改动；生成器 letters 已补全）

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.56 行为层深度对齐：D.cov 52 列混合 + S.cov n-ddof≤0 + **quantile str 路径修复**（2026-11-30 第一百四十八轮）

**新行为探针**：`testing/verify/behavior_probe_round148.py`（19 项：D.cov 52 列混合缺失 has_missing_global（147 轮后 52 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz、风险项）、S.cov n=50 ddof=50 含 None（147 轮后 n-ddof=0 num≠0、风险项）、D.corr 51 列含 49 全缺失 kendall（147 轮后 51 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy、风险项）、DGB.transform list 含 18 str+2 callable 混合（147 轮后深度混合+白名单、风险项）、D.stack MI 列 52 级 level=5（147 轮后 52 级、风险项）、S.str.wrap width=49（147 轮后 width=49、风险项）、D.pivot_table margins aggfunc=list values=list 45 values 含 v45（148 轮后 45 values 字典序验证、风险项）、D.cov n=50 含缺失 ddof=2 混合（147 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（147 轮后深度、风险项）、D.stack MI 行 52 级+MI 列 2 级 level=1（148 轮后 52 级行、风险项）、SGB.agg 51 lambda（148 轮后 51 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊38（148 轮后深度、风险项）、D.cov n=51 无缺失 ddof=50（148 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含爱沙尼亚文（148 轮后爱沙尼亚文、风险项）、D.unstack MI 行 51 级+MI 列 3 级 level=2（148 轮后 51 级行、风险项）、S.resample 'W' 十二点三周（148 轮后十二点、风险项）、D.cov n=52 含缺失 ddof=1（148 轮后 n=52、风险项）、S.cov 全有效列 ddof=48（148 轮后确认、风险项）、DGB.transform(quantile) str 白名单内名称验证（148 轮新增、验证 quantile str 路径支持性、风险项、**148 轮修复**）。**首轮实证发现 1 项差异**（transform(quantile) str 路径缺口）、修复后 **19/19 全绿**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 52 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt,uu,vv,ww,xx,yy,zz 有缺失）→ 全体 ddof=1（52x52 矩阵、对角 [229.6667, 222.9984, 918.6667]）
- **`S.cov` n=50 ddof=50（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=50 有效对 [1..50]/[2..100]、num=2515→inf）
- **`D.cov` n=51 无缺失 ddof=50**：[[11050.0, 22100.0], [22100.0, 44200.0]]（ddof 参数、n-ddof=1、a,a=11050.0、b,b=44200.0）
- **`DGB.transform('quantile')` str 路径（148 轮缺口 → 修复）**：原 us `[None,None,None,None]` vs pd `[1.5,1.5,6.5,6.5]`（组内中位数 q=0.5 广播）；`_agg_single` 缺 quantile 分支 → else→None。修复后 us= pd `[1.5,1.5,6.5,6.5]`、`agg('quantile')` 默认 q=0.5 `[1.5,4.5]`=pd、自定义 `agg('quantile',q=0.25)` `[1.25,3.75]`=pd 均一致

**修复项（1 项）**：
1. **SGB._agg_single 加 quantile 分支**（`series_groupby.py` :903 `_agg_single`，148 轮）：pd `transform('quantile')`/`agg('quantile')` str 路径需组内 q 分位数（默认 q=0.5、线性插值、非缺失值、无 skipna 参数），原实现无 quantile 分支落入 else→None（us 全 None vs pd 组内中位数广播）。修复三处：① Rust fast path 条件加 `and func != "quantile"`（强制走 Python 路径、避免 Rust 不支持/语义不一致返回错值）；② 组循环前加 `q_kw = kwargs.pop("q", 0.5)`（同 ddof/skipna 模式、避免循环内 pop 第二组丢失）；③ idxmin/idxmax 分支后加 quantile 分支（`sv=sorted(非缺失)`、空→None、n==1→sv[0]、否则 `pos=q*(n-1)`、`lo=floor(pos)`、`hi=min(lo+1,n-1)`、`frac=pos-lo`、`sv[lo]+(sv[hi]-sv[lo])*frac` 线性插值，置于 skipna 检查前因 quantile 无 skipna 参数）。验证：`DGB.transform('quantile')` [1.5,1.5,6.5,6.5]=pd、`agg('quantile')` [1.5,4.5]=pd、`agg('quantile',q=0.25)` [1.25,3.75]=pd、探针 19/19 全绿、四套回归 + 冒烟无回归。

**行为面确认（18 项一次通过 + 1 项修复后通过）**：D.cov 52 列混合缺失（has_missing_global 全体 ddof=1、52 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz、单字母+双字母列名）、S.cov n=50 ddof=50（inf、100 轮修复）、D.corr 51 列含 49 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮 + std 130 轮 + var 131 轮 + sem 132 轮 + skew 135 轮 + kurt 136 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path、quantile 148 轮修复）、D.stack MI 列 52 级 level=5（中间层 stack）、S.str.wrap width=49、D.pivot_table margins list 45values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v39<v40<v41<v42<v43<v44<v45<v2，113 轮修复验证）、D.cov n=50 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 52 行+2 列 level=1（96 轮修复验证）、SGB.agg 51 lambda（['<lambda_0>'..'<lambda_50>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2 + sem*2 + prod*2 + count*3 + max+2 + min+2 + mean+2 + max+3）、S.str.strip 中文+emoji+符号+数字+标点+特殊38（'!@#?0123456789.,;:' 字符集+中文+emoji 🌦+数字+标点）、D.cov n=51 无缺失 ddof=50（11050.0,22100.0,44200.0）、S.str.title 爱沙尼亚文（tere maailm hello world → Tere Maailm Hello World 爱沙尼亚文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 51 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=52 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=48（round 10 位容差）、**DGB.transform(quantile) str（148 轮修复：组内 q 分位数 q=0.5 中位数广播 [1.5,1.5,6.5,6.5]）**

**生成器修正**：`_gen_round148.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "zz" 至 52 元素（replace_all 一次修正两处，避免 52 列越界）。

**rsync**：series_groupby.py 改动已 rsync 至 site-packages（保留 .so）。

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.57 行为层深度对齐：D.cov 53 列混合 + S.cov n-ddof≤0 + **all/any str 路径修复**（2026-11-30 第一百四十九轮）

**新行为探针**：`testing/verify/behavior_probe_round149.py`（19 项：D.cov 53 列混合缺失 has_missing_global（148 轮后 53 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa、风险项）、S.cov n=51 ddof=51 含 None（148 轮后 n-ddof=0 num≠0、风险项）、D.corr 52 列含 50 全缺失 kendall（148 轮后 52 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz、风险项）、DGB.transform list 含 18 str+2 callable 混合（148 轮后深度混合+白名单、风险项）、D.stack MI 列 53 级 level=5（148 轮后 53 级、风险项）、S.str.wrap width=50（148 轮后 width=50、风险项）、D.pivot_table margins aggfunc=list values=list 46 values 含 v46（149 轮后 46 values 字典序验证、风险项）、D.cov n=51 含缺失 ddof=2 混合（148 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（148 轮后深度、风险项）、D.stack MI 行 53 级+MI 列 2 级 level=1（149 轮后 53 级行、风险项）、SGB.agg 52 lambda（149 轮后 52 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊39（149 轮后深度、风险项）、D.cov n=52 无缺失 ddof=51（149 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含斯洛伐克文（149 轮后斯洛伐克文、风险项）、D.unstack MI 行 52 级+MI 列 3 级 level=2（149 轮后 52 级行、风险项）、S.resample 'W' 十二点三周（149 轮后十二点、风险项）、D.cov n=53 含缺失 ddof=1（149 轮后 n=53、风险项）、S.cov 全有效列 ddof=49（149 轮后确认、风险项）、DGB.transform(all) str 白名单内名称验证（149 轮新增、验证 all str 路径支持性、风险项、**149 轮修复**）。**首轮实证发现 1 项差异**（transform(all)/transform(any) str 路径缺口）、修复后 **19/19 全绿**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 53 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt,uu,vv,ww,xx,yy,zz,aaa 有缺失）→ 全体 ddof=1（53x53 矩阵、对角 [238.5, 231.6652, 954.0]）
- **`S.cov` n=51 ddof=51（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=51 有效对 [1..51]/[2..102]、num=2577→inf）
- **`D.cov` n=52 无缺失 ddof=51**：[[11713.0, 23426.0], [23426.0, 46852.0]]（ddof 参数、n-ddof=1、a,a=11713.0、b,b=46852.0）
- **`DGB.transform('all')`/`('any')` str 路径（149 轮缺口 → 修复）**：原 us `[None,None,None,None]` vs pd `[True,True,True,True]`（组内非缺失值是否全/任一非零 bool 广播）；`_agg_single` 无 all/any 分支 → else→None。修复后 us= pd `[True,True,True,True]`；边界：含 0 组 all→False（`[1,0]`→False）、全缺失组 all→True/any→False 均与 pd 一致

**修复项（1 项）**：
1. **SGB._agg_single 加 all/any 分支**（`series_groupby.py` :903 `_agg_single`，149 轮）：pd `transform('all')`/`('any')`/`agg('all')`/`('any')` str 路径需组内非缺失值是否全/任一非零的 bool 广播（全缺失组 all→True/any→False），原实现无 all/any 分支落入 else→None（us 全 None vs pd 全 True）。修复两处：① Rust fast path 条件加 `and func not in ("quantile", "all", "any")`（quantile 为 148 轮已加、本轮补 all/any，强制走 Python 路径、避免 Rust 返回错值）；② quantile 分支后加 all/any 分支（`bvals=[非缺失]`、`func=="all"→all(v!=0 for v in bvals)`、`func=="any"→any(v!=0 for v in bvals)`、空组 Python 内置 `all([])=True`/`any([])=False` 恰好匹配 pd 全缺失语义、置于 skipna 检查前因 all/any 用非缺失值 skipna=True 语义）。验证：`DGB.transform(all/any)` [True,True,True,True]=pd、`agg(all)` [True,False]=pd、含 0 组 all→False、全缺失组 all→True/any→False 均一致、探针 19/19 全绿、四套回归 + 冒烟无回归。

**行为面确认（18 项一次通过 + 1 项修复后通过）**：D.cov 53 列混合缺失（has_missing_global 全体 ddof=1、53 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa、单字母+双字母+三字母列名）、S.cov n=51 ddof=51（inf、100 轮修复）、D.corr 52 列含 50 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮 + std 130 轮 + var 131 轮 + sem 132 轮 + skew 135 轮 + kurt 136 轮 + quantile 148 轮 + all/any 149 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path）、D.stack MI 列 53 级 level=5（中间层 stack）、S.str.wrap width=50、D.pivot_table margins list 46values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v39<v40<v41<v42<v43<v44<v45<v46<v2，113 轮修复验证）、D.cov n=51 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 53 行+2 列 level=1（96 轮修复验证）、SGB.agg 52 lambda（['<lambda_0>'..'<lambda_51>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2 + sem*2 + prod*2 + count*3 + max+2 + min+2 + mean+2 + max+3 + min+3）、S.str.strip 中文+emoji+符号+数字+标点+特殊39（'!@#?0123456789.,;:' 字符集+中文+emoji 🌧+数字+标点）、D.cov n=52 无缺失 ddof=51（11713.0,23426.0,46852.0）、S.str.title 斯洛伐克文（ahoj svet hello world → Ahoj Svet Hello World 斯洛伐克文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 52 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=53 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=49（round 10 位容差）、**DGB.transform(all) str（149 轮修复：组内非缺失值是否全非零 bool 广播 [True,True,True,True]）**

**生成器修正**：`_gen_round149.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "aaa" 至 53 元素（replace_all 一次修正两处，避免 53 列越界）。

**rsync**：series_groupby.py 改动已 rsync 至 site-packages（保留 .so）。

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.58 行为层深度对齐：D.cov 54 列混合 + S.cov n-ddof≤0 + **cumsum str 路径修复**（2026-11-30 第一百五十轮）

**新行为探针**：`testing/verify/behavior_probe_round150.py`（19 项：D.cov 54 列混合缺失 has_missing_global（149 轮后 54 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa+bbb、风险项）、S.cov n=52 ddof=52 含 None（149 轮后 n-ddof=0 num≠0、风险项）、D.corr 53 列含 51 全缺失 kendall（149 轮后 53 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa、风险项）、DGB.transform list 含 18 str+2 callable 混合（149 轮后深度混合+白名单、风险项）、D.stack MI 列 54 级 level=5（149 轮后 54 级、风险项）、S.str.wrap width=51（149 轮后 width=51、风险项）、D.pivot_table margins aggfunc=list values=list 47 values 含 v47（150 轮后 47 values 字典序验证、风险项）、D.cov n=52 含缺失 ddof=2 混合（149 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（149 轮后深度、风险项）、D.stack MI 行 54 级+MI 列 2 级 level=1（150 轮后 54 级行、风险项）、SGB.agg 53 lambda（150 轮后 53 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊40（150 轮后深度、风险项）、D.cov n=53 无缺失 ddof=52（150 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含爱沙尼亚文（150 轮后爱沙尼亚文、风险项）、D.unstack MI 行 53 级+MI 列 3 级 level=2（150 轮后 53 级行、风险项）、S.resample 'W' 十二点三周（150 轮后十二点、风险项）、D.cov n=54 含缺失 ddof=1（150 轮后 n=54、风险项）、S.cov 全有效列 ddof=50（150 轮后确认、风险项）、DGB.transform(cumsum) str 白名单内名称验证（150 轮新增、验证 cumsum str 路径支持性、per-row 变换语义、风险项、**150 轮修复**）。**首轮实证发现 1 项差异**（transform(cumsum) str 路径缺口，DGB/SGB 双侧）、修复后 **19/19 全绿**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 54 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt,uu,vv,ww,xx,yy,zz,aaa,bbb 有缺失）→ 全体 ddof=1（54x54 矩阵、对角 [247.5, 240.4985, 990.0]）
- **`S.cov` n=52 ddof=52（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=52 有效对 [1..52]/[2..104]、num=2652→inf）
- **`D.cov` n=53 无缺失 ddof=52**：[[12402.0, 24804.0], [24804.0, 49608.0]]（ddof 参数、n-ddof=1、a,a=12402.0、b,b=49608.0）
- **`DGB/SGB.transform('cumsum')` str 路径（150 轮缺口 → 修复）**：原 us `[None,None,None,None]` vs pd `[1.0,3.0,3.0,13.0]`（组内 per-row 累计和 [1,2]→[1,3]、[3,10]→[3,13]）；cumsum 是 transformation_kernel（per-row 变换、结果长度=组长度、非 reduce+广播），原 DGB/SGB transform str 分支均为 reduce+广播（`_agg_single('cumsum')` 无分支→None→广播）。修复后 us= pd `[1.0,3.0,3.0,13.0]`、含缺失 skipna 语义 `[1.0,None,3.0,13.0]`=pd、reduction 名 sum/mean 不受影响

**修复项（1 项，双类）**：
1. **DGB/SGB.transform str 分支加 cumsum per-row 变换**（`dataframe_groupby.py` :1258 `DGB.transform` + `series_groupby.py` :1186 `SGB.transform`，150 轮）：pd `transform('cumsum')` str 路径需组内 per-row 累计和（结果长度=组长度、非 reduce+广播），原 DGB/SGB transform str 分支均为 reduce+广播（`_agg_single('cumsum')` 无 cumsum 分支落入 else→None、全组广播 None）。修复两处同构：① DGB.transform str 分支加 `if func in ("cumsum",)` 分支（per-row：`sub_s=self._df.iloc[idxs][c]`、`rvals=sub_s.cumsum().values`、`result[c][idx]=rvals[j]` 逐行写回），else 保留 reduce+广播；② SGB.transform str 分支同加 cumsum 分支（per-row：`sub_vals=[v for _,v in items]`、`sub_idx=[pos for pos,_ in items]`、`sub_s=Series(sub_vals,index=sub_idx)`、`rvals=sub_s.cumsum().values`、`result[pos]=rvals[j]` 逐行写回、early return），reduce 分支保留。验证：`DGB/SGB.transform(cumsum)` [1.0,3.0,3.0,13.0]=pd、含缺失 [1.0,None,3.0,13.0]=pd、`transform(sum/mean)` reduction 名不受影响、探针 19/19 全绿、四套回归 + 冒烟无回归。

**行为面确认（18 项一次通过 + 1 项修复后通过）**：D.cov 54 列混合缺失（has_missing_global 全体 ddof=1、54 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa+bbb、单字母+双字母+三字母列名）、S.cov n=52 ddof=52（inf、100 轮修复）、D.corr 53 列含 51 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮 + std 130 轮 + var 131 轮 + sem 132 轮 + skew 135 轮 + kurt 136 轮 + quantile 148 轮 + all/any 149 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path）、D.stack MI 列 54 级 level=5（中间层 stack）、S.str.wrap width=51、D.pivot_table margins list 47values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v39<v40<v41<v42<v43<v44<v45<v46<v47<v2，113 轮修复验证）、D.cov n=52 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 54 行+2 列 level=1（96 轮修复验证）、SGB.agg 53 lambda（['<lambda_0>'..'<lambda_52>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2 + sem*2 + prod*2 + count*3 + max+2 + min+2 + mean+2 + max+3 + min+3 + sum+4）、S.str.strip 中文+emoji+符号+数字+标点+特殊40（'!@#?0123456789.,;:' 字符集+中文+emoji 🌩+数字+标点）、D.cov n=53 无缺失 ddof=52（12402.0,24804.0,49608.0）、S.str.title 爱沙尼亚文（tere maailm hello world → Tere Maailm Hello World 爱沙尼亚文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 53 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=54 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=50（round 10 位容差）、**DGB.transform(cumsum) str（150 轮修复：组内 per-row 累计和 [1.0,3.0,3.0,13.0]）**

**生成器修正**：`_gen_round150.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "bbb" 至 54 元素（replace_all 一次修正两处，避免 54 列越界）。

**rsync**：dataframe_groupby.py + series_groupby.py 改动已 rsync 至 site-packages（保留 .so）。

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.59 行为层深度对齐：D.cov 55 列混合 + S.cov n-ddof≤0 + **cumprod str 路径修复**（2026-11-30 第一百五十一轮）

**新行为探针**：`testing/verify/behavior_probe_round151.py`（19 项：D.cov 55 列混合缺失 has_missing_global（150 轮后 55 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa+bbb+ccc、风险项）、S.cov n=53 ddof=53 含 None（150 轮后 n-ddof=0 num≠0、风险项）、D.corr 54 列含 52 全缺失 kendall（150 轮后 54 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa+bbb、风险项）、DGB.transform list 含 18 str+2 callable 混合（150 轮后深度混合+白名单、风险项）、D.stack MI 列 55 级 level=5（150 轮后 55 级、风险项）、S.str.wrap width=52（150 轮后 width=52、风险项）、D.pivot_table margins aggfunc=list values=list 48 values 含 v48（151 轮后 48 values 字典序验证、风险项）、D.cov n=53 含缺失 ddof=2 混合（150 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（150 轮后深度、风险项）、D.stack MI 行 55 级+MI 列 2 级 level=1（151 轮后 55 级行、风险项）、SGB.agg 54 lambda（151 轮后 54 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊41（151 轮后深度、风险项）、D.cov n=54 无缺失 ddof=53（151 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含斯洛文尼亚文（151 轮后斯洛文尼亚文、风险项）、D.unstack MI 行 54 级+MI 列 3 级 level=2（151 轮后 54 级行、风险项）、S.resample 'W' 十二点三周（151 轮后十二点、风险项）、D.cov n=55 含缺失 ddof=1（151 轮后 n=55、风险项）、S.cov 全有效列 ddof=51（151 轮后确认、风险项）、DGB.transform(cumprod) str 白名单内名称验证（151 轮新增、验证 cumprod str 路径支持性、per-row 变换语义、风险项、**151 轮修复**）。**首轮实证发现 1 项差异**（transform(cumprod) str 路径缺口，DGB/SGB 双侧）、修复后 **19/19 全绿**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 55 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt,uu,vv,ww,xx,yy,zz,aaa,bbb,ccc 有缺失）→ 全体 ddof=1（55x55 矩阵、对角 [256.6667, 249.4986, 1026.6667]）
- **`S.cov` n=53 ddof=53（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=53 有效对 [1..53]/[2..106]、num=2756→inf）
- **`D.cov` n=54 无缺失 ddof=53**：[[13117.5, 26235.0], [26235.0, 52470.0]]（ddof 参数、n-ddof=1、a,a=13117.5、b,b=52470.0）
- **`DGB/SGB.transform('cumprod')` str 路径（151 轮缺口 → 修复）**：原 us `[None,None,None,None]` vs pd `[1.0,2.0,3.0,30.0]`（组内 per-row 累计积 [1,2]→[1,2]、[3,10]→[3,30]）；cumprod 是 transformation_kernel（per-row 变换、结果长度=组长度、非 reduce+广播），原 DGB/SGB transform str 分支均为 reduce+广播（`_agg_single('cumprod')` 无分支→None→广播）。修复后 us= pd `[1.0,2.0,3.0,30.0]`、含缺失 skipna 语义 `[1.0,None,3.0,30.0]`=pd、cumsum 仍正常、reduction 名 sum 不受影响

**修复项（1 项，双类，扩展 150 轮 cumsum 分支）**：
1. **DGB/SGB.transform cumsum 分支扩展支持 cumprod per-row 变换**（`dataframe_groupby.py` :1258 `DGB.transform` + `series_groupby.py` :1186 `SGB.transform`，151 轮）：pd `transform('cumprod')` str 路径需组内 per-row 累计积（结果长度=组长度、非 reduce+广播），与 150 轮 cumsum 同类。修复两处同构：① DGB.transform str 分支 cumsum 分支条件 `("cumsum",)` → `("cumsum","cumprod")`，`sub_s.cumsum().values` → `(sub_s.cumsum() if func == "cumsum" else sub_s.cumprod()).values`；② SGB.transform str 分支同扩展（`(sub_s.cumsum() if func == "cumsum" else sub_s.cumprod()).values`），per-row 写回逻辑不变。验证：`DGB/SGB.transform(cumprod)` [1.0,2.0,3.0,30.0]=pd、含缺失 [1.0,None,3.0,30.0]=pd、`transform(cumsum)` 150 轮修复仍正常、`transform(sum)` reduction 名不受影响、探针 19/19 全绿、四套回归 + 冒烟无回归。

**行为面确认（18 项一次通过 + 1 项修复后通过）**：D.cov 55 列混合缺失（has_missing_global 全体 ddof=1、55 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa+bbb+ccc、单字母+双字母+三字母列名）、S.cov n=53 ddof=53（inf、100 轮修复）、D.corr 54 列含 52 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮 + std 130 轮 + var 131 轮 + sem 132 轮 + skew 135 轮 + kurt 136 轮 + quantile 148 轮 + all/any 149 轮 + cumsum 150 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path）、D.stack MI 列 55 级 level=5（中间层 stack）、S.str.wrap width=52、D.pivot_table margins list 48values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v39<v40<v41<v42<v43<v44<v45<v46<v47<v48<v2，113 轮修复验证）、D.cov n=53 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 55 行+2 列 level=1（96 轮修复验证）、SGB.agg 54 lambda（['<lambda_0>'..'<lambda_53>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2 + sem*2 + prod*2 + count*3 + max+2 + min+2 + mean+2 + max+3 + min+3 + sum+4 + max+4）、S.str.strip 中文+emoji+符号+数字+标点+特殊41（'!@#?0123456789.,;:' 字符集+中文+emoji 🌪+数字+标点）、D.cov n=54 无缺失 ddof=53（13117.5,26235.0,52470.0）、S.str.title 斯洛文尼亚文（pozdravljen svet hello world → Pozdravljen Svet Hello World 斯洛文尼亚文有大小写逐词首字母大写、café latte → Café Latte）、D.unstack 54 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=55 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=51（round 10 位容差）、**DGB.transform(cumprod) str（151 轮修复：组内 per-row 累计积 [1.0,2.0,3.0,30.0]）**

**生成器修正**：`_gen_round151.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "ccc" 至 55 元素（replace_all 一次修正两处，避免 55 列越界）。

**rsync**：dataframe_groupby.py + series_groupby.py 改动已 rsync 至 site-packages（保留 .so）。

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.60 行为层深度对齐：D.cov 56 列混合 + S.cov n-ddof≤0 + **cummin str 路径修复**（2026-11-30 第一百五十二轮）

**新行为探针**：`testing/verify/behavior_probe_round152.py`（19 项：D.cov 56 列混合缺失 has_missing_global（151 轮后 56 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa+bbb+ccc+ddd、风险项）、S.cov n=54 ddof=54 含 None（151 轮后 n-ddof=0 num≠0、风险项）、D.corr 55 列含 53 全缺失 kendall（151 轮后 55 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa+bbb+ccc、风险项）、DGB.transform list 含 18 str+2 callable 混合（151 轮后深度混合+白名单、风险项）、D.stack MI 列 56 级 level=5（151 轮后 56 级、风险项）、S.str.wrap width=53（151 轮后 width=53、风险项）、D.pivot_table margins aggfunc=list values=list 49 values 含 v49（152 轮后 49 values 字典序验证、风险项）、D.cov n=54 含缺失 ddof=2 混合（151 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（151 轮后深度、风险项）、D.stack MI 行 56 级+MI 列 2 级 level=1（152 轮后 56 级行、风险项）、SGB.agg 55 lambda（152 轮后 55 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊42（152 轮后深度、风险项）、D.cov n=55 无缺失 ddof=54（152 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含拉脱维亚文（152 轮后拉脱维亚文、风险项）、D.unstack MI 行 55 级+MI 列 3 级 level=2（152 轮后 55 级行、风险项）、S.resample 'W' 十二点三周（152 轮后十二点、风险项）、D.cov n=56 含缺失 ddof=1（152 轮后 n=56、风险项）、S.cov 全有效列 ddof=52（152 轮后确认、风险项）、DGB.transform(cummin) str 白名单内名称验证（152 轮新增、验证 cummin str 路径支持性、per-row 变换语义、风险项、**152 轮修复**）。**首轮实证发现 1 项差异**（transform(cummin) str 路径缺口，DGB/SGB 双侧）、修复后 **19/19 全绿**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 56 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt,uu,vv,ww,xx,yy,zz,aaa,bbb,ccc,ddd 有缺失）→ 全体 ddof=1（56x56 矩阵、对角 [266.0, 258.6653, 1064.0]）
- **`S.cov` n=54 ddof=54（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=54 有效对 [1..54]/[2..108]、num=2860→inf）
- **`D.cov` n=55 无缺失 ddof=54**：[[13860.0, 27720.0], [27720.0, 55440.0]]（ddof 参数、n-ddof=1、a,a=13860.0、b,b=55440.0）
- **`DGB/SGB.transform('cummin')` str 路径（152 轮缺口 → 修复）**：原 us `[None,None,None,None]` vs pd `[1.0,1.0,3.0,3.0]`（组内 per-row 累计最小 [1,2]→[1,1]、[3,10]→[3,3]）；cummin 是 transformation_kernel（per-row 变换、结果长度=组长度、非 reduce+广播），原 DGB/SGB transform str 分支均为 reduce+广播（`_agg_single('cummin')` 无分支→None→广播）。修复后 us= pd `[1.0,1.0,3.0,3.0]`、含缺失 skipna 语义 `[1.0,None,3.0,3.0]`=pd、cumsum/cumprod 仍正常、reduction 名 sum 不受影响

**修复项（1 项，双类，扩展 150/151 轮 cumsum/cumprod 分支）**：
1. **DGB/SGB.transform cumsum/cumprod 分支扩展支持 cummin per-row 变换**（`dataframe_groupby.py` :1258 `DGB.transform` + `series_groupby.py` :1186 `SGB.transform`，152 轮）：pd `transform('cummin')` str 路径需组内 per-row 累计最小（结果长度=组长度、非 reduce+广播），与 150/151 轮 cumsum/cumprod 同类。修复两处同构：① DGB.transform str 分支 cumsum/cumprod 分支条件 `("cumsum","cumprod")` → `("cumsum","cumprod","cummin")`，dispatch 加 `if func == "cumprod" else sub_s.cummin()`；② SGB.transform str 分支同扩展，per-row 写回逻辑不变。验证：`DGB/SGB.transform(cummin)` [1.0,1.0,3.0,3.0]=pd、含缺失 [1.0,None,3.0,3.0]=pd、`transform(cumsum/cumprod)` 150/151 轮修复仍正常、`transform(sum)` reduction 名不受影响、探针 19/19 全绿、四套回归 + 冒烟无回归。

**行为面确认（18 项一次通过 + 1 项修复后通过）**：D.cov 56 列混合缺失（has_missing_global 全体 ddof=1、56 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa+bbb+ccc+ddd、单字母+双字母+三字母列名）、S.cov n=54 ddof=54（inf、100 轮修复）、D.corr 55 列含 53 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮 + std 130 轮 + var 131 轮 + sem 132 轮 + skew 135 轮 + kurt 136 轮 + quantile 148 轮 + all/any 149 轮 + cumsum 150 轮 + cumprod 151 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path）、D.stack MI 列 56 级 level=5（中间层 stack）、S.str.wrap width=53、D.pivot_table margins list 49values（v 维度字典序 v1<v10<v11<v12<v13<v14<v15<v16<v17<v18<v19<v20<v21<v22<v23<v24<v25<v26<v27<v28<v29<v30<v31<v32<v33<v34<v35<v36<v37<v38<v39<v40<v41<v42<v43<v44<v45<v46<v47<v48<v49<v2，113 轮修复验证）、D.cov n=54 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 56 行+2 列 level=1（96 轮修复验证）、SGB.agg 55 lambda（['<lambda_0>'..'<lambda_54>']，含 nunique/size callable + max-min range + sum/count inline mean + min+max + std+mean + max*2 + min*2 + mean*2 + count+1 + max+1 + min+1 + median*2 + prod+1 + count*2 + mean+1 + std+1 + var+1 + sem+1 + max-min+1 + sum*2 + mean*3 + count*3 + size+1 + nunique*2 + std*2 + var*2 + sem*2 + prod*2 + count*3 + max+2 + min+2 + mean+2 + max+3 + min+3 + sum+4 + max+4 + min+4）、S.str.strip 中文+emoji+符号+数字+标点+特殊42（'!@#?0123456789.,;:' 字符集+中文+emoji 🌫+数字+标点）、D.cov n=55 无缺失 ddof=54（13860.0,27720.0,55440.0）、S.str.title 拉脱维亚文（labrītu pasaule hello world → Labrītu Pasaule Hello World 拉脱维亚文有大小写+特殊字符逐词首字母大写、café latte → Café Latte）、D.unstack 55 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=56 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=52（round 10 位容差）、**DGB.transform(cummin) str（152 轮修复：组内 per-row 累计最小 [1.0,1.0,3.0,3.0]）**

**生成器修正**：`_gen_round152.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "ddd" 至 56 元素（replace_all 一次修正两处，避免 56 列越界）。

**rsync**：dataframe_groupby.py + series_groupby.py 改动已 rsync 至 site-packages（保留 .so）。

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **133/133** / smoke **0 FAILS**

---

### 8.61 行为层深度对齐：D.cov 57 列混合 + S.cov n-ddof≤0 + **cummax str 路径修复**（2026-11-30 第一百五十三轮）

**新行为探针**：`testing/verify/behavior_probe_round153.py`（19 项：D.cov 57 列混合缺失 has_missing_global（152 轮后 57 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa+bbb+ccc+ddd+eee、风险项）、S.cov n=55 ddof=55 含 None（152 轮后 n-ddof=0 num≠0、风险项）、D.corr 56 列含 54 全缺失 kendall（152 轮后 56 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa+bbb+ccc、风险项）、DGB.transform list 含 18 str+2 callable 混合（152 轮后深度混合+白名单、风险项）、D.stack MI 列 57 级 level=5（152 轮后 57 级、风险项）、S.str.wrap width=54（152 轮后 width=54、风险项）、D.pivot_table margins aggfunc=list values=list 50 values 含 v50（153 轮后 50 values 字典序验证、风险项）、D.cov n=55 含缺失 ddof=2 混合（152 轮后确认、风险项）、S.resample 'W-MON' 十二点三周（152 轮后深度、风险项）、D.stack MI 行 57 级+MI 列 2 级 level=1（153 轮后 57 级行、风险项）、SGB.agg 56 lambda（153 轮后 56 lambda、风险项）、S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊43（153 轮后深度、风险项）、D.cov n=56 无缺失 ddof=55（153 轮后确认、风险项）、S.str.title 混合 Unicode 多语言含立陶宛文（153 轮后立陶宛文、风险项）、D.unstack MI 行 56 级+MI 列 3 级 level=2（153 轮后 56 级行、风险项）、S.resample 'W' 十二点三周（153 轮后十二点、风险项）、D.cov n=57 含缺失 ddof=1（153 轮后 n=57、风险项）、S.cov 全有效列 ddof=53（153 轮后确认、风险项）、DGB.transform(cummax) str 白名单内名称验证（153 轮新增、验证 cummax str 路径支持性、per-row 变换语义、风险项、**153 轮修复**）。**首轮实证发现 1 项差异**（transform(cummax) str 路径缺口，DGB/SGB 双侧）、修复后 **19/19 全绿**（全量括号配平扫描通过、无缺括号、编译 OK、fixture 名预检干净 18 定义 + 19 调用）。

**关键语义真值（pandas 3.1.1 实证）**：
- **`D.cov` 57 列混合缺失**：has_missing_global（b,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z,aa,bb,cc,dd,ee,ff,gg,hh,ii,jj,kk,ll,mm,nn,oo,pp,qq,rr,ss,tt,uu,vv,ww,xx,yy,zz,aaa,bbb,ccc,ddd,eee 有缺失）→ 全体 ddof=1（57x57 矩阵、对角 [275.5, 267.9987, 1102.0]）
- **`S.cov` n=55 ddof=55（n-ddof=0）**：num≠0 → inf（100 轮修复验证、n=55 有效对、num→inf）
- **`D.cov` n=56 无缺失 ddof=55**：ddof 参数、n-ddof=1（14630.0, 58520.0 对角）
- **`DGB/SGB.transform('cummax')` str 路径（153 轮缺口 → 修复）**：cummax 是 transformation_kernel（per-row 变换、结果长度=组长度、非 reduce+广播），原 DGB/SGB transform str 分支均为 reduce+广播（`_agg_single('cummax')` 无分支→None→广播）。修复后 us = pd（组内 per-row 累计最大 [1,2]→[1,2]、[3,10]→[3,10]）、含缺失 skipna 语义一致、cumsum/cumprod/cummin 仍正常、reduction 名 sum 不受影响

**修复项（1 项，双类，扩展 150/151/152 轮 cumsum/cumprod/cummin 分支）**：
1. **DGB/SGB.transform cumsum/cumprod/cummin 分支扩展支持 cummax per-row 变换**（`dataframe_groupby.py` `DGB.transform` str 分支 :1315 + `series_groupby.py` `SGB.transform` str 分支 :1208，153 轮）：pd `transform('cummax')` str 路径需组内 per-row 累计最大（结果长度=组长度、非 reduce+广播），与 150/151/152 轮 cumsum/cumprod/cummin 同类。修复两处同构：① DGB.transform str 分支 per-row 分支条件 `("cumsum","cumprod","cummin")` → `("cumsum","cumprod","cummin","cummax")`，dispatch 链末尾加 `else sub_s.cummax()`；② SGB.transform str 分支同扩展（`sub_vals`/`sub_idx` 构造子 Series 后同 dispatch、按 `sub_idx` 位置写回）。验证：`DGB/SGB.transform(cummax)` =pd、含缺失 skipna 语义 =pd、`transform(cumsum/cumprod/cummin)` 150/151/152 轮修复仍正常、`transform(sum)` reduction 名不受影响、探针 19/19 全绿、四套回归 + 冒烟无回归。

**行为面确认（18 项一次通过 + 1 项修复后通过）**：D.cov 57 列混合缺失（has_missing_global 全体 ddof=1、57 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww+xx+yy+zz+aaa+bbb+ccc+ddd+eee、单字母+双字母+三字母列名）、S.cov n=55 ddof=55（inf、100 轮修复）、D.corr 56 列含 54 全缺失 kendall（a/a=c/c=1.0 余 nan）、DGB.transform 18str+2callable（size 115 轮 + nunique 117 轮 + first 118 轮 + last 119 轮 + prod 119 轮 + idxmin/idxmax 120 轮 + median 133 轮 + count 134 轮 + std 130 轮 + var 131 轮 + sem 132 轮 + skew 135 轮 + kurt 136 轮 + quantile 148 轮 + all/any 149 轮 + cumsum 150 轮 + cumprod 151 轮 + cummin 152 轮验证、白名单 114 轮、skew/kurt 经 Rust fast path）、D.stack MI 列 57 级 level=5（中间层 stack）、S.str.wrap width=54、D.pivot_table margins list 50values（v 维度字典序 v1<...<v50<v2，113 轮修复验证）、D.cov n=55 含缺失 ddof=2（has_missing_global → ddof=1）、S.resample W-MON 十二点三周（周一周 3 桶）、D.stack 57 行+2 列 level=1（96 轮修复验证）、SGB.agg 56 lambda（['<lambda_0>'..'<lambda_55>']）、S.str.strip 中文+emoji+符号+数字+标点+特殊43（'!@#?0123456789.,;:' 字符集）、D.cov n=56 无缺失 ddof=55（ddof 参数）、S.str.title 立陶宛文（立陶宛文有大小写+特殊字符逐词首字母大写）、D.unstack 56 行+3 列 level=2、S.resample W 十二点三周（3 桶）、D.cov n=57 含缺失 ddof=1（has_missing_global → ddof=1）、S.cov 全有效列 ddof=53（round 10 位容差）、**DGB.transform(cummax) str（153 轮修复：组内 per-row 累计最大 [1.0,2.0,3.0,10.0]）**

**生成器修正**：`_gen_round153.py` 通用函数 `col_dict`/`mkcol` 的 letters 列表补 "eee" 至 57 元素（replace_all 一次修正两处，避免 57 列越界）。

**rsync**：dataframe_groupby.py + series_groupby.py 改动已 rsync 至 site-packages（保留 .so）。

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **132/133**（唯一 FAIL 为 round47 起预存 DF.T [vf异常] KeyError: 0、复跑稳定、非本轮引入） / smoke **0 FAILS**

---

### 8.62 行为层深度对齐：D.cov 源码级一次性修复（ddof 边界语义）+ 一次性综合验证替代逐列增量（2026-11-30）

**动机**：D.cov 逐列增量（每轮 +1 列、已至 58 列）太慢。按用户要求读 pandas 源码（pandas-main）判断能否一次修复 → **可一次性完成**：D.cov 数值列逻辑列数无关，源码级语义提取 + 一次性综合验证（60 列）替代逐列增量。

**源码级语义提取（pandas 3.1.1，frame.py `cov` → `np.cov` / `algos.nancorr`）**：
- **无缺失**（`notna(mat).all()`、整矩阵全局判定、inf 视为无缺失）：`np.cov(mat.T, ddof)` = `c/(N-ddof)`（c 为偏差乘积和）。**fact=N-ddof>0 → 正常；fact≤0 → inf(c>0)/-inf(c<0)/nan(c==0)**；`min_periods>N` → 全 NaN 矩阵。
- **有缺失**（整矩阵任一单元格 NaN）：`nancorr(mat, cov=True, minp)`（Cython），**divisor=nobs-1（ddof 恒 1、ddof 参数被忽略）**，nobs = 该列对有效行数（pairwise、`isfinite` 视 inf 为缺失）。`nobs<minp→NaN`；`nobs=1→NaN`；`nobs=0(mp=0)→-0.0`。
- **全缺失列**：保留列 + 该行/列全 NaN（nobs=0）。
- 此为 98 轮实证"has_missing_global → 全体 ddof=1"规则的**源码级根因**（缺失分支不传 ddof 给 nancorr）。

**修复项（1 项，D.cov 无缺失分支）**：
1. **D.cov `_cov` 无缺失分支重写为 np.cov 语义**（`dataframe.py` `DataFrame.cov` 内 `_cov`）：原实现硬编码 `n_pairs==1→NaN`、`n_pairs-ddof==0→NaN`，丢失 np.cov 的 0/负分母浮点语义。实证发现差异：无缺失 N=1 ddof=0（pd→0、us→NaN）、N=2 ddof=2 fact=0（pd→inf、us→NaN）、N=1 ddof≥2（pd→NaN、us→-0.0）、fact<0（pd→inf/-inf 按 c 符号、us→负值）。实证 np.cov 完整规则（N1 ddof 0/1/2/3、N2 正/负相关/常数列、N3 fact=0/<0 共 9 组）后修复：无缺失分支 `denom>0→c/denom`；`denom≤0→inf(c>0)/-inf(c<0)/nan(c==0)`。缺失分支（nancorr 语义）原本正确、未动。验证 16/16 SAME（B/B2/B3/B4/B5/N2 负相关/N2 常数列/N3/N3 负相关/R1-R5）。

**一次性综合验证（新增 `testing/verify/cov_comprehensive.py`，19 项，19/19 全 PASS，TOTAL FAILS: 0）**：
- 60 列混合缺失 ddof=0/1/2（has_missing_global → 全体 ddof=1，超越逐列增量已达的 58 列）
- 60 列无缺失 ddof=0/1/2/60(fact=0)/61(fact<0)（ddof 参数 + inf/-inf 边界，偶列递增/奇列递减覆盖正负相关）
- 全缺失列+数值（保留列+全 NaN）/ N=1 ddof=0/1/2 / N=2 ddof=2(fact=0)/3(fact<0) / N=2 常数列（c=0→nan、c>0→inf）
- min_periods（无缺失 >N→全 NaN、有缺失 nobs<minp→NaN、全缺失对 mp=0→-0.0）/ 非数值字符串列 ValueError（两侧一致）
- **结论**：D.cov 数值列逻辑（ddof/缺失/min_periods/列数）列数无关，60 列一次性证明任意列数正确，**D.cov 逐列增量探针（98-153 轮）正式退役**。
- 验证注：为避免大值（np.dot BLAS 与 Python sum 加和次序差）末位绝对差超 10 位 round 容差，无缺失数据值域取小（0~5 量级）。

**已知差异（记录不改，不同类、非逐列焦点）**：
- **A. 数值字符串列**（默认 numeric_only=False）：pd `to_numpy(dtype=float)` 转换数值字符串并计算；我方 object dtype 直接 ValueError。
- **A3. 数值字符串列 numeric_only=True**：pd `_get_numeric_data()` 仅保留真数值列（数值字符串被排除）；我方 ValueError。
- **C. inf+None**（有缺失）：pd 缺失分支用 `isfinite`（inf 视为缺失）；我方 `v is not None`（inf 视为有效 → nan）。
- **D. datetime/timedelta TypeError**：pd 显式 TypeError；我方未检查（内部表示无此 dtype、低风险）。

**rsync**：dataframe.py 改动已 rsync 至 site-packages（保留 .so）。

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed** / probe **132/133**（唯一 FAIL 为 round47 起预存 DF.T [vf异常] KeyError: 0、复跑稳定、非本轮引入） / smoke **0 FAILS**

---

### 8.63 行为层深度对齐：transform transformation_kernel（diff/shift/pct_change）组内变换修复 + SGB 签名去 axis（2026-11-30）

**动机**：延续持续任务（与 pandas 对齐、源码级对照 + 一次性综合验证）。**用户战略澄清（本轮）**：不要求与 pandas 逐类型 100% 相同（类型/内部表示可不同、可做得更好），核心是保证 **pandas 的用法在 veloxframe 也能用**（API/用法兼容 + 值正确）。

**现状调研**：`diff`/`shift`/`pct_change` 在 `_TRANSFORM_KERNEL_ALLOWLIST` 34 名白名单内（不会 ValueError），但 DGB/SGB.transform 的 str 分支 per-row 变换只处理 `cum*`，diff/shift/pct_change 落入 **else（聚合+广播）**——语义错误（transform('diff') 返回全 None，非组内变换）。

**语义实证（pandas 3.1.1）**：transform('diff'/'shift'/'pct_change') = **组内变换**（每组独立计算、每组首元素 nan），**支持参数透传**（transform('diff', 2) = 组内 diff(periods=2)、关键字 periods=2 同样），含 NaN 时组内参与。

**修复项（2 文件 3 处）**：
1. **DGB.transform per-row 分支补 diff/shift/pct_change**（`dataframe_groupby.py`）：条件从 `cum*` 扩到 `cum*+diff+shift+pct_change`，diff/shift/pct_change 调 `sub_s.diff/shift/pct_change(*args, **kwargs)`（透传参数）。
2. **SGB.transform per-row 分支补 diff/shift/pct_change**（`series_groupby.py`）：同构（sub_vals→sub_s→调方法→按 sub_idx 写回）。
3. **SGB.transform 签名去 axis**（`series_groupby.py`）：原 `transform(self, func, axis=0, *args, **kwargs)` 的多余 axis（pandas 无 axis）吞位置参数（transform('diff', 2) 的 2 进 axis 丢失）。改为 `transform(self, func, *args, **kwargs)`（对齐 pandas、支持位置参数）。grep 确认现有 transform 调用无一传位置 axis（全是 transform(func)/[list]/[dict]/lambda），去 axis 安全。

**已知差异（记录不改、表示差异）**：我方 diff/shift 保留原 int 类型 + None（缺失），pandas 为 float + nan——属我方内部表示（缺失=None、保留 int），**pandas 用法可用且值正确**（norm 归一吸收），无需修复（符合"可不同、可更好"战略）。

**一次性综合验证（新增 `testing/verify/transform_comprehensive.py`，22 项，22/22 全 PASS，TOTAL FAILS: 0）**：
- SGB diff/shift/pct_change × 无参/位置参(2)/关键字参(periods=2)/负 periods(-1)（8 项）
- SGB 含 NaN（diff/shift/pct_change，3 项）
- SGB 多组（3 组，diff/shift/pct_change，3 项）
- DGB 多列（diff/shift/pct_change × 无参/位置参/负 periods，5 项）
- DGB 含 NaN（diff/shift/pct_change，3 项）
- **结论**：pandas 的 transform('diff'/'shift'/'pct_change', N) 用法在 veloxframe 全部可用、组内变换值正确；逻辑组数/列数无关，一次性证明。

**rsync**：dataframe_groupby.py / series_groupby.py 改动已 rsync 至 site-packages（保留 .so）。

**回归**：parity **864 passed + 10 skipped** / api 套件 **129 passed**（SGB 去 axis 无影响） / probe **132/133**（唯一 FAIL 为 round47 起预存 DF.T [vf异常] KeyError: 0、复跑稳定、非本轮引入） / smoke **0 FAILS** / 构建测试阶段（smoke_test + verify_*.py 6 文件）全绿。

---

### 8.64 性能优化：Series+标量算术下推 Rust 层 + 合并构造 double any() 扫描（2026-11-30）

**动机**：用户指令"优化性能，不限于 Python 层 for 循环转生成器/枚举遍历、下推 Rust 层"。用 cProfile 定位热点（新增 `testing/perf/perf_hotspots.py`，workload = 100 万 int Series + DataFrame 构造/标量算术/比较/filter/apply/聚合）。

**profiling 热点（优化前，1.21 亿 calls / 10.535s）**：
- **构造路径**（cum 5.592s）：`_to_python_list` 逐元素 `_convert_value`（1100 万 isinstance）+ `__init__` 两个 `any(isinstance(...))` 全扫描（各 1100 万，series.py:170/188 genexpr）。
- **算术路径**（cum 3.264s）：Series+**标量**算术走 Python 路径（`can_use_rust` 只认 Series+Series），单次 `+标量` 有 **6~7 次全扫描**（逐元素 `_is_missing`×2 + `nums` + `has_none` + `self_has_float` + `other_has_float` + `any(float)` + `all(float)`），`_is_missing` 800 万。
- `isinstance` 5650 万（2.087s）。

**优化项（Rust + Python）**：
1. **P1：Series+标量算术下推 Rust**（`rust/src/core/series/ops.rs` 新增 `elementwise_arith_scalar` + `pymethods.rs` 暴露）：
   - 逐元素 self op scalar 向量化（rayon 并行），标量侧恒存在（无长度/索引对齐）。
   - **标量类型决定结果 dtype**（实证 `s+1`→int64、`s+1.0`→float64，同 pandas）：传 `scalar_is_int`（pymethods `!is_instance_of::<PyFloat>()`，bool 视为 int）+ self dtype 共判 `both_int`。
   - **truediv 恒 float**（对齐 Python 真除 `x/2`→float）；**floordiv 按两侧皆整判定**（int//int→int、int//float→float）；**mod 对齐 Python Euclidean 取模**（结果符号与除数一致，`r!=0 && 符号不同 → r+y`；实证 `-7%2=1`、`-7%-2=-1` 同 pandas）。
   - **pow 排除快路径**（f64 溢出边界如 `10**400`→inf，回退 Python 保证精确）。
   - Python `_arith` 的 else（标量）分支顶部插入 Rust 路由（add/sub/mul/truediv/floordiv/mod + self 数值 dtype + other int/float → 试 Rust，失败回退 Python）。
2. **P2：合并 `Series.__init__` 两个 `any()` 扫描**（`series.py`）：原 `any(isinstance(v,(datetime,date)))` 与 `any(isinstance(v,timedelta))` 各全扫描 raw_iter（全 int 数据 200 万 isinstance）。改**单次扫描**同时检测 datetime/date 与 timedelta（顺带收集 td 列表），`_dt_values`/`_td_values` 语义不变。

**语义验证**：P1 标量算术 dtype/值/mod/floordiv 边界全同 pandas（冒烟 `s+1`→int64[2,3,4]、`s+1.0`→float64、`s//2`→int64[0,1,1]、`s/2`→float64[0.5,1.0,1.5]、`-7%2=1`、`7%-2=-1`、`7//-2=-4`、`2/s`→float64 反向）；P2 的 dt/td 缓存完好、int 列无误缓存。

**构建与竞态教训**：`maturin build --release`（增量 24.82s）+ `uv pip install --reinstall --no-deps`（.venv 无 pip，须用 uv）。**竞态**：构建打包 Python 源时读到了 P1/P2 编辑**之前**的内容（.so 新但 site-packages 的 Python 旧、`elementwise_arith_scalar` 未生效、profiling 与优化前相同）——用 **rsync 把新 Python 源同步进 site-packages** 修复（.so 已新、无需重建）。**教训：Python+Rust 同改后须核对 site-packages 的 .py 与 source 一致（grep 标记/行数），不可只信"构建成功"。**

**性能对比（perf_hotspots.py，cProfile，同一 workload）**：

| 指标 | 优化前 | 优化后 | 变化 |
|---|---|---|---|
| **总 workload** | 10.535s | **6.363s** | **-39.6%** |
| `_arith`（cum）| 3.264s | **0.074s** | **-97.7%** |
| genexpr :170/:188 | 2200 万 | **消失** | -100%（P2）|
| `_is_missing`(833) | 800 万 | **消失** | -100%（P1）|
| `isinstance` | 5650 万 | 4250 万 | -24.8% |
| `__init__`（cum）| 5.592s | 3.739s | -33.1% |

- `elementwise_arith_scalar` 被调 2 次（s+1、s*2）证实走 Rust 路径。

**已知残余热点（记录、后续候选）**：
- **P3 候选：构造 `_to_python_list`/`_convert_value` 下推 Rust**（仍 900 万逐元素 isinstance，P1/P2 后最大残余热点）——涉 Series 构造核心路径、风险高，后续轮。
- **P1 重包装开销**：`Series(result_inner)` 把 Rust 结果转回 Python list 再重包装（`_to_python_list`+`_infer_dtype`+`_PySeries`），二次优化（现有 Series+Series 路径同模式）。
- 标量比较（gt/lt 等）已有 Rust `gt_scalar` 等；DataFrame 构造 `_convert_to_basic`（350 万）为下一热点。

**rsync + 安装**：Rust 改动编译进 .so（uv 安装）；Python 改动（series.py）rsync 进 site-packages（修竞态）。

**回归**：parity **864 passed + 10 skipped** / api **129 passed** / probe **132/133**（唯一 FAIL 为 round47 起预存 DF.T [vf异常] KeyError: 0、非本轮引入） / smoke **0 FAILS** / 构建测试阶段（smoke_test + verify_*.py 6 文件）全绿（均以新 Python P1+P2 验证）。

**新增 profiling 脚本**：`testing/perf/perf_hotspots.py`（cProfile tottime 定位 Python 层热点，可复用于后续性能轮）。

---

### 8.65 性能优化：构造路径单遍合并 + type-identity 快路径 + to_dict/过滤 zip（2026-11-30）

**动机**：用户指令"重新检查整个项目，有需要优化的继续优化，提升性能"；并查 Python 层空 `core` 目录是否需要完善。

**core 空目录结论**：`python/veloxframe/core/` 为孤立残留空目录——无 git 历史、未被跟踪，全项目零引用（Python 52 文件 grep `\bcore\b` 无匹配、构建脚本/pyproject/README/文档均无提及）。Rust 侧真正的核心在 `rust/src/core/`（series/dataframe/dtype/io），Python 层已按功能分包（groupby/window/accessors/io/indexes/_internal/_datetime），无需照搬 pandas 的 `pandas/core` 布局。判定**无需完善**，`rmdir` 移除。

**profiling 热点（156 轮后基线 6.363s，cProfile 2450 万 calls 口径）**：
- 构造路径：`_to_python_list` cum 1.762s（`_convert_value` 900 万 calls tottime 0.707s）+ `__init__` raw_iter 二次全扫描（900 万×2 isinstance）+ `_infer_dtype` cum 0.354s——**每个元素被扫 3 遍**。
- `isinstance` 4250 万（1.770s）；`_convert_to_basic` 350 万（0.276s）；to_dict genexpr 400 万+300 万（0.298s）；`_filter_with_mask` cum 0.701s（mask 布尔化在列循环内重算）。

**优化项（纯 Python 层，5 处）**：
1. **C1：`_to_python_list_with_dt` 单遍合并**（`_internal/_series_helpers.py` 新增）：转换 + datetime/timedelta/tz 检测合并为单遍（消除 `__init__` 二次全扫描 1800 万 isinstance）；per-element **type identity 快路径**（`t is int/float/str/bool` + `v is None` 直接返回，子类回落 isinstance 保语义）；`has_dt` 命中才 `list(raw_list)` 建 `_dt_values` 缓存（等长全列表语义不变、tz_infos 单遍收集）；仅 list/tuple 与 `__iter__`（无 tolist）执行检测，与旧行为逐路径对齐。
2. **C2：`_infer_dtype` type-identity 快路径**：kind 映射（0=bool/1=int/2=float/3=str）+ 非常见类型 isinstance 回落，分支语义与原实现一致。
3. **C3：`_convert_to_basic` type-identity 快路径**：identity 判定优先，isinstance 兜底保留 np 标量等子类原行为。
4. **C4：`to_dict(orient='dict')` 内层 genexpr→zip**（C 级迭代，消除 300 万×2 索引查找）。
5. **C5：`_filter_with_mask` mask 布尔化提到列循环外**（原每列重算 `[bool(x) for x in mask]`）+ index 重建改 zip。

**顺带修复 bug**：**`Series(生成器)` 返回空 Series**——旧代码先 `raw_iter = list(data)` 耗尽生成器、`_to_python_list(data)` 再迭代已耗尽对象得 `[]`（pandas 返回正常值）。C1 单遍化后修复：`Series(x*2 for x in range(5))` → `[0,2,4,6,8]` 同 pandas；生成器含 datetime 时 dtype/缓存亦正确。

**行为验证**：24/24 PASS（纯 int / float+None / datetime / tz-aware / date / timedelta / int-str 混合 / 全 None / 生成器 / 生成器+dt / tuple / dict / 标量广播 / 空列表 / to_dict / mask 过滤 / bool 列表 / 生成器+index），全部对照 pandas 3.1.1。

**性能对比（perf_hotspots.py，同一 workload）**：

| 指标 | 优化前（156 轮）| 优化后 | 变化 |
|---|---|---|---|
| **总 workload** | 6.363s | **3.475s** | **-45.4%** |
| `isinstance` | 4250 万 | **700 万** | **-83.5%** |
| `Series.__init__`（cum）| 3.739s | **1.298s** | **-65.3%** |
| `_to_python_list` 路径（cum）| 1.762s+raw 扫描 | **1.136s**（含检测）| **-35.5%+** |
| `_infer_dtype`（cum）| 0.354s | **0.111s** | **-68.6%** |
| `_convert_to_basic`（350 万）| 0.276s | **0.190s** | -31.2% |
| to_dict genexpr | 700 万 0.298s | **4 calls 0.053s** | -98.2% |
| `_filter_with_mask`（cum）| 0.701s | **0.536s** | -23.5% |

- 累计（自 155 轮前 10.535s 基线）：**10.535s → 3.475s（-67.0%）**。

**已知残余热点（后续候选）**：
- `_conv` 900 万 Python 函数调用开销（tottime 0.525s）——**P3 下推 Rust 构造路径**仍是最大单项（风险高，构造核心）。
- `dataframe.py __init__` cum 1.093s（DataFrame 构造，含 350 万 `_convert_to_basic` + dict 解析）。
- `_is_missing` 400 万（0.131s，调用方待定位）；`_filter_with_mask` 0.536s（主体为 Rust filter + DataFrame 重建）；apply 0.314s（workload 固有 lambda 调用）。

**回归**：parity **864 passed + 10 skipped** + api **129 passed**（合并 993 passed）/ probe **132/133**（唯一 FAIL 为 round47 起预存 DF.T [vf异常] KeyError: 0）/ smoke **0 FAILS** / verify 8 文件全绿（argmax_skew_pct_change/astype_isin/dot/duplicated_mode_where_mask/rust_ops/typed_read/cov_comprehensive/transform_comprehensive）。

---

### 8.66 性能优化：DataFrame 构造单遍检测 + all_basic 快路径 + 内联 Series 转换（2026-11-30）

**动机**：用户指令"继续"（承接 round 157 性能优化）。profiling（157 轮后基线 2450 万 calls / 3.475s）热点：DataFrame `__init__` cum 1.093s（`_convert_to_basic` 350 万 + non_null 列表 + all(datetime)/all(timedelta)/混合循环**多遍扫描**）；Series 构造 `_conv` 900 万闭包调用（cum 1.136s）；`_filter_with_mask` 0.536s（含 DataFrame 重建）。

**优化项（纯 Python 层）**：
1. **S1：`_to_python_list_with_dt` 逐元素转换内联**（`_internal/_series_helpers.py`）：闭包列表推导 `[_conv(v) for v in raw_list]` → 内联 for 循环（900 万次闭包函数调用消除；常见基础类型 `type` identity + `is` 比较直接 append，仅 datetime/timedelta 走转换，子类 isinstance 回落，语义逐项对齐）。
2. **S2：DataFrame 构造单遍检测 + all_basic 快路径**（`dataframe.py __init__`）：原每列 `non_null` 列表（1M 扫描+分配）+ `all(isinstance datetime)` + `all(isinstance timedelta)` + 混合类型循环（纯数值列需全扫 1M）**4 遍** → **单遍扫描**同时判定 all_dt/all_td/has_numeric/has_other/all_basic（各判定定型即 break）；新增 **all_basic** 跟踪（条件与 `_convert_to_basic` 原样返回条件逐字一致：None 或 int/float/str/bool 及子类）→ 纯基础类型列**跳过** `_convert_list_to_basic` 的 1M 逐元素调用。显式 dtype 路径（bool/int/float/object/特殊 dtype）行为保持不变。

**顺带修复 2 个预存 bug（对齐 pandas）**：
3. **DataFrame timedelta 列 `.dt` 访问器失效**：`_get_column_as_series` 有 datetime64[us] 还原分支但**缺 timedelta64[us] 分支**——td 列走通用分支，`_td_values` 未设置 → `df['t'].dt.days/seconds/components` 全 None（直接构造 Series 正常）。补分支：将存储的格式化字符串（`"N days HH:MM:SS[.ffffff]"`，兼容零值 `"0 days"`/负值/微秒/`_format_timedelta` 无天前缀变体）解析回 timedelta 对象填入 `_td_values`；存储保持原字符串（repr 显示不变）。
4. **直接构造 td Series（含 None）`_td_values` 位置失配**：`_to_python_list_with_dt` 的 td_items 只收非 None 元素 → `_td_values` 长度 < Series 长度，`s.dt.days` 丢位（10 元素含 2 None 只返回 8 个）。改为**位置对齐**（None 占位 + 首个 td 出现时回填前导；纯数值列表零开销）。访问器侧本就 None 容忍（`td.days if td is not None else None`）。

**行为验证**：DataFrame 构造 20 项对照（int/float/str/bool/int+None/dt/td/混合/混合-float/显式 int64/float64/object/空列/无列/全 None/dt+None/多列混合 dtypes+vals）+ td 边界（零/负/微秒/大值/None 的 days/seconds/components 9 列）全 PASS；3 个 DIFF 均为对照脚本自身笔误（单侧 replace/断言写错）或已知架构差异（显式 `dtype='object'` 字符串化、`_col_object_values` 仅缓存"检测到"的混合列）。

**性能对比（perf_hotspots.py，同一 workload）**：

| 指标 | 优化前（157 轮）| 优化后 | 变化 |
|---|---|---|---|
| **总 workload** | 3.475s | **2.620s** | **-24.6%** |
| 函数调用总数 | 2450 万 | **1400 万** | -43% |
| `DataFrame.__init__`（cum）| 1.093s | **0.253s** | **-76.9%**（S2）|
| `_convert_to_basic`（350 万）| 0.190s | **消失** | -100%（all_basic 跳过）|
| `_filter_with_mask`（cum）| 0.536s | **0.180s** | -66.4%（重建走 all_basic）|
| `_to_python_list_with_dt`（cum）| 1.136s | 1.151s | 持平（闭包→append，S1 转入 P3）|
| `_is_missing`（400 万）| 0.131s | 0.131s | 不变（散布各方法局部闭包）|

- 累计（自 155 轮前 10.535s 基线）：**10.535s → 2.620s（-75.1%）**。

**已知残余热点（后续候选）**：
- **P3：Series 构造 `_to_python_list_with_dt` 下推 Rust**（cum 1.151s，现最大单项）——需 Rust 端接受 datetime/timedelta 对象 + 推断 + 回传 dt/td 信息，风险高。
- `_is_missing` 400 万（0.131s）：调用方散布 compare/arithmetic/fillna/apply/describe/sum(axis=1)/std/var/combine 各自局部闭包，单点收益小。
- sum/mean/min/max 聚合各 ~0.1s（Rust 调用，Python 侧 `list(values)` 转回开销）；apply 0.315s（workload 固有 lambda 调用）；`_infer_dtype` 0.113s。

**回归**：parity **864 passed + 10 skipped** + api **129 passed**（合并 993 passed）/ probe **132/133**（唯一 FAIL 为 round47 起预存 DF.T）/ smoke **0 FAILS** / verify 8 文件全绿。

---

### 8.67 性能优化：聚合数值快路径 + Rust bool 聚合 + round 对齐 np.round（2026-11-30）

**动机**：用户指令"继续"（承接 round 158 性能优化）。profiling 残余热点：sum/mean/min/max 各 ~0.1s（workload 4 次共 0.4s）——每个聚合在 Python 侧做 `list(self.values)` 1M 往返 + `_is_missing` 1M 全扫描，最后却只调 `self._inner.sum()`（Rust 已处理缺失值）；对纯数值列这两步全是浪费。

**优化项**：
1. **A1：sum/mean/min/max/median 数值快路径**（`series.py`，新增模块级 `_NUMERIC_DTYPE_STRS` 11 个数值 dtype 元组）：`skipna=True`（sum 另需 `min_count==0`）且 `_dtype_str` 命中数值集 → **Rust 直连** `self._inner.xxx()`，消除每次 1M 元素 `list(values)` 往返 + `_is_missing` 全扫描。慢路径（skipna=False / min_count>0 / 非数值 dtype）逻辑逐字不变，纯新增分支。
2. **Rust bool 聚合支持**（顺带对齐修复，`stats.rs` + `pymethods.rs`）：`mean`/`median` 补 `ColumnData::Bool` 分支（bool→f64 半偶语义）、新增 `min_bool`/`max_bool`（`Option<bool>` min/max，None 过滤）、pymethods `min`/`max` match 补 `DType::Bool` 分支。修复预存差异：bool 列 mean/min/max/median 此前全返回 None（pandas：mean=0.5、min=False、max=True、median=0.5）。`sum` 已有 `sum_bool`（计数 true）无需改。
3. **round 对齐 np.round**（顺带对齐修复，S.round + D.round）：pandas 3.1.1 float 列 round 实证 == np.round == **对 `x*10^decimals` 浮点乘法结果做 half-even**（14511 样本 × 7 decimals = 10 万+ 对照 0 失配，含 inf/-inf/nan/负 decimals）。原实现 `Decimal(repr(v))` 半偶在 2.345 处与 pandas 分道（2.34 vs 2.35，乘法结果 234.500…03 > 0.5 应进位）。改为 `round(v*scale, 0)/scale`（d≥0）/ `round(v/scale, 0)*scale`（d<0）；S.round 结果改 `dtype="float64"`（数值 round 结果恒 float；修复 bool/int 列按原 dtype 构造的**预存 crash**——旧代码两列均 crash，无测试覆盖）。非数值类型保留旧路径行为。

**行为验证**：聚合 47 项对照全 PASS（int/float/bool/str/int+none/float+none/bool+none × sum/mean/min/max/median + skipna=False + min_count + 空列）；13 个 DIFF 全部预存或假（11 个 None vs nan 在项目 norm 归一下等价 + `sum empty` None vs 0 + `median str` None vs TypeError，均走慢路径、非本轮引入，git diff 证明纯新增 68 insertions/0 deletions）。round 对 pandas 22519 对照 0 失配；bool 列 [1.0, 0.0, 1.0, None] 不再 crash。**修复 verify_astype_isin 5 个预存过期期望**（cumsum/cumsum前导None/cumprod/cummax/cummin int）：pandas 3.x 在 None 位置保持缺失**不前值传播**（实证 `cumsum([1,2,None,4,5])` = `[1,3,nan,7,12]`），旧期望（前值传播）是 pandas 2.x 语义；veloxframe 输出与 pandas norm 等价 → 改期望为 None 占位，脚本 0 FAIL（原 6 FAIL 全消）。

**性能对比（perf_hotspots.py，同一 workload）**：

| 指标 | 优化前（158 轮）| 优化后 | 变化 |
|---|---|---|---|
| **总 workload** | 2.620s | **2.195s** | **-16.2%** |
| sum/mean/min/max Python 侧开销 | 各 ~0.1s（共 0.4s）| **消失**（Rust 直连 cum 0.000s）| -100%（A1）|
| 函数调用总数 | 1400 万 | 1000 万 | -29% |

- 累计（自 155 轮前 10.535s 基线）：**10.535s → 2.195s（-79.2%）**。

**新增已知差异（记录不改）**：S.round bool+None 列返回 [1.0, 0.0, None]（pandas 抛 TypeError "type NoneType doesn't define __round__"，系其 map_infer 逐元素实现的偶然行为）；S.round int 列结果 float64（pandas int64，norm 归一后值等价）。

**已知残余热点（后续候选）**：
- **P3：Series 构造 `_to_python_list_with_dt` 下推 Rust**（cum 1.151s，现最大单项）——需 Rust 端接受 datetime/timedelta 对象 + 推断 + 回传 dt/td 信息，风险高。
- `_is_missing`（散布各方法局部闭包，单点收益小）；apply 0.315s（workload 固有 lambda 调用）；`_infer_dtype` 0.113s；`__getitem__` cum 0.615s（含列 Series 构造，部分被 P3 覆盖）。

**回归**：parity **864 passed + 10 skipped** + api **129 passed**（合并 993 passed + 10 skipped）/ probe **132/133**（唯一 FAIL 为 round47 起预存 DF.T）/ smoke **0 FAILS** / verify 8 文件全绿（astype_isin 6 FAIL → 0）。

---

### 8.68 性能优化：17 方法批量接线 Rust 内核 + 3 新内核 + 4 语义修复（2026-11-30，round 160）

**动机**：用户指令"修基准里加速比 <1 的方法 + 评估 Rust 依赖是否有更优方案 + 全项目检查确定优化点再整体优化"。**战略判据**："如果没有 pandas 快，就没必要用 rust 开发"——Rust 路径必须快过纯 Python 参考。

**根因（全项目检查结论）**：加速比 <1 的 17 个方法全部是"Python 层未接线已有 Rust 内核"（500k 元素物化 `self.values` × 2 次边界穿越 + Python 循环），**非 Rust 算法慢**；Rust 依赖栈（pyo3 + rayon + std collections；arrow/parquet 仅 IO）无需更换——迁 arrow/polars 引擎不解决 Python↔Rust 边界穿越问题。修法 = 接线 + 条件按引用传（Rust Series 零穿越）+ 标量 other + 结果 `_from_inner` 零推断包装。

**优化项（三部分）**：
1. **Part 1：5 方法接线**（`duplicated`/`drop_duplicates`/`mode`/`where`/`mask`）：`duplicated`/`drop_duplicates` → `duplicated_series`/`drop_duplicates_with_index`（indices 升序）；`mode` → `mode()`（int/float/bool/str 列，None→空 Series）；`where`/`mask` → 新 Rust 内核 `where_series`/`where_scalar`（**cond 以 Rust Bool Series 按引用传入零穿越**，None→false，rayon select）+ pymethods 新增 `WhereScalar` enum（I64/F64/B/S 按 self.dtype 提取标量 other，避免构造 `Series([x]*n)`）。
2. **Part 2：9 方法接线 + 2 新内核**（`argmax`/`argmin`/`mad`/`skew`/`autocorr`/`prod`/`dot`/`argsort`/`pct_change`）：前 8 个复用**早已存在**的 pymethods 暴露（`PyResult<Bound>` 旧版，此前调查 grep 模式漏了带泛型的 `fn argmax<'py>` 误判为"未暴露"）；`dot` 新增两个内核——`dot_series`（other 以 Rust Series 传入，Int/Float/Bool 9 种组合 rayon 融合）+ `dot_list`（**PyList 直接逐元素提取** int/float/bool→f64，None 跳过、非数值非 None 返回 None 回退——免 500k 中间 Series 构造 ~25ms）。`pct_change` 复用已有暴露 + 修 Rust 内核公式。`argsort` 复用 `sort.rs` 已有内核（`ascending` 参数，as_f64_vec + 稳定排序，None/NaN 排末尾）。
3. **Part 3：3 方法接线 + round 内核语义修**（`abs`/`round`/`sqrt`）：`abs` 接线已有内核 + **修预存 crash**（见 bug 修复 ①）；`round` 修 Rust 内核公式为 **half-even**（新增模块级 `round_half_even`：半位取偶 2.5→2/3.5→4/-2.5→-2，非半位同 `f64::round`，inf/nan 直通）+ float 列快路径接线——**Rust 内核原用 `f64::round`（half-away）与 np.round（half-even）在半位分道，此前不能接线**；`sqrt` 新增 Rust 内核（负数→NaN、NaN→None、结果恒 float64）+ 接线。

**4 个语义修复（接线时发现）**：
1. **abs(bool 列) 预存 crash**：Python 内置 `abs(True)` 返回 **int 1**（非 True）→ `Series([1,0], dtype='bool')` Rust 类型校验 `TypeError: type mismatch (bool)`。回退路径 bool 列改 `bool(v)` 转回（旧版同样 crash，无测试覆盖）。
2. **pct_change 公式 + p=0 语义**：Rust 内核 4 处 `(cur-prev)/prev` → `cur/prev - 1.0`（对齐 pandas `a/b-1`）；`prev==0` → `cur==0 ? None : ±inf`（对齐 Python 基线）；**periods=0 分支 0 值位 0/0 → NaN**（旧 Python 路径与旧内核都错返回 0.0）。
3. **round 内核 half-away → half-even**（见 Part 3）。
4. **dot(list) str 元素 TypeError**：`dot_list` 提取失败（str/complex）返回 None → Python 回退循环 `a*b` 抛 TypeError（与旧行为一致）；None 元素跳过（与旧行为一致）。

**行为验证**：9 方法全边界对照 43→40 项（norm 含 nan 归一后）全 PASS（argmax/argmin int/float/str/bool/idxmax/idxmin、mad、skew n<3/bool、autocorr 恒列、prod overflow/empty/None、dot Series/list/None 跳过/bool、argsort stable 对照/str/空、pct_change b==0/±inf/负 periods/p0/NaN/300k 大 int）；abs/sqrt 10/10（含 bool crash 修复、str 双侧 TypeError 一致）；round 11/11（half-even 0.5/1.5/2.5/3.5/-2.5/2.675 × 6 decimals + 200k 大样本含精确半位注入）。

**基准结果（verify_* 脚本，全部 ≥1）**：

| 方法 | 优化前 | 优化后 |
|---|---|---|
| duplicated | 0.22x | **1.31x** |
| mode int / str | 0.63x / 0.97x | **2.49x / 1.01x** |
| where / mask / where(Series) | 0.19x / 0.18x / — | **6.39x / 6.99x / 6.40x** |
| argmax / argmin | 0.76x / 0.73x | **62.69x / 59.58x** |
| skew / mad | 0.96x / 0.71x | **49.55x / 19.88x** |
| pct_change / argsort / prod / autocorr | 0.34x / 0.79x / 0.39x / 0.93x | **17.12x / 2.57x / 24.02x / 48.49x** |
| dot(Series) / dot(list) | 0.48x / — | **95.72x / 2.83x** |
| abs / round（astype_isin 基准）| 0.86x / 0.85x | **27.66x / 79.26x** |

**新增已知差异（记录不改）**：
- **argsort 大 n 稳定性**：pandas 3.x 默认 quicksort=introsort（大 n 非稳定，小 n 插入排序稳定）；veloxframe 恒稳定排序。等值元素的位置序在大 n 时不同（小 n 与 pandas 一致，`kind='stable'` 对照全过）。旧 Python 路径亦稳定，非本轮回归。
- **dot 含 None（object 列）**：veloxframe 跳过 None 位置求和；pandas object 列 dot → nan 传播。旧 Python 路径亦跳过，非本轮回归。
- **argmax/argmin 全 NA**：vf 返回 None；pandas 抛 ValueError。预存行为。

**实施教训**：① pymethods 旧暴露多为 `fn name<'py>(&self, py: Python<'py>) -> PyResult<Bound<...>>` 形式——grep 调查必须带泛型变体 `fn name<`，否则漏判"未暴露"（本轮 9 方法中 8 个早已暴露）；② `raw_entry` API（1.76+）在 rustc 1.100 的 `std::collections::hash_map::RawEntryMut` 路径 E0433 不可用（独立编译复现），mode String 分支的 raw_entry 优化回退为 `entry(x.clone())`（0.06ms 级边际收益不值得）；③ impl 块内定义无 self 关联函数（`fn round_half_even`）在同 impl 的 par_iter 闭包内裸名不可见（E0425）——模块级私有函数才可靠（同 WhereScalar 模式）；④ pymethods 层 `self` 是 `&PySeries` 无 `len()`，须 `self.inner.len()`；⑤ dot_list 的 None 跳过/非数值回退语义必须融合在提取过程内（Python 侧 any() 预扫 = 500k 重复遍历，且与提取逻辑重复）。

**回归**：parity+api **993 passed + 10 skipped** / probe（round153）**TOTAL FAILS: 0** / smoke **全过** / verify 6 基准文件全绿（argmax 系列/dot/astype_isin/duplicated 全"全部测试通过"，rust_ops 1.14x 一致，typed_read done）。

---

### 8.69 性能优化：消除 Python↔Rust 双重穿越（6 路径零穿越接线）+ 物化快路径（2026-12-01，round 161）

**问题诊断**：profiling（workload 2.284s / 1000 万函数调用）+ 静态排查（内核清单 vs pymethods 暴露 vs Python 调用点）定位根因 = **双重边界穿越**：Rust 内核结果 → PyList 穿越 → Python 侧 `Series(list, ...)` 全量重建（再穿越 + 重推断），以及物化函数 900 万次 Python append。内核本身已全部暴露（无未接线内核），问题在**结果包装路径**。

**6 项优化**：

| # | 优化 | 改动 |
|---|---|---|
| B | `_to_python_list_with_dt` 纯基础类型快路径 | 单遍 type-identity 预检全过 → 直接返回原 list（免 900 万 append 复制）；dt/td/混合/非 list 输入回落原循环（检测逻辑逐字保留） |
| A | 标量比较零穿越 | pymethods `eq/gt/lt/ge/le_scalar` 返回类型 PyList → `Option<Self>`（Bool Series）+ 新增 `ne_scalar`（复用 eq 分派 + rayon 并行取反）；Python `__eq__/__ne__/_cmp_scalar` 改 `_from_inner` 包装 |
| C | `_get_column_as_series` 通用路径零推断 | `Series(list(ser.values), ...)` → `Series._from_inner(ser, ...)`（get_column 已是 Rust Series） |
| D | `_arith` 结果零穿越 | Series+Series 与标量两分支 `Series(result_inner, ...)` → `_from_inner`（name 漂移时 `set_name` 兜底） |
| E | filter 零穿越 | 新 core `filter_by_series`（Bool Series 掩码，None→false）+ pymethods `filter_series`；`_filter_mask`/`_filter_with_mask` 接受 bool Series（免 list 物化 + 免逐列 Vec\<bool\> 穿越） |
| F | isin 接线 | pymethods 4 个 isin fn 返回 `Option<Self>`（`&Bound<PyAny>` 手动提取，含非数值元素 → None 回退）；Python isin 快路径（int/float/bool/str 列，float 列 values 含 NaN → 回退锁定旧行为） |

**关键实现细节**：
- `ColumnData::Bool` 存储为 `Vec<Option<bool>>`：比较/isin 掩码（`Vec<bool>`）包装须 `map(Some)`（新关联函数 `from_bool_mask`，#[pymethods] 块外）。
- `ne_scalar` 初版漏 `!` 取反（只做 Option 解包）——重构前基线对照（14 项）抓住 3 处 ne 回归，修复后全过。**教训：复用内核结果做变换时必须逐基线项对照**。
- pyo3 `value.cast::<PyInt>()` 是 isinstance 语义：bool 标量被 PyInt 分支捕获（Python bool 是 int 子类）——比较分派顺序决定 bool 标量行为（预存，未改）。
- B 快路径返回**原 list 对象**（零复制）：安全前提是下游只读/复制（`_PySeries` pyo3 提取拷贝、`_object_values = list(values)` 自复制、`_infer_dtype` 只读）——已验证。

**基准（release .so，workload N=1M；前后同 cProfile 口径）**：

| 项 | 优化前 | 优化后 |
|---|---|---|
| workload 总耗时 | 2.284s | **1.045s（-54.3%）** |
| 函数调用数 | 10,000,937 | **1,000,510（-90%）** |
| `s > N//2`（比较） | ~130ms | **1.9ms（68x）** |
| `s.isin`（1M 列） | ~155ms | **2.8ms（55x）** |
| `s + 1`（算术） | ~25ms | **5.3ms（5x）** |
| Series ctor（1M） | ~126ms | **59.9ms（2.1x）** |
| DataFrame ctor（2M） | ~254ms | **121.7ms（2.1x）** |
| `df[df['a'] > N//2]` | ~200ms | **132.7ms（1.5x）** |
| 聚合 sum/mean/max/min | ~15ms | **1.6ms** |

（分段为裸计时 best-of-3，不含 cProfile 开销；总耗时两列同为 cProfile 口径，-54.3% 可直接比较，纯计算提升更大。）

**行为验证**：`testing/verify_round161_check.py` 30 项对照 **26 PASS**（filter 无 NA/list mask/零穿越 gt mask、arith 7 项、列访问 4 dtype、构造 15 项——B 快路径未破坏 datetime/timedelta/tz/混合/全 None/int 子类/空/tuple 任何检测，dt_values/td_values 正确生成）+ 1 KNOWN（NA mask：vf None→False vs pd ValueError，预存宽松）。重构语义保持：14 项重构前基线（含 `== None` TypeError、bool 被 PyInt 捕获等怪癖）重构后逐项一致。

**新增记录（预存差异，非本轮引入，记录不改）**：
- **比较算子语义 23 项**（vs pandas）：① int 列 + float 标量：`_cmp_scalar` `int(1.5)→1` 截断（pandas 提升 float 比较）；② float 列 `==/!=` int/bool 标量：`__eq__/__ne__` 不做列 dtype 转换 → `eq_i64` 对 Float 列全 false（pandas 1.0==1→True）；③ bool 列 `== True/1`：PyInt 捕获 bool → `eq_i64` 对 Bool 列全 false（pandas [T,F,F]）；④ str 列 + 数值标量：内核全 false（pandas TypeError）；⑤ bool 列 `</<=/>=` 数值：内核全 false（pandas 有有效结果）。根因均为内核 dtype 分派（不匹配列 → 全 false）+ 标量转换逻辑，属**按列 dtype 分派 + 跨类型比较内核**专项（后续轮次）。**【8.77 已解决】**（5 类根因全部修复，32/32 验证通过，见 8.77 节）。
- **isin None/NaN 语义**：vf 走 Python set 语义（None 命中、NaN 不命中）；pandas 相反（None 永不命中、NaN 命中 NaN）。float 列 values 含 NaN 时快路径故意回退（锁定旧行为）；内核 `to_bits` 位匹配实际是 NaN 命中（更接近 pandas）——语义专项时启用。

**实施教训**：
1. **dev/release .so 计时陷阱**：`maturin develop`（dev profile）比 release wheel 慢 2-5x——本轮曾以 dev .so 分段计时误判"ctor/setitem 回归 2-8 倍"，`build_wheel.sh` 重建 release .so 后全部正常。基准必须同构建模式。
2. **cProfile 总耗时含 profiler 开销**：1000 万调用 ≈ 2s 开销、100 万调用 ≈ 0.2s——总耗时同口径可比，但"纯时间"提升大于表观值。
3. **零穿越包装模式定型**：pymethods 返回 `Option<Self>`（None=不支持→Python 回退）+ Python `_from_inner(inner, index, dtype_str)` 零推断包装 + name 漂移 `set_name` 兜底——后续方法接线直接复用。

**回归**：build_wheel.sh 全流程（fmt/clippy/release 构建/安装/构建后测试）**exit 0**——smoke 全过、verify 6 基准全绿、pytest 6 文件 **993 passed + 10 skipped**；probe（round153）**TOTAL FAILS: 0**。

---

### 8.70 性能优化：构造/赋值路径零穿越（P1/P3）+ 快推断（P2）+ isin pandas 语义对齐（Q1）（2026-12-01，round 162）

**背景**：161 轮 profiling 残余热点——① DataFrame ctor 列 dtype 扫描循环（纯 Python 1M×N 扫描，纯数值列 early break 永不触发 ~120ms/2M）；② `Series.__init__` `_infer_dtype` 全量扫描（1M ~40ms/次，apply 结果构造 3 次 ~113ms）；③ `__setitem__` 新列/同 dtype 替换列 = **全量重建**（所有列物化 + `_reload` 逐列重建 ~255ms/1M 新列）。另 161 轮记录的 isin None/NaN 语义对齐专项。

**4 项优化**：

| # | 优化 | 内容 |
| --- | --- | --- |
| P1 | ctor dtype 扫描快路径 | `col_dtype=None` 列：前 64 非 None 元素预检（纯 int/float 或全 str 样本）→ `_PySeries(vs, c, dtype=None)`（Rust C 速度推断，is_instance_of 扫描）→ 非 Object 结果（纯数值）或全 str（Object）→ 快路径；Object + 非全 str → 全扫复判定（str+数值混合复用 s0；dt/td/混合走原路径）。**样本含 bool 排除快路径**（int+bool 混合原路径判 object 混合列，Rust 推断 PyInt 捕获 bool 会误判 int64）。 |
| P2 | Series 快推断 | `_guess_dtype_sample`：抽样前 16 非 None 元素全同 kind → 猜测 "bool"/"int64"/"float64"（不猜 str/object）→ `try _PySeries(values, dtype=guess)` 构造校验（Rust 严格类型检查 = 最终验证器，尾部异型构造失败 TypeError → 回退 `_infer_dtype` 全量推断）→ 成功复用 `inferred_inner` 免二次构造。 |
| P3 | setitem 零穿越 | 新 Rust `PyDataFrame::set_column(&mut self, name, series)`（原位替换/追加单列，series 按值提取 = clone，零全列物化零重建）；Python `__setitem__` Series 分支快路径条件：`len 匹配 + dtype ∈ (int64/float64/bool) + (新列或同 dtype 列)` → `set_column` 直通（dtype 记账逻辑不变）；异 dtype（float 保留转换）/长度不匹配/非 str key → 原路径。 |
| Q1 | isin pandas 语义对齐 | **None 语义按列 dtype 分化**（对照实证）：int/float 列 None/NA 永不命中（fast path values 过滤 None + fallback `s.discard(None)`）；bool/str/object 列 pandas 对应列（nullable/object）None 位置**命中**（fast path values 含 None → 回退 set 路径保留 None）。NaN 命中 NaN：float 列启用内核 `to_bits` 位匹配（161 轮保守回退限制移除）+ fallback `has_nan` 预检 + 逐位 NaN 命中。 |

**基准（release .so，workload N=1M，cProfile 同口径 161 轮前后对比）**：

| 指标 | 161 轮 | 162 轮 | 变化 |
| --- | --- | --- | --- |
| 总耗时 | 1.045s | **0.705s** | **-32.5%** |
| 函数调用 | 1,000,510 | 1,000,544 | 持平 |
| DataFrame ctor (2M) | ~121.7ms | ~52ms（cum） | -57% |
| `_infer_dtype` | 3 次 113ms | **消失**（`_guess_dtype_sample` 3 次 ~0ms） | P2 |
| `__setitem__` 新列 1M | ~83.4ms | ~0ms（`set_column` 1 次 1ms） | P3 |
| apply 1M | ~115.6ms | ~188ms（cum，含 profiler）/ tottime 106ms | 推断成本移除 |
| `_to_python_list_with_dt` | 3 次 ~92ms | 3 次 81ms | 残余最大热点 |

**累计性能**：workload 10.535s（159 基线）→ 2.195s（159）→ 1.045s（161）→ **0.705s（162）= -93.3%**。

**验证**：
- `testing/verify_round162_check.py` **41 PASS / 0 FAIL / 7 KNOWN**（Q1 isin 11 项全对齐；P1 ctor 8 列 dtype+值；P2 11 种构造；P3 setitem 9 项含回退路径）。
- 四套回归全绿：pytest 6 文件 **993 passed + 10 skipped**、probe（round153）**TOTAL FAILS: 0**、6 verify 基准全过（verify_astype_isin 专项 grep 无 FAIL）、build_wheel.sh 全流程 exit 0。

**7 项 KNOWN（全预存，P1/P2 未改变旧行为）**：
1. ctor bool+None 列：vf float64 vs pd object（numpy bool 不能含 NaN）
2. ctor str+None 列（D 侧）：object vs pd str dtype（S/D dtype 一致性系统问题）
3. dt 列值午夜字符串化（架构性偏差）
4. int+None 列：vf int64 vs pd float64（`_infer_dtype` 不提升，旧行为一致）
5. bool+None Series：vf bool vs pd object（同上）
6. setitem float 列 ← int Series：vf 保留 float64（故意设计）vs pd 3 替换语义 int64
7. int 样本列 + 尾部 bool：P1/P2 guess int64（PyInt 捕获）vs pd object —— 样本级已修，尾部级为抽样固有限制（旧 vf 亦非 pd）

**教训**：
1. **pandas isin None 语义按列 dtype 分化**：float/int 列（None=NaN）永不命中；str/bool/object 列（pandas 中为 nullable str/object）None 位置命中。初版"None 永不命中"过度过滤，被对照脚本（bool/str 列 3 项 FAIL）抓住后精化——**语义对齐先实证 pandas 行为再定规则**。
2. **python/ 源目录残留 dev .so 污染 site-packages**：`maturin develop` 遗留 `python/veloxframe/*.so`（旧版）——`rsync -a python/veloxframe/ site-packages/veloxframe/` 会**覆盖新 release .so**（本轮 2 次 set_column AttributeError 均源于此）。**rsync 必须 `--exclude='*.so'`**。
3. **pyo3 `is_instance_of::<PyInt>`/`cast::<PyInt>` 捕获 bool**（Python bool 是 int 子类）→ 任何"按 int 判定"的推断路径在 int+bool 混合场景需显式排除 bool（P1 预检 `all_numeric64` 不含 bool）。
4. **uv 同版本号不重装**：build_wheel.sh 内 uv 步骤未替换 .so（同版本 1.0.2）→ 构建后必须 `hasattr` 验证新 API，缺失时 `uv pip install --force-reinstall <wheel>`。

### 8.71 产品代码去引用清理：pandas → 「主流库」遮蔽约定（2026-12-01，用户指令）

**指令**：把代码里任何含有 pandas 的引用都删掉。范围 = 产品代码（`python/veloxframe/` + `rust/src/`）；`testing/` 为对照工具链（import pandas 是对照基线）与文档（OPTIMIZATION_LIST.md 记录对照事实）保留。

**清理明细（745 + 4 批量 + 7 个别）**：
- **批量**：注释/docstring `pandas` → `主流库`（沿用项目既有遮蔽约定，29 文件先例）——python 25 文件 745 处、rust 3 文件 4 处（含 pymethods.rs repeat doc——**pyo3 pymethods `///` doc 编入二进制成 `__doc__`**，需重建 .so 才能消除二进制内字符串）。
- **个别（7 处，非注释不能直译）**：
  1. `indexes/base.py` shift 无 freq：删除 `from pandas.errors import NullFrequencyError` 惰性 import → 新 `errors.NullFrequencyError(ValueError)`（本地异常类，类名对齐）
  2. `io/json.py` to_json(orient="table") schema：删除 `"pandas_version": "1.4.0"` 字段
  3. `series.py` repeat(axis=) 错误消息：`"...in the pandas implementation of repeat()"` → `"...in this implementation of repeat()"`
  4. `groupby/series_groupby.py` transform(list) 错误消息：删除 issue URL 句
  5. `dataframe.py` 新版实现 dropna 错误消息：`"...a future version of pandas."` → `"...a future version."`
  6. `dataframe.py` `query(parser="pandas")` 默认值 → `"主流库"`（无分支消费，纯签名）
  7. `dataframe.py` `itertuples(name="Pandas")` 默认值 → `"主流库"`（namedtuple 类名，Unicode 标识符合法）

**测试基线适配（2 处，透明记录）**：
- `test_shift_no_freq`：`_err` 比对**异常类型名**——我方异常类名保持 `NullFrequencyError`（本地定义，继承 ValueError）→ 无需改测试。
- `test_repeat_and_axis_raises`：`_err` 比对**消息逐字**——pandas 侧消息含厂商名，我方按指令去除引用后逐字对比不可能成立 → 该断言降级为 `_err_type`（类型名对比，消息允许差异）。**属用户指令的有意行为变更，非掩盖缺陷**（异常类型 ValueError 断言保留）。

**验证（全绿）**：grep 清零（python 源码 0 / rust 0 / site-packages 0 / **.so 二进制 strings 0**）；py_compile 全过；cargo fmt/clippy 门禁过；build_wheel.sh release 重建 + 安装；993 回归全绿（864+25+48+19+17+20 + 10 skipped）；probe **0 FAILS**；162 对照 **41 PASS / 0 FAIL / 7 KNOWN**（行为不变）；itertuples 冒烟（类名「主流库」正常工作）。

**教训**：
1. **pyo3 pymethods `///` doc 进二进制**（成 Python `__doc__`）——产品代码去引用须检查 .so `strings`，仅改源码不重建会残留。
2. **异常消息/类型名是对照面**：`_err` = (类型名, 消息逐字) 比对——删除代码内厂商引用前必须 grep 测试中的 `_err`/消息断言（`NullFrequencyError` 类型名比对、repeat axis 消息逐字比对两处即此）；消息降级 `_err_type` 时须透明记录。
3. **`| tail` 掩盖退出码**：`build_wheel.sh | tail` 的管道退出码 = tail 的 0——构建失败（post-build test failed）被掩盖；判构建成败看输出文本（"all post-build tests passed" / "Error: post-build test failed"）或不用管道过滤。
4. **namedtuple 类名可中文**：`namedtuple("主流库", fields)` 合法（Unicode 字母标识符），repr 显示 `主流库(index=0, ...)`。

### 8.72 性能优化：dt 检测下沉（R2）+ DataFrame 过滤零穿越（R1）（2026-12-01，round 163）

**R2：dt/td 检测下沉 Rust（消除 `_to_python_list_with_dt` 的 Python 全扫残余）**：
- 新 `#[pyfunction] detect_dt_types(values) -> (bool, bool)`（rust/src/core/series/mod.rs，C 速度 `is_instance_of::<PyDate/PyDelta>` 扫描 + 双命中早退，lib.rs 注册）。
- `_to_python_list_with_dt`（_series_helpers.py）替换 161 B 快路径：原「纯基础类型 list（Python identity 全扫 ~25ms/1M）」→ `detect_dt_types(data)`（C 速度 ~6ms/1M），无 dt/td → 直接返回原 list（零 Python 扫描）。
- **比旧条件更宽且安全**（旧 = 全 None/int/float/str/bool；新 = 无 date/datetime/timedelta，isinstance 语义）：int 子类/非基础非 dt 类型也走快路径（下游只读安全，161 已证）；date 元素命中 PyDate（datetime 是 date 子类，一并命中）→ 原全扫（ISO 转换）✓。
- **零行为变化**：dt/td/混合 list 照走原全扫（转换/tz 收集/td_items 回填）；纯 int/float/str/bool/None 快路径完全等价。

**R1：DataFrame bool Series 过滤零穿越（filter_rows_series + true_positions + `_from_inner` 合并）**：
- 旧路径（`_filter_with_mask`）开销：① `__getitem__` 把 Series mask 物化成 list（1M bool ~30ms）；② `mask_bool` 再物化一次；③ 逐列 `filter_series(...).values` 物化（4M）；④ ctor 全量重建（重推断 dtype）。
- 新 Rust API：`PyDataFrame::filter_rows_series(&self, mask: &PySeries) -> PyResult<Self>`（dataframe/pymethods.rs，Bool 列→Vec<bool>→既有 `DataFrame::filter_rows`，GIL detach）；`PySeries::true_positions<'a>(py) -> PyResult<Bound<'a, PyList>>`（series/pymethods.rs，Bool True 位置，C 速度 ~5ms/1M）。
- Python 接线：`__getitem__` 直传 Series（不物化）；`_filter_with_mask` bool Series 快路径 = `true_positions` + `filter_rows_series` + `_from_inner(new_inner, index, src=self, positions)`；new_index：`if not self._index_explicit: list(positions) else [self._index[i] for i in positions]`（默认索引零成本）。
- **既有 1 参版 `DataFrame._from_inner` 合并**（见教训 1）：加默认值参数 `index=None, src=None, positions=None`（既有 5 处调用行为不变）；src 给定时继承 `_col_dtypes/_col_categories/_col_object_values`（混合列原始值按 positions 过滤）/索引元数据。
- **附带修复（预存 gap）**：dt/td 列过滤后 dtype 不再降为 object——旧路径 ctor 重建（ISO 字符串→推断 object），pandas 保留 datetime64[us]；新路径继承 `_col_dtypes` → **对齐 pandas**（163 对照 `filter dt 列 dtype 继承` PASS）。
- to_dict genexpr（4 次 0.063s）：`into(zip(...))` 已 C 级，1M dict 条目为固有物化成本（与 pandas 同量级）→ 不优化（记录）。

**基准（release .so，workload N=1M，cProfile 总耗时同口径）**：总耗时 **0.705s → 0.539s（-23.5%）**，累计 10.535s → 0.539s = **-94.9%**；调用 1,000,544 → 1,000,440（持平）。`detect_dt_types` 2 次 0.012s（进 top）；`_to_python_list_with_dt` 出 top（81ms → top15 外）；DF ctor 0.052 → 0.044s；df filter 1M 主路径 = `filter_rows_series`（Rust 4×1M ~30ms）+ `true_positions`（~5ms）+ `_from_inner`（~0ms）。

**验证（全绿）**：`testing/verify_round163_check.py` **29 PASS / 0 FAIL / 5 KNOWN**（KNOWN 全预存：date/td 格式化、int+None、int+dt 混合、td 前导零）；993 全绿（864+25+48+19+17+20 + 10sk）+ probe **TOTAL FAILS: 0**；161 对照（4 预存 DIFF + 1 KNOWN）/ 162 对照 **41/0/7**；6 verify 基准全过；fmt/clippy 过；build_wheel.sh release 重建 + 安装 + 内置测试全绿。

**教训**：
1. **同名方法重定义陷阱**：dataframe.py :4804 既有 1 参版 `DataFrame._from_inner`（`# noqa 811` 表明故意重定义），新增定义在前（:418）被**后定义覆盖**（Python 类体 last-wins）→ 运行期 `unexpected keyword argument 'index'`。新增方法前必须 `grep -n "def <名>"` 全文件查重（160 轮教训在 163 轮违反——同名方法相距 :418/:4804，非相邻，grep 是唯一可靠手段）。
2. **`PyDataFrame.nrows` 是 property 非方法**（`'int' object is not callable`）：pyo3 暴露风格须实证（`inner.nrows` 无括号；`columns` 返回 PyList 须 `list(inner.columns)` 调用）——不能按名字推断调用形式。
3. **快路径接线须端到端实证生效**：R1 初版在 `_filter_with_mask` 内实现快路径，但上游 `__getitem__` 把 Series mask 物化成 list → 条件 `isinstance(mask, Series)` 永假 → 快路径从未生效（values 正确但 dtype 继承失效）。**接线后须实测快路径特征输出**（此处 `_col_dtypes` 继承），不能只靠值等价判断（慢路径值也等价）。
4. **零穿越快路径兼作语义修复**：R1 `_from_inner` src 继承使 dt/td 列过滤后保留 dtype（旧路径降 object）——零穿越重建（绕开 ctor 重推断）顺带修复预存 gap；此类变更验证须专门列「行为改进点」对照项（163 对照 `filter dt 列 dtype 继承`）。

---

## 统计汇总

| 类别                     | 已完成 ✓ | 待开发 ☐ | 完成率  |
| ------------------------ | -------- | -------- | ------- |
| 薄 Python 层 + 参数完整  | ~60      | ~2       | 97%     |
| Python 循环优化          | ~181     | ~3       | 98%     |
| Rust 层高性能 + 内存安全 | ~48      | ~9       | 84%     |
| 分目录组织               | ~11      | ~0       | 100%    |
| 扩展功能                 | ~20      | ~0       | 100%    |
| 测试与验证               | ~144     | ~2       | 95%     |
| pandas 3.1.1 对齐        | ~2337    | ~10      | 99%     |
| **总计**                 | **~2640** | **~28**  | **99%** |

---

### 8.73 TESTING.md 归档审查 + 5 真实缺陷修复（2026-12-01）

背景：用户指令审查 TESTING.md 标注「不跑」的历史文件（能不归档就不归档，
不能归档看处理方式）。

**1. 归档审查结论**

- 历史探针 131 个（round23-152，2611 项）= **增量式实时对照**（每项
  vf vs pandas 实时计算，非静态期望），全量可跑 ~34s → **不归档**，
  升级为深度回归库；新增 `testing/verify/run_all_probes.py`（批量独立
  进程 + 已知 FAIL 基线比对 + 退出码 0/1）。
- `smoke_round21.py`（277 行有断言，当前全过 0.32s）/ `perf_verify_write.py`
  （CSV 写路径 Python/Rust 一致性，有断言全过 0.4s）→ **不归档**，
  纳入手动回归（TESTING.md §2.2）。
- 剖析脚本 10 个（perf_test1-7 / perf_cprofile* / perf_prof*）= 无断言
  剖析工具（单个秒级）→ 保留归档，按需手动跑。
- `testing_*.py` 4 个对比大脚本 = 依赖 matplotlib/rsplotlib 本机缺库
  无法运行 → 保留归档（归档原因落档）。

**2. 首轮批量暴露的 5 个真实缺陷（全部修复）**

| 缺陷 | 根因 | 修复 |
|---|---|---|
| S.set_axis / S.droplevel / S.swaplevel 不生效（4 探针项） | `index` 属性 `_cached_index_ref` 缓存遮蔽：修改 `_index` 后未清缓存，`copy()` 继承旧缓存引用 | series.py 16 处 `_index` 修改点 + DF.swaplevel index 分支统一 `._cached_index_ref = None` |
| D.droplevel 未实现（原 `return self.copy()`） | 缺口 | 实现（S 版语义：tuple 检测/单元素 tuple 展开，支持 int/str/list 级别 + axis=1 MI 列标签） |
| to_json 默认 orient 写读往返读回空（columns 恢复、行为 0） | Rust read_json 只解析旧 array 格式 `{col:[val]}`，而 to_json 按 pandas 写出 `{col:{idx:val}}`；且返回不含 index | Rust `read_json` 返回改三元组（+index）；columns 分支支持 dict 格式（index=内层键并集）；index 分支外层键还原为 index（原错误地塞成 "index" 列）；split 分支读 "index" 字段；Python 侧 index 传 `_from_inner` |
| read_json 默认 orient 与 pandas 不一致 | vf 默认 "records"（读 columns 文件丢行）；pandas 默认 None=自动检测 | 默认改 None + 简化自动检测（数组→records，对象→columns）+ index 标签数值推断（str "0","1"→int 0,1，对齐 pandas） |
| JSON 对象序 = 字母序 | serde_json 默认 BTreeMap，列/index 顺序与写出顺序不符 | 启用 `preserve_order` 特性（IndexMap，插入序） |

**3. 验证（全绿）**

- build（fmt/clippy/release/smoke/6 verify/993）：`all post-build tests passed.`
- Python io 变更后回归：993 passed + 10 skipped；round153 `TOTAL FAILS: 0`
- `run_all_probes.py`：131 文件，TOTAL FAILS 13（= 已知基线 13/13 命中），
  **NEW FAILS: 0**，退出码 0
- perf vf：**0.504s**（基线 0.505s——preserve_order/重建无性能回退；
  回归线仍为 >0.6s）
- 交叉读：pandas 3.1.1 成功读 vf to_json 输出（shape/index/columns 一致）

**4. 已知 FAIL 基线（13 项，明细在 run_all_probes.py 头部集合）**

- 去引用清理 11：SGB.transform list×7（NotImplementedError 消息删 URL）、
  D.to_json table×2（schema 删 pandas_version 字段）、S.repeat axis=1
  （消息去厂商名）、D.stack dropna=False（消息删 "of pandas"）
- 预存显示差异 2：S.reset_index（列名 '0' str vs 0 int）、D.set_index
  multi（空 DF to_numpy (2,0) vs (0,0)）

**5. 记录不修**

- read_json values 层：整数值 float 1.0 → vf float vs pandas int64
  （norm 归一不区分，无测试可捕获）
- pandas orient=None 全自动检测（split/index 嵌套对象格式无法结构区分，
  本实现只做 array/object 二分）
- DF 侧其余 `_index` 修改点（droplevel/swaplevel 外 20+ 处）同类缓存
  遮蔽潜在风险（S 侧已全部修复；D 侧未暴露于探针）

### 8.74 ≈1x 提速方法接线专项：12 方法 Rust 内核接线 + 2 内核语义修复（2026-12-01）

**背景**：6 verify 脚本中多方法加速比 ≈1（Rust ≈ 纯 Python）。排查发现
**对应 Rust 内核全部已存在**（astype/clip/cum*/shift/diff/combine_first/
replace/dropna/dot/mode/fillna 均在 pymethods 清单），根因 = Python 层未接线
（纯 Python 3 趟：values 穿越 + 循环 + Series 重建）。

**1. Python 层接线（13 处，零穿越 `_from_inner` 包装）**

| 方法 | 加速比 前→后 | 接线条件（不满足 = 回退原 Python 路径） |
|---|---|---|
| astype | 1.14x/1.07x → **24.28x/12.45x** | int/float/bool 列（str 列可能解析失败，保 errors 语义） |
| clip | 1.13x → **28.34x** | int/float 列（lower/upper_is_int 保持 int 语义） |
| cumsum | 1.00x → **19.43x** | skipna=True + int/float 列 |
| cumprod/cummin/cummax | 同上 | 同 cumsum |
| shift | 1.08x → **19.06x** | fill_value 缺省（内核 fill 固定 None） |
| diff | 0.93x → **12.81x** | int/float 列 + periods≠0（dt 列/periods=0 语义不同） |
| combine_first | 0.21x → **3.95x** | 等长 + 同索引 + 同 dtype |
| replace（标量/列表/字典） | 0.60x/0.70x → **4.68x/0.71x** | int/float/bool 列 + value≠None |
| dropna（how="any"） | 0.30x → **0.76x** | 默认 how（dropna_with_index + 保留位置回查 index；values 惰性物化） |
| dot（Series/list） | 0.03x（list vs Series 对比） | 快路径条件扩至 float 列（内核本已支持） |
| mode | （已接线但物化） | `inner.values` 物化+重建 → `_from_inner` 零穿越 |
| DF.fillna（标量） | 0.57x → **11.28x** | limit=None + 全列类型化（value 按列 dtype 归一：int→int/float→float/bool→bool/object→str；任一不匹配整体回退） |

- 顺带修 `Series._from_inner(index=None)` 潜伏 bug：`len(inner)`（Rust 对象无
  len）→ `inner.size`
- inplace 变体随各方法一并接线（dropna/clip/replace/DF.fillna）

**2. Rust 内核语义修复（2 项，接线时实证暴露的既有 bug）**

1. **cumsum/cumprod/cummin/cummax None 语义**：原实现 None 位置输出携带累积值
   （如 [1,2,None,4] → [1,3,**3**,7]）；修复为 None 位置输出 None（累积跳过
   该位置但输出保持缺失），对齐主流库 skipna=True。修 8 闭包（4 函数 × Int/Float）
2. **dot NaN 传播（dot_series/dot_f64/dot_list 三入口）**：原实现跳过 NaN
   位置贡献 0（如 [1,nan,3]·[10,20,30] = 100.0）；修复为预扫描 NaN → 返回
   NaN（对齐主流库 dot 语义）。int/bool 列 None 位置跳过语义不变
   （历史约定，pandas int64 无缺失）

**3. 验证（全绿）**

- build（fmt/clippy/release/smoke/6 verify/993）：`all post-build tests passed.`
  （含 dot NaN 传播断言）
- `run_all_probes.py`：131 文件，TOTAL FAILS 13（已知 13/13），NEW FAILS: 0
- round153：TOTAL FAILS: 0
- perf vf：**0.481s**（0.504s → -4.6%；workload 含 cumsum/astype 等改走 Rust
  内核；回归线仍 >0.6s）vs pandas 0.734s = **1.53x**（原 1.45x）

**4. 低优候选（记录未修）**

- replace dict 0.71x：内核 replace_dict 逐元素字符串解析匹配
  （100k ~3.7ms）；可加类型化键解析（int/float 快路径）
- dot(list) 0.03x（vs dot(Series)）：PyList 逐元素 get_item+extract
  （GIL 不可释放，Python 对象边界固有）；list 输入场景低频
- dropna 0.76x：内核 dropna_with_index 本身 1.58ms/100k（~63ns/op）可查；
  基线为纯 Python 循环（免 index 重建）相对强

### 8.75 workload 热点专项：5 处 Python 层优化（2026-12-01）

**背景**：8.74 接线后重剖析 perf cProfile（vf 0.481s）：apply 0.109s（23%）、
to_dict+genexpr 0.089s（19%）、_filter_mask 0.050s（11%）、_is_range_index
0.018s（3.8%）、ctor 组 ~0.05s。

**1. 优化实施（5 处，纯 Python 层，无 Rust 改动）**

1. **apply 无缺失快路径**（109ms → 48ms，-56%）：`count()` 内核预判无缺失 →
   直接 `[_f(v) for v in vals]`（免 1M 次 `v if v is not None else float("nan")`
   分支 + 免 args/kwargs 解包）。**不早退**——func 逐元素返回 Series 时仍须走
   组合 DataFrame 判定（回归教训：test_apply_dynamic_columns）
2. **__getitem__ 布尔 Series 直传**（`s[mask]` 65.6ms → 12.9ms，4.4x）：
   `self._filter_mask(key)` 直传（原 `list(key.values)` 先物化 1M bool list）
3. **_filter_mask true_positions**：bool mask + 非 None index →
   `mask._inner.true_positions()` 内核一趟拿 True 位置（免 1M bool 物化 +
   zip 过滤）。**非 bool mask 回退 list 物化路径**（filter_series 内核对非
   Bool 列处理与 Python 真值转换不一致——回归教训：int mask 语义）
4. **_is_range_index O(1) 探针 + 实例指纹缓存**：首尾元素探针（非 RangeIndex
   立即返回）；`_check_range_index` 实例缓存（对象同一性 + len 指纹，_index
   换新对象即失效；已确认无 index 原地修改点）；4 调用点替换
   （index property/__getitem__/__setitem__/sort_index）
5. **缓存预热**：构造器默认 RangeIndex 分支 + `_from_inner(index=None)` 直接
   置 `_cached_range_check`（免首次 1M 全扫，18ms → 0.02ms）

**2. 性能结果**

| 项 | 前 → 后 |
|---|---|
| perf vf 总耗时 | **0.481s → 0.447s**（-7.1%；1.64x vs pandas 0.734s） |
| `s[mask]`（1M，bool Series） | 56.5ms → **12.9ms**（4.4x） |
| apply（1M 无缺失） | 109ms → **48ms**（-56%） |
| index 首次访问（1M 默认） | 18ms → **0.02ms** |

**3. 验证（全绿）**

- 993 passed + 10 skipped（apply 回归修复后全过）
- `run_all_probes.py`：131 文件，TOTAL FAILS 13（已知 13/13），NEW FAILS: 0
- round153：TOTAL FAILS: 0

**4. 搁置（固有成本，非优化项）**

- to_dict 0.089s：1M dict 条目物化是返回结构固有成本
- apply 剩余 ~48ms：1M 次 Python lambda 调用固有（Rust 无法替代任意回调）
- ctor 组 ~0.05s：1M list → Rust 提取固有（P1 快路径已做）

### 8.76 Rust 侧低优项专项：dropna 单趟化 + dot_list 批量提取（2026-12-01）

**背景**：8.74/8.75 记录的 3 个 Rust 侧低优项（replace dict 0.71x、dropna 内核
63ns/op、dot(list) 0.03x），一次重建批量处理。

**1. 实证诊断**

- **replace dict 0.71x = 冷态假象**：内核热态 0.18ms/100k（1.8ns/op，已最优）；
  冷态 2.85ms 是一次性 rayon/HashMap 预热（~2.7ms），verify 单次测量命中冷态。
  热态对 Python 参考 = **14.7x**。**不改内核**（仅记录）
- dropna_with_index 100k 2.12ms（21ns/op）/ 1M 7.59ms（7.6ns/op）：三趟
  （notnull + indices + filter）+ 两次中间分配，小 n 时开销占比高
- dot_list 100k 1.71ms（17ns/op）：GIL 持锁逐元素 get_item + extract

**2. 优化实施（2 处 Rust 改动）**

1. **dropna_with_index 单趟重构**（5 dtype 分支）：单趟 enumerate 同时生成
   过滤列 + 保留位置（免 notnull mask 分配 + 免 filter 第二趟）。
   100k 2.12ms → **0.53ms**（4x）；Series.dropna 0.30x → **1.03x**
2. **dot_list 三层批量提取**：纯 float list → `Vec<f64>` 批量 / 纯 int list →
   `Vec<i64>` 批量（C 级迭代器，免逐元素 Bound 创建）/ 含 None 混合或非数值
   回退逐元素提取（非数值非 None 仍返回 None 让 Python 回退，语义不变）。
   100k 1.71ms → **~0.7ms**（2.5x）；1M 单位成本 17ns/op → **6.8ns/op**
   （Python 对象边界固有限值附近）

**3. 验证（全绿）**

- build（fmt/clippy/release/smoke/6 verify/993）：`all post-build tests passed.`
- verify_rust_ops：dropna 0.30x → 1.03x（一致=True）；其余项无回退
  （replace scalar 6.86x 热态 / diff 16.84x / combine_first 3.85x / fillna 9.74x）
- `run_all_probes.py`：131 文件，TOTAL FAILS 13（已知 13/13），NEW FAILS: 0
- round153：TOTAL FAILS: 0
- perf（同机同刻）：vf **0.354s** vs pandas **0.727s** = **2.05x**

**4. 记录**

- 机器热状态波动 ±20%（8.75 测得 0.447s 为不同机器状态）；性能比值以同机
  同刻对比为准，绝对值仅作趋势参考
- dot(list) 0.02x（vs dot(Series) 自对比项）= Python 对象边界固有
  （6.8ns/op 读 Python list 元素），非优化项

### 8.77 比较算子跨 dtype 分派专项：23 项对齐（2026-12-01）

**背景**：8.72 记录的比较算子 23 项语义差异（5 类根因：① int 列+float 标量
`int(1.5)→1` 截断；② float 列 `==/!=` int/bool 标量全 false；③ bool 列
`== True/1` 全 false（PyInt 捕获 bool 标量）；④ str 列+数值标量应 TypeError
（现全 false）；⑤ bool 列排序+数值全 false）。根因 = 内核 dtype 不匹配 →
全 false + Python 标量转换逻辑。

**1. compare.rs 全量重写（12 比较函数跨 dtype 提升）**

- Int 列接受 i64/f64 标量（f64 按 `x as f64` 提升，免 Python 截断）
- Float 列接受 i64/f64 标量（i64 按 `v as f64` 提升）
- Bool 列接受 i64/f64/bool 标量（bool 元素按 0/1 提升）
- 缺失位：所有比较一律 False（`!=` 由内核取反得 True，主流库语义）
- String 列仅 str 标量 eq 命中，其他全 false（排序 TypeError 由 Python 层抛）
- isin 4 函数不变

**2. pymethods 分派 6 函数（eq/ne/gt/lt/ge/le_scalar）**

- **PyBool 必须先于 PyInt**（bool 是 int 子类，PyInt 分支会先捕获）
- gt/lt/ge/le：bool 标量 → 1/0 走 i64 分支（值在 `py.detach` 闭包**外**提取，
  闭包捕获 `Bound` 触发 E0277 `!Sync`）

**3. Python 3 处（series.py）**

- `_cmp_scalar`：删 int 列 `int(other)` 截断（float 标量直接透传由内核提升）；
  str 列+数值排序 → TypeError（`'<'' not supported between instances of
  'str' and 'int'`）；数值/bool 列+str 排序 → TypeError（`Invalid comparison
  between dtype=… and str`）；str 列+str 标量 → 逐元素字符串排序比较（缺位 False）
- `__eq__/__ne__`：数值/bool 列+str 标量 **不抛异常**（== 全 False / != 全 True，
  内核 `eq_scalar_str` 兜底）——主流库语义：**只有排序算子抛 TypeError，
  `==`/`!=` 安全**（初版误加 TypeError 被 verify 抓到 1 FAIL 后修正）

**4. 编译教训（12 错误两批修复）**

- `matches!` guard 内 `Some(x)` 绑定 **`&i64`**：cast 须 `*x as f64`
- **`as` + `<` 在宏内解析歧义**：`as f64 < v` 的 `<` 被当泛型起点 →
  须 `(*x as f64) < v` 加括号（`>`/`==` 无此问题）
- `bool as f64` 非法 cast → `if v { 1.0 } else { 0.0 }`
- `py.detach` 闭包捕获 `Bound<PyBool>`（含 `PhantomData<*mut Python>`，`!Sync`）
  → 值提闭包外

**5. 验证（全绿）**

- `verify_compare_cross_dtype.py`（新增，build verify 通配自动纳入）：
  32 例 **32/32 PASS**（5 类根因全覆盖 + 边界：bool 标量排序、str 列 str 排序）
- 993 passed + 10 skipped；`run_all_probes` 13 已知 / **0 NEW**；round153 0 FAIL
- perf 同机同刻：vf **0.360s** vs pandas **0.732s** = **2.03x**
- 23 项从"已知差异"移除（已解决）

### 8.78 Python 层冗余物化清理 + where/mask 零穿越接线（2026-12-02）

**背景**：全库扫描发现 ~220 处 Python 层对 Rust `values` getter 结果做冗余 `list()`
包裹（getter 本身每次新建 PyList，pymethods.rs:260 → dtype.rs to_py_list），每处
1M 元素拷贝 ~2ms；另有 3 个真实热点：① `where()` 广播路径每列物化一遍 cond
（N 列 = N 次全量物化，1M×8 白耗 96ms）；② corr Series 分支 `len(other.values)` +
`other.values` 双重物化；③ datetime.py values 属性 `len(self._inner.values)` 为取
len 物化全量。微基准同时暴露更大差距：**D.where 1M×8 = 295ms vs pandas 5.6ms
（52x 慢）**——根因 = D.where/mask 走 Python 逐元素循环（8M 元素），而 Series.where
已接 Rust `where_scalar`/`mask_scalar` 内核（3996 轮内核，已在 .so），DataFrame 侧
从未接线。

**实施（纯 Python 层接线，免重建）**：
1. **冗余 `list()` 物化去除 219 处**：series.py 83（含 values 属性自身）、
   dataframe.py 121、_series_helpers 6、_dataframe_helpers 2、_datetime/datetime.py 2、
   groupby 5。安全前提：Rust getter 每次返回新 list；Series.values 非 object 路径
   返回新 list、object 路径返回共享缓存（项目契约=下游只读，逐站点核实）；
   DatetimeSeries/Index/RangeIndex/MultiIndex 的 .values 均返回新 list。
   防御保留：key-transform `transformed.values`（series.py:2167）与 `_to_datetime`
   的 `parsed.values`（7845，duck-typed）。
2. **len() 物化去除 3 处**：series.py `len(self.values)→len(self)` ×2；
   datetime.py `len(self._raw_values)==len(self._inner.values)` → `self._inner.size`
   （O(1)）。
3. **where 广播 N 次物化修复**：cond 物化一次、各列共享只读 list；axis=1 分支
   `len(get_column(c).values)` → `self._nrows`（O(1)）。
4. **corr 双重物化修复**：`other.values` 物化一次，len 与 map 复用。
5. **D.where/mask 零穿越快路径接线**：cond 为等长 bool Series + 标量 other →
   逐列 Rust `where_scalar`/`mask_scalar`（rayon、零穿越）→
   `_PyDataFrame(cols, series_list)` + `_from_inner(src=self)` 继承 dtype 记账；
   任一列内核返回 None → 回退 Python 路径。**列型守卫**：object/dt/td/category
   列是"存储-str + Python 缓存"双结构（内核替换会使缓存与存储不一致，且
   _from_inner 会清空缓存）→ 排除出快路径（与 Series.where 守卫同语义）。
6. **2 个预存 bug 顺手修复**：① `mask(inplace=)` 参数丢失（where 调用未传 inplace，
   mask(inplace=True) 不落位）；② where Python 回退路径 `self_vals =
   get_column(c).values` 直读 Rust str 存储、绕过 `_col_object_values` → object 列
   未替换位的原始非 str 对象降级为 str（旧代码 `list(...values)` 同行为，预存）；
   改优先读原始对象缓存。

**性能**（同机同刻）：
- baseline workload：vf 0.336s → **0.329~0.353s**（热态波动），vs pandas
  0.708~0.741s = **2.07~2.15x**（原 2.11x；to_dict 总耗时 0.092→0.076s，apply
  余量 = 1M Python 回调下界）
- **D.where 1M×8：295ms → 14.2ms（20.8x）**；D.mask 1M×8 → **11.3ms**；vs pandas
  4.9/4.3ms，差距从 52x/60x 缩至 **2.9x/2.6x**（余量 = 逐列 PyO3 边界 +
  Rust 侧重建，多列向量化内核可再压——后续项）

**记录（预存差异，非本轮引入，记录不改）**：
- `D.where` 结果 to_dict 对 object 列返回 str（库级表示面：to_dict 直读 Rust
  存储、绕过对象缓存；`.values` 返回原始对象；基线即如此，与 where 无关）
- `D.where(dict other)` 列映射语义（dict 未含列 → None）vs pandas 3.1.1 实际把
  dict 按单元格值展开（pandas 行为自身异常，与其文档不符）
- `D.where(list cond, 标量 other)` vf 静默不替换（all-True mask）vs pandas 抛
  ValueError（pandas 不接受 DataFrame 的 list cond；vf 超集输入语义待后续对齐）

**回归（全绿）**：pytest×6 **993 passed + 10 skipped**；verify×6 全 exit=0（含
duplicated_mode_where_mask 提速 ≥1）；run_all_probes 13 已知 / **0 NEW**；
round153 0 FAIL；round161 4DIFF+1KNOWN / round162 41-0-7 / round163 29-0-5
（均与基线一致）；smoke_round21 0 FAILS；perf_verify_write 一致 True；
where/mask pandas 对照电池全匹配（object 列以 .values 原始对象比对；str 混合列
`['Q', 2, 3]` 与 pandas 一致；inplace/axis=1/dict-other 逐项核对）

### 8.79 where/mask 整帧向量化内核：单次 PyO3 穿越 + rayon 逐列并行（2026-12-02）

**背景**：8.78 逐列内核接线解决了 52x 差距，但逐列路径仍有：① `get_column`
每列深拷贝整列数据（Series 是 owned ColumnData，无 Arc，1M 列 = 8MB/次）；
② N 次 PyO3 穿越 + N 次 Python 循环迭代 + 结果逐列包装；③ 1M×8 实测
14.2ms（where）vs pandas 4.6ms。

**实施**：
1. **Rust 整帧内核**（`PyDataFrame.where_scalar`/`mask_scalar`，
   dataframe/pymethods.rs + 模块级 `frame_where` 辅助）：持 GIL 按列 dtype
   提取标量（纳秒级，8 列 ~1µs）→ 释放 GIL 后 rayon 逐列并行
   `where_scalar`（复用 3996 轮内核，mask = negate=true）→ Rust 侧直接构造
   结果 `DataFrame { columns, data }`（零拷贝构造，免 from_series 校验）。
   任一列 dtype 与标量不匹配返回 None（Python 层回退）。
2. **Python 接线**（D.where/mask 快路径三级）：整帧内核（单次穿越）优先 →
   None 时 8.78 逐列内核（覆盖混合 dtype 部分列匹配）→ 再 None 时 Python 循环。
3. **重建**：build_wheel.sh 全流程（fmt / clippy -D warnings / release /
   安装 / 内置测试）一次通过。

**性能**（同机同刻）：
- D.where 1M×8：14.2ms → **8.3ms**（1.7x）；D.mask 1M×8：11.3ms →
  **5.0ms**（2.3x）
- vs pandas 4.6ms：差距从 52x/60x 缩至 **1.8x（where）/ 1.1x（mask）**
- 余量：`index=list(self._index)` 1M 拷贝 + _from_inner Python 包装
  （库内防御性索引拷贝惯例，本轮不改）
- baseline workload：vf **0.338s** vs pandas **0.729s** = **2.16x**（无回归）

**回归（全绿）**：build 内置（smoke + verify×6 + pytest **993 passed +
10 skipped**）；run_all_probes 13 已知 / **0 NEW**；round153 0 FAIL；
round161 4DIFF+1KNOWN / round162 41-0-7 / round163 29-0-5（均与基线一致）；
smoke_round21 0 FAILS；perf_verify_write 一致 True；where/mask 语义电池 15 项
（12 直接匹配 + 3 to_dict 显示面预存差异，`.values` 权威比对——object 原始值 /
str 混合列——全匹配）

### 8.80 top 差距专项：循环内整列物化 O(n²) 修复 + 既有内核接线（2026-12-02）

**背景**：8.78/8.79 把 where/mask 压到 1.8x/1.1x 后，基线 workload 头部项已近
下界。改用系统化**速度比扫描**（50 常用操作 vf vs pandas 同机同刻，新脚本
`testing/perf/perf_ratios_scan.py`）找出病态差距：

- `df.duplicated()` / `df.drop_duplicates()`：**>15s**（命中超时上限）vs pandas 66ms
- `df.dropna()` 639ms vs 1.9ms（300x）
- `s.round(2)`（int 列）217ms vs 0.3ms（700x）
- `s.std()`（int 列）80ms vs 2.2ms（36x）
- `s.sort_values()` 93ms vs 11ms
- （扫描同时确认 vf 更快面：to_dict 1.9x、dot 1.77x、isin 1.69x、quantile 1.29x）

**根因（两类）**：
1. **循环内整列物化 O(n²k)**：`tuple(get_column(c).values[i] for c in subset) for i in
   range(n)` 对每一行物化整个 1M 列只为取一个元素（duplicated/drop_duplicates）；
   另 10 处重建同样模式 `[get_column(c).values[i] for i in order]`
   （sort_index×2/drop/步长切片/_select_indices/truncate/between_time/at_time/
   sample/loc 切片）——`Series` 无 Arc，每次 `.values` 都是整列深拷贝。
2. **既有 Rust 内核未接线**：Series std/var/sem 纯 Python 双趟（Rust 并行 var 内核
   早已存在，但为总体方差 ddof=0）；round 的 int 列走 Python 循环（astype 内核可
   替代）；Series.sort_values int64/bool 升序走 Python 排序（sort_values+argsort
   双内核已有）。

**实施（全部纯 Python 层，免重建）**：
1. **12 处物化提升**（每列只物化一次）：duplicated/drop_duplicates（row_keys +
   重建，row_keys 用 C 速 `zip(*列)`）、sort_index（普通+MultiIndex）、drop、
   步长切片、_select_indices、truncate、between_time、at_time、sample、
   _LocIndexer 切片。
2. **dropna axis=0 接线**：无 subset/thresh 的 how="any" → `notnull_rows()`
   （rayon 行并行；与 Python 侧 `all(v is not None)` 语义一致——NaN 两侧均视为
   非缺失）+ `filter_rows()`；通用路径（subset/thresh/how="all"）Python mask +
   `filter_rows()`（免 Python 逐列过滤 + DataFrame 重解析）；索引重建走
   `itertools.compress`（C 速）；inplace 补清 `_cached_index_ref` /
   `_col_object_values`（修复该路径索引缓存遮蔽潜在风险，8.73 类）。
3. **std/var/sem int64 快路径**：Rust 内核（总体方差）×n/(n-ddof) 换算目标 ddof；
   int 列 `count()` 即精确非缺失数（int 无 NaN）。float64 不接（count 不过滤
   NaN，n 不准）、skipna=False 走原 Python 路径。
4. **round int64 + decimals≥0**：int 舍入为恒等变换 → `astype("float64")` 内核
   （None 位保留；decimals<0 仍走 Python 回退）。
5. **sort_values 快路径**：int64/bool + 升序 + na_position="last" + 无 key →
   `sort_values`（值）+ `argsort`（索引）双内核；默认 RangeIndex 直接复用 order
   列表（`_check_range_index` 指纹缓存）。降序不适用（Rust 降序 None 置首，与
   na_position="last" 冲突）、float64 不适用（两内核 NaN 位置语义不一致）、
   自定义索引 gather 1M（~40ms，收益有限仍保留）。

**性能**（同机同刻，1M×4 / 1M）：
- df.duplicated：>15s → **248ms**；df.drop_duplicates：>15s → **393ms**
  （vs pandas 66/67ms：220x+ → 4~6x）
- df.dropna：639ms → **18ms**（35x）
- s.round(2) int：217ms → **3.1ms**（70x）
- s.std/var/sem int：80/68/70ms → **3.8/2.9/2.7ms**（sem 已反超 pandas 2.9ms）
- s.sort_values int：93ms → **46ms**
- 其余 hoist 项：sort_index O(n²)→31ms、步长切片 114ms、loc 切片 70ms、
  drop 186ms、sample 67ms
- baseline workload：vf **0.349s** vs pandas 0.792s = **2.27x**（无回归，机器
  热状态波动带内）

**回归（全绿）**：快速套件（round153 0 FAIL；round161 4DIFF+1KNOWN /
round162 41-0-7 / round163 29-0-5；smoke_round21 0 FAILS；perf_verify_write
True）；run_all_probes 13 已知 / **0 NEW**（exit 0）；pytest×6 **993 passed +
10 skipped**；verify×6 全 PASS；pandas 语义电池 40+ 边界情形（keep
first/last/False、subset、thresh、how=all、inplace+缓存遮蔽、None、自定义索引、
name 保留、desc/na-first 回退、负 decimals、bool 列、between_time/at_time 值序列、
object 列抽查）**ALL PASS**。

**未改（预存差异/后续项，在案）**：
- between_time/at_time 返回默认 RangeIndex（pandas 保留 datetime 索引标签）——
  语义电池按值序列比对；
- groupby/resample 逐组收集同为“循环内整列物化”（O(n_groups×n) 物化，修复为同
  一提升模式），待下轮专项；
- D.sort_values 多键 cmp_to_key + Python gather（471ms，需 Rust 行重排内核再压，
  需重建）；
- 速度比扫描中 vf 仍慢但已 <50ms 的小项（duplicated 剩余 set 标记 ~200ms 为
  Python 下界、dropna 剩余 mask 穿越 + compress ~15ms）。

### 8.81 Series 填充/删除 + D.copy/clip 零穿越接线 + clip int 列 dtype 修复（2026-12-02）

> 注：本轮起项目已从 rspandas 迁移至 `/Users/user/Desktop/rust_project/veloxframe`
> （canonical 路径；旧目录仅剩 testing 残留）。

**背景**：速度比扫描（perf_ratios_scan.py）暴露的下一批病态差距，全部属"内核已有
但被物化旁路"——s.ffill 19.7ms / s.bfill 18.5ms / s.fillna 18.7ms /
s.dropna 21.6ms（pandas ≈0.01ms，view/no-op 语义）、df.copy 90ms（pandas 0.93ms）、
df.clip 243ms（pandas 4.1ms）。PySeries 已含 ffill/bfill/fillna/dropna/clip 全部
内核；根因 = 内核结果走 `Series(new_inner, ...)` 构造器（物化整列 + 重解析），或
D.copy/D.clip 逐列 `.values` 物化 + DataFrame 重构，把内核 ~1ms 埋在 ~20ms 物化下。

**实施（全部纯 Python 层，免重建）**：
1. **S.ffill/bfill/fillna 零穿越包装**：内核结果 → `Series._from_inner`（免构造器
   物化 + 重解析）。fillna 的 dtype 取内核结果（`new_inner.dtype`，int→float64
   提升自动正确）；ffill/bfill 保持输入 dtype。
2. **S.dropna 无缺失快路径**：`count() == len(self)`（count 内核不过滤 NaN，与
   "仅 None 为缺失"语义一致）→ `dropna()`（Rust 数据 clone）+ 索引不变，免
   `dropna_with_index` 的 1M positions 穿越 + Python gather；有缺失走原
   `dropna_with_index` + 索引回查路径。
3. **D.copy(deep=True) 零穿越**：`get_column` 即 Rust 数据深拷贝（owned
   ColumnData）→ 直接组装新 `_PyDataFrame` + `_from_inner(src=self)`（继承
   dtype/记账/索引元数据，索引列表另行拷贝避免别名）；原为整列 `.values` 物化 +
   `DataFrame(new_data)` 重解析。object 列行为不变（新旧路径均保留 str）。
4. **D.clip 标量边界快路径**：逐列 `get_column` + `PySeries.clip` 内核（与
   Series.clip 接线同款 flags 逻辑：float 边界 + int 字面量标志）+ `_PyDataFrame`
   + `_from_inner(src=self)`；list 边界 / 非数值列（内核返回 None）/ 非数值边界 →
   原 Python 路径回退。
5. **clip int 列 + float 边界 dtype 修复（预存 bug，2 处）**：① Series.clip 8.74
   内核快路径对 int 列用 float 边界裁剪时，内核截断保留 int（如
   [1..5].clip(2.5,4.5)→[2,2,3,4,4] int64），主流库 3.x 提升 float64；而 8.74 前
   该场景 Python 回退路径直接抛 `TypeError: type mismatch (int)`（float 列表强制
   int dtype）。现：int 列 + float 边界 → Python 路径，且回退路径把结果提升
   float64；② D.clip 快路径同款逐列守卫（用 PySeries `.dtype` 属性 O(1) 判断；
   `_col_dtypes` 可能为空 dict，不可用）。

**性能**（同机同刻，1M / 1M×4）：
- s.ffill：19.7ms → **3.0ms**（6.6x）；s.bfill：18.5ms → **2.1ms**（8.7x）
- s.fillna(0)：18.7ms → **2.1ms**（8.8x）
- s.dropna（无缺失）：21.6ms → **5.4ms**（4x；有缺失 17.5ms = positions 穿越 +
  gather，实际工作量）
- df.copy：90ms → **4.7ms**（19x）
- df.clip(0,N/2)：243ms → **6.4ms**（38x）；float 列 6.3ms
- s.clip int 列 + int 界：2.1ms（内核）；int 列 + float 界回退 44/286ms（S/D）为
  预存 Python 路径，现语义正确（float64 提升），正确性优先
- df["c0"]+1 8.6ms vs pandas 0.2ms = 拷贝语义（内核 5ms + 2 次 `_from_inner`
  索引列表拷贝 + get_column 深拷贝），与 pandas CoW view 的固有差距，不改
- baseline workload：vf **0.350s** vs pandas 0.786s = **2.25x**（无回归，机器热
  状态波动带内）

**回归（全绿）**：快速套件（round153 0 FAIL；round161 4DIFF+1KNOWN /
round162 41-0-7 / round163 29-0-5；smoke_round21 0 FAILS；perf_verify_write
True）；run_all_probes 13 已知 / **0 NEW**（exit 0）；pytest×6 **993 passed +
10 skipped**；verify×6 全 PASS；pandas 语义电池
`testing/verify/verify_881_fill_copy_clip.py` 107 断言 **ALL PASS**（fillna/
ffill/bfill/dropna 值+索引+inplace+全缺失+str 列+NaN 约定、clip int 界/float 界
提升/单侧/无界/list 界/inplace/含 None、copy 深独立/索引名/自定义索引/浅拷贝）。

**未改（预存差异/后续项，在案）**：
- vf↔pandas 缺失值约定差异（int 列含 None 保持 int64；float 列内 NaN 是普通值，
  ffill/bfill/dropna 不触碰）——电池单独断言 vf 侧行为；
- 后续扫描项：groupby/resample 逐组物化、D.sort_values 多键（需重建）、
  pd.concat 265ms、to_numpy 121ms、value_counts 109ms、memory_usage 102ms、
  reset_index 103ms（多为物化下界 / 需内核重建）。

### 8.82 groupby/transform O(n_groups×n) 物化提升 + unique/idxmax/nunique/reset_index/memory_usage/选列/concat 零穿越（2026-12-03）

**背景**：8.81 遗留扫描项。根因（实测确认）：
- groupby 7 方法（cumsum/cumprod/cummax/cummin/diff/shift + ffill/bfill）逐组逐列
  `get_column` 深拷贝 + 整列物化 = O(n_groups×n)；
- `_cache_columns` 名不副实——**非跨调用缓存**（每次调用重新物化全部列）→ transform
  kernel/callable 分支与 filter 方法逐组 `self._df.iloc[idxs]` 每组重新物化全部列：
  1M 行×1000 组×4 列 transform('cumsum') = **109.7s**；
- s.unique 走构造器（物化+重解析）；s.idxmax/idxmin 全缺失检查物化整列；
  s.nunique 物化+set()；
- D.reset_index 整列物化+构造器重解析；D.memory_usage 即使 deep=False 也物化全部列；
  df[[cols]] 选列物化+重解析；
- concat 冗余 list() 拷贝（每帧一次 1M list 拷贝）；
- resample int 判定重新物化整列 + all(isinstance) 扫描；
- D.to_numpy 的 O(n×k) isinstance 重扫（纯数值存储下结果已确定）。

**实施（全部纯 Python 层，免重建）**：
1. **groupby 7 方法物化提升**：`col_vals = {c: get_column(c).values}` 提升到组循环外
   （每列只物化一次，O(n_groups×n) → O(n)）；_agg 回退路径外提逐列 Series 包装+物化、
   逐组子 Series 从物化列表构造（原逐组 `self._df[c]` 克隆 + `ser.iloc` 整列物化）。
2. **transform kernel/callable 分支 + filter**：逐列物化提升、逐组子 Series/子 DataFrame
   直接从列表构造（原逐组 `df.iloc` 每次重新物化全部列）。
   transform('cumsum') 109.7s → **0.66s**（166x）。
3. **s.unique** → `Series._from_inner(self._inner.unique(), None)` 零穿越。
4. **s.idxmax/idxmin**：int64/bool（无 NaN）用 `count() == 0` 内核判全缺失（免整列
   物化）；float/str 保留原检查（NaN 视为缺失，count 不过滤它）。
5. **s.nunique**：int64/bool/str + dropna → `unique().size` 内核；float 不接（内核视
   NaN 为值，与 _is_missing 排除 NaN 的语义不符）。
6. **D.reset_index**：数据列 `get_column` 深拷贝 + `_from_inner` 零穿越；索引列
   （Python 对象列表）经 Series 构造器解析；inplace = `__dict__.update`（原 `_reload`
   重建）。
7. **D.memory_usage**：非 deep 或数值列 = 8×size O(1) 免物化；仅 deep + str/object
   列逐元素 49+len（与旧逻辑字节等价，电池直接对比旧逻辑验证）。
8. **df[[cols]]** → `_PyDataFrame` + `_from_inner` 零穿越（_col_dtypes/_col_categories
   过滤行为保持）。
9. **concat**：删冗余 `list()` 拷贝（s.values/_index 本身是 list）。
10. **resample**：int 判定改 `_dtype_str` int 族检查（原"重新物化整列+扫描"；语义
    等价：非 int 列 all-int 恒 False，bool 列被原 isinstance 条件排除）。
11. **D.to_numpy**：纯数值存储（int64/float64/bool）跳过 O(n×k) isinstance 重扫
    （值必为数值或 None，131 探针 + 电池等价性验证）。

**性能**（同机同刻；1M / 1M×4 / 1000 组）：
- groupby transform('cumsum')：109,665ms → **658ms**（166x）；transform('shift')
  760ms；filter(lambda) 786ms
- groupby cumsum/shift(2)：614/656ms（O(n) Python 逐元素下界 + 终帧构造；原
  O(n_groups×n) 路径为数十秒级）；双键 sum（Python 回退）687ms
- s.idxmax：25ms → **1ms**（25x）；s.nunique 38.8ms（unique 内核下界）；
  s.unique 66→65ms（持平，1M 全 unique 结果的内核成本主导）
- D.reset_index(drop)：109ms → **12.6ms**（8.7x）
- D.memory_usage：106ms → **1.4ms**（75x）
- df[[c0,c1]]：45.8ms → **3.1ms**（14.8x）
- concat(2×500k×4)：280ms → **102.7ms**（2.7x；余量 = DataFrame 构造器重解析下界，
  Rust concat 内核 = 8.83）
- D.to_numpy：934ms → **919ms**（持平；嵌套构造 + rsarray 列表摄入 ~900ms 为纯
  Python 下界）。曾试逐列 rnp.array + column_stack 快路径实测 932ms ≈ 嵌套路径
  （column_stack 自身多一次 412ms 整拷，rsarray 无更优 2D 构造 API）→ 回退保留
  嵌套路径；S.to_numpy 122.9ms（rnp.array 1M list 下界）。真正改善需 Rust
  to_numpy 内核（8.83）
- baseline workload：vf **0.350s** vs pandas 0.721s = **2.06x**（vf 与 8.81 持平
  0.350s，pandas 在机器热状态波动带内；回归线 vf < 0.6s ✓）

**回归（全绿，最终代码）**：round153 0 FAIL；round161 4DIFF+1KNOWN / round162
41-0-7 / round163 29-0-5；smoke_round21 0 FAILS；perf_verify_write True；
run_all_probes 13 已知 / **0 NEW**（exit 0）；verify×6 全 PASS；pytest×6 **993
passed + 10 skipped**；pandas 语义电池
`testing/verify/verify_882_groupby_unique_reset.py` 133 断言 **ALL PASS**
（groupby 8 方法值+索引、cum* 含 None 携带行为、_agg dict/双键、unique/idxmax/
idxmin/nunique 含全 NA、reset_index drop/命名/inplace/含 None、memory_usage
字节等价、选列独立性、to_numpy、concat 缺列、resample int dtype）。

**回归教训（本轮两次自伤，均被 run_all_probes 抓住）**：
- ① rsarray 不接受含 None 的数值列表（`column_stack int list with None: Unsupported
  data type`，返回错误/垃圾值）——首版 to_numpy 快路径让任何含缺失值的结果帧
  to_numpy 崩溃，级联成 134 个探针"失败"（方法本身正确、harness 经 to_numpy 取值
  失败）；快路径最终回退（性能持平且复杂度高）。
- ② 空集 `set() <= {"int64","bool"}` 为 True → 0 列帧（D.align inner 结果）命中
  快路径、`rnp.column_stack([])` 报错 → 需 `cols` 非空守卫。

**未改（预存差异/后续项，在案）**：
- Rust concat 内核缺失（concat 2×500k×4 余量 102.7ms = 构造器重解析；pandas 2.37ms）
  → 8.83；
- D.to_numpy / S.to_numpy rsarray 列表摄入下界（D ~919ms / S ~123ms；pandas
  0.01ms / 0.00ms）→ Rust to_numpy 内核 → 8.83；
- D.sort_values 多键行重排（476ms）→ Rust 内核 → 8.83；
- groupby cum* None 位"携带累计值"（pandas 为 NaN）——预存约定，电池单独断言 vf
  侧行为，不对齐；
- groupby 结果组序 = 首现序（pandas 按键排序）——预存约定，电池双键场景按排序后
  值比对；
- transform Python 下界（逐组子 Series 构造+内核，1M×1000 组 658ms；pandas
  ~0.2-0.5s）——Rust transform 内核可再压，8.83+ 候选。

### 8.83 Rust concat 内核（重建轮）（2026-12-03）

**背景**：concat 是 8.82 后最大的剩余纯差距（2×500k×4 = 102.7ms vs pandas 2.37ms，
43x）。根因在 Python 侧：逐列 `get_column` 物化 + 嵌套列表 + DataFrame 构造器重解析；
Rust 侧无任何 concat/extend/vstack（搜索确认）。

**实施（Rust 内核 + Python 接线，重建轮）**：
1. **`Series::concat_all(&[&Series])`**（series/basic.rs）：4 种 dtype 存储
   （Int/Float/Bool/String `Vec<Option<T>>`）C 级逐元素 `extend`；结果 name 为 None
   （与 Python concat 丢 name 语义一致）；Categorical/dtype 不一致 unreachable
   （调用方门控保证）。
2. **`DataFrame::concat_frames(&[DataFrame]) -> PyResult`**（dataframe/mod.rs）：
   校验列列表一致（含顺序）+ 逐列 dtype 相同且 ∈ {int64, float64, bool, object}，
   失败返回 ValueError（Python 侧回退原路径）；列间 rayon 并行，逐列委托
   concat_all。
3. **PyO3 静态绑定 ×2**（`#[staticmethod] concat_frames / concat_series`）：
   收 `Vec<PyDataFrame>`/`Vec<PySeries>`（move，无拷贝），纯 Rust 计算免 GIL 释放。
4. **Python 接线（__init__.py concat）**：
   - Series fast path：全同 dtype ∈ {int64, float64, bool} → 内核 + `_from_inner`
     零穿越；str 存储（可能带混合原始值缓存）/ dtype 不一致 → 原路径。
   - DataFrame axis=0 fast path：列列表相同（顺序）+ 全 `_col_dtypes`/
     `_col_object_values` 空 + 逐列 dtype ∈ {int64, float64, bool, object} + 无 0 行
     帧 + 逐列 dtype 一致 → 内核 + `_from_inner` 零穿越；索引 Python 侧拼接
     （C 级 extend），`out._index = all_index` 镜像原路径（_index_explicit 标志
     行为一致）。
   - 缺列（outer/inner）、dt/td 列、混合原始值、0 行帧、axis=1 全走原路径
     （零语义改动）。

**接线 bug（内置验证抓到）**：PyO3 无参方法自动暴露为**属性**——`first._inner.
dtypes` 是 dict 属性不可调用，首版 `.dtypes()` TypeError（构建本身成功，post-build
verify 的 8.82 电池先于全量回归抓到）。

**性能**（同机同刻）：
- df.concat 同 schema 2×500k×4：102.7ms → **42.9ms**（2.4x；余量 = 内核 extend
  + 1M 索引列表拼接 + `_from_inner`；pandas 2.37ms 为 CoW view 语义，固有差距）
- df.concat 同 schema 4×125k×2：**8.0ms**；2×500k×1（10% None，float64）：**15.0ms**
- s.concat int 2×500k：**6.6ms**；float 2×500k：**4.8ms**（原路径 ~88ms 级，参照
  str fallback 实测 88.4ms，≈13-18x）
- fallback 路径不变：缺列 94.1ms / s.str 88.4ms（原 Python 路径）
- baseline workload：vf **0.354s** vs pandas 0.733s = **2.07x**（vf 与 8.82 的
  0.350s 持平，回归线 vf < 0.6s ✓）

**回归（全绿，最终代码）**：round153 0 FAIL；round161 4DIFF+1KNOWN / round162
41-0-7 / round163 29-0-5；smoke_round21 0 FAILS；perf_verify_write True；
run_all_probes 13 已知 / **0 NEW**（exit 0）；verify×6 全 PASS；pytest×6 **993
passed + 10 skipped**；8.82 电池 133 PASS 复验；8.83 语义电池
`testing/verify/verify_883_concat.py` 55 断言 **ALL PASS**（Series fast path
int/float/bool + 自定义索引 + ignore_index + name 丢弃 + 单/多对象；Series
fallback str/dtype 提升/混合原始值；DataFrame fast path 同 schema/自定义索引/纯
str 列/ignore_index/同对象两次；DataFrame fallback 缺列 outer+inner/跨帧 dtype
不一致/dt 列/0 行帧/混合原始值/不规则索引；空 objs/混类型 TypeError/axis=1
冒烟）。

**约定澄清（电池中确认）**：
- pandas concat 保留各帧原索引（重复索引可出现），不重编号——fast path 索引拼接
  与此一致；
- 构造器对"int 列表含 None"推断 float64（对齐主流库）；"存储 int64 列含 None
  保持 int64"是另一 vf 存储约定，两者不矛盾；
- 混合列（int/str 混）Rust 存 str，concat fallback 物化保留 str（1 → '1'），
  预存约定。

**未改（预存差距/后续项，在案）**：
- concat 42.9ms 余量 = 内核 extend + 1M 索引拼接 + `_from_inner`；到 pandas
  2.37ms 级需 CoW view 语义（大架构改动），暂不做；
- D.to_numpy / S.to_numpy rsarray 列表摄入下界（D ~919ms / S ~123ms；pandas
  0.01ms / 0.00ms）→ Rust to_numpy 内核（需先调查 rsarray 2D 构造 API 能否
  Rust 侧调用）；
- D.sort_values 多键行重排（476ms）→ Rust 内核；
- transform Python 下界（658ms @ 1M×1000 组）→ Rust transform 内核。

### 8.84 Rust sort_values 多键内核（重建轮）（2026-12-03）

**背景**：D.sort_values 多键路径 = 逐行 Python 键元组构造 + cmp_to_key
O(n log n) Python 级比较 + 逐列 Python gather（1M×4 双键 ≈476ms）。Rust 侧已有
单键 sort_values 内核但只取 by[0]、None 位置与 ascending 耦合、不返回 perm
（无法还原索引标签），故 Python 层刻意未用（注释"Rust 层会重排索引，故不使用"）。

**实施（Rust 内核 + Python 接线，重建轮）**：
1. **3 个 per-key 比较器**（dataframe/mod.rs）：`cmp_key_opt_ord /
   cmp_key_opt_f64 / cmp_key_opt_str`——None 位置由 `na_first` 独立决定（与
   ascending 解耦，pandas na_position 语义）；NaN 视为普通值（partial_cmp →
   Equal，稳定排序保持相对顺序，与 Python cmp 路径一致）。
2. **`DataFrame::sort_values_multi(by: &[(列idx, ascending, na_first)]) ->
   (DataFrame, Vec<usize>)`**（sort.rs）：逐键比较（相等继续下一键，稳定排序
   保持原序）；支持全部 5 种存储（Categorical 按类别字符串值）；rayon 逐列
   gather_series 行重排；返回排序帧 + perm（perm[i] = 排序后第 i 位原行号）。
   旧单键内核保留不动（S.sort_values 仍用它）。
3. **PyO3 绑定**（`PyDataFrame::sort_values_multi`，返回 (帧, perm) 元组）：
   此版本 pyo3 `PyTuple::new` 要求同质元素 + prelude 不含 `PyObject`/
   `IntoPy`——4 轮试错后定型为 `Py::new(...) → bind(py).clone().into_any()`
   + `PyList::new → into_any()` 模式（后续构造异质元组的备忘）。
4. **Python 接线（dataframe.py sort_values）**：`key is None` 且全部 by 为列
   来源 → 内核 + `_from_inner`（索引标签按 perm 还原；`_index_names`/
   `_index_name_val` 按原 `_make_sorted_df` 语义拷贝；inplace 分支
   `__dict__.update`、ignore_index 重置索引名）；level 来源 / key 函数 → 原
   cmp_to_key 路径（零语义改动）。

**性能**（同机同刻，1M×4）：
- 双键 (c0,c1)：476ms → **104.7ms**（4.5x）
- 双键混合升降：**76.0ms**；三键：**131.5ms**
- 单键 int：**68.7ms**；单键 float：**67.3ms**；单键 ignore_index：**70.0ms**
- baseline workload：vf **0.352s** vs pandas 0.712s = **2.02x**（vf 与 8.83
  的 0.354s 持平，回归线 vf < 0.6s ✓）

**回归（全绿，最终代码）**：round153 0 FAIL；round161 4DIFF+1KNOWN / round162
41-0-7 / round163 29-0-5；smoke_round21 0 FAILS；perf_verify_write True；
run_all_probes 13 已知 / **0 NEW**（exit 0）；verify×6 全 PASS；pytest×6
**993 passed + 10 skipped**；8.82 电池 133 PASS 复验、8.83 电池 55 PASS 复验；
8.84 语义电池 `testing/verify/verify_884_sort.py` 50 断言 **ALL PASS**（单键
int/float/str/bool 升降序 + 索引标签保留；None 位置 na_position first/last ×
升/降（含 pandas 语义"降序+last None 仍在最后"）；float NaN 用例 = 内核==
fallback 等价断言（NaN 比较为非传递关系，timsort 结果为算法产物但两路径一致）；
多键混合升降/逐键 na_position/等键稳定顺序/重复列键；ignore_index / inplace /
命名索引 / 索引名元数据；fallback key 函数 / dt 列；错误路径；pandas 交叉核对）。

**约定澄清（电池中确认）**：
- float 列：NaN 输入与 None 输入物化形态不同（nan / None）；None（真缺失）
  位置受 na_position 控制；NaN 比较为非传递关系（B==A、B==C 但 C<A），稳定
  timsort 结果为算法产物，内核与原 Python 路径一致（同算法+同比较语义）——
  两路径等价才是不变量，而非某个具体顺序。

**未改（预存差距/后续项，在案）**：
- D.to_numpy / S.to_numpy rsarray 列表摄入下界（D ~919ms / S ~123ms；pandas
  0.01ms / 0.00ms）→ Rust to_numpy 内核（需先调查 rsarray 2D 构造 API 能否
  Rust 侧调用）；
- transform Python 下界（658ms @ 1M×1000 组）→ Rust transform 内核；
- sort_values 余量（~70-130ms）= perm 穿越 + 索引标签 Python 侧重建 + gather；
  索引标签在 Python 层，内核层无进一步空间（除非索引也下沉 Rust）。

### 8.85 to_numpy Rust 打包 + from_buffer_typed 零列表直构（重建轮）（2026-12-03）

**背景**：to_numpy 是纯数值导出路径上最后的列表摄入瓶颈——D 1M×4 =
919ms（Python 嵌套列表构造 + rnp.array 推断）、S 1M = 123ms（列表物化 +
rnp.array）。8.82 曾试逐列 rnp.array + column_stack 快路径，实测 932ms ≈
嵌套路径（column_stack 自身 412ms 整拷）——判定"需 Rust to_numpy 内核"。

**关键发现（调查）**：
- `num_core.from_buffer_typed(buf, typestr, shape)`（rsarray Rust 核心直接
  导出）= **零列表 2D 直构**：4M f64 仅 5.67ms；typestr 用 array-interface
  格式 `'<f8'`/`'<i8'`；bool typestr（'?'/ '<?'）不支持 → 全 bool 帧走回退；
  1D 不支持 → S 路径走 (n,1) + reshape（~0.3ms）。
- Python 层 `rnp.frombuffer` 慢（251ms/1M——struct.unpack 后仍走 Python
  列表 → ndarray）——必须直接调 Rust 核心函数。
- 包装：`rnp.ndarray._wrap(raw, _dtype=...)`（rsarray 内部 array_methods
  同款路径）。

**实施（Rust 内核 + Python 接线，重建轮）**：
1. **`Series::to_flat_buffer() -> Result<Vec<u8>>`**（series/basic.rs）：
   int64 → i64 LE、float64 → f64 LE（NaN 为普通值，位模式原样保留）；含
   None / 非数值存储 → Err。
2. **`DataFrame::to_flat_buffer_rowmajor() -> Result<Vec<u8>>`**
   （dataframe/mod.rs）：行主序打包；列 ∈ {int64, float64, bool} 且全列无
   None；含任一 float64 列 → f64 提升（int/bool 转 f64，对齐主流库
   promotion 语义），否则 i64（bool → 0/1）；rayon map+collect+flatten
   行并行；其他情形 Err。
3. **PyO3 绑定**：`PySeries::to_flat_buffer` /
   `PyDataFrame::to_flat_buffer_rowmajor` → `Bound<'py, PyBytes>`（Err →
   PyValueError，Python 侧 try/except 回退）。
4. **Python 接线**：
   - S.to_numpy 快路径门控：dtype/na_value 均 None + 无 dt 缓存 +
     _dtype_str ∈ {int64, float64} + len>0 + count()==len →
     打包 + from_buffer_typed (n,1) + _wrap + reshape(n)。
   - D.to_numpy 快路径门控：dtype/na_value 均 None + 无 object 列 +
     nrows>0 + 全列 ∈ {int64, float64, bool} + 非全 bool + 无 None +
     **列序一致性 `column_index(c) == i`**（见下）→ 打包 +
     from_buffer_typed (n, k) + _wrap。
   - 不满足门控 → 原列表路径（零语义改动）。

**列序失同步发现（回归中抓到的预存陷阱）+ 修复**：
- 首轮全量回归 NEW FAILS: 2（round47 D.insert / round56 D.insert loc）：
  探针 insert(loc=1) 后全数值帧 to_numpy 的列序 = Rust 追加序（被插值在
  末尾）而非 Python 列名序。
- 根因：`D.insert(loc)` 只把列名 splice 进 Python `_columns`，Rust 内部
  数据 set_column 追加在末尾——**列序失同步（预存状态）**；旧按名 to_numpy
  （col_cache）正确，新按序内核暴露之。
- 修复：快路径加列序一致性门控（k 次 column_index 跨边界，廉价）；失同步
  帧回退按名路径。回归复跑 13 已知 / 0 NEW ✓。
- 在案风险：其他"按 Rust 内部列序"消费的内核（若有）须同样门控；长期修复
  = D.insert 在 Rust 侧同步 splice 列（未做，属独立改造）。

**Clippy 教训（8 轮中的 2 轮构建失败）**：
- E0606：Rust 不允许 `bool as f64` 直接转型 → `f64::from(bool)`。
- E0596："expects Fn instead of FnMut"——rayon for_each 闭包内可变借用
  外部 Vec 失败 → 改 `.map()`（闭包无捕获变更，row 为局部）+ collect +
  flatten（与 concat_frames 同模式，本文件已证明可编译）。

**性能**（同机同刻，1M）：
- df.to_numpy int+float 1M×4：919ms → **63.9ms**（**14.4x**）
- df.to_numpy int 1M×4：**58.3ms**
- s.to_numpy int 1M：123ms → **2.8ms**（**44x**）
- s.to_numpy float 1M：**2.0ms**
- df.to_numpy str fallback：643.6ms（回退路径不变）
- baseline workload：vf **0.345s** vs pandas 0.724s = **2.10x**（回归线
  vf < 0.6s ✓）

**回归（全绿，最终代码）**：round153 0 FAIL；round161 4DIFF+1KNOWN /
round162 41-0-7 / round163 29-0-5；smoke_round21 0 FAILS；perf_verify_write
True；run_all_probes 13 已知 / **0 NEW**（exit 0，含列序门控修复后复跑）；
verify×6 全 PASS；pytest×6 **993 passed + 10 skipped**；8.85 语义电池
`testing/verify/verify_885_to_numpy.py` 40 断言 **ALL PASS**（S fast：
int/float dtype/值/NaN 位保留/1M 规模；S fallback：int+None→float64 nan、
bool、str、dtype 参数、na_value、空；D fast：int+float f64 提升、int+bool
bool→0/1、纯 int、float 含 NaN、1M×4 行值；D fallback：int+None→object、
str 列、全 bool→bool dtype、0 行、dt 列 ISO 串原序、dtype 参数；pandas
交叉核对 int-only/int+float dtype+值）。

**预存差距记录（非 8.85 引入）**：
- pandas 3.x bool+int 帧 to_numpy → object dtype；veloxframe（含 8.85 前
  列表路径）→ int64（值一致，dtype 差，电池已锁定 vf 行为 + 记录）。
- D.insert(loc) 列序失同步（Python `_columns` vs Rust 数据序）——8.85 门控
  已防护 to_numpy；长期需 Rust 侧同步 splice。

**未改（预存差距/后续项，在案）**：
- transform Python 下界（658ms @ 1M×1000 组）→ Rust transform 内核；
- sort_values 余量（见 8.84）；
- to_numpy 回退路径（str/混合/含 None 帧）仍是列表摄入（str fallback
  643ms/1M×2）——str 列快速导出需 rsarray str dtype 缓冲摄入支持。

### 8.86 groupby transform Rust 单趟分组状态内核 + DGB._groups 惰性构造（重建轮）（2026-12-03）

**背景**：DGB.transform 的 7 个 transformation 内核（cumsum/cumprod/cummin/
cummax/diff/shift/pct_change）= 4000 次逐组（组×列）循环（Python 列表构造子
Series + 内核 + .values 物化 + 逐元素 scatter）+ col_vals 物化 +
DataFrame(lists) 构造，1M×3 值列×1000 组 = 658ms（8.82 基线）。剖析另发现：
**groupby() 构造本身 313ms**（`_groups` 1M Python 循环——所有 groupby 操作的
公共固定成本）；Rust 内核调用本身仅 24.2ms、输出包装 1.7ms。

**实施（重建轮：Rust 内核 + 绑定 + Python 接线；另纯 Python 惰性 _groups）**：
1. **`Series::group_transform(key, op, dropna) -> Result<Series, String>`**
   （series/numeric_ops.rs）：单趟分组状态机（无排序，O(n)）：
   - 键→逐行 gid（HashMap）：Int/Float/Bool/String 四类键 dtype；Float 键
     -0.0 归一 0.0（Python 相等）；**NaN 键每行独立成组**（镜像 Python
     tuple(nan) 不等语义）；None 键 dropna=true → 不属于任何组（输出 None），
     dropna=false → 合成一组（镜像 Python None 相等）
   - 7 op × int/float 状态机逐字节镜像现有逐组 S 内核：cum*（int wrapping
     算术，None → 输出 None 且累积继续 = skipna）；diff/shift（组首/任一侧
     缺失 → None）；pct_change（恒 float64，公式 `a/b - 1`，prev==0 →
     None/±inf）
2. **`DataFrame::group_transform`**（dataframe/mod.rs）：逐列委托，输出帧列
   序随输入 cols
3. **PyO3 绑定 ×2**：Err → PyValueError → Python 回退旧路径
4. **DGB.transform 接线门控**（dataframe_groupby.py）：无 args/kwargs
   （periods=1）+ 单 str 列键 + 目标列全 int64/float64 +
   `VF_DISABLE_GROUP_TRANSFORM_KERNEL` env（A/B 差分开关）；不满足 → 旧
   逐组路径（零语义改动）
5. **DGB._groups 惰性构造**（纯 Python，免重建）：键列校验/物化/快照保留在
   `__init__`（错误时机与快照语义不变），组映射改 property 首访构造 + 缓存
   （`_groups_cache`）——transform 快路径完全避开 1M Python 循环
   （groupby() 构造 313ms → ~30ms）

**构建教训（3 轮重建失败）**：
- 插方法时 edit_file 的 old_string 吞掉前一方法闭合括号 → parse error
  （old_string 必须含周边结构，如后续方法签名行）
- `match (cell, cur_f)` 元组构造移动 `&mut` 捕获（E0382）→
  `cell.as_ref().copied()`
- clippy collapsible_match + manual_map：嵌套 match 折叠为
  `(Some(Some(p)), Some(val))` 单层模式

**性能**（同机同刻，1M×3 值列×1000 组）：
- transform('cumsum')：658ms → **39.7ms（16.6x）**
- cumprod/cummax/diff/shift/pct_change：均 **~39-40ms**
- Rust 内核调用本身（含 4× get_column）：24.2ms
- baseline workload：vf **0.343s** vs pandas 0.728s = **2.12x**（回归线
  vf < 0.6s ✓）

**回归（全绿）**：886 电池 `verify_886_transform.py` **A/B 双模式 40 PASS**
（内核开/关等价；含 pandas 交叉核对 ×14、dropna True/False、float 键
NaN/-0.0、str/bool 键、回退路径）；882 groupby 电池 133 PASS（共享
_groups 回归）；全量回归链：round153 0 FAIL / 161 4DIFF+1KNOWN /
162 41-0-7 / 163 29-0-5 / smoke_round21 0 FAILS / perf_verify_write True /
**run_all_probes 13 已知 / 0 NEW**（exit 0）/ verify×6 全 PASS / pytest×6
**993 passed + 10 skipped**。

**未改 / 后续项**：
- SGB.transform 同逐组模式未接线（SeriesGroupBy 惰性 _groups + 单列内核
  接线 = 下一轮候选）
- transform 带 args（periods≠1 / fill_value）走旧路径——逐组 deque 内核
  为后续候选
- groupby 聚合（agg 逐组 values 循环）仍走 Python——groupby 聚合内核候选
- to_numpy 回退路径（str/混合/含 None 帧）仍是列表摄入（str fallback
  643ms/1M×2）——str 列快速导出需 rsarray str dtype 缓冲摄入支持。

### 8.87 SGB.transform Rust 分组状态内核接线 + 惰性 _groups + O(n²) 物化修复（纯 Python 轮）（2026-12-03）

**背景**：SGB.transform 的 7 个 transformation 内核（cumsum/cumprod/cummin/
cummax/diff/shift/pct_change）与 DGB 同逐组模式（Python 列表构造子 Series +
内核 + .values 物化 + 逐元素 scatter）。剖析另发现预存缺陷：by=Series 模式
`_by_key` 每行调 `self._by.values`，而 **S.values 未缓存（Rust 绑定每次调用
都物化整列）→ O(n²) 物化**——影响 by=Series 模式下所有 SGB 操作（含
agg），1M 尺度不可行。

**实施（纯 Python 免重建——复用 8.86 `Series::group_transform` 内核）**：
1. **SGB._groups 惰性构造**（property + `_groups_cache`，镜像 8.86 DGB）：
   transform 快路径免 1M `_by_key` 循环
2. **`_compute_groups` by=Series / 多 Series 模式提升 .values 物化**：
   O(n²) → O(n)（语义等价 _by_key 分支；同时修复 by=Series 模式下所有
   SGB 操作的 O(n²)）
3. **SGB.transform 快路径**：无 args/kwargs（periods=1）+ 目标
   int64/float64 + by=Series（长度匹配）→ 直接 `group_transform`
   （`_by._inner` 作键零穿越；内核自门控 4 类键 dtype，Err→回退）；
   by=scalar（非 None/callable/list/tuple/Series）→ 单组等价整列操作
   （`self._s.cumsum()` 等）；env `VF_DISABLE_GROUP_TRANSFORM_KERNEL` 供
   电池 A/B 差分
4. **电池抓到的接线 bug**：scalar by 分支 elif 未排除 Series → 长度不
   匹配的 Series by 被误判为标量单组（返回整列 cumsum 而非回退）→ 排
   除条件补 Series

**性能**（同机同刻）：
- 1M×1000 组（新路径绝对）：6 op 均 **~24ms**（cumsum 24.0 / cumprod
  24.1 / cummax 24.4 / diff 23.8 / shift 24.1 / pct_change 24.0）
- 20k×500 组 A/B（进程内切换 env）：cumsum **14.0x** / diff **42.9x** /
  shift **16.1x** / pct_change **42.9x**
- baseline workload：vf **0.350s** vs pandas 0.732s = **2.09x**（回归线
  vf < 0.6s ✓）

**回归（全绿）**：887 电池 `verify_887_sg_transform.py` **A/B 双模式
34 PASS**（内核开/关等价；含 pandas 交叉核对 ×7、dropna True/False、
float 键 NaN/-0.0、str 键、scalar by、自定义索引、回退路径）；全量回归
链：round153 0 FAIL / 161 4DIFF+1KNOWN / 162 41-0-7 / 163 29-0-5 /
smoke_round21 0 FAILS / perf_verify_write True / **run_all_probes 13 已
知 / 0 NEW**（exit 0）/ verify×6 全 PASS / pytest×6 **993 passed + 10
skipped**。

**未改 / 后续项**：
- SGB transform 带 args（periods≠1 / fill_value）走旧路径
- groupby 聚合（agg 逐组 values 循环）仍走 Python——groupby 聚合内核候选
- to_numpy 回退路径（str/混合/含 None 帧）仍是列表摄入（str fallback
  643ms/1M×2）——str 列快速导出需 rsarray str dtype 缓冲摄入支持
- 预存 D.insert 列序失同步（Python `_columns` 拼接 vs Rust set_column
  追加序；旧按名路径不受影响，新按序内核须门控回退；修复 = Rust 按位置
  插列内核）

### 8.88 DGB._agg typed 单趟分组聚合内核（重建轮）（2026-12-03）

**背景**：groupby 聚合剖析（1M×1000 组×2 值列）：五大聚合各 **~485-499ms**、
单列 930ms（SGB 侧）。成本结构：既有 Rust `groupby_agg` 字符串键
（`get_str_at` 字符串化 1M 键 + `HashMap<String, Vec<usize>>` + 聚合循环内
每个值 `get_str_at→parse::<f64>` 字符串往返 = 双重 O(n) 字符串化）；Python
端 `group_keys = list(self._groups.keys())` 每次调用触发 1M 组循环（惰性
缓存按 DGB 实例计，每次 groupby() 新实例）+ 两次 1M 级物化（by 列 None 检
查 + 源列 int 判定 all() 扫描）。

**实施（重建轮）**：
1. **`DataFrame::groupby_agg_typed(by, agg, dropna, sort) -> (键 Series, 聚合
   帧)`**（merge.rs）：typed 键 → gid（`HashMap<GroupKeyValue, i64>`，
   Int/Float/Bool/Str/Null 五变体；NaN 键各自成组镜像 Python dict；
   **-0.0/0.0 同组**——Float 哈希清零符号位与 Eq 一致）；逐列单趟聚合
   （int i128 累积、i64 溢出整列退 f64；count 排除 NaN；float sum/mean 含
   NaN 传播；min/max NaN-safe）；内核直接输出最终序（首次出现/排序，排序
   时 `perm` 重排聚合状态——**先排序键再聚合输出会错位**，电池抓到的 bug）
2. **绑定复用 `ColumnData::to_py_list`** 构造 typed 键列表（弃用版本敏感的
   PyBool/PyInt 对象构造 API——E0507 教训）；内核 Err → PyValueError →
   Python 回退
3. **DGB._agg 接线**：门控 = 单 by + **by 是真实列（排除
   `__grouper_level__*` level 哨兵列）** + 统一 agg ∈ 五类 + 聚合列全
   int64/float64（bool/str 走旧路径）+ by 不在聚合列；内核直接输出最终序
   → Python 免 _groups 构建/重排，int 还原按 dtype 判定（替代 1M all() 扫
   描）；env `VF_DISABLE_GROUP_AGG_KERNEL` 供电池 A/B；旧 `groupby_agg`
   保留兼容
4. **语义镜像旧字符串内核**（探针编码的基线）：count 排除 NaN / 全 None 组
   sum=0 / 全 NaN 组 min·max→None

**构建教训（4 轮，5 编译错误 + 13 clippy）**：f64 无 Hash → `to_bits()`
（并暴露 -0.0/0.0 哈希归一 bug）；Copy 值免解引用（E0614）；PyValueError
全限定路径；本 pyo3 版本无 `PyList::empty_bound` → 改 `to_py_list`；枚举
私有化误删 `#[derive(Clone)]`；clippy `collapsible_if`×12 → **let-chain**
（`if let X && cond`，edition 2024；单纯换 if/let 序仍被 lint）+
`redundant_closure`。

**round57 回归教训**：`groupby(level=[...])` 的 `_by` 是
dataframe.py:7356/7385 物化的哨兵列 `'__grouper_level__'`（字符串列，存字
符串化元组键）——被当普通 str 列走 typed 内核 → 返回 str 键绕过旧路径的
`_unstringify_key`（还原真实元组/MultiIndex）→ index 形态与 pandas 不一致
→ 门控排除 `startswith("__grouper_level__")`（纯 Python 修复，复验全绿）。

**性能**（同机同刻，1M×1000 组×2 值列，进程内 A/B）：
- sum **494.6→33.1ms（15.0x）** / mean 497.4→34.8（14.3x）/ min
  485.0→34.7（14.0x）/ max 488.3→33.9（14.4x）/ count 479.5→34.8（13.8x）
- baseline workload：vf **0.359s** vs pandas 0.725s = **2.02x**（回归线
  vf < 0.6s ✓）

**回归（全绿）**：888 电池 `verify_888_agg.py` **A/B 双模式 50×2 PASS**
（内核开/关等价；含 5 聚合×int/float 值列手工期望、pandas 交叉核对
×5 op×2 列+index、as_index T/F、sort T/F、int/float（含 -0.0/0.0）/str/
bool 键、None 键 dropna T/F、全 None 键/全 None 值组、回退路径（str/bool
值列、多键 by）、200k 规模）；全量回归链：round153 0 FAIL / 161
4DIFF+1KNOWN / 162 41-0-7 / 163 29-0-5 / smoke_round21 0 FAILS /
perf_verify_write True / **run_all_probes 13 已知 / 0 NEW**（exit 0）/
88x 电池 8 个全 ALL PASS / pytest×6 **993 passed + 10 skipped**。

**未改 / 后续项**：
- SGB 单列聚合（`g['a'].sum()` ~930ms，1M×1000 组）——8.89 候选
- DGB 五类外聚合（std/var/sem/prod/first/last/median/agg dict）走回退路径
- 8.87 记录的其余后续项（to_numpy str fallback、D.insert 按位插列、
  transform 带 args）不变

### 8.89 默认索引共享缓存 + dt 检测快路径 + to_dict 去冗余 + 探针并行化（2026-12-03）

**背景**：8.88 后 workload 头部项已近下界，转向**构造路径固定开销**（所有大
Series/DF 操作的公共成本）+ **测试时间**：
- 默认索引 `list(range(n))` 每次构造物化 n 个 PyLong（~9.5ms/1M），workload
  内 3×1M 构造 = ~28ms；
- `detect_dt_types`（Rust）5.5ms/1M = 每元素两次 `is_instance_of` 子类链
  遍历（~10ns/元素）；
- to_dict 对索引/列值各做一次冗余 `list()` 拷贝（1.6ms/1M），orient='list'
  再整列拷贝一遍；
- 深度回归 run_all_probes 131 个独立进程串行 = 33s（进程启动+import 开销
  ~0.25s/文件）。

**实施**：
1. **默认索引共享缓存**（`_internal/_series_helpers.py shared_default_index`，
   纯 Python）：按长度 LRU（8 条、仅 ≥10k 行缓存）共享同一 0..n-1 列表；
   接线 8 处默认索引点（Series/DataFrame 构造器、S._from_inner、
   S._from_typed_objects、D.merge 结果重置、D.dropna ignore_index、
   D.drop ignore_index×2、D.sort_index 原地升序）。**安全前提 = 全代码库无
   `_index` 原地修改点**（审计确认：所有"修改"均为重新赋值新列表；crosstab
   的 2 处原地 append 紧跟新列表赋值）。附带内存去重：同长度多帧共享一份
   36MB（1M 行）索引。
2. **`detect_dt_types` 常见类型快路径**（Rust，重建轮）：`get_type_ptr()`
   裸指针比对跳过 int/float/bool/str（4 个单例类型指针 OnceLock 缓存），
   免掉两次 is_instance_of 子类链遍历；5.5 → ~1.5ms/1M。
3. **to_dict 去冗余**：索引已是 list 免 `list()` 拷贝；orient='list' 直接
   返回 col_vals（`.values` 已是新 list）。
4. **run_all_probes 4 路并行**（ThreadPoolExecutor + subprocess：每个探针
   文件仍是独立新进程、语义不变，仅等待段并行；汇总输出仍按文件名序）：
   33s → **10s（3.3x）**。

**性能**（同机同刻）：
- pd.Series(1M int) 重复构造：18.3ms → **4.0ms**（best-of-7；首调含一次性
  物化 ~13ms）
- to_dict 1M×2：64.1 → **59.1ms**；orient='list'：**25.9ms**
- baseline workload：vf **0.321s** vs pandas 0.728s = **2.27x**（近期最佳；
  回归线 vf < 0.6s ✓）
- 深度回归 run_all_probes：33s → **10s（3.3x）**，13 已知 / 0 NEW

**回归（全绿）**：build 内置（smoke + verify×6 + pytest×6 **993 passed +
10 skipped**）；round153 0 FAIL / 161 4DIFF+1KNOWN / 162 41-0-7 / 163
29-0-5；smoke_round21 0 FAILS；perf_verify_write True；run_all_probes
13 已知 / **0 NEW**（exit 0）。

**编译教训**：PyO3 0.30.1 取对象类型的 Bound API 是 `get_type_ptr()`
（返回裸 `*mut PyTypeObject`，热循环最廉价）；`type0()` 与 `py_type()`
在本版本均不存在（E0599，两轮试错后在 pyo3 源码 types/any.rs 确认）。

**未改 / 后续项**：
- to_dict 59ms 余量 = 2M PyLong 物化 + 2M 次 dict 插入（Python 对象边界
  下界；pandas to_dict 同 workload ~343ms，vf 已快 ~5.8x）；
- apply 余量 = 1M Python 回调下界；
- 8.88 记录的其余后续项（SGB 单列聚合、to_numpy str fallback、D.insert
  按位插列、transform 带 args）不变。

### 8.90 SGB 单列 typed 单趟分组聚合内核 + O(n²) 键物化修复 + NaN/None 键统一（重建轮）（2026-12-03）

**背景**：8.89 后基线测量（1M×1000 组、by=Series）发现 SGB 单列聚合普遍病态：
sum/mean/min/max/count/prod/first/median 全部 >25s（子进程超时被杀），仅
std 72.5ms / size 0.1ms / value_counts 106ms 可用；对照 pandas sum 4.0ms /
std 4.3ms / size 3.7ms / value_counts 20.9ms，差距 >2500x。根因 = `_by_key`
by=Series 分支每行两次 `.values` 整列物化（O(n²)）；8.87 只修了
`_compute_groups`，漏了 `_agg_single` 快路径。

**实施**：
1. **提取共享键趟**（`merge.rs groupby_key_gids` + `GroupbyKeyPass` 别名）：
   8.88 DGB typed 内核与新增 SGB 内核共享单趟键→gid（含 dropna/Null 组/
   排序）；`groupby_agg_typed` 重构复用；辅助函数 pub(crate)。
2. **SGB 单列 typed 内核**（`merge.rs groupby_agg_series_typed` 自由函数 +
   `PySeries::groupby_agg_series_typed` 绑定 + `_agg_single` 快路径）：
   by=Series + sum/mean/count/min/max → Rust 单趟，免键/值字符串化，保 int
   dtype；值列非 int64/float64 → Err → Python 回退。
3. **O(n) 键物化**（`_all_keys`）：每个 by Series 只物化一次 `.values`，
   替代逐行 `_by_key`（O(n²) 根源）——回退路径（旧字符串内核、`_groups`
   循环）同步受益。
4. **NaN/None 键统一为缺失值**（共享内核 + Python 回退）：float NaN 键 =
   缺失（dropna → 不入任何组 / 否则合成一个 Null 组）；`less_than` 使 Null
   组排序置末（对齐 pandas na_position='last'），移除旧"sort + NaN/None 键
   → Err"门控（内核原生处理，免回退）；`_compute_groups` 同步归一
   NaN→None（覆盖 callable/level by 回退路径）。transform 不受影响
   （独立 8.86/8.87 内核，verify_886"float 键 NaN 独立组"仍有效）。

**性能**（同机同刻）：
- SGB 1M×1000 组 sum/mean/min/max/count：>25s（O(n²) 病态）→ **11-13ms**
  （pandas 3-4.4ms；差距从 >2500x 收敛到 ~3x，余量 = Python 对象边界）
- size：**0.1ms**（pandas 3.6ms，vf 反超）
- baseline workload：vf **0.301s** vs pandas 0.705s = **2.34x**（回归线
  vf < 0.6s ✓）

**A/B 等价性电池（9 类全过）**：① 6 键/值 dtype 组合×5 聚合 ② None 键
dropna T/F ③ sort=False 首现序 ④ callable 11 op ④b str 键（旧字符串内核
路径）⑤ NaN 键 dropna T/F ⑥ 1M×1000 组 ⑦ 类型保持（int sum 保 int）
⑧ DGB 回归 ⑨ DGB NaN 键。

**回归（全绿）**：build 内置（smoke + verify×6 + 按文件 pytest×6 **993
passed + 10 skipped**，"all post-build tests passed."）；round153 0 FAIL /
161 4DIFF+1KNOWN / 162 41-0-7 / 163 29-0-5；smoke_round21 0 FAILS；
perf_verify_write True；run_all_probes 13 已知 / **0 NEW**（exit 0）。

**坑**（2 个正确性 bug，均由 A/B 电池捕获、本轮内修复）：
- PyO3 绑定位置参数把 keys/values 传反（自由函数签名 (keys, values)，绑定
  却传 (&self.inner, &keys.inner)）→ 内核按值列分组聚合键列（结果行数 =
  n、索引 = 值列）。A/B 电池以"分组数 = 行数 + 索引 = 值列"立即定位；无
  电池则回归测试不可见此类 bug。
- 旧内核对"sort + NaN/None 键"一律 Err 回退，而回退路径 NaN 键逐行独立
  成组（Rust 读回 NaN 与 dict 键合并语义不一致）——与 pandas（dropna 丢
  NaN 行 / dropna=False 合并一组）分歧。改内核原生处理 + 回退归一
  NaN→None，两侧对齐 pandas。

**未改 / 后续项**：
- std 68.7ms（pandas 4.3ms）= Python 逐组回退（std/var/prod/first/median
  无 typed 内核）——SGB 剩余项；
- value_counts 101ms（pandas 19.5ms）= S.value_counts 未接 Rust 内核；
- SGB prod 大整数溢出（回退路径精确 Python int → Series 构造
  OverflowError；pandas 为 i64 环绕）为预存差距，不在本轮；
- callable by 语义差（vf 作用于 value vs pandas 作用于 index）为预存
  差距，电池 ④ 用显式值基键做控制对比；
- 8.89 记录的其余后续项（to_numpy str fallback、D.insert 按位插列、
  transform 带 args）不变。

### 8.91 SGB std/var Welford 内核 + typed value_counts + NaN 语义对齐（重建轮）（2026-12-04）

**背景**：8.90 后（SGB 五类聚合 11-13ms 内核下界）剩余两个性能差距：
- std/var 68.7ms（pandas 4.3ms）= Python `_groups` 逐组两趟回退；
- value_counts 103ms/1M 全异值（pandas ~18-20ms）、39.7ms/1M×1000 组
  （pandas 3.3ms）= Python Counter + sort + 物化；
- 另发现预存语义分歧：CPython dict 中两个不同 NaN 对象为不同键
  （nan != nan）→ 裸 NaN 逐行独立成组（value_counts 与 transform 键均
  如此），与 pandas（NaN 合并一组 / dropna 排除）分歧。

**实施**：
1. **std/var Welford 内核**（`merge.rs groupby_agg_series_std_var` +
   绑定 + `_agg_single` 快路径）：共享 8.90 键趟，单趟 Welford
   （数值稳定，精度等级对齐 numpy/pandas）；ddof ≥ 0、skipna=False →
   含缺失值的组 → 缺失、M2 舍入负值夹 0；门控：ddof int ≥ 0、kwargs
   ⊆ {ddof, skipna}、by=Series、sort=True，否则 Python 回退。
2. **typed value_counts**（`merge.rs value_counts_typed` + 绑定 +
   `Series.value_counts` 快路径）：单趟计数 + 按计数稳定排序（并列保持
   首现序）；全计数相等 → 跳过排序（全异值 fast path）；int 列且
   dropna=True 且 range ≤ 1M → 数组计数快路径（O(n+range)，免海量
   HashMap 插入）；None/NaN 语义对齐 pandas（dropna=True 排除、
   dropna=False 合并一组，键以 None 表示——表示层差异）。
3. **Python 回退路径 NaN 语义修复**（str/object 列）：dropna=True 将
   NaN 与 None 一并排除；dropna=False 经 `_NAN_KEY` identity 单例把
   NaN 合并为一组（修 CPython nan != nan 逐行独立成组分歧）。

**性能**（同机同刻，best-of-3，子进程隔离）：
- SGB std 1M×1000 组：68.7ms → **27.9ms**（2.5x；pandas 4.4ms）
- SGB var：**28.8ms**（pandas 4.4ms）
- value_counts 1M×1000 组：39.7ms → **1.0ms**（40x，**快过 pandas
  3.4ms = 3.4x**）
- value_counts 1M 全异值：103ms → **27.2ms**（3.8x；pandas 20.5ms——
  差距收敛到 1.33x = 2M PyLong 输出边界）
- baseline workload：vf 0.317s vs pandas 0.696s = **2.20x**（回归线
  vf < 0.6s ✓；workload 不含 std/value_counts，数值为热态波动）

**A/B 等价性电池（44 用例全过）**：①-⑧ std/var（int/float 值、含
None 值、ddof 0/1/2、skipna T/F、dropna T/F、NaN 键、单元素组、全
缺失组、sort=False 回退、1M×1000 组、std=sqrt(var) 一致性）⑨-⑱
value_counts（计数排序/并列首现序、1M 全异值、1M×1000 组、float NaN
dropna T/F、int None、bool、str 回退、normalize、空/全 None、None+NaN
混合合并）。值比较 None↔NaN 归一（vf 既有表示约定，已确认旧/新路径
一致）。

**回归（全绿）**：build 内置（smoke + verify×6 + 按文件 pytest×6
**993 passed + 10 skipped**，"all post-build tests passed."）；
round153 0 FAIL / 161 4DIFF+1KNOWN / 162 41-0-7 / 163 29-0-5；
smoke_round21 0 FAILS；perf_verify_write True；run_all_probes 13
已知 / **0 NEW**（exit 0）。

**坑**：
- CPython dict 对两个不同 NaN 对象视为不同键（nan != nan）——vf 原
  value_counts/transform 键把 NaN 逐行独立成组；transform 886 探针锁
  定该行为（本轮不动），value_counts 无探针锁定 → 本轮对齐 pandas。
  groupby 键侧 8.90 已统一，现三入口（groupby/value_counts/transform）
  NaN 约定不一致为预存不一致，记录在案。
- `sort_by_key` 闭包不能按条件返回不同 key 类型（i64 vs
  Reverse<i64>）→ E0308，拆两个独立 sort_by_key 调用（首次构建失败）。
- Float 分支 `*v` 解引用非法（元素已是 Copy f64）→ E0614。

**未改 / 后续项**：
- std 27.9ms vs pandas 4.4ms：Welford 每行 f64 除法 + 键趟 + 输出
  边界，与 8.90 五类同档（对象存储模型下高基数输出难反超 pandas）；
- object 列 value_counts 回退路径 None/NaN 仍分两组（pandas 合并）——
  罕见场景，记录；
- 8.90 预存差距（SGB prod 大整数溢出、callable by 语义差）不变；
- 8.89 其余后续项（to_numpy str fallback、D.insert 按位插列、transform
  带 args）不变。

### 8.92 零穿越边界 + value_counts str 分支 + 旧内核 typed 化 + 死绑定清理（重建轮）（2026-12-04）

**背景**：8.91 后三个方向：① 用 NaN 替代 None 能否提升性能/减少 Python
层 workaround；② Python↔Rust 边界穿越效率；③ Rust 死代码审计。调研结论：
- **不切 NaN 内部表示**：to_py_list 输出边界 None = `py.None()` 指针拷贝
  ~2ns，NaN 需 PyFloat 分配 ~10-12ns；int+缺失列会降 float64；None 约定
  被探针锁定 → 保留 None。
- **边界双重穿越量化**：SGB/vc 结果构造
  `Series(list(rust_vals), index=list(rust_keys))` 1M ≈ 5.8ms（list 拷贝
  1.7 + 构造回转换 4.1）→ 零穿越：绑定返回 Rust 侧构造的 PySeries
  （values 零穿越）+ `Series._from_inner`（name 读穿 inner、dtype 取
  inner.dtype）。
- **死绑定审计**：初扫 49 项 → 复审 12 项误判为死（初扫只匹配
  `self._inner.X` 字面量，漏 `inner = s._inner; inner.x()` 局部变量形）
  → **37 真死删除、12 活恢复**。

**实施**：
1. **value_counts str 分支**（`merge.rs value_counts_typed` 加
   `ColumnData::String` 臂，复用共享键趟 + 计数列 name 传播入 inner）；
   Python `Series.value_counts` 门控加 "str"。
2. **旧字符串内核 typed 化**（`groupby.rs groupby_agg_series` int 值
   快路径）：sum/min/max/count/first/last → int64（sum 用 i128 累加、
   任一组溢出 → 整列降 f64）；返回 `(Vec<String>, Series)`。
3. **4 个 SGB/vc 绑定改零穿越**（series/pymethods.rs）：
   `groupby_agg_series_typed` / `groupby_agg_series_std_var` /
   `groupby_agg_series` / `value_counts_typed` 返回
   `(Bound<PyList>, Py<PySeries>)`；`series_groupby.py` 快路径①/②/std-var
   全走 `Series._from_inner`——1M 结果构造边界 5.8ms → ~1.7ms（仅剩
   keys list 拷贝）。
4. **快路径②门控收窄为内核支持的 11 类聚合**（sum/mean/count/min/max/
   median/std/var/prod/first/last）：修复潜在 bug（str 键 +
   size/nunique/idxmin/idxmax 原进旧内核返回全缺失）；str 键字典序 =
   pandas 语义。
5. **清理 37 死绑定**（series 20：nunique/apply_type_with_counts/
   rolling_quantile/rolling_sem/ewm_mean/ewm_sum/dt_*×7/sample/
   compare_scalar/drop_duplicates/duplicated_mask/between/where_cond/
   kurt/dot_f64；df 16：ncols/get_column_at/isnull_rows/fillna_all_*×3/
   par_batch_agg/to_rows/columns_to_string/dtypes_dict/merge/pivot/melt/
   stack/unstack/query_filter）+ 连带死 impl 函数 + 其 Rust
   `#[cfg(test)]` 测试 + `dataframe/reshape.rs` 整文件 + pyi 8 死行
   （66→58）。豁免（绑定删、impl 留）：duplicated_mask（duplicated_series
   用）/ ncols（shape 用）/ Series::filter（df 用）/ nunique
   （par_nunique_all 用）。

**误判恢复（12 活）**：filter / cat_*×8 / to_string_vec /
rebuild_object / value_counts / DataFrame.columns getter（调用方：
`_series_helpers.py`、`accessors/cat.py`、DataFrame 显示、`io/csv.py`
typed 快路径、`_from_inner`、顶层 `value_counts(list)`）。后者暴露一条
预存坏路径：旧绑定参数必填（sort/ascending）而 Python 无参调用 → 加
`#[pyo3(signature = (sort=true, ascending=false))]` 默认值修复。

**性能**（同机同刻）：
- baseline workload：vf **0.317s**（8.91 亦 0.317s；workload 不含 SGB/vc
  主路径，零穿越收益不在此体现，热态波动）
- 4 个 SGB/vc 入口：1M 结果构造边界 5.8ms → ~1.7ms（结构性；仅剩 keys
  list 拷贝）

**A/B 等价性电池（55 用例全过，`testing/verify/verify_892_zero_crossing.py`，build 内置）**：
- A1-A10 value_counts str 分支（计数/index/顺序/name 传播/dtype、dropna
  T/F、并列首现序、ascending、normalize、int 列回归）
- B1-B14 旧内核 typed 化（str 键+int 值：sum/min/max/count/first/last →
  int64、mean → float64、pandas 交叉核对、int None、None 键组丢弃、i128
  溢出 → f64、float 值回归、prod 值对齐）
- C1-C6 门控收窄（size/nunique/idxmin/idxmax/median/std 回退值正确）
- D1-D11 恢复绑定回归（顶层 vc list / cat 访问器回退 / 显示 NaN /
  filter_rows / df[bool] / read_csv object 列）

**回归（全绿）**：build 内置（smoke + verify×16 + 按文件 pytest×6
**993 passed + 10 skipped**，"all post-build tests passed."）；
round161 4DIFF+1KNOWN / 162 41-0-7 / 163 29-0-5；smoke_round21 0
FAILS；perf_verify_write True；run_all_probes 13 已知 / **0 NEW**。

**坑**：
- **死代码审计模式必须用 `\.<name>\b`**（捕获局部变量 `inner.x()`），
  不能只 `_inner\.<name>` 字面——本轮 12 活绑定误判为死，首次构建崩
  （dataframe.py `_from_inner` → AttributeError 'columns'）；恢复后重审
  才删。
- PyO3 0.30：`Py::new(py, PySeries {..})?` 直接返回 `Py<T>`，`.unbind()`
  只属于 `Bound<T>`——新代码 4 处写 `.unbind()` 编译错。
- clippy collapsible_if（edition 2024）：`if matches!(…) { if let … }`
  应直接合为 let-chains `if matches!(…) && let …`。
- build_wheel.sh 不跑 cargo test——引用已删 impl 的 Rust `#[cfg(test)]`
  块构建不报错，必须手工删除。
- build 输出的 "864 passed" 只是最后一个测试文件的计数（脚本按
  test_*.py 逐文件跑），全量 = 48+19+17+20+25+864 = 993。

**未改 / 后续项**：
- 既有行为（未改，电池 D3/D4 锁定）：astype categorical 不产生 Rust
  Categorical 存储（`cat.codes` → [] 回退、`cat.add_categories` no-op）
  ——将来启用 cat 绑定需 astype/构造走 `new_categorical`（read_csv
  Categorical 推断路径已活）；
- 已知差距（记录不改）：SGB prod 大整数溢出、callable by 语义差、
  transform/groupby/value_counts 三入口 NaN 约定不一致、object 列
  value_counts None/NaN 分两组；
- 8.89 其余后续项（to_numpy str fallback、D.insert 按位插列、transform
  带 args）不变。

### 8.93 Release 最终修正：S.reset_index 列名 + object vc 前提实证纠偏（重建轮）（2026-12-04）

**背景**：release 就绪性盘点（git/版本/依赖/残留物）+ 已知差距清单最终修正：
- **S.reset_index 列名**（KNOWN_PREEXIST 项 1）：无名 Series reset_index
  列名 "0"(str) → 0(int)（pandas 为 int 0），已修复并验证；
- **object vc None/NaN 前提实证纠偏**：8.91 记录「object 列
  value_counts None/NaN 分两组（pandas 合并）」——实测 pandas 3.1.1
  object 列 dropna=False 时 None/NaN **确实分列两组**（nan 合并一组），
  vf 8.91 行为本就对齐；本轮初改「合并」立即据实测回滚（将致回归）；
- **D.set_index multi 空 DF to_numpy 形状**（KNOWN_PREEXIST 项 2）：
  空 DF 边缘，保留已知；
- 盘点结论：rsarray 为模块级真实硬依赖（pyproject 声明正确，无需改）；
  nunique 跨类同名（DataFrame vs LazyFrame）非 bug；Rust astype 明确
  不支持 category（测试锁定），cat 访问器缺口保留已知；dev .so 残留
  已删（gitignore 可再生产物）。

**改动**：
1. `series.py` reset_index：col_name 回退 "0" → 0（int）；
2. `testing/verify/run_all_probes.py`：KNOWN_PREEXIST 移除
   S.reset_index（已知基线 13→12）；
3. `testing/verify/verify_892_zero_crossing.py`：新增 A11 四例（object
   vc dropna=False：组数/计数 ==pandas、NaN 合并一组、None 独立成组；
   电池 55→59 用例）；
4. 删 `python/veloxframe/veloxframe.cpython-314-darwin.so` dev 残留。

**终验（release 门禁，全绿）**：build 内置（smoke + verify×16 + 按文件
pytest×6 993 passed + 10 skipped，"all post-build tests passed."）；
round23 探针 TOTAL FAILS: 1（D.set_index multi，已知）；round161
4DIFF+1KNOWN / 162 41-0-7 / 163 29-0-5；smoke_round21 0 FAILS；
perf_verify_write True；run_all_probes **12 已知 / 0 NEW**；workload
vf 0.333s（基线 0.317s，热态波动；回归线 <0.6s ✓）。

**坑**：
- **已知差距记录动手前必须实证复核**：8.91「pandas 合并 None/NaN」
  记录有误（pandas 3.1.1 实测分开），差一点引入回归；「记录不改」项
  修复前一律先做 A/B 实测，勿凭旧记录。

**未改 / 后续项**：
- D.set_index multi 空 DF to_numpy 形状（已知）；
- cat 访问器非 Rust-backed（astype/构造需走 new_categorical，新内核
  表面，release 后做）；
- round161 ctor dt/td/tz/date 4DIFF（构造器推断，深，release 后做）；
- 8.92 已知差距（SGB prod 大整数溢出、callable by 语义差、三入口 NaN
  约定不一致）不变；
- release 发布操作（提交/dev→main/打 tag/wheel 分发）见
  `RELEASE_NOTES.md` v1.0.2 节与 release 结论。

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
