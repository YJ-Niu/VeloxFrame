//! Series 比较运算：返回布尔掩码 (`Vec<bool>`) 的标量比较方法。
//!
//! 跨 dtype 提升比较（与 主流库 对齐）：
//! - Int 列接受 i64/f64 标量（f64 标量按 `x as f64` 提升比较，免 Python 层截断）
//! - Float 列接受 i64/f64 标量（i64 标量按 `v as f64` 提升比较）
//! - Bool 列接受 i64/f64/bool 标量（bool 元素按 0/1 提升比较）
//! - 缺失（None）位：所有比较一律 False（`!=` 由 Python/内核取反得到 True）
//! - String 列仅接受 str 标量（eq 命中比较，其他返回全 false）

use rayon::prelude::*;

use crate::core::dtype::ColumnData;
use crate::core::series::Series;

impl Series {
    // ---------- 相等/不等 (标量) ----------

    pub fn eq_scalar_i64(&self, v: i64) -> Vec<bool> {
        match &self.data {
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x == v))
                .collect(),
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x == v as f64))
                .collect(),
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if (if *x { 1 } else { 0 }) == v))
                .collect(),
            _ => vec![false; self.len()],
        }
    }
    pub fn eq_scalar_f64(&self, v: f64) -> Vec<bool> {
        match &self.data {
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x as f64 == v))
                .collect(),
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x == v))
                .collect(),
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if (if *x { 1.0 } else { 0.0 }) == v))
                .collect(),
            _ => vec![false; self.len()],
        }
    }
    pub fn eq_scalar_bool(&self, v: bool) -> Vec<bool> {
        match &self.data {
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x == v))
                .collect(),
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x == (v as i64)))
                .collect(),
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x == (if v { 1.0 } else { 0.0 })))
                .collect(),
            _ => vec![false; self.len()],
        }
    }
    pub fn eq_scalar_str(&self, v: &str) -> Vec<bool> {
        match &self.data {
            ColumnData::String(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if x == v))
                .collect(),
            _ => vec![false; self.len()],
        }
    }

    // ---------- 排序 (标量) ----------
    //
    // 缺失位一律 False（主流库排序语义）；String 列返回全 false
    // （str 列 + 数值排序由 Python 层抛 TypeError）。

    pub fn gt_scalar_i64(&self, v: i64) -> Vec<bool> {
        match &self.data {
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x > v))
                .collect(),
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x > v as f64))
                .collect(),
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if (if *x { 1 } else { 0 }) > v))
                .collect(),
            _ => vec![false; self.len()],
        }
    }
    pub fn gt_scalar_f64(&self, v: f64) -> Vec<bool> {
        match &self.data {
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x as f64 > v))
                .collect(),
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x > v))
                .collect(),
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if (if *x { 1.0 } else { 0.0 }) > v))
                .collect(),
            _ => vec![false; self.len()],
        }
    }
    pub fn lt_scalar_i64(&self, v: i64) -> Vec<bool> {
        match &self.data {
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x < v))
                .collect(),
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x < v as f64))
                .collect(),
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if (if *x { 1 } else { 0 }) < v))
                .collect(),
            _ => vec![false; self.len()],
        }
    }
    pub fn lt_scalar_f64(&self, v: f64) -> Vec<bool> {
        match &self.data {
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if (*x as f64) < v))
                .collect(),
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x < v))
                .collect(),
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if (if *x { 1.0 } else { 0.0 }) < v))
                .collect(),
            _ => vec![false; self.len()],
        }
    }
    pub fn ge_scalar_i64(&self, v: i64) -> Vec<bool> {
        match &self.data {
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x >= v))
                .collect(),
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x >= v as f64))
                .collect(),
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if (if *x { 1 } else { 0 }) >= v))
                .collect(),
            _ => vec![false; self.len()],
        }
    }
    pub fn ge_scalar_f64(&self, v: f64) -> Vec<bool> {
        match &self.data {
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x as f64 >= v))
                .collect(),
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x >= v))
                .collect(),
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if (if *x { 1.0 } else { 0.0 }) >= v))
                .collect(),
            _ => vec![false; self.len()],
        }
    }
    pub fn le_scalar_i64(&self, v: i64) -> Vec<bool> {
        match &self.data {
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x <= v))
                .collect(),
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x <= v as f64))
                .collect(),
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if (if *x { 1 } else { 0 }) <= v))
                .collect(),
            _ => vec![false; self.len()],
        }
    }
    pub fn le_scalar_f64(&self, v: f64) -> Vec<bool> {
        match &self.data {
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x as f64 <= v))
                .collect(),
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if *x <= v))
                .collect(),
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(x) if (if *x { 1.0 } else { 0.0 }) <= v))
                .collect(),
            _ => vec![false; self.len()],
        }
    }

    // ---------- 集合成员判断 (isin) ----------
    //
    // 接受目标 dtype 的 Vec，构造 HashSet 后并行检查每个元素是否在集合中。
    // 仅匹配 dtype 的列产生有效掩码，其他类型返回全 false（与现有 eq_scalar_*
    // 行为一致），Python 层据此回退到通用实现。

    /// Int64 列的成员判断。其他 dtype 返回全 false。
    pub fn isin_i64(&self, values: Vec<i64>) -> Vec<bool> {
        let set: std::collections::HashSet<i64> = values.into_iter().collect();
        match &self.data {
            ColumnData::Int(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(v) if set.contains(v)))
                .collect(),
            _ => vec![false; self.len()],
        }
    }

    /// Float64 列的成员判断。其他 dtype 返回全 false。
    /// NaN 永远不命中（NaN != NaN），与 Python `nan in {nan}` 返回 False 一致。
    pub fn isin_f64(&self, values: Vec<f64>) -> Vec<bool> {
        let set: std::collections::HashSet<u64> = values.into_iter().map(|f| f.to_bits()).collect();
        match &self.data {
            ColumnData::Float(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(v) if set.contains(&v.to_bits())))
                .collect(),
            _ => vec![false; self.len()],
        }
    }

    /// Bool 列的成员判断。其他 dtype 返回全 false。
    pub fn isin_bool(&self, values: Vec<bool>) -> Vec<bool> {
        let set: std::collections::HashSet<bool> = values.into_iter().collect();
        match &self.data {
            ColumnData::Bool(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(v) if set.contains(v)))
                .collect(),
            _ => vec![false; self.len()],
        }
    }

    /// String 列的成员判断。其他 dtype 返回全 false。
    pub fn isin_string(&self, values: Vec<String>) -> Vec<bool> {
        let set: std::collections::HashSet<String> = values.into_iter().collect();
        match &self.data {
            ColumnData::String(col) => col
                .par_iter()
                .map(|x| matches!(x, Some(v) if set.contains(v)))
                .collect(),
            _ => vec![false; self.len()],
        }
    }
}
