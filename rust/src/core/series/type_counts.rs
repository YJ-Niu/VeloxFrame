//! apply(type) 的类型名计数：单趟统计各元素类型名（不生成任何 PyObject）。
//!
//! 对纯类型列（Int64/Float64/Bool）：类型 100% 确定，直接 O(1) count()。
//! 对 String/Object 列：并行分类（int/float/bool/str/other）+ 计数。

use rayon::prelude::*;

use crate::core::dtype::ColumnData;
use crate::core::series::Series;

impl Series {
    /// 仅统计各元素的 Python type 名称计数（不生成任何 PyObject、不填 Vec），
    /// 用于 apply(type).value_counts 短路。
    ///
    /// 返回按 count 降序 + 名字升序排好的 (type_name_vec, count_vec)。
    /// None 位置不计入（dropna=True 语义）。
    pub fn type_counts_only(&self) -> (Vec<String>, Vec<usize>) {
        // ---------- 纯类型快速路径：0 次循环，直接 count() ----------
        match &self.data {
            ColumnData::Int(_) => {
                return build_sorted_pairs(&[("int", self.count())]);
            }
            ColumnData::Float(_) => {
                return build_sorted_pairs(&[("float", self.count())]);
            }
            ColumnData::Bool(_) => {
                return build_sorted_pairs(&[("bool", self.count())]);
            }
            _ => {}
        }

        // ---------- String/Object 列：并行分类 + HashMap 计数 ----------
        if let ColumnData::String(v) = &self.data {
            // 阶段一：脱离 GIL 并行分类，得到计数映射（使用本地计数数组再归并）
            // 编码：1=int / 2=float / 3=bool / 4=str / 其他=other
            let counts_array: [usize; 5] = {
                // per-thread local counts: [int, float, bool, str, other]
                // 使用 rayon 的 fold + reduce 做无锁并行计数
                v.par_iter()
                    .fold(
                        || [0usize; 5],
                        |mut acc, opt| {
                            if let Some(s) = opt.as_ref() {
                                match classify_type_code(s) {
                                    1 => acc[0] += 1, // int
                                    2 => acc[1] += 1, // float
                                    3 => acc[2] += 1, // bool
                                    4 => acc[3] += 1, // str
                                    _ => acc[4] += 1, // other (理论不会到)
                                }
                            }
                            // None -> 不计入
                            acc
                        },
                    )
                    .reduce(
                        || [0usize; 5],
                        |mut a, b| {
                            for i in 0..5 {
                                a[i] += b[i];
                            }
                            a
                        },
                    )
            };

            let [ic, fc, bc, sc, oc] = counts_array;
            let mut pairs: Vec<(&'static str, usize)> = Vec::with_capacity(5);
            if ic > 0 {
                pairs.push(("int", ic));
            }
            if fc > 0 {
                pairs.push(("float", fc));
            }
            if bc > 0 {
                pairs.push(("bool", bc));
            }
            if sc > 0 {
                pairs.push(("str", sc));
            }
            if oc > 0 {
                pairs.push(("other", oc));
            }
            // 按 count 降序，按名字升序（ties 稳定）
            pairs.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(b.0)));
            let names = pairs.iter().map(|(n, _)| n.to_string()).collect();
            let counts = pairs.iter().map(|(_, c)| *c).collect();
            return (names, counts);
        }

        // ---------- Categorical 列：所有非 None 视为 str ----------
        if let ColumnData::Categorical(c) = &self.data {
            let str_count = c.codes.iter().filter(|c| c.is_some()).count();
            return build_sorted_pairs(&[("str", str_count)]);
        }

        // ---------- 兜底：空 ----------
        build_sorted_pairs(&[])
    }
}

// =====================================================================
// 辅助函数
// =====================================================================

/// 将字符串分类为 Python 类型编码（与 string_ops.rs 的 classify_type_code 保持一致）。
///
/// 返回：
/// - 1 -> int
/// - 2 -> float
/// - 3 -> bool
/// - 4 -> str（其他）
fn classify_type_code(s: &str) -> u8 {
    if s.parse::<i64>().is_ok() {
        1
    } else if s.parse::<f64>().is_ok() {
        2
    } else if matches!(s, "True" | "TRUE" | "true" | "False" | "FALSE" | "false") {
        3
    } else {
        4
    }
}

/// 纯类型列：用 slice of (name, count) 构造排序后的 (names, counts)，跳过计数为 0 的项。
fn build_sorted_pairs(items: &[(&'static str, usize)]) -> (Vec<String>, Vec<usize>) {
    let mut filtered: Vec<(&'static str, usize)> =
        items.iter().filter(|(_, c)| *c > 0).copied().collect();
    // 按 count 降序，按名字升序（ties 稳定）
    filtered.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(b.0)));
    let names = filtered.iter().map(|(n, _)| n.to_string()).collect();
    let counts = filtered.iter().map(|(_, c)| *c).collect();
    (names, counts)
}
