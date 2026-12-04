//! DataFrame 合并与分组方法：merge / groupby_agg / query_filter。
//!
//! - merge：基于键列的哈希连接（inner/left/right/outer）
//! - groupby_agg：按 by 列分组并对每列执行聚合函数
//! - query_filter：按列比较标量过滤行（query 简化版）

use std::collections::HashMap;

use crate::core::dataframe::DataFrame;
use crate::core::dtype::ColumnData;
use crate::core::series::Series;

// ---------- 8.88: typed 单趟分组聚合 ----------

/// typed 分组键（免键字符串化；dropna=False 时 None 键合成一组 = Null）。
#[derive(Clone)]
pub(crate) enum GroupKeyValue {
    Int(i64),
    Float(f64),
    Bool(bool),
    Str(String),
    Null,
}

impl PartialEq for GroupKeyValue {
    fn eq(&self, other: &Self) -> bool {
        match (self, other) {
            (Self::Int(a), Self::Int(b)) => a == b,
            // NaN != NaN → false（每个 NaN 键行独立成组，镜像 Python dict 语义）
            (Self::Float(a), Self::Float(b)) => a == b,
            (Self::Bool(a), Self::Bool(b)) => a == b,
            (Self::Str(a), Self::Str(b)) => a == b,
            (Self::Null, Self::Null) => true,
            _ => false,
        }
    }
}

impl Eq for GroupKeyValue {}

impl std::hash::Hash for GroupKeyValue {
    fn hash<H: std::hash::Hasher>(&self, state: &mut H) {
        std::mem::discriminant(self).hash(state);
        match self {
            Self::Int(v) => v.hash(state),
            Self::Float(v) => {
                // -0.0 == 0.0 → 同哈希（清零符号位，与 Eq 一致）
                let bits = v.to_bits();
                (if bits == 0x8000_0000_0000_0000u64 {
                    0u64
                } else {
                    bits
                })
                .hash(state)
            }
            Self::Bool(v) => v.hash(state),
            Self::Str(v) => v.hash(state),
            Self::Null => {}
        }
    }
}

impl GroupKeyValue {
    /// 同 dtype 键比较（镜像 Python sorted；单键列恒同 dtype，跨变体不可达）。
    /// 8.90: Null/NaN 组排序置末（对齐 pandas na_position='last'）。
    fn less_than(&self, other: &Self) -> bool {
        match (self, other) {
            (Self::Int(a), Self::Int(b)) => a < b,
            (Self::Float(a), Self::Float(b)) => a < b,
            (Self::Bool(a), Self::Bool(b)) => a < b,
            (Self::Str(a), Self::Str(b)) => a < b,
            (Self::Null, Self::Null) => false,
            (_, Self::Null) => true,
            (Self::Null, _) => false,
            _ => false,
        }
    }
}

/// 键 → gid（保留首次出现顺序）。
pub(crate) fn group_gid(
    map: &mut HashMap<GroupKeyValue, i64>,
    order: &mut Vec<GroupKeyValue>,
    k: GroupKeyValue,
) -> i64 {
    if let Some(&gid) = map.get(&k) {
        gid
    } else {
        let gid = order.len() as i64;
        map.insert(k.clone(), gid);
        order.push(k);
        gid
    }
}

/// None 键合成组的 gid（dropna=False；首次出现时创建）。
pub(crate) fn null_group_gid(
    null_gid: &mut i64,
    map: &mut HashMap<GroupKeyValue, i64>,
    order: &mut Vec<GroupKeyValue>,
) -> i64 {
    if *null_gid < 0 {
        *null_gid = order.len() as i64;
        map.insert(GroupKeyValue::Null, *null_gid);
        order.push(GroupKeyValue::Null);
    }
    *null_gid
}

/// 8.90: groupby_key_gids 返回值（gids, 最终键序, 输出位置 → 原 gid）。
pub(crate) type GroupbyKeyPass = (Vec<i64>, Vec<GroupKeyValue>, Vec<usize>);

/// 8.88/8.90: typed 键 → gid 单趟（DGB groupby_agg_typed 与 SGB
/// groupby_agg_series_typed 共享）。
/// 返回 (gids, order, perm)：gids[i] = -1 表示该行不属于任何组
/// （dropna=True 的 None 键）；order 为最终输出序（sort=True 时按键排序）；
/// perm[p] = 输出位置 p 对应的原 gid。
/// 8.90: float NaN 键 = 缺失值（dropna → 不属于任何组；否则合成一个
/// Null 组）；sort=True 时 Null/NaN 组排序置末（对齐 pandas
/// na_position='last'）。
pub(crate) fn groupby_key_gids(
    key_col: &Series,
    dropna: bool,
    sort: bool,
) -> Result<GroupbyKeyPass, String> {
    let mut map: HashMap<GroupKeyValue, i64> = HashMap::new();
    let mut order: Vec<GroupKeyValue> = Vec::new();
    let mut gids: Vec<i64> = Vec::with_capacity(key_col.len());
    let mut null_gid: i64 = -1;

    match &key_col.data {
        ColumnData::Int(v) => {
            for x in v.iter() {
                match x {
                    Some(val) => {
                        gids.push(group_gid(&mut map, &mut order, GroupKeyValue::Int(*val)));
                    }
                    None => {
                        if dropna {
                            gids.push(-1);
                        } else {
                            gids.push(null_group_gid(&mut null_gid, &mut map, &mut order));
                        }
                    }
                }
            }
        }
        ColumnData::Float(v) => {
            for x in v.iter() {
                match x {
                    // 8.90: NaN 键 = 缺失值（与 None 统一语义）
                    Some(val) if val.is_nan() => {
                        if dropna {
                            gids.push(-1);
                        } else {
                            gids.push(null_group_gid(&mut null_gid, &mut map, &mut order));
                        }
                    }
                    Some(val) => {
                        gids.push(group_gid(&mut map, &mut order, GroupKeyValue::Float(*val)));
                    }
                    None => {
                        if dropna {
                            gids.push(-1);
                        } else {
                            gids.push(null_group_gid(&mut null_gid, &mut map, &mut order));
                        }
                    }
                }
            }
        }
        ColumnData::Bool(v) => {
            for x in v.iter() {
                match x {
                    Some(val) => {
                        gids.push(group_gid(&mut map, &mut order, GroupKeyValue::Bool(*val)));
                    }
                    None => {
                        if dropna {
                            gids.push(-1);
                        } else {
                            gids.push(null_group_gid(&mut null_gid, &mut map, &mut order));
                        }
                    }
                }
            }
        }
        ColumnData::String(v) => {
            for x in v.iter() {
                match x {
                    Some(val) => {
                        gids.push(group_gid(
                            &mut map,
                            &mut order,
                            GroupKeyValue::Str(val.clone()),
                        ));
                    }
                    None => {
                        if dropna {
                            gids.push(-1);
                        } else {
                            gids.push(null_group_gid(&mut null_gid, &mut map, &mut order));
                        }
                    }
                }
            }
        }
        _ => {
            return Err("unsupported key dtype for groupby_agg_typed".to_string());
        }
    }

    if sort {
        order.sort_by(|a, b| {
            let lt = a.less_than(b);
            let gt = b.less_than(a);
            if lt && !gt {
                std::cmp::Ordering::Less
            } else if gt && !lt {
                std::cmp::Ordering::Greater
            } else {
                std::cmp::Ordering::Equal
            }
        });
    }

    let ngroups = order.len();
    // perm: 输出位置 → 原 gid（sort=True 时聚合状态按排序键序重排对齐；
    // sort=False 时恒等）
    let perm: Vec<usize> = if sort {
        order
            .iter()
            .map(|k| map.get(k).copied().unwrap() as usize)
            .collect()
    } else {
        (0..ngroups).collect()
    };
    Ok((gids, order, perm))
}

/// 8.88/8.90: 按最终键序构造 typed 键 Series（Null 组 → None）。
pub(crate) fn groupby_key_series(key_col: &Series, order: &[GroupKeyValue]) -> Series {
    let key_name: Option<String> = key_col.name().map(|s| s.to_string());
    match &key_col.data {
        ColumnData::Int(_) => Series::new_int(
            key_name,
            order
                .iter()
                .map(|k| match k {
                    GroupKeyValue::Int(v) => Some(*v),
                    _ => None,
                })
                .collect(),
        ),
        ColumnData::Float(_) => Series::new_float(
            key_name,
            order
                .iter()
                .map(|k| match k {
                    GroupKeyValue::Float(v) => Some(*v),
                    _ => None,
                })
                .collect(),
        ),
        ColumnData::Bool(_) => Series::new_bool(
            key_name,
            order
                .iter()
                .map(|k| match k {
                    GroupKeyValue::Bool(v) => Some(*v),
                    _ => None,
                })
                .collect(),
        ),
        _ => Series::new_string(
            key_name,
            order
                .iter()
                .map(|k| match k {
                    GroupKeyValue::Str(v) => Some(v.clone()),
                    _ => None,
                })
                .collect(),
        ),
    }
}

/// 8.88: int 列单趟聚合（sum 用 i128 累积；i64 溢出时整列退化为 Float）。
pub(crate) fn agg_int_column(
    name: &str,
    vals: &[Option<i64>],
    gids: &[i64],
    agg: &str,
    ngroups: usize,
    perm: &[usize],
) -> Series {
    let n = vals.len();
    match agg {
        "count" => {
            let mut cnt = vec![0i64; ngroups];
            for i in 0..n {
                let g = gids[i];
                if g >= 0 && vals[i].is_some() {
                    cnt[g as usize] += 1;
                }
            }
            Series::new_int(
                Some(name.to_string()),
                (0..ngroups).map(|p| Some(cnt[perm[p]])).collect(),
            )
        }
        "sum" => {
            let mut acc = vec![0i128; ngroups];
            let mut any = vec![false; ngroups];
            for i in 0..n {
                let g = gids[i];
                if let Some(v) = vals[i]
                    && g >= 0
                {
                    acc[g as usize] += v as i128;
                    any[g as usize] = true;
                }
            }
            let overflow = acc
                .iter()
                .zip(any.iter())
                .any(|(a, has)| *has && (*a < i64::MIN as i128 || *a > i64::MAX as i128));
            if overflow {
                let out: Vec<Option<f64>> = (0..ngroups)
                    .map(|p| {
                        let g = perm[p];
                        if any[g] {
                            Some(acc[g] as f64)
                        } else {
                            Some(0.0)
                        }
                    })
                    .collect();
                Series::new_float(Some(name.to_string()), out)
            } else {
                let out: Vec<Option<i64>> = (0..ngroups)
                    .map(|p| {
                        let g = perm[p];
                        if any[g] { Some(acc[g] as i64) } else { Some(0) }
                    })
                    .collect();
                Series::new_int(Some(name.to_string()), out)
            }
        }
        "mean" => {
            let mut sum = vec![0f64; ngroups];
            let mut cnt = vec![0i64; ngroups];
            for i in 0..n {
                let g = gids[i];
                if let Some(v) = vals[i]
                    && g >= 0
                {
                    sum[g as usize] += v as f64;
                    cnt[g as usize] += 1;
                }
            }
            let out: Vec<Option<f64>> = (0..ngroups)
                .map(|p| {
                    let g = perm[p];
                    if cnt[g] > 0 {
                        Some(sum[g] / cnt[g] as f64)
                    } else {
                        None
                    }
                })
                .collect();
            Series::new_float(Some(name.to_string()), out)
        }
        "min" => {
            let mut out: Vec<Option<i64>> = vec![None; ngroups];
            for i in 0..n {
                let g = gids[i];
                if let Some(v) = vals[i]
                    && g >= 0
                {
                    out[g as usize] = Some(match out[g as usize] {
                        Some(m) => m.min(v),
                        None => v,
                    });
                }
            }
            Series::new_int(
                Some(name.to_string()),
                (0..ngroups).map(|p| out[perm[p]]).collect(),
            )
        }
        "max" => {
            let mut out: Vec<Option<i64>> = vec![None; ngroups];
            for i in 0..n {
                let g = gids[i];
                if let Some(v) = vals[i]
                    && g >= 0
                {
                    out[g as usize] = Some(match out[g as usize] {
                        Some(m) => m.max(v),
                        None => v,
                    });
                }
            }
            Series::new_int(
                Some(name.to_string()),
                (0..ngroups).map(|p| out[perm[p]]).collect(),
            )
        }
        _ => unreachable!("agg pre-validated"),
    }
}

/// 8.88: float 列单趟聚合（语义镜像旧字符串内核：count 排除 NaN；sum/mean 含
/// NaN（NaN 传播）；min/max NaN-safe（跳过 NaN，全 NaN 组 → None））。
pub(crate) fn agg_float_column(
    name: &str,
    vals: &[Option<f64>],
    gids: &[i64],
    agg: &str,
    ngroups: usize,
    perm: &[usize],
) -> Series {
    let n = vals.len();
    match agg {
        "count" => {
            let mut cnt = vec![0i64; ngroups];
            for i in 0..n {
                let g = gids[i];
                if let Some(v) = vals[i]
                    && g >= 0
                    && !v.is_nan()
                {
                    cnt[g as usize] += 1;
                }
            }
            Series::new_int(
                Some(name.to_string()),
                (0..ngroups).map(|p| Some(cnt[perm[p]])).collect(),
            )
        }
        "sum" => {
            let mut acc = vec![0f64; ngroups];
            let mut any = vec![false; ngroups];
            for i in 0..n {
                let g = gids[i];
                if let Some(v) = vals[i]
                    && g >= 0
                {
                    acc[g as usize] += v;
                    any[g as usize] = true;
                }
            }
            let out: Vec<Option<f64>> = (0..ngroups)
                .map(|p| {
                    let g = perm[p];
                    if any[g] { Some(acc[g]) } else { Some(0.0) }
                })
                .collect();
            Series::new_float(Some(name.to_string()), out)
        }
        "mean" => {
            let mut sum = vec![0f64; ngroups];
            let mut cnt = vec![0i64; ngroups];
            for i in 0..n {
                let g = gids[i];
                if let Some(v) = vals[i]
                    && g >= 0
                {
                    sum[g as usize] += v;
                    cnt[g as usize] += 1;
                }
            }
            let out: Vec<Option<f64>> = (0..ngroups)
                .map(|p| {
                    let g = perm[p];
                    if cnt[g] > 0 {
                        Some(sum[g] / cnt[g] as f64)
                    } else {
                        None
                    }
                })
                .collect();
            Series::new_float(Some(name.to_string()), out)
        }
        "min" => {
            let mut acc = vec![f64::INFINITY; ngroups];
            let mut has_real = vec![false; ngroups];
            for i in 0..n {
                let g = gids[i];
                if let Some(v) = vals[i]
                    && g >= 0
                    && !v.is_nan()
                {
                    acc[g as usize] = f64::min(acc[g as usize], v);
                    has_real[g as usize] = true;
                }
            }
            let out: Vec<Option<f64>> = (0..ngroups)
                .map(|p| {
                    let g = perm[p];
                    if has_real[g] { Some(acc[g]) } else { None }
                })
                .collect();
            Series::new_float(Some(name.to_string()), out)
        }
        "max" => {
            let mut acc = vec![f64::NEG_INFINITY; ngroups];
            let mut has_real = vec![false; ngroups];
            for i in 0..n {
                let g = gids[i];
                if let Some(v) = vals[i]
                    && g >= 0
                    && !v.is_nan()
                {
                    acc[g as usize] = f64::max(acc[g as usize], v);
                    has_real[g as usize] = true;
                }
            }
            let out: Vec<Option<f64>> = (0..ngroups)
                .map(|p| {
                    let g = perm[p];
                    if has_real[g] { Some(acc[g]) } else { None }
                })
                .collect();
            Series::new_float(Some(name.to_string()), out)
        }
        _ => unreachable!("agg pre-validated"),
    }
}

impl DataFrame {
    /// 基于键列的哈希连接
    /// left_on/right_on: 左右表的键列索引
    /// how: "inner"=内连接, "left"=左连接, "right"=右连接, "outer"=外连接
    pub fn merge(
        &self,
        right: &DataFrame,
        left_on: usize,
        right_on: usize,
        how: &str,
    ) -> DataFrame {
        let n_left = self.data.first().map(|s| s.len()).unwrap_or(0);
        let n_right = right.data.first().map(|s| s.len()).unwrap_or(0);

        // 构建 right 表的键到行索引的映射
        let mut right_map: HashMap<String, Vec<usize>> = HashMap::new();
        if let Some(right_key_col) = right.data.get(right_on) {
            for i in 0..n_right {
                let key = right_key_col.get_str_at(i);
                right_map.entry(key).or_default().push(i);
            }
        }

        // 左表键列
        let left_key_col = self.data.get(left_on);

        // 收集匹配的行对 (左行索引, 右行索引)
        // 左表无匹配时右索引为 None；右表无匹配时左索引为 usize::MAX
        let mut matched: Vec<(usize, Option<usize>)> = Vec::new();
        let mut right_matched: std::collections::HashSet<usize> = std::collections::HashSet::new();

        if let Some(lkc) = left_key_col {
            for i in 0..n_left {
                let key = lkc.get_str_at(i);
                if let Some(right_indices) = right_map.get(&key) {
                    for &j in right_indices {
                        matched.push((i, Some(j)));
                        right_matched.insert(j);
                    }
                } else if how == "left" || how == "outer" {
                    matched.push((i, None));
                }
            }
        }

        // 右连接/外连接：补充未匹配的右表行
        if how == "right" || how == "outer" {
            for j in 0..n_right {
                if !right_matched.contains(&j) {
                    // usize::MAX 表示左表无匹配
                    matched.push((usize::MAX, Some(j)));
                }
            }
        }

        // 构建结果列
        let mut result_columns: Vec<String> = Vec::new();
        let mut result_data: Vec<Series> = Vec::new();

        // 左表所有列（保留全部列，主流库 风格）
        for (col_idx, col_name) in self.columns.iter().enumerate() {
            result_columns.push(col_name.clone());
            let series = &self.data[col_idx];
            let mut values: Vec<Option<String>> = Vec::with_capacity(matched.len());
            for &(li, _) in &matched {
                if li != usize::MAX && li < n_left {
                    let val = series.get_str_at(li);
                    values.push(if val.is_empty() { None } else { Some(val) });
                } else {
                    values.push(None);
                }
            }
            // 统一转为 String 列（保持原列名）
            result_data.push(Series::from_options_string(col_name.clone(), &values));
        }

        // 右表列（跳过键列以避免重复）
        for (col_idx, col_name) in right.columns.iter().enumerate() {
            if col_idx == right_on {
                continue;
            }
            result_columns.push(col_name.clone());
            let series = &right.data[col_idx];
            let mut values: Vec<Option<String>> = Vec::with_capacity(matched.len());
            for &(_, rj) in &matched {
                if let Some(j) = rj {
                    if j < n_right {
                        let val = series.get_str_at(j);
                        values.push(if val.is_empty() { None } else { Some(val) });
                    } else {
                        values.push(None);
                    }
                } else {
                    values.push(None);
                }
            }
            result_data.push(Series::from_options_string(col_name.clone(), &values));
        }

        DataFrame {
            columns: result_columns,
            data: result_data,
        }
    }

    /// 基于键列的哈希连接（保类型版）
    ///
    /// 与 [Self::merge] 的匹配逻辑相同，但输出列直接从源 Series 按行索引
    /// gather（保留 Int/Float/Bool/String/Categorical 原始类型），
    /// 避免字符串中转导致的类型丢失。
    pub fn merge_typed(
        &self,
        right: &DataFrame,
        left_on: usize,
        right_on: usize,
        how: &str,
    ) -> DataFrame {
        let n_left = self.data.first().map(|s| s.len()).unwrap_or(0);
        let n_right = right.data.first().map(|s| s.len()).unwrap_or(0);

        // 构建 right 表的键到行索引的映射
        let mut right_map: HashMap<String, Vec<usize>> = HashMap::new();
        if let Some(right_key_col) = right.data.get(right_on) {
            for i in 0..n_right {
                let key = right_key_col.get_str_at(i);
                right_map.entry(key).or_default().push(i);
            }
        }

        // 收集匹配的行对 (左行索引, 右行索引)
        let mut matched: Vec<(Option<usize>, Option<usize>)> = Vec::new();
        let mut right_matched: std::collections::HashSet<usize> = std::collections::HashSet::new();

        if let Some(lkc) = self.data.get(left_on) {
            for i in 0..n_left {
                let key = lkc.get_str_at(i);
                if let Some(right_indices) = right_map.get(&key) {
                    for &j in right_indices {
                        matched.push((Some(i), Some(j)));
                        right_matched.insert(j);
                    }
                } else if how == "left" || how == "outer" {
                    matched.push((Some(i), None));
                }
            }
        }

        // 右连接/外连接：补充未匹配的右表行
        if how == "right" || how == "outer" {
            for j in 0..n_right {
                if !right_matched.contains(&j) {
                    matched.push((None, Some(j)));
                }
            }
        }

        // 构建结果列（保类型 gather）
        let left_idx_list: Vec<Option<usize>> = matched.iter().map(|(l, _)| *l).collect();
        let right_idx_list: Vec<Option<usize>> = matched.iter().map(|(_, r)| *r).collect();

        let mut result_columns: Vec<String> = Vec::new();
        let mut result_data: Vec<Series> = Vec::new();

        // 左表所有列
        for (col_idx, col_name) in self.columns.iter().enumerate() {
            result_columns.push(col_name.clone());
            let series = &self.data[col_idx];
            result_data.push(Series {
                name: Some(col_name.clone()),
                data: series.data.gather(&left_idx_list),
            });
        }

        // 右表列（跳过键列以避免重复）
        for (col_idx, col_name) in right.columns.iter().enumerate() {
            if col_idx == right_on {
                continue;
            }
            result_columns.push(col_name.clone());
            let series = &right.data[col_idx];
            result_data.push(Series {
                name: Some(col_name.clone()),
                data: series.data.gather(&right_idx_list),
            });
        }

        DataFrame {
            columns: result_columns,
            data: result_data,
        }
    }

    /// 按 by 列分组并对每列执行聚合函数
    /// by: 分组键列索引
    /// agg: 聚合函数名 ("sum"/"mean"/"count"/"min"/"max")
    /// 返回 (group_keys, aggregated_data) — 每组一行结果
    pub fn groupby_agg(&self, by: usize, agg: &str) -> (Vec<String>, DataFrame) {
        let n = self.data.first().map(|s| s.len()).unwrap_or(0);

        // 按键列分组，记录每组的行索引；group_order 保留首次出现顺序
        let mut groups: HashMap<String, Vec<usize>> = HashMap::new();
        let mut group_order: Vec<String> = Vec::new();

        if let Some(key_col) = self.data.get(by) {
            for i in 0..n {
                let key = key_col.get_str_at(i);
                if !groups.contains_key(&key) {
                    group_order.push(key.clone());
                }
                groups.entry(key).or_default().push(i);
            }
        }

        // 构建结果
        let mut result_columns = vec![self.columns[by].clone()];
        let mut result_data: Vec<Series> = Vec::new();

        // 键列
        let key_values: Vec<Option<String>> = group_order.iter().map(|s| Some(s.clone())).collect();
        result_data.push(Series::from_options_string(
            self.columns[by].clone(),
            &key_values,
        ));

        // 对每列（除键列外）执行聚合
        for (col_idx, col_name) in self.columns.iter().enumerate() {
            if col_idx == by {
                continue;
            }
            let series = &self.data[col_idx];
            let mut agg_values: Vec<Option<f64>> = Vec::with_capacity(group_order.len());

            for key in &group_order {
                let indices = &groups[key];
                match agg {
                    "count" => {
                        let count = indices
                            .iter()
                            .filter(|&&i| {
                                let v = series.get_str_at(i);
                                !v.is_empty() && v != "NaN"
                            })
                            .count();
                        agg_values.push(Some(count as f64));
                    }
                    "sum" => {
                        let sum: f64 = indices
                            .iter()
                            .filter_map(|&i| series.get_str_at(i).parse::<f64>().ok())
                            .sum();
                        agg_values.push(Some(sum));
                    }
                    "mean" => {
                        let values: Vec<f64> = indices
                            .iter()
                            .filter_map(|&i| series.get_str_at(i).parse::<f64>().ok())
                            .collect();
                        if values.is_empty() {
                            agg_values.push(None);
                        } else {
                            agg_values.push(Some(values.iter().sum::<f64>() / values.len() as f64));
                        }
                    }
                    "min" => {
                        let min_val = indices
                            .iter()
                            .filter_map(|&i| series.get_str_at(i).parse::<f64>().ok())
                            .fold(f64::INFINITY, f64::min);
                        if min_val.is_infinite() {
                            agg_values.push(None);
                        } else {
                            agg_values.push(Some(min_val));
                        }
                    }
                    "max" => {
                        let max_val = indices
                            .iter()
                            .filter_map(|&i| series.get_str_at(i).parse::<f64>().ok())
                            .fold(f64::NEG_INFINITY, f64::max);
                        if max_val.is_infinite() {
                            agg_values.push(None);
                        } else {
                            agg_values.push(Some(max_val));
                        }
                    }
                    _ => agg_values.push(None),
                }
            }

            // 数值聚合结果统一使用 Float 类型
            result_columns.push(col_name.clone());
            result_data.push(Series::new_float(Some(col_name.clone()), agg_values));
        }

        (
            group_order,
            DataFrame {
                columns: result_columns,
                data: result_data,
            },
        )
    }

    // ---------- 8.88: typed 单趟分组聚合 ----------

    /// 8.88: typed 单趟分组聚合（免键/值字符串化；旧 groupby_agg 保留兼容）。
    /// by: 分组键列索引（Int/Float/Bool/String；其他 dtype → Err）；
    /// agg: "sum"/"mean"/"count"/"min"/"max"；
    /// dropna: None/NaN 键 → 不属于任何组 (True) / 合成一组 (False)；
    /// sort: 是否按键排序（镜像 Python sorted；Null/NaN 组置末，
    /// 对齐 pandas na_position='last'）。
    /// 返回 (typed 键 Series, 聚合结果帧)——键序即最终输出序，Python 端免
    /// _groups 构建与重排。
    pub fn groupby_agg_typed(
        &self,
        by: usize,
        agg: &str,
        dropna: bool,
        sort: bool,
    ) -> Result<(Series, DataFrame), String> {
        if !matches!(agg, "sum" | "mean" | "count" | "min" | "max") {
            return Err(format!("unsupported agg: {agg}"));
        }
        if by >= self.data.len() {
            return Err(format!("column index {by} out of range"));
        }

        let (gids, order, perm) = groupby_key_gids(&self.data[by], dropna, sort)?;
        let ngroups = order.len();
        let mut result_columns: Vec<String> = Vec::new();
        let mut result_data: Vec<Series> = Vec::new();

        for (col_idx, col_name) in self.columns.iter().enumerate() {
            if col_idx == by {
                continue;
            }
            let series = &self.data[col_idx];
            let out: Series = match &series.data {
                ColumnData::Int(vals) => agg_int_column(col_name, vals, &gids, agg, ngroups, &perm),
                ColumnData::Float(vals) => {
                    agg_float_column(col_name, vals, &gids, agg, ngroups, &perm)
                }
                _ => {
                    return Err(format!(
                        "column {col_name} dtype unsupported by groupby_agg_typed"
                    ));
                }
            };
            result_columns.push(col_name.clone());
            result_data.push(out);
        }

        // 键 Series（typed；Null 组 → None）
        let key_series = groupby_key_series(&self.data[by], &order);

        Ok((
            key_series,
            DataFrame {
                columns: result_columns,
                data: result_data,
            },
        ))
    }

    // ---------- 简单查询（query 简化版） ----------

    /// 按列比较标量过滤行
    /// col_idx: 列索引
    /// op: ">" / "<" / ">=" / "<=" / "==" / "!="
    /// value: 比较值
    pub fn query_filter(&self, col_idx: usize, op: &str, value: f64) -> DataFrame {
        if col_idx >= self.data.len() {
            return DataFrame::new_empty();
        }
        let mask = self.data[col_idx].compare_scalar(op, value);
        self.filter_rows(&mask)
            .unwrap_or_else(|_| DataFrame::new_empty())
    }
}

// ---------- 8.90: SGB 单列 typed 分组聚合 ----------

/// 8.90: SGB 单列 typed 分组聚合（共享 8.88 键趟与单趟聚合函数，
/// 免键/值字符串化）。
/// keys/values: 分组键 Series 与值 Series（等长）；
/// agg: "sum"/"mean"/"count"/"min"/"max"；
/// dropna: None/NaN 键 → 不属于任何组 (True) / 合成一组 (False)；
/// sort: 按键排序（Null/NaN 组置末，对齐 pandas）。
/// 值列仅 int64/float64（其他 dtype → Err，Python 回退）。
/// 返回 (typed 键 Series, typed 值 Series)——键序即最终输出序。
pub fn groupby_agg_series_typed(
    keys: &Series,
    values: &Series,
    agg: &str,
    dropna: bool,
    sort: bool,
) -> Result<(Series, Series), String> {
    if !matches!(agg, "sum" | "mean" | "count" | "min" | "max") {
        return Err(format!("unsupported agg: {agg}"));
    }
    if keys.len() != values.len() {
        return Err("key/value length mismatch".to_string());
    }
    let (gids, order, perm) = groupby_key_gids(keys, dropna, sort)?;
    let ngroups = order.len();
    let name: &str = values.name().unwrap_or_default();
    let out: Series = match &values.data {
        ColumnData::Int(vals) => agg_int_column(name, vals, &gids, agg, ngroups, &perm),
        ColumnData::Float(vals) => agg_float_column(name, vals, &gids, agg, ngroups, &perm),
        _ => return Err("value dtype unsupported by groupby_agg_series_typed".to_string()),
    };
    Ok((groupby_key_series(keys, &order), out))
}

// ---------- 8.91: std/var Welford 内核 + typed value_counts ----------

/// 8.91: 单趟 Welford 单列分组 std/var（共享 8.90 键趟；数值稳定，
/// 精度等级对齐 numpy/pandas）。
/// kind: "std" | "var"；ddof: 自由度修正（>= 0）；skipna: False → 含缺失
/// 值的组 → 缺失；dropna/sort: 同 groupby_agg_series_typed（NaN/None 键
/// 原生处理，Null 组置末）。值列仅 int64/float64（其他 dtype → Err，
/// Python 回退）。
pub fn groupby_agg_series_std_var(
    keys: &Series,
    values: &Series,
    kind: &str,
    ddof: i64,
    skipna: bool,
    dropna: bool,
    sort: bool,
) -> Result<(Series, Series), String> {
    if !matches!(kind, "std" | "var") {
        return Err(format!("unsupported kind: {kind}"));
    }
    if ddof < 0 {
        return Err(format!("ddof must be >= 0, got {ddof}"));
    }
    if keys.len() != values.len() {
        return Err("key/value length mismatch".to_string());
    }
    let (gids, order, perm) = groupby_key_gids(keys, dropna, sort)?;
    let ngroups = order.len();
    let name: &str = values.name().unwrap_or_default();
    let n = gids.len();
    let mut cnt = vec![0i64; ngroups];
    let mut mean = vec![0f64; ngroups];
    let mut m2 = vec![0f64; ngroups];
    let mut has_null = vec![false; ngroups];

    let mut welford = |g: usize, x: f64| {
        cnt[g] += 1;
        let d = x - mean[g];
        mean[g] += d / cnt[g] as f64;
        m2[g] += d * (x - mean[g]);
    };
    match &values.data {
        ColumnData::Int(vals) => {
            for i in 0..n {
                let g = gids[i];
                if g < 0 {
                    continue;
                }
                let g = g as usize;
                match vals[i] {
                    Some(v) => welford(g, v as f64),
                    None => has_null[g] = true,
                }
            }
        }
        ColumnData::Float(vals) => {
            for i in 0..n {
                let g = gids[i];
                if g < 0 {
                    continue;
                }
                let g = g as usize;
                match vals[i] {
                    Some(v) => welford(g, v),
                    None => has_null[g] = true,
                }
            }
        }
        _ => return Err("value dtype unsupported by groupby_agg_series_std_var".to_string()),
    }

    let out: Vec<Option<f64>> = (0..ngroups)
        .map(|p| {
            let g = perm[p];
            if !skipna && has_null[g] {
                return None;
            }
            let denom = cnt[g] - ddof;
            if cnt[g] == 0 || denom <= 0 {
                return None;
            }
            // Welford M2 舍入可致极小负值 → 夹到 0（对齐 numpy）
            let v = (m2[g] / denom as f64).max(0.0);
            Some(if kind == "std" { v.sqrt() } else { v })
        })
        .collect();
    Ok((
        groupby_key_series(keys, &order),
        Series::new_float(Some(name.to_string()), out),
    ))
}

/// 8.91: typed value_counts（单趟计数 + 按计数稳定排序）。
/// dropna: True → 排除 None/NaN（对齐 pandas）；False → None/NaN 各成
/// 一组（vf 键以 None 表示，主流库为 NaN——表示层差异）。sort: 按计数
/// 排序（默认降序，ascending 升序）；并列保持首现顺序（稳定）。
/// int 列且 dropna=True 且 range <= 1M → 数组计数快路径（免海量
/// HashMap 插入）；否则走共享键趟。
/// 返回 (typed 值 Series, count i64 Series)。
pub fn value_counts_typed(
    col: &Series,
    sort: bool,
    ascending: bool,
    dropna: bool,
) -> Result<(Series, Series), String> {
    let (order, counts) = match &col.data {
        ColumnData::Int(vals) => int_value_counts(vals, dropna, col)?,
        ColumnData::Float(_) | ColumnData::Bool(_) => {
            let (gids, order, _perm) = groupby_key_gids(col, dropna, false)?;
            let ngroups = order.len();
            let mut cnt = vec![0i64; ngroups];
            for &g in gids.iter() {
                if g >= 0 {
                    cnt[g as usize] += 1;
                }
            }
            (order, cnt)
        }
        _ => return Err("dtype unsupported by value_counts_typed".to_string()),
    };
    let ngroups = order.len();
    let mut pairs: Vec<(usize, i64)> = (0..ngroups).map(|g| (g, counts[g])).collect();
    let n_valid: i64 = pairs.iter().map(|&(_, c)| c).sum();
    if sort && ngroups > 1 {
        // 全计数相等 → 稳定排序为 no-op（如全异值）→ 跳过
        let all_equal = n_valid % ngroups as i64 == 0
            && pairs.iter().all(|&(_, c)| c == n_valid / ngroups as i64);
        if !all_equal {
            if ascending {
                pairs.sort_by_key(|&(_, c)| c);
            } else {
                pairs.sort_by_key(|&(_, c)| std::cmp::Reverse(c));
            }
        }
    }
    let sorted_order: Vec<GroupKeyValue> = pairs.iter().map(|&(g, _)| order[g].clone()).collect();
    let out_counts: Vec<Option<i64>> = pairs.iter().map(|&(_, c)| Some(c)).collect();
    Ok((
        groupby_key_series(col, &sorted_order),
        Series::new_int(Some("count".to_string()), out_counts),
    ))
}

/// 8.91: int value_counts——dropna=True 且 range <= 1M → 数组计数
/// （O(n + range)，全异值免海量插入）；否则共享键趟。
/// 返回 (首现序键序列, 对应计数序列)。
fn int_value_counts(
    vals: &[Option<i64>],
    dropna: bool,
    col: &Series,
) -> Result<(Vec<GroupKeyValue>, Vec<i64>), String> {
    let mut min = i64::MAX;
    let mut max = i64::MIN;
    let mut has_valid = false;
    for v in vals.iter().flatten() {
        has_valid = true;
        if *v < min {
            min = *v;
        }
        if *v > max {
            max = *v;
        }
    }
    let range_ok = has_valid && dropna && (max as i128 - min as i128 + 1) <= 1_000_000;
    if !range_ok {
        let (gids, order, _perm) = groupby_key_gids(col, dropna, false)?;
        let ngroups = order.len();
        let mut cnt = vec![0i64; ngroups];
        for &g in gids.iter() {
            if g >= 0 {
                cnt[g as usize] += 1;
            }
        }
        return Ok((order, cnt));
    }
    let width = (max - min) as usize + 1;
    let mut arr = vec![0u64; width];
    let mut first_seen: Vec<i64> = Vec::with_capacity(width.min(vals.len()));
    for v in vals.iter().flatten() {
        let idx = (*v - min) as usize;
        if arr[idx] == 0 {
            first_seen.push(*v);
        }
        arr[idx] += 1;
    }
    let order: Vec<GroupKeyValue> = first_seen.iter().map(|&v| GroupKeyValue::Int(v)).collect();
    let counts: Vec<i64> = first_seen
        .iter()
        .map(|v| arr[(*v - min) as usize] as i64)
        .collect();
    Ok((order, counts))
}
