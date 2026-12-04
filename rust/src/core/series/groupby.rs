//! Series 分组与批量聚合：groupby_agg_series / batch_agg。
//!
//! - groupby_agg_series 按字符串键分组后单趟聚合（sum/mean/count/min/max/...）
//! - batch_agg 一次遍历计算多个聚合值

use std::collections::HashMap;

use crate::core::dtype::ColumnData;
use crate::core::series::Series;

impl Series {
    // ---------- SeriesGroupBy 聚合 ----------

    /// 按 by 列（Vec<String>）分组聚合
    /// by: 每行对应的分组键（字符串表示）
    /// agg: "sum"/"mean"/"count"/"min"/"max"/"median"/"std"/"var"/"prod"/"first"/"last"
    /// 返回 (group_keys, typed 聚合值 Series)
    /// 8.92: int 值列 + int 保持聚合（sum/min/max/count/first/last）→ int64
    /// （dtype 对齐 8.88 typed 内核①；sum i128 溢出 → 整列降 f64）；
    /// 其余走 f64 路径。返回类型由 Vec<Option<f64>> 改为 Series（绑定侧零穿越）。
    pub fn groupby_agg_series(&self, by: &[String], agg: &str) -> (Vec<String>, Series) {
        let n = self.len();
        if n == 0 {
            return (
                Vec::new(),
                Series::new_float(self.name().map(|s| s.to_string()), Vec::new()),
            );
        }
        let values = self.as_f64_vec();
        // 分组：键 -> 行索引列表
        let mut groups: HashMap<String, Vec<usize>> = HashMap::new();
        let mut group_order: Vec<String> = Vec::new();
        for (i, key) in by.iter().enumerate().take(n.min(by.len())) {
            if !groups.contains_key(key) {
                group_order.push(key.clone());
            }
            groups.entry(key.clone()).or_default().push(i);
        }
        // 排序键（保持稳定）
        group_order.sort();
        // 8.92: typed int 快路径（sum/min/max/count/first/last → int64；
        // i128 溢出 → 整列降 f64 走下方路径）
        if matches!(agg, "sum" | "min" | "max" | "count" | "first" | "last")
            && let ColumnData::Int(vals) = &self.data
        {
            let ngroups = group_order.len();
            let mut any = vec![false; ngroups];
            let mut cnt = vec![0i64; ngroups];
            let mut sum = vec![0i128; ngroups];
            let mut minv = vec![i64::MAX; ngroups];
            let mut maxv = vec![i64::MIN; ngroups];
            let mut firstv = vec![0i64; ngroups];
            let mut lastv = vec![0i64; ngroups];
            for (g, k) in group_order.iter().enumerate() {
                for &i in groups.get(k).unwrap() {
                    if let Some(v) = vals[i] {
                        if !any[g] {
                            any[g] = true;
                            firstv[g] = v;
                        }
                        cnt[g] += 1;
                        sum[g] += v as i128;
                        if v < minv[g] {
                            minv[g] = v;
                        }
                        if v > maxv[g] {
                            maxv[g] = v;
                        }
                        lastv[g] = v;
                    }
                }
            }
            let overflow = sum
                .iter()
                .zip(any.iter())
                .any(|(s, a)| *a && (*s < i64::MIN as i128 || *s > i64::MAX as i128));
            if !overflow {
                let out: Vec<Option<i64>> = (0..ngroups)
                    .map(|g| {
                        if !any[g] {
                            return None;
                        }
                        Some(match agg {
                            "count" => cnt[g],
                            "sum" => sum[g] as i64,
                            "min" => minv[g],
                            "max" => maxv[g],
                            "first" => firstv[g],
                            _ => lastv[g],
                        })
                    })
                    .collect();
                return (
                    group_order,
                    Series::new_int(self.name().map(|s| s.to_string()), out),
                );
            }
        }
        let out_vals: Vec<Option<f64>> = group_order
            .iter()
            .map(|k| {
                let indices = groups.get(k).unwrap();
                let nums: Vec<f64> = indices.iter().filter_map(|&i| values[i]).collect();
                if nums.is_empty() {
                    return None;
                }
                match agg {
                    "sum" => Some(nums.iter().sum()),
                    "mean" => Some(nums.iter().sum::<f64>() / nums.len() as f64),
                    "count" => Some(nums.len() as f64),
                    "min" => nums.iter().cloned().fold(None::<f64>, |acc, x| {
                        Some(match acc {
                            Some(a) => a.min(x),
                            None => x,
                        })
                    }),
                    "max" => nums.iter().cloned().fold(None::<f64>, |acc, x| {
                        Some(match acc {
                            Some(a) => a.max(x),
                            None => x,
                        })
                    }),
                    "median" => {
                        let mut sorted = nums.clone();
                        sorted
                            .sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
                        let m = sorted.len();
                        if m % 2 == 1 {
                            Some(sorted[m / 2])
                        } else {
                            Some((sorted[m / 2 - 1] + sorted[m / 2]) / 2.0)
                        }
                    }
                    "std" => {
                        if nums.len() < 2 {
                            return None;
                        }
                        let m = nums.iter().sum::<f64>() / nums.len() as f64;
                        let v =
                            nums.iter().map(|x| (x - m).powi(2)).sum::<f64>() / nums.len() as f64;
                        Some(v.sqrt())
                    }
                    "var" => {
                        if nums.len() < 2 {
                            return None;
                        }
                        let m = nums.iter().sum::<f64>() / nums.len() as f64;
                        Some(nums.iter().map(|x| (x - m).powi(2)).sum::<f64>() / nums.len() as f64)
                    }
                    "prod" => Some(nums.iter().product()),
                    "first" => Some(nums[0]),
                    "last" => Some(nums[nums.len() - 1]),
                    _ => None,
                }
            })
            .collect();
        (
            group_order,
            Series::new_float(self.name().map(|s| s.to_string()), out_vals),
        )
    }

    // ---------- 批量聚合（一次遍历多聚合） ----------

    /// 一次遍历计算多个聚合值
    /// aggs: 聚合名列表，如 ["sum", "mean", "min", "max", "count", "std", "var"]
    pub fn batch_agg(&self, aggs: &[String]) -> Vec<Option<f64>> {
        let values: Vec<f64> = self.as_f64_vec().into_iter().flatten().collect();
        let cnt = values.len();
        if cnt == 0 {
            return aggs.iter().map(|_| None).collect();
        }
        let sum: f64 = values.iter().sum();
        let mean = sum / cnt as f64;
        let mut sorted = values.clone();
        sorted.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
        aggs.iter()
            .map(|a| match a.as_str() {
                "sum" => Some(sum),
                "mean" => Some(mean),
                "count" => Some(cnt as f64),
                "min" => Some(sorted[0]),
                "max" => Some(sorted[cnt - 1]),
                "median" => {
                    if cnt % 2 == 1 {
                        Some(sorted[cnt / 2])
                    } else {
                        Some((sorted[cnt / 2 - 1] + sorted[cnt / 2]) / 2.0)
                    }
                }
                "std" => {
                    // 默认 ddof=1（与 主流库 一致）
                    if cnt < 2 {
                        None
                    } else {
                        let v = values.iter().map(|x| (x - mean).powi(2)).sum::<f64>()
                            / (cnt - 1) as f64;
                        Some(v.sqrt())
                    }
                }
                "var" => {
                    // 默认 ddof=1（与 主流库 一致）
                    if cnt < 2 {
                        None
                    } else {
                        Some(
                            values.iter().map(|x| (x - mean).powi(2)).sum::<f64>()
                                / (cnt - 1) as f64,
                        )
                    }
                }
                "prod" => Some(values.iter().product()),
                _ => None,
            })
            .collect()
    }
}
