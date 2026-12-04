//! Series 的 PyO3 绑定：将 Rust 端 Series 方法暴露给 Python。
//!
//! 该模块包含单个 `#[pymethods] impl PySeries` 块，涵盖构造、属性、切片、
//! 比较、聚合、缺失值、Categorical 访问器、排序、字符串方法、窗口/排名、
//! 日期时间、插值/采样/重采样、分组聚合与表达式过滤等全部 Python 可见方法。
//!
//! 所有计算密集型方法均通过 `py.detach` 释放 GIL 后再委托给 Rust 端 :struct:`Series`。

use pyo3::IntoPyObject;
use pyo3::Py;
use pyo3::prelude::*;
use pyo3::types::PyAny;
use pyo3::types::PyAnyMethods;
use pyo3::types::{PyBool, PyBoolMethods, PyBytes, PyFloat, PyInt, PyList, PyString, PyTuple};
use rayon::prelude::*;

use crate::core::dtype::{CategoricalData, ColumnData, DType};
use crate::core::series::{AggResult, PySeries, Series};

impl PySeries {
    /// 将 Bool 掩码包装为 PySeries（保留 base 的列名）；比较零穿越路径共用。
    /// Bool 列存储为 Vec<Option<bool>>：比较/isin 掩码无缺失（None 位已按
    /// False 处理在内核内），全部以 Some 存储。
    fn from_bool_mask(base: &Series, mask: Vec<bool>) -> PySeries {
        let mask: Vec<Option<bool>> = mask.into_iter().map(Some).collect();
        PySeries {
            inner: Series {
                name: base.name.clone(),
                data: ColumnData::Bool(mask),
            },
        }
    }
}

#[pymethods]
impl PySeries {
    /// 构造: data 必须是 list，每个元素是 None/bool/int/float/str
    #[new]
    #[pyo3(signature = (data, name=None, dtype=None))]
    fn new(data: &Bound<'_, PyAny>, name: Option<String>, dtype: Option<&str>) -> PyResult<Self> {
        let pylist: &Bound<'_, PyList> = data
            .cast::<PyList>()
            .map_err(|_| pyo3::exceptions::PyTypeError::new_err("Series data must be a list"))?;

        // 如果指定了 dtype，使用指定的类型
        if let Some(dt_str) = dtype {
            let dt = DType::parse(dt_str).unwrap_or(DType::Object);
            return Self::new_with_dtype(pylist, name, dt);
        }

        // 类型推断: bool -> int -> float -> str (按"最宽"覆盖)
        let mut all_bool = true;
        let mut all_int = true;
        let mut all_float = true;
        let mut all_int_or_float = true;
        let mut all_numeric = true;
        let mut any_non_null = false;
        let mut has_none = false;

        for item in pylist.iter() {
            if item.is_none() {
                has_none = true;
                continue;
            }
            any_non_null = true;
            if !item.is_instance_of::<PyBool>() {
                all_bool = false;
            }
            if !item.is_instance_of::<PyInt>() {
                all_int = false;
            }
            if !item.is_instance_of::<PyFloat>() {
                all_float = false;
            }
            if !item.is_instance_of::<PyInt>() && !item.is_instance_of::<PyFloat>() {
                all_int_or_float = false;
            }
            if !item.is_instance_of::<PyBool>()
                && !item.is_instance_of::<PyInt>()
                && !item.is_instance_of::<PyFloat>()
            {
                all_numeric = false;
            }
        }

        // 全 None 时默认 object (避免误判为 bool)
        // 有 None 值时，整数和布尔类型提升为 float（NaN 需要浮点存储）
        let dtype = if !any_non_null {
            DType::Object
        } else if all_bool {
            if has_none {
                DType::Float64
            } else {
                DType::Bool
            }
        } else if all_int {
            if has_none {
                DType::Float64
            } else {
                DType::Int64
            }
        } else if all_float || all_int_or_float || all_numeric {
            DType::Float64
        } else {
            DType::Object
        };

        let inner = match dtype {
            DType::Bool => {
                let mut v: Vec<Option<bool>> = Vec::with_capacity(pylist.len());
                for item in pylist.iter() {
                    if item.is_none() {
                        v.push(None);
                    } else if let Ok(b) = item.cast::<PyBool>() {
                        v.push(Some(b.is_true()));
                    } else {
                        return Err(pyo3::exceptions::PyTypeError::new_err(
                            "type mismatch (bool)",
                        ));
                    }
                }
                crate::core::series::Series::new_bool(name, v)
            }
            DType::Int64 => {
                let mut v: Vec<Option<i64>> = Vec::with_capacity(pylist.len());
                for item in pylist.iter() {
                    if item.is_none() {
                        v.push(None);
                    } else if let Ok(i) = item.cast::<PyInt>() {
                        v.push(Some(i.extract::<i64>()?));
                    } else {
                        return Err(pyo3::exceptions::PyTypeError::new_err(
                            "type mismatch (int)",
                        ));
                    }
                }
                crate::core::series::Series::new_int(name, v)
            }
            DType::Float64 => {
                let mut v: Vec<Option<f64>> = Vec::with_capacity(pylist.len());
                for item in pylist.iter() {
                    if item.is_none() {
                        v.push(None);
                    } else if let Ok(f) = item.cast::<PyFloat>() {
                        v.push(Some(f.extract::<f64>()?));
                    } else if let Ok(i) = item.cast::<PyInt>() {
                        v.push(Some(i.extract::<i64>()? as f64));
                    } else {
                        return Err(pyo3::exceptions::PyTypeError::new_err(
                            "type mismatch (float)",
                        ));
                    }
                }
                crate::core::series::Series::new_float(name, v)
            }
            DType::Object => {
                let mut v: Vec<Option<String>> = Vec::with_capacity(pylist.len());
                for item in pylist.iter() {
                    if item.is_none() {
                        v.push(None);
                    } else if let Ok(s) = item.cast::<PyString>() {
                        v.push(Some(s.extract::<String>()?));
                    } else if let Ok(b) = item.cast::<PyBool>() {
                        v.push(Some(b.extract::<bool>()?.to_string()));
                    } else if let Ok(i) = item.cast::<PyInt>() {
                        v.push(Some(i.extract::<i64>()?.to_string()));
                    } else if let Ok(f) = item.cast::<PyFloat>() {
                        let fv = f.extract::<f64>()?;
                        if fv.is_nan() {
                            // NaN 在 object dtype 中存储为 None, 便于缺失值检测
                            v.push(None);
                        } else {
                            v.push(Some(fv.to_string()));
                        }
                    } else {
                        // 其他类型 (如 list/dict) 使用 str() 转为字符串
                        let s = item.str()?;
                        v.push(Some(s.extract::<String>()?));
                    }
                }
                crate::core::series::Series::new_string(name, v)
            }
            DType::Categorical => {
                // Categorical: 只接受字符串, 自动去重编码
                let mut raw: Vec<Option<String>> = Vec::with_capacity(pylist.len());
                for item in pylist.iter() {
                    if item.is_none() {
                        raw.push(None);
                    } else if let Ok(s) = item.cast::<PyString>() {
                        raw.push(Some(s.extract::<String>()?));
                    } else {
                        raw.push(Some(item.str()?.extract::<String>()?));
                    }
                }
                // 构建 categories 映射
                let mut cat_map: std::collections::HashMap<String, i32> =
                    std::collections::HashMap::new();
                let mut categories: Vec<String> = Vec::new();
                let mut codes: Vec<Option<i32>> = Vec::with_capacity(raw.len());
                for val in &raw {
                    match val {
                        Some(s) => {
                            let next_idx = categories.len() as i32;
                            let code = *cat_map.entry(s.clone()).or_insert_with(|| {
                                categories.push(s.clone());
                                next_idx
                            });
                            codes.push(Some(code));
                        }
                        None => codes.push(None),
                    }
                }
                crate::core::series::Series {
                    name,
                    data: ColumnData::Categorical(CategoricalData {
                        categories,
                        codes,
                        ordered: false,
                    }),
                }
            }
        };

        Ok(PySeries { inner })
    }

    // ---------- 属性 ----------

    #[getter]
    fn name(&self) -> Option<&str> {
        self.inner.name()
    }
    #[setter]
    fn set_name(&mut self, value: Option<String>) {
        self.inner.set_name(value);
    }
    #[getter]
    fn dtype(&self) -> &'static str {
        self.inner.dtype_name()
    }
    #[getter]
    fn shape(&self) -> (usize,) {
        self.inner.shape()
    }
    #[getter]
    fn size(&self) -> usize {
        self.inner.len()
    }
    #[getter]
    fn empty(&self) -> bool {
        self.inner.is_empty()
    }
    #[getter]
    fn nbytes(&self) -> usize {
        self.inner.nbytes()
    }

    /// 原始 list (None -> Python None)
    #[getter]
    fn values<'py>(&self, py: Python<'py>) -> Bound<'py, PyList> {
        self.inner.data.to_py_list(py)
    }

    /// 设置指定位置的值 (用于 Python 端 __setitem__)
    fn set_value(&mut self, idx: usize, value: &Bound<'_, PyAny>) -> PyResult<()> {
        // None 值: 各类型统一设为 None
        if value.is_none() {
            match &mut self.inner.data {
                ColumnData::Float(v) => {
                    if idx < v.len() {
                        v[idx] = None;
                    }
                }
                ColumnData::Int(v) => {
                    if idx < v.len() {
                        v[idx] = None;
                    }
                }
                ColumnData::Bool(v) => {
                    if idx < v.len() {
                        v[idx] = None;
                    }
                }
                ColumnData::String(v) => {
                    if idx < v.len() {
                        v[idx] = None;
                    }
                }
                ColumnData::Categorical(c) => {
                    if idx < c.codes.len() {
                        c.codes[idx] = None;
                    }
                }
            }
            return Ok(());
        }
        // 数值/字符串值: 按 data 类型提取并设置
        match &mut self.inner.data {
            ColumnData::Float(v) => {
                if idx >= v.len() {
                    return Err(pyo3::exceptions::PyIndexError::new_err(
                        "index out of range",
                    ));
                }
                let f: f64 = value.extract()?;
                v[idx] = Some(f);
            }
            ColumnData::Int(v) => {
                if idx >= v.len() {
                    return Err(pyo3::exceptions::PyIndexError::new_err(
                        "index out of range",
                    ));
                }
                // nan -> None; 否则 as i64
                if let Ok(f) = value.extract::<f64>() {
                    if f.is_nan() {
                        v[idx] = None;
                    } else {
                        v[idx] = Some(f as i64);
                    }
                }
            }
            ColumnData::Bool(v) => {
                if idx >= v.len() {
                    return Err(pyo3::exceptions::PyIndexError::new_err(
                        "index out of range",
                    ));
                }
                if let Ok(b) = value.extract::<bool>() {
                    v[idx] = Some(b);
                } else if let Ok(f) = value.extract::<f64>() {
                    v[idx] = Some(f != 0.0);
                }
            }
            ColumnData::String(v) => {
                if idx >= v.len() {
                    return Err(pyo3::exceptions::PyIndexError::new_err(
                        "index out of range",
                    ));
                }
                if let Ok(s) = value.extract::<String>() {
                    v[idx] = Some(s);
                }
            }
            ColumnData::Categorical(c) => {
                if idx >= c.codes.len() {
                    return Err(pyo3::exceptions::PyIndexError::new_err(
                        "index out of range",
                    ));
                }
                if let Ok(f) = value.extract::<f64>() {
                    c.codes[idx] = if f.is_nan() { None } else { Some(f as i32) };
                }
            }
        }
        Ok(())
    }

    // ---------- 切片 / 过滤 ----------

    fn head(&self, py: Python<'_>, n: usize) -> Self {
        let inner = py.detach(|| self.inner.head(n));
        PySeries { inner }
    }
    fn tail(&self, py: Python<'_>, n: usize) -> Self {
        let inner = py.detach(|| self.inner.tail(n));
        PySeries { inner }
    }
    fn filter(&self, py: Python<'_>, mask: Vec<bool>) -> PyResult<Self> {
        if mask.len() != self.inner.len() {
            return Err(pyo3::exceptions::PyValueError::new_err(format!(
                "mask length {} != series length {}",
                mask.len(),
                self.inner.len()
            )));
        }
        let inner = py.detach(|| self.inner.filter(&mask));
        Ok(PySeries { inner })
    }

    /// 以 Bool Series 掩码过滤（零穿越：mask 按引用，无 Vec<bool> 边界穿越）。
    fn filter_series(&self, py: Python<'_>, mask: &Self) -> Self {
        let inner = py.detach(|| self.inner.filter_by_series(&mask.inner));
        PySeries { inner }
    }

    /// bool Series 中为 True 的位置（0-based，None→false）。
    fn true_positions<'a>(&self, py: Python<'a>) -> PyResult<Bound<'a, PyList>> {
        let pos: Vec<usize> = match &self.inner.data {
            ColumnData::Bool(v) => v
                .iter()
                .enumerate()
                .filter(|(_, b)| b.unwrap_or(false))
                .map(|(i, _)| i)
                .collect(),
            _ => {
                return Err(pyo3::exceptions::PyTypeError::new_err(
                    "true_positions requires a bool Series",
                ));
            }
        };
        PyList::new(py, pos)
    }

    // ---------- 比较 (零穿越：返回 Bool Series；类型不支持返回 None，Python 回退/报错) ----------

    fn eq_scalar(&self, py: Python<'_>, value: &Bound<'_, PyAny>) -> Option<Self> {
        // 在 GIL 内提取 Rust 值，然后释放 GIL 计算掩码。
        // PyBool 必须在 PyInt 之前（bool 是 int 子类，PyInt 会先捕获）；
        // 内核已支持跨 dtype 提升比较（bool/int/float 列互认，缺失位 False）
        let mask: Vec<bool> = if let Ok(b) = value.cast::<PyBool>() {
            let v = b.is_true();
            py.detach(|| self.inner.eq_scalar_bool(v))
        } else if let Ok(i) = value.cast::<PyInt>() {
            let v = i.extract::<i64>().ok()?;
            py.detach(|| self.inner.eq_scalar_i64(v))
        } else if let Ok(f) = value.cast::<PyFloat>() {
            let v = f.extract::<f64>().ok()?;
            py.detach(|| self.inner.eq_scalar_f64(v))
        } else if let Ok(s) = value.cast::<PyString>() {
            let v = s.extract::<String>().ok()?;
            py.detach(|| self.inner.eq_scalar_str(&v))
        } else {
            return None;
        };
        Some(Self::from_bool_mask(&self.inner, mask))
    }

    fn ne_scalar(&self, py: Python<'_>, value: &Bound<'_, PyAny>) -> Option<Self> {
        // 复用 eq 分派，掩码并行取反（eq 结果无缺失位）
        let r = self.eq_scalar(py, value)?;
        let mask: Vec<bool> = match &r.inner.data {
            ColumnData::Bool(v) => v.par_iter().map(|b| !b.unwrap_or(false)).collect(),
            _ => return None,
        };
        Some(Self::from_bool_mask(&r.inner, mask))
    }

    fn gt_scalar(&self, py: Python<'_>, value: &Bound<'_, PyAny>) -> Option<Self> {
        // PyBool 先于 PyInt（bool 是 int 子类）；bool 标量 → 1/0 走 i64 分支
        // （内核 Bool 列已支持 0/1 提升比较）
        let mask: Vec<bool> = if let Ok(b) = value.cast::<PyBool>() {
            let v = if b.is_true() { 1 } else { 0 };
            py.detach(|| self.inner.gt_scalar_i64(v))
        } else if let Ok(i) = value.cast::<PyInt>() {
            let v = i.extract::<i64>().ok()?;
            py.detach(|| self.inner.gt_scalar_i64(v))
        } else if let Ok(f) = value.cast::<PyFloat>() {
            let v = f.extract::<f64>().ok()?;
            py.detach(|| self.inner.gt_scalar_f64(v))
        } else {
            return None;
        };
        Some(Self::from_bool_mask(&self.inner, mask))
    }

    fn lt_scalar(&self, py: Python<'_>, value: &Bound<'_, PyAny>) -> Option<Self> {
        // PyBool 先于 PyInt（bool 是 int 子类）；bool 标量 → 1/0 走 i64 分支
        let mask: Vec<bool> = if let Ok(b) = value.cast::<PyBool>() {
            let v = if b.is_true() { 1 } else { 0 };
            py.detach(|| self.inner.lt_scalar_i64(v))
        } else if let Ok(i) = value.cast::<PyInt>() {
            let v = i.extract::<i64>().ok()?;
            py.detach(|| self.inner.lt_scalar_i64(v))
        } else if let Ok(f) = value.cast::<PyFloat>() {
            let v = f.extract::<f64>().ok()?;
            py.detach(|| self.inner.lt_scalar_f64(v))
        } else {
            return None;
        };
        Some(Self::from_bool_mask(&self.inner, mask))
    }

    fn ge_scalar(&self, py: Python<'_>, value: &Bound<'_, PyAny>) -> Option<Self> {
        // PyBool 先于 PyInt（bool 是 int 子类）；bool 标量 → 1/0 走 i64 分支
        let mask: Vec<bool> = if let Ok(b) = value.cast::<PyBool>() {
            let v = if b.is_true() { 1 } else { 0 };
            py.detach(|| self.inner.ge_scalar_i64(v))
        } else if let Ok(i) = value.cast::<PyInt>() {
            let v = i.extract::<i64>().ok()?;
            py.detach(|| self.inner.ge_scalar_i64(v))
        } else if let Ok(f) = value.cast::<PyFloat>() {
            let v = f.extract::<f64>().ok()?;
            py.detach(|| self.inner.ge_scalar_f64(v))
        } else {
            return None;
        };
        Some(Self::from_bool_mask(&self.inner, mask))
    }

    fn le_scalar(&self, py: Python<'_>, value: &Bound<'_, PyAny>) -> Option<Self> {
        // PyBool 先于 PyInt（bool 是 int 子类）；bool 标量 → 1/0 走 i64 分支
        let mask: Vec<bool> = if let Ok(b) = value.cast::<PyBool>() {
            let v = if b.is_true() { 1 } else { 0 };
            py.detach(|| self.inner.le_scalar_i64(v))
        } else if let Ok(i) = value.cast::<PyInt>() {
            let v = i.extract::<i64>().ok()?;
            py.detach(|| self.inner.le_scalar_i64(v))
        } else if let Ok(f) = value.cast::<PyFloat>() {
            let v = f.extract::<f64>().ok()?;
            py.detach(|| self.inner.le_scalar_f64(v))
        } else {
            return None;
        };
        Some(Self::from_bool_mask(&self.inner, mask))
    }

    // ---------- 聚合 ----------

    fn count(&self, py: Python<'_>) -> usize {
        py.detach(|| self.inner.count())
    }

    fn sum<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let dtype = self.inner.dtype();
        let result = py.detach(|| match dtype {
            DType::Int64 => self
                .inner
                .sum_i64()
                .map(AggResult::Int)
                .unwrap_or(AggResult::None),
            DType::Float64 => self
                .inner
                .sum_f64()
                .map(AggResult::Float)
                .unwrap_or(AggResult::None),
            DType::Bool => AggResult::Usize(self.inner.sum_bool()),
            _ => AggResult::None,
        });
        match result {
            AggResult::Int(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::Float(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::Usize(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::Bool(v) => Ok(v.into_pyobject(py)?.as_any().clone()),
            AggResult::Str(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::None => Ok(py.None().into_bound(py)),
        }
    }

    fn mean<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.mean().map(AggResult::Float));
        match result {
            Some(AggResult::Float(v)) => Ok(v.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    fn min<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let dtype = self.inner.dtype();
        let result = py.detach(|| match dtype {
            DType::Int64 => self
                .inner
                .min_i64()
                .map(AggResult::Int)
                .unwrap_or(AggResult::None),
            DType::Float64 => self
                .inner
                .min_f64()
                .map(AggResult::Float)
                .unwrap_or(AggResult::None),
            DType::Object => self
                .inner
                .min_str()
                .map(AggResult::Str)
                .unwrap_or(AggResult::None),
            DType::Bool => self
                .inner
                .min_bool()
                .map(AggResult::Bool)
                .unwrap_or(AggResult::None),
            _ => AggResult::None,
        });
        match result {
            AggResult::Int(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::Float(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::Usize(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::Bool(v) => Ok(v.into_pyobject(py)?.as_any().clone()),
            AggResult::Str(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::None => Ok(py.None().into_bound(py)),
        }
    }

    fn max<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let dtype = self.inner.dtype();
        let result = py.detach(|| match dtype {
            DType::Int64 => self
                .inner
                .max_i64()
                .map(AggResult::Int)
                .unwrap_or(AggResult::None),
            DType::Float64 => self
                .inner
                .max_f64()
                .map(AggResult::Float)
                .unwrap_or(AggResult::None),
            DType::Object => self
                .inner
                .max_str()
                .map(AggResult::Str)
                .unwrap_or(AggResult::None),
            DType::Bool => self
                .inner
                .max_bool()
                .map(AggResult::Bool)
                .unwrap_or(AggResult::None),
            _ => AggResult::None,
        });
        match result {
            AggResult::Int(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::Float(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::Usize(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::Bool(v) => Ok(v.into_pyobject(py)?.as_any().clone()),
            AggResult::Str(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::None => Ok(py.None().into_bound(py)),
        }
    }

    fn std<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.std().map(AggResult::Float));
        match result {
            Some(AggResult::Float(v)) => Ok(v.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    fn var<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.var().map(AggResult::Float));
        match result {
            Some(AggResult::Float(v)) => Ok(v.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    fn median<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.median().map(AggResult::Float));
        match result {
            Some(AggResult::Float(v)) => Ok(v.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    fn any<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.any().map(AggResult::Bool));
        match result {
            Some(AggResult::Bool(v)) => Ok(v.into_pyobject(py)?.as_any().clone()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    fn all<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.all().map(AggResult::Bool));
        match result {
            Some(AggResult::Bool(v)) => Ok(v.into_pyobject(py)?.as_any().clone()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    // ---------- 缺失值 ----------

    fn isnull<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        let mask = py.detach(|| self.inner.isnull());
        PyList::new(py, mask.iter().copied())
    }

    fn notnull<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        let mask = py.detach(|| self.inner.notnull());
        PyList::new(py, mask.iter().copied())
    }

    fn dropna(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.dropna());
        PySeries { inner }
    }

    /// 与 dropna 等价，但额外返回被保留行的原始位置索引，
    /// 让 Python 层跳过 notnull() 二次调用与循环重建索引。
    fn dropna_with_index(&self, py: Python<'_>) -> (Self, Vec<usize>) {
        let (inner, indices) = py.detach(|| self.inner.dropna_with_index());
        (PySeries { inner }, indices)
    }

    /// 填充缺失值 (根据 dtype 自动选择)
    fn fillna<'py>(&self, py: Python<'py>, value: &Bound<'_, PyAny>) -> PyResult<Self> {
        let dtype = self.inner.dtype();
        let inner = match dtype {
            DType::Int64 => {
                let v: i64 = value.extract::<i64>()?;
                py.detach(|| self.inner.fillna_i64(v))
            }
            DType::Float64 => {
                let v: f64 = value.extract::<f64>()?;
                py.detach(|| self.inner.fillna_f64(v))
            }
            DType::Bool => {
                let v: bool = value.extract::<bool>()?;
                py.detach(|| self.inner.fillna_bool(v))
            }
            DType::Object => {
                let v: String = value.extract::<String>()?;
                py.detach(|| self.inner.fillna_string(&v))
            }
            DType::Categorical => {
                let v: String = value.extract::<String>()?;
                py.detach(|| self.inner.fillna_categorical(&v))
            }
        };
        Ok(PySeries { inner })
    }

    // ---------- 唯一值 ----------

    fn unique(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.unique());
        PySeries { inner }
    }

    /// 8.83: concat 快路径（C 级 extend，无物化）。所有 series 须同 dtype
    /// （int64/float64/bool；object 存储的混合原始值由 Python 侧走原路径）；
    /// 结果 name 为 None（与 Python concat 语义一致）。
    #[staticmethod]
    fn concat_series(series_list: Vec<PySeries>) -> PyResult<Self> {
        let ss: Vec<Series> = series_list.into_iter().map(|s| s.inner).collect();
        if ss.is_empty() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "concat_series requires at least one series",
            ));
        }
        let d0 = ss[0].dtype();
        if !matches!(
            d0,
            crate::core::dtype::DType::Int64
                | crate::core::dtype::DType::Float64
                | crate::core::dtype::DType::Bool
        ) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "concat_series unsupported dtype",
            ));
        }
        for s in ss.iter().skip(1) {
            if s.dtype() != d0 {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "concat_series dtype mismatch",
                ));
            }
        }
        let refs: Vec<&Series> = ss.iter().collect();
        Ok(PySeries {
            inner: Series::concat_all(&refs),
        })
    }

    /// 8.85: 打包为小端字节缓冲（int64/float64 无 None）；否则 Err 由 Python 回退。
    fn to_flat_buffer<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        let buf = py
            .detach(|| self.inner.to_flat_buffer())
            .map_err(|e: String| pyo3::exceptions::PyValueError::new_err(e))?;
        Ok(PyBytes::new(py, &buf))
    }

    /// 8.86: 分组感知单趟 transform（key 为等长 Series）；门控不满足 Err 由 Python 回退。
    fn group_transform(&self, key: &PySeries, op: &str, dropna: bool) -> PyResult<Self> {
        let r = self
            .inner
            .group_transform(&key.inner, op, dropna)
            .map_err(|e: String| pyo3::exceptions::PyValueError::new_err(e))?;
        Ok(PySeries { inner: r })
    }

    fn nunique(&self, py: Python<'_>) -> usize {
        py.detach(|| self.inner.nunique())
    }

    // ---------- Categorical 访问器 ----------

    fn cat_categories<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let cats: Option<Vec<String>> = py.detach(|| self.inner.cat_categories().cloned());
        match cats {
            Some(c) => Ok(c.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
        }
    }

    fn cat_codes<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let codes: Option<Vec<Option<i32>>> = py.detach(|| self.inner.cat_codes().cloned());
        match codes {
            Some(codes) => {
                let list = PyList::empty(py);
                for c in codes {
                    match c {
                        Some(v) => list.append(v).unwrap(),
                        None => list.append(py.None()).unwrap(),
                    }
                }
                Ok(list.into_any())
            }
            None => Ok(py.None().into_bound(py)),
        }
    }

    fn cat_ordered(&self) -> Option<bool> {
        self.inner.cat_ordered()
    }

    fn cat_add_categories(&self, py: Python<'_>, new_cats: Vec<String>) -> Option<PySeries> {
        py.detach(|| {
            self.inner
                .cat_add_categories(&new_cats)
                .map(|s| PySeries { inner: s })
        })
    }

    fn cat_remove_unused_categories(&self, py: Python<'_>) -> Option<PySeries> {
        py.detach(|| {
            self.inner
                .cat_remove_unused_categories()
                .map(|s| PySeries { inner: s })
        })
    }

    fn cat_rename_categories(&self, py: Python<'_>, new_names: Vec<String>) -> Option<PySeries> {
        py.detach(|| {
            self.inner
                .cat_rename_categories(&new_names)
                .map(|s| PySeries { inner: s })
        })
    }

    fn cat_as_ordered(&self) -> Option<PySeries> {
        self.inner.cat_as_ordered().map(|s| PySeries { inner: s })
    }

    fn cat_as_unordered(&self) -> Option<PySeries> {
        self.inner.cat_as_unordered().map(|s| PySeries { inner: s })
    }

    // ---------- 显示辅助 ----------

    /// 转换为字符串列表 (None -> "NaN")
    fn to_string_vec<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        let svec: Vec<String> = py.detach(|| self.inner.to_string_vec());
        PyList::new(py, svec.iter().map(|s| s.as_str()))
    }

    // ---------- 排序 ----------

    fn sort_values(&self, py: Python<'_>, ascending: bool) -> Self {
        let inner = py.detach(|| self.inner.sort_values(ascending));
        PySeries { inner }
    }

    fn sort_index(&self, py: Python<'_>, ascending: bool) -> Self {
        let inner = py.detach(|| self.inner.sort_index(ascending));
        PySeries { inner }
    }

    /// 返回 nlargest/nsmallest 对应的原始索引列表。
    /// - n: 数量
    /// - keep: "first" / "last" / "all"
    /// - largest: true=nlargest，false=nsmallest
    fn arg_top_n<'py>(
        &self,
        py: Python<'py>,
        n: usize,
        keep: &str,
        largest: bool,
    ) -> PyResult<Bound<'py, PyList>> {
        let idx: Vec<usize> = py.detach(|| self.inner.arg_top_n(n, keep, largest));
        PyList::new(py, idx.iter().copied())
    }

    // ---------- 前向/后向填充 ----------

    fn ffill(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.ffill());
        PySeries { inner }
    }

    fn bfill(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.bfill());
        PySeries { inner }
    }

    // ---------- Series vs Series 逐元素运算（Rust 加速路径） ----------

    /// 逐元素算术运算：Series vs Series。
    /// 仅支持 Int64/Float64 且长度相同；不满足时返回 None，Python 层回退。
    fn elementwise_arith_series<'py>(
        &self,
        py: Python<'py>,
        other: &Self,
        op: &str,
        reverse: bool,
        fill_value: Option<f64>,
    ) -> Option<Self> {
        let op_owned = op.to_string();
        let result = py.detach(|| {
            self.inner
                .elementwise_arith_series(&other.inner, &op_owned, reverse, fill_value)
        });
        result.map(|inner| PySeries { inner })
    }

    /// 逐元素比较运算：Series vs Series。
    /// 仅支持 Int64/Float64 且长度相同；不满足时返回 None，Python 层回退。
    fn elementwise_compare_series<'py>(
        &self,
        py: Python<'py>,
        other: &Self,
        op_name: &str,
        fill_value: Option<f64>,
    ) -> Option<Self> {
        let op_owned = op_name.to_string();
        let result = py.detach(|| {
            self.inner
                .elementwise_compare_series(&other.inner, &op_owned, fill_value)
        });
        result.map(|inner| PySeries { inner })
    }

    /// 逐元素算术运算：Series vs 标量（标量广播）。
    /// 仅支持 self 为 Int64/Float64 且标量为 int/float；不满足时返回 None，Python 层回退。
    fn elementwise_arith_scalar(
        &self,
        py: Python<'_>,
        scalar: &Bound<'_, PyAny>,
        op: &str,
        reverse: bool,
        fill_value: Option<f64>,
    ) -> Option<Self> {
        // 提取标量为 f64；失败（非数值）返回 None，Python 层回退
        let scalar_f64: f64 = match scalar.extract::<f64>() {
            Ok(v) => v,
            Err(_) => return None,
        };
        // 标量是否为 int 类型（bool 视为 int）；决定结果能否保留 Int
        let scalar_is_int = !scalar.is_instance_of::<PyFloat>();
        let op_owned = op.to_string();
        let result = py.detach(|| {
            self.inner.elementwise_arith_scalar(
                scalar_f64,
                scalar_is_int,
                &op_owned,
                reverse,
                fill_value,
            )
        });
        result.map(|inner| PySeries { inner })
    }

    // ---------- 字符串方法 ----------

    fn str_upper(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.str_upper());
        PySeries { inner }
    }

    fn str_lower(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.str_lower());
        PySeries { inner }
    }

    fn str_len(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.str_len());
        PySeries { inner }
    }

    fn str_strip(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.str_strip());
        PySeries { inner }
    }

    fn str_contains<'py>(&self, py: Python<'py>, pattern: &str) -> PyResult<Bound<'py, PyList>> {
        // pattern 是 &str，闭包需要捕获它；&str 是 Sync，可以用
        let mask: Vec<bool> = py.detach(|| self.inner.str_contains(pattern));
        PyList::new(py, mask.iter().copied())
    }

    fn str_replace(&self, py: Python<'_>, from: &str, to: &str) -> Self {
        // 将 &str 转为 String，避免闭包捕获引用生命期问题
        let from_owned = from.to_string();
        let to_owned = to.to_string();
        let inner = py.detach(|| self.inner.str_replace(&from_owned, &to_owned));
        PySeries { inner }
    }

    // ---------- 分位数 / 排名 / searchsorted ----------

    fn quantile<'py>(&self, py: Python<'py>, q: f64) -> PyResult<Bound<'py, PyAny>> {
        match py.detach(|| self.inner.quantile(q)) {
            Some(v) => Ok(v.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
        }
    }

    /// rsarray.searchsorted：返回 values 在已升序（或经 sorter 重排后升序）的
    /// self 中的插入位置。返回与 values 等长的 usize 列表。
    #[pyo3(signature = (values, side="left", sorter=None))]
    fn searchsorted<'py>(
        &self,
        py: Python<'py>,
        values: &Bound<'py, PyAny>,
        side: &str,
        sorter: Option<&Bound<'py, PyAny>>,
    ) -> PyResult<Bound<'py, PyList>> {
        // 解析 values：标量 → 单元素列表；列表/元组 → 元素逐一转 f64
        let vals_f64: Vec<f64> = if let Ok(list) = values.cast::<PyList>() {
            list.iter()
                .map(|x| {
                    x.extract::<f64>().or_else(|_| {
                        x.extract::<i64>()
                            .map(|i| i as f64)
                            .or_else(|_| x.extract::<bool>().map(|b| if b { 1.0 } else { 0.0 }))
                    })
                })
                .collect::<PyResult<Vec<f64>>>()?
        } else if let Ok(t) = values.cast::<pyo3::types::PyTuple>() {
            t.iter()
                .map(|x| {
                    x.extract::<f64>().or_else(|_| {
                        x.extract::<i64>()
                            .map(|i| i as f64)
                            .or_else(|_| x.extract::<bool>().map(|b| if b { 1.0 } else { 0.0 }))
                    })
                })
                .collect::<PyResult<Vec<f64>>>()?
        } else {
            // 标量
            let v: f64 = values
                .extract::<f64>()
                .or_else(|_| values.extract::<i64>().map(|i| i as f64))
                .or_else(|_| values.extract::<bool>().map(|b| if b { 1.0 } else { 0.0 }))
                .map_err(|_| {
                    pyo3::exceptions::PyTypeError::new_err(
                        "searchsorted 'value' must be numeric scalar or iterable",
                    )
                })?;
            vec![v]
        };

        // 解析 sorter：Option<Vec<usize>>。传入 None/list/tuple。
        let sorter_vec: Option<Vec<usize>> = if let Some(s) = sorter {
            if s.is_none() {
                None
            } else if let Ok(list) = s.cast::<PyList>() {
                let mut v = Vec::with_capacity(list.len());
                for item in list.iter() {
                    let i: i64 = item.extract().map_err(|_| {
                        pyo3::exceptions::PyTypeError::new_err(
                            "searchsorted sorter must be list[int]",
                        )
                    })?;
                    v.push(i.max(0) as usize);
                }
                Some(v)
            } else if let Ok(t) = s.cast::<pyo3::types::PyTuple>() {
                let mut v = Vec::with_capacity(t.len());
                for item in t.iter() {
                    let i: i64 = item.extract().map_err(|_| {
                        pyo3::exceptions::PyTypeError::new_err(
                            "searchsorted sorter must be tuple[int]",
                        )
                    })?;
                    v.push(i.max(0) as usize);
                }
                Some(v)
            } else {
                return Err(pyo3::exceptions::PyTypeError::new_err(
                    "searchsorted sorter must be None or list[int]/tuple[int]",
                ));
            }
        } else {
            None
        };

        let side_valid = if side != "left" && side != "right" {
            return Err(pyo3::exceptions::PyValueError::new_err(format!(
                "searchsorted side must be 'left' or 'right', got '{side}'"
            )));
        } else {
            side
        };

        let result = py.detach(|| match &sorter_vec {
            Some(idx) => self.inner.searchsorted(&vals_f64, side_valid, Some(idx)),
            None => self.inner.searchsorted(&vals_f64, side_valid, None),
        });
        PyList::new(py, result)
    }

    #[pyo3(signature = (method, ascending, na_option=None))]
    fn rank<'py>(
        &self,
        py: Python<'py>,
        method: &str,
        ascending: bool,
        na_option: Option<&str>,
    ) -> PyResult<Bound<'py, PyList>> {
        let ranks = py.detach(|| self.inner.rank(method, ascending, na_option));
        // 将 Option<f64> 转为 Python list
        let list = PyList::empty(py);
        for r in ranks {
            match r {
                Some(v) => list.append(v)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    /// 值计数: 返回 ([values], [counts])，Python 层再转 Series
    fn value_counts<'py>(
        &self,
        py: Python<'py>,
        sort: bool,
        ascending: bool,
    ) -> PyResult<(Bound<'py, PyList>, Bound<'py, PyList>)> {
        let (vals, counts) = py.detach(|| self.inner.value_counts(sort, ascending));
        let v_list = PyList::new(py, vals.iter().map(|s| s.as_str()))?;
        let c_list = PyList::new(py, counts.iter().copied())?;
        Ok((v_list, c_list))
    }

    /// 返回 ``apply(type)`` 的完整结果：类型对象列表与作为存储的类型 repr 字符串列。
    ///
    /// 在 Rust 层对 object 列的存储字符串做类型分类（并行、脱离 GIL），然后持有 GIL
    /// 一次性构造：
    ///
    /// - :class:`PySeries`：存储为类型 repr 字符串（``<class 'int'>`` 等），
    ///   供 ``value_counts`` 等后续操作直接使用，避免 Python 层二次构造。
    /// - :class:`PyList`：元素为对应的 Python 类型对象（int/float/bool/str），
    ///   供 ``.values`` 返回。
    fn apply_type<'py>(&self, py: Python<'py>) -> PyResult<(PySeries, Bound<'py, PyList>)> {
        const INT: &str = "<class 'int'>";
        const FLOAT: &str = "<class 'float'>";
        const BOOL: &str = "<class 'bool'>";
        const STR: &str = "<class 'str'>";

        // 1. 脱离 GIL 并行分类，得到类型编码（0=缺失/1=int/2=float/3=bool/4=str）
        let codes = py.detach(|| self.inner.type_codes());

        // 2. 持有 GIL 构造类型对象列表与 repr 字符串存储
        let int_t = py.get_type::<PyInt>();
        let float_t = py.get_type::<PyFloat>();
        let bool_t = py.get_type::<PyBool>();
        let str_t = py.get_type::<PyString>();

        let objs = PyList::empty(py);
        let mut reprs: Vec<Option<String>> = Vec::with_capacity(codes.len());
        for c in codes {
            match c {
                Some(1) => {
                    reprs.push(Some(INT.to_owned()));
                    objs.append(int_t.to_owned())?;
                }
                Some(2) => {
                    reprs.push(Some(FLOAT.to_owned()));
                    objs.append(float_t.to_owned())?;
                }
                Some(3) => {
                    reprs.push(Some(BOOL.to_owned()));
                    objs.append(bool_t.to_owned())?;
                }
                Some(4) => {
                    reprs.push(Some(STR.to_owned()));
                    objs.append(str_t.to_owned())?;
                }
                _ => {
                    reprs.push(None);
                    objs.append(py.None())?;
                }
            }
        }

        let inner = PySeries {
            inner: Series::new_string(self.inner.name.clone(), reprs),
        };
        Ok((inner, objs))
    }

    /// 单次遍历同时完成 ``apply(type)`` + ``type`` 名计数。
    ///
    /// 返回 ``(inner, out_list, names_list, counts_list)``：
    /// - ``inner``：``_Series``（Rust PySeries），与 :meth:`apply_type` 返回的 inner 一致，
    ///   存储为类型 repr 字符串（``"<class 'int'>"`` 等），供 Python 层快速构造返回 Series
    ///   而无需二次推断 dtype；
    /// - ``out_list``：list，每个元素是对应的 Python type 对象（None 处为 ``None``），
    ///   与 :meth:`apply_type` 返回的 out 一致；
    /// - ``names_list``：``list[str]``，按 count 降序、名字升序排好（仅非 None 的类型）；
    /// - ``counts_list``：``list[int]``，与 ``names_list`` 等长，对应计数。
    #[allow(clippy::type_complexity)] // Python 暴露层需要四元组，不适合再拆分
    fn apply_type_with_counts<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<(Py<PyAny>, Py<PyAny>, Py<PyAny>, Py<PyAny>)> {
        let (inner_any, out_any, type_names, counts) = self.inner.apply_type_with_counts(py)?;
        let names_list = pyo3::types::PyList::new(py, type_names.iter().map(|s| s.as_str()))?;
        let counts_list = pyo3::types::PyList::new(py, counts.iter().copied())?;
        // Bound<'_, T> → Py<PyAny>：into_any().unbind()
        Ok((
            inner_any,
            out_any,
            names_list.into_any().unbind(),
            counts_list.into_any().unbind(),
        ))
    }

    /// 仅统计各元素的 Python type 名称计数（不生成任何 PyObject），
    /// 用于 ``apply(type).value_counts`` 短路。
    ///
    /// 返回 ``(names_list, counts_list)``：按 count 降序 + 名字升序排好，
    /// None 位置不计入（dropna=True 语义）。
    fn type_counts_only<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<(Bound<'py, PyList>, Bound<'py, PyList>)> {
        let (names, counts) = py.detach(|| self.inner.type_counts_only());
        let names_list = PyList::new(py, names.iter().map(|s| s.as_str()))?;
        let counts_list = PyList::new(py, counts.iter().copied())?;
        Ok((names_list, counts_list))
    }

    /// 根据类型标签将 object 列（字符串存储）还原为混合类型 Python 对象列表。
    ///
    /// 供 ``read_csv`` typed 快速路径使用：避免 Python 层逐元素 ``int()/float()``
    /// 解析。tag 编码：0=缺失 / 1=int / 2=float / 3=bool / 4=str。
    fn rebuild_object<'py>(&self, py: Python<'py>, tags: Vec<u8>) -> PyResult<Bound<'py, PyList>> {
        let out = PyList::empty(py);
        if let ColumnData::String(v) = &self.inner.data {
            for (s, t) in v.iter().zip(tags.iter()) {
                match t {
                    1 => match s.as_ref().and_then(|x| x.parse::<i64>().ok()) {
                        Some(i) => out.append(i)?,
                        None => out.append(py.None())?,
                    },
                    2 => match s.as_ref().and_then(|x| x.parse::<f64>().ok()) {
                        Some(f) => out.append(f)?,
                        None => out.append(py.None())?,
                    },
                    3 => match s
                        .as_ref()
                        .map(|x| matches!(x.as_str(), "True" | "TRUE" | "true"))
                    {
                        Some(b) => out.append(b)?,
                        None => out.append(py.None())?,
                    },
                    4 => match s {
                        Some(x) => out.append(x.as_str())?,
                        None => out.append(py.None())?,
                    },
                    _ => out.append(py.None())?,
                }
            }
        }
        Ok(out)
    }

    // ---------- 滚动窗口 ----------

    fn rolling_sum<'py>(
        &self,
        py: Python<'py>,
        window: usize,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.rolling_sum(window, min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn rolling_mean<'py>(
        &self,
        py: Python<'py>,
        window: usize,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.rolling_mean(window, min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn rolling_std<'py>(
        &self,
        py: Python<'py>,
        window: usize,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.rolling_std(window, min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    // ---------- 扩展窗口 ----------

    fn expanding_sum<'py>(
        &self,
        py: Python<'py>,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.expanding_sum(min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn expanding_mean<'py>(
        &self,
        py: Python<'py>,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.expanding_mean(min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    // ---------- 第三轮窗口原语: ohlc / quantile / sem / corr / cov ----------

    fn rolling_ohlc<'py>(
        &self,
        py: Python<'py>,
        window: usize,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.rolling_ohlc(window, min_periods));
        let list = PyList::empty(py);
        for item in result {
            match item {
                Some((o, h, l, c)) => {
                    list.append(PyTuple::new(py, [o, h, l, c])?)?;
                }
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn expanding_ohlc<'py>(
        &self,
        py: Python<'py>,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.expanding_ohlc(min_periods));
        let list = PyList::empty(py);
        for item in result {
            match item {
                Some((o, h, l, c)) => {
                    list.append(PyTuple::new(py, [o, h, l, c])?)?;
                }
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn rolling_quantile<'py>(
        &self,
        py: Python<'py>,
        window: usize,
        min_periods: Option<usize>,
        q: f64,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.rolling_quantile(window, min_periods, q));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn expanding_quantile<'py>(
        &self,
        py: Python<'py>,
        min_periods: Option<usize>,
        q: f64,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.expanding_quantile(min_periods, q));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn rolling_sem<'py>(
        &self,
        py: Python<'py>,
        window: usize,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.rolling_sem(window, min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn expanding_sem<'py>(
        &self,
        py: Python<'py>,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.expanding_sem(min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn expanding_corr<'py>(
        &self,
        py: Python<'py>,
        other: &Self,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.expanding_corr(&other.inner, min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn expanding_cov<'py>(
        &self,
        py: Python<'py>,
        other: &Self,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.expanding_cov(&other.inner, min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    // ---------- 指数加权 ----------

    fn ewm_mean<'py>(
        &self,
        py: Python<'py>,
        alpha: f64,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.ewm_mean(alpha, min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn ewm_sum<'py>(
        &self,
        py: Python<'py>,
        alpha: f64,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.ewm_sum(alpha, min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn rolling_min<'py>(
        &self,
        py: Python<'py>,
        window: usize,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.rolling_min(window, min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    fn rolling_max<'py>(
        &self,
        py: Python<'py>,
        window: usize,
        min_periods: Option<usize>,
    ) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.rolling_max(window, min_periods));
        let list = PyList::empty(py);
        for v in result {
            match v {
                Some(val) => list.append(val)?,
                None => list.append(py.None())?,
            }
        }
        Ok(list)
    }

    // ---------- 日期时间方法 ----------

    fn dt_year(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.dt_year());
        PySeries { inner }
    }

    fn dt_month(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.dt_month());
        PySeries { inner }
    }

    fn dt_day(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.dt_day());
        PySeries { inner }
    }

    fn dt_hour(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.dt_hour());
        PySeries { inner }
    }

    fn dt_minute(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.dt_minute());
        PySeries { inner }
    }

    fn dt_second(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.dt_second());
        PySeries { inner }
    }

    fn dt_dayofweek(&self, py: Python<'_>) -> Self {
        let inner = py.detach(|| self.inner.dt_dayofweek());
        PySeries { inner }
    }

    // ---------- 插值 / 采样 / 重采样 ----------

    /// 线性插值填充 None
    fn interpolate(&self, py: Python<'_>, method: &str, limit: Option<usize>) -> Self {
        let method_owned = method.to_string();
        let inner = py.detach(|| self.inner.interpolate(&method_owned, limit));
        PySeries { inner }
    }

    /// 随机采样
    fn sample(
        &self,
        py: Python<'_>,
        n: Option<usize>,
        frac: Option<f64>,
        replace: bool,
        seed: Option<u64>,
    ) -> Self {
        let inner = py.detach(|| self.inner.sample(n, frac, replace, seed));
        PySeries { inner }
    }

    /// 时间序列重采样聚合
    /// 返回 (桶起始时间列表, 聚合值列表)
    fn resample<'py>(
        &self,
        py: Python<'py>,
        timestamps: Vec<f64>,
        freq_seconds: f64,
        agg: &str,
    ) -> PyResult<(Bound<'py, PyList>, Bound<'py, PyList>)> {
        let agg_owned = agg.to_string();
        let (out_ts, out_vals) =
            py.detach(|| self.inner.resample(&timestamps, freq_seconds, &agg_owned));
        let ts_list = PyList::new(py, out_ts.iter().copied())?;
        let val_list = PyList::new(py, out_vals.iter().map(|v| v.into_pyobject(py).ok()))?;
        Ok((ts_list, val_list))
    }

    // ---------- SeriesGroupBy 聚合 ----------

    /// 按字符串列表分组聚合
    /// 返回 (group_keys, agg_values)
    fn groupby_agg_series<'py>(
        &self,
        py: Python<'py>,
        by: Vec<String>,
        agg: &str,
    ) -> PyResult<(Bound<'py, PyList>, Bound<'py, PyList>)> {
        let agg_owned = agg.to_string();
        let (keys, vals) = py.detach(|| self.inner.groupby_agg_series(&by, &agg_owned));
        let keys_list = PyList::new(py, keys.iter().map(|s| s.as_str()))?;
        let vals_list = PyList::new(py, vals.iter().map(|v| v.into_pyobject(py).ok()))?;
        Ok((keys_list, vals_list))
    }

    /// 8.90: typed 单趟单列分组聚合（共享 8.88 DGB 内核路径，免键/值字符串化）。
    /// agg: "sum"/"mean"/"count"/"min"/"max"；self 为值列、keys 为键列。
    /// None/NaN 键：dropna → 不入组 / 否则合成一组（排序置末）。
    /// 返回 (typed 键列表, typed 值列表)；Err（键/值 dtype 不支持、长度
    /// 不等）→ Python 回退。
    fn groupby_agg_series_typed<'py>(
        &self,
        py: Python<'py>,
        keys: &PySeries,
        agg: &str,
        dropna: bool,
        sort: bool,
    ) -> PyResult<(Bound<'py, PyList>, Bound<'py, PyList>)> {
        let (ks, vs) = py
            .detach(|| {
                crate::core::dataframe::merge::groupby_agg_series_typed(
                    &keys.inner, // 键列
                    &self.inner, // 值列
                    agg,
                    dropna,
                    sort,
                )
            })
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        let keys_list = ks.data.to_py_list(py);
        let vals_list = vs.data.to_py_list(py);
        Ok((keys_list, vals_list))
    }

    /// 8.91: typed 单趟分组 std/var（Welford 单趟，共享 8.90 键趟；
    /// 数值稳定，精度等级对齐 numpy/pandas）。
    /// kind: "std"/"var"；ddof >= 0；skipna=False → 含缺失值的组 → 缺失。
    /// self 为值列、keys 为键列。返回 (typed 键列表, typed 值列表)；Err
    /// （键/值 dtype 不支持、长度不等）→ Python 回退。
    #[allow(clippy::too_many_arguments)]
    fn groupby_agg_series_std_var<'py>(
        &self,
        py: Python<'py>,
        keys: &PySeries,
        kind: &str,
        ddof: i64,
        skipna: bool,
        dropna: bool,
        sort: bool,
    ) -> PyResult<(Bound<'py, PyList>, Bound<'py, PyList>)> {
        let (ks, vs) = py
            .detach(|| {
                crate::core::dataframe::merge::groupby_agg_series_std_var(
                    &keys.inner, // 键列
                    &self.inner, // 值列
                    kind,
                    ddof,
                    skipna,
                    dropna,
                    sort,
                )
            })
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        let keys_list = ks.data.to_py_list(py);
        let vals_list = vs.data.to_py_list(py);
        Ok((keys_list, vals_list))
    }

    /// 8.91: typed value_counts（单趟计数 + 按计数稳定排序；dropna=True
    /// 排除 None/NaN 对齐 pandas；并列保持首现顺序）。
    /// 返回 (typed 值列表, count i64 列表)；Err（dtype 不支持）→ Python 回退。
    fn value_counts_typed<'py>(
        &self,
        py: Python<'py>,
        sort: bool,
        ascending: bool,
        dropna: bool,
    ) -> PyResult<(Bound<'py, PyList>, Bound<'py, PyList>)> {
        let (vs, cs) = py
            .detach(|| {
                crate::core::dataframe::merge::value_counts_typed(
                    &self.inner,
                    sort,
                    ascending,
                    dropna,
                )
            })
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        let vals_list = vs.data.to_py_list(py);
        let counts_list = cs.data.to_py_list(py);
        Ok((vals_list, counts_list))
    }

    // ---------- 批量聚合（一次遍历多聚合） ----------

    /// 一次遍历计算多个聚合值
    /// aggs: 聚合名列表
    fn batch_agg<'py>(&self, py: Python<'py>, aggs: Vec<String>) -> PyResult<Bound<'py, PyList>> {
        let result = py.detach(|| self.inner.batch_agg(&aggs));
        let list = PyList::new(py, result.iter().map(|v| v.into_pyobject(py).ok()))?;
        Ok(list)
    }

    // ---------- 简单表达式过滤（query 简化版） ----------

    /// 简单比较过滤：列 op 标量
    /// op: ">" / "<" / ">=" / "<=" / "==" / "!="
    fn compare_scalar<'py>(
        &self,
        py: Python<'py>,
        op: &str,
        value: f64,
    ) -> PyResult<Bound<'py, PyList>> {
        let op_owned = op.to_string();
        let mask = py.detach(|| self.inner.compare_scalar(&op_owned, value));
        PyList::new(py, mask.iter().copied())
    }

    // ---------- 替换 / 差分 / 去重 / 合并（ops_extra） ----------

    /// 标量值替换：将 ``old_str`` 表示的值替换为 ``new_str`` 表示的值。
    /// 仅对 Int64/Float64/Bool/Categorical 加速；Object 列返回 None（Python 层回退）。
    fn replace_scalar(&self, py: Python<'_>, old_str: &str, new_str: &str) -> Option<Self> {
        // 将 &str 转为 String 以脱离借用，避免闭包捕获引用生命期问题
        let old_owned = old_str.to_string();
        let new_owned = new_str.to_string();
        let result = py.detach(|| self.inner.replace_scalar(&old_owned, &new_owned));
        result.map(|inner| PySeries { inner })
    }

    /// 字典批量替换：``pairs`` 是 ``(old_str, new_str)`` 列表。
    /// 仅对 Int64/Float64/Bool/Categorical 加速；Object 列返回 None（Python 层回退）。
    fn replace_dict(&self, py: Python<'_>, pairs: Vec<(String, String)>) -> Option<Self> {
        let result = py.detach(|| self.inner.replace_dict(&pairs));
        result.map(|inner| PySeries { inner })
    }

    /// 计算差分：``result[i] = self[i] - self[i - periods]``。
    /// - periods > 0：前 periods 个为 None
    /// - periods < 0：后 |periods| 个为 None
    /// - periods == 0：返回原 Series 的副本
    /// 仅 Int64/Float64 列实际计算差分；其他类型返回全 None 的同 dtype Series。
    fn diff(&self, py: Python<'_>, periods: i32) -> Self {
        let inner = py.detach(|| self.inner.diff(periods));
        PySeries { inner }
    }

    /// 去重：依据 ``keep`` 策略保留重复值的代表行。
    /// - keep="first"：保留首次出现（默认）
    /// - keep="last"：保留末次出现
    /// - keep=False：删除所有重复值，仅保留唯一值
    fn drop_duplicates(&self, py: Python<'_>, keep: &str) -> Self {
        let keep_owned = keep.to_string();
        let inner = py.detach(|| self.inner.drop_duplicates(&keep_owned));
        PySeries { inner }
    }

    /// 与 drop_duplicates 等价，但额外返回被保留行的原始位置索引，
    /// 让 Python 层跳过二次 mask 计算与循环重建索引。
    fn drop_duplicates_with_index(&self, py: Python<'_>, keep: &str) -> (Self, Vec<usize>) {
        let keep_owned = keep.to_string();
        let (inner, indices) = py.detach(|| self.inner.drop_duplicates_with_index(&keep_owned));
        (PySeries { inner }, indices)
    }

    /// 重复值标记：返回与 self 等长的 bool Vec，``true`` 表示该位置为重复行。
    /// 与 :meth:`drop_duplicates` 互补（标记的是被丢弃的行）。
    fn duplicated_mask(&self, py: Python<'_>, keep: &str) -> Vec<bool> {
        let keep_owned = keep.to_string();
        py.detach(|| self.inner.duplicated_mask(&keep_owned))
    }

    /// 与 :meth:`duplicated_mask` 等价，但直接返回 PySeries（Bool 列），
    /// 避免双重边界穿越。Python 层可直接 ``_from_inner`` 包装结果。
    fn duplicated_series(&self, py: Python<'_>, keep: &str) -> Self {
        let keep_owned = keep.to_string();
        let inner = py.detach(|| self.inner.duplicated_series(&keep_owned));
        PySeries { inner }
    }

    /// 计算众数：返回出现次数最多的值（可能多个），按升序排列。
    /// 空列或全 None 列返回 None（由 Python 层回退到空 Series）。
    fn mode(&self, py: Python<'_>) -> Option<Self> {
        let result = py.detach(|| self.inner.mode());
        result.map(|inner| PySeries { inner })
    }

    /// 用 ``other`` 的非空值填充 self 的空值。
    /// 仅支持长度相同且 dtype 相同的 Int64/Float64/Bool/String 列；
    /// dtype 不匹配 / 长度不同 / Categorical 列 → 返回 None（Python 层回退）。
    fn combine_first(&self, py: Python<'_>, other: &Self) -> Option<Self> {
        let result = py.detach(|| self.inner.combine_first(&other.inner));
        result.map(|inner| PySeries { inner })
    }

    // ---------- 数值运算扩展（numeric_ops） ----------

    /// 逐元素绝对值。仅 Int64/Float64 加速；其他列返回 None。
    fn abs(&self, py: Python<'_>) -> Option<Self> {
        let result = py.detach(|| self.inner.abs());
        result.map(|inner| PySeries { inner })
    }

    /// 逐元素平方根（负数 → NaN，NaN 视为缺失 → None）。仅 Int64/Float64 加速。
    fn sqrt(&self, py: Python<'_>) -> Option<Self> {
        let result = py.detach(|| self.inner.sqrt());
        result.map(|inner| PySeries { inner })
    }

    /// 逐元素四舍五入到 ``decimals`` 位小数。
    fn round(&self, py: Python<'_>, decimals: i32) -> Option<Self> {
        let result = py.detach(|| self.inner.round(decimals));
        result.map(|inner| PySeries { inner })
    }

    /// 逐元素裁剪到 ``[lower, upper]`` 区间。
    /// lower/upper 任一为 None 表示该侧无限制。
    /// lower_is_int/upper_is_int 标志用于精确处理 int 字面量在 float 列上的裁剪。
    fn clip(
        &self,
        py: Python<'_>,
        lower: Option<f64>,
        upper: Option<f64>,
        lower_is_int: bool,
        upper_is_int: bool,
    ) -> Option<Self> {
        let result = py.detach(|| self.inner.clip(lower, upper, lower_is_int, upper_is_int));
        result.map(|inner| PySeries { inner })
    }

    /// 逐元素判断是否在 ``[lower, upper]`` 区间（返回 Bool Series）。
    /// inclusive: 'both' / 'left' / 'right' / 'neither'。
    fn between(&self, py: Python<'_>, lower: f64, upper: f64, inclusive: &str) -> Option<Self> {
        let inc_owned = inclusive.to_string();
        let result = py.detach(|| self.inner.between(lower, upper, &inc_owned));
        result.map(|inner| PySeries { inner })
    }

    /// 累积求和。仅 Int64/Float64 加速；其他列返回 None。
    fn cumsum(&self, py: Python<'_>) -> Option<Self> {
        let result = py.detach(|| self.inner.cumsum());
        result.map(|inner| PySeries { inner })
    }

    /// 累积乘积。
    fn cumprod(&self, py: Python<'_>) -> Option<Self> {
        let result = py.detach(|| self.inner.cumprod());
        result.map(|inner| PySeries { inner })
    }

    /// 累积最小值。
    fn cummin(&self, py: Python<'_>) -> Option<Self> {
        let result = py.detach(|| self.inner.cummin());
        result.map(|inner| PySeries { inner })
    }

    /// 累积最大值。
    fn cummax(&self, py: Python<'_>) -> Option<Self> {
        let result = py.detach(|| self.inner.cummax());
        result.map(|inner| PySeries { inner })
    }

    /// 按 ``periods`` 偏移数据。
    fn shift(&self, py: Python<'_>, periods: i32) -> Option<Self> {
        let result = py.detach(|| self.inner.shift(periods));
        result.map(|inner| PySeries { inner })
    }

    /// 各元素按指定次数重复 (主流库 repeat 语义)。repeats 长度需与列长一致。
    fn repeat(&self, py: Python<'_>, repeats: Vec<usize>) -> Self {
        let result = py.detach(|| self.inner.repeat(&repeats));
        PySeries { inner: result }
    }

    /// 三元条件选择：cond[i] 为 true 取 self[i]，否则取 other[i]。
    /// 仅同 dtype 同长度的 Int64/Float64/Bool/String 加速；其他返回 None。
    fn where_cond(&self, py: Python<'_>, cond: Vec<bool>, other: &Self) -> Option<Self> {
        let result = py.detach(|| self.inner.where_cond(&cond, &other.inner));
        result.map(|inner| PySeries { inner })
    }

    /// 零边界穿越 where：cond/other 直接以 Rust Series 传入（避免 500k list 穿越）。
    fn where_series(&self, py: Python<'_>, cond: &Self, other: &Self) -> Option<Self> {
        let result = py.detach(|| self.inner.where_series(&cond.inner, &other.inner, false));
        result.map(|inner| PySeries { inner })
    }

    /// 零边界穿越 mask（where 的取反）。
    fn mask_series(&self, py: Python<'_>, cond: &Self, other: &Self) -> Option<Self> {
        let result = py.detach(|| self.inner.where_series(&cond.inner, &other.inner, true));
        result.map(|inner| PySeries { inner })
    }

    /// 零边界穿越 where（标量 other）：按 self.dtype 提取标量，不匹配返回 None。
    fn where_scalar(&self, py: Python<'_>, cond: &Self, other: &Bound<'_, PyAny>) -> Option<Self> {
        use crate::core::series::numeric_ops::WhereScalar;
        let scalar = match self.inner.dtype() {
            DType::Int64 => other.extract::<i64>().ok().map(WhereScalar::I64),
            DType::Float64 => other.extract::<f64>().ok().map(WhereScalar::F64),
            DType::Bool => other.extract::<bool>().ok().map(WhereScalar::B),
            _ => other.extract::<String>().ok().map(WhereScalar::S),
        }?;
        let result = py.detach(|| self.inner.where_scalar(&cond.inner, scalar, false));
        result.map(|inner| PySeries { inner })
    }

    /// 零边界穿越 mask（标量 other）。
    fn mask_scalar(&self, py: Python<'_>, cond: &Self, other: &Bound<'_, PyAny>) -> Option<Self> {
        use crate::core::series::numeric_ops::WhereScalar;
        let scalar = match self.inner.dtype() {
            DType::Int64 => other.extract::<i64>().ok().map(WhereScalar::I64),
            DType::Float64 => other.extract::<f64>().ok().map(WhereScalar::F64),
            DType::Bool => other.extract::<bool>().ok().map(WhereScalar::B),
            _ => other.extract::<String>().ok().map(WhereScalar::S),
        }?;
        let result = py.detach(|| self.inner.where_scalar(&cond.inner, scalar, true));
        result.map(|inner| PySeries { inner })
    }

    /// 点积（零边界穿越）：other 以 Rust Series 传入；Int/Float/Bool 组合加速。
    fn dot_series(&self, py: Python<'_>, other: &Self) -> Option<f64> {
        py.detach(|| self.inner.dot_series(&other.inner))
    }

    /// 点积（list 版）：直接从 Python list 逐元素提取 int/float 融合计算，
    /// 避免构造中间 Series（500k list 的完整构造 ≈ 25ms，此处 ≈ 5ms）。
    /// self 须为 Int64/Float64/Bool 列；长度不匹配返回 None。
    fn dot_list(&self, _py: Python<'_>, other: &Bound<'_, PyList>) -> Option<f64> {
        if self.inner.len() != other.len() {
            return None;
        }
        let n = self.inner.len();
        if n == 0 {
            return Some(0.0);
        }
        // 快路径: 纯 float / 纯 int list 批量提取 (C 级迭代器，免逐元素 Bound 创建)；
        // 含 None 混合或非数值回退逐元素提取（非数值非 None 返回 None 让 Python 回退）
        let vals: Vec<Option<f64>> = match other.extract::<Vec<f64>>() {
            Ok(v) => v.into_iter().map(Some).collect(),
            Err(_) => match other.extract::<Vec<i64>>() {
                Ok(v) => v.into_iter().map(|x| Some(x as f64)).collect(),
                Err(_) => {
                    let mut vals = Vec::with_capacity(n);
                    for i in 0..n {
                        let item = match other.get_item(i) {
                            Ok(v) => v,
                            Err(_) => return None,
                        };
                        if item.is_none() {
                            vals.push(None);
                            continue;
                        }
                        match item
                            .extract::<f64>()
                            .or_else(|_| item.extract::<i64>().map(|x| x as f64))
                        {
                            Ok(y) => vals.push(Some(y)),
                            Err(_) => return None,
                        }
                    }
                    vals
                }
            },
        };
        // NaN 传播 (主流库 dot: 任一侧含 NaN 结果为 NaN)
        let self_has_nan = matches!(&self.inner.data, ColumnData::Float(v)
            if (0..n).into_par_iter().any(|i| matches!(v[i], Some(x) if x.is_nan())));
        let other_has_nan = (0..n)
            .into_par_iter()
            .any(|i| matches!(vals[i], Some(y) if y.is_nan()));
        if self_has_nan || other_has_nan {
            return Some(f64::NAN);
        }
        let result = match &self.inner.data {
            ColumnData::Int(a) => (0..n)
                .filter_map(|i| match (a[i], vals[i]) {
                    (Some(x), Some(y)) => Some(x as f64 * y),
                    _ => None,
                })
                .sum(),
            ColumnData::Float(a) => (0..n)
                .filter_map(|i| match (a[i], vals[i]) {
                    (Some(x), Some(y)) => Some(x * y),
                    _ => None,
                })
                .sum(),
            ColumnData::Bool(a) => (0..n)
                .filter_map(|i| match (a[i], vals[i]) {
                    (Some(x), Some(y)) => Some((x as i64 as f64) * y),
                    _ => None,
                })
                .sum(),
            _ => return None,
        };
        Some(result)
    }

    // ---------- 类型转换 (astype) ----------

    /// 通用 astype：将当前 Series 转换为 ``target`` dtype。
    ///
    /// 返回 None 时 Python 层回退到通用实现（如 categorical 转换、未知 dtype）。
    /// Rust 层不区分分子类型（int8/int16/.../uint64 统一为 int64 存储），
    /// Python 层在调用方设置 ``_dtype_str`` 以保留子类型信息。
    fn astype(&self, py: Python<'_>, target: &str) -> Option<Self> {
        let target_owned = target.to_string();
        let result = py.detach(|| self.inner.astype(&target_owned));
        result.map(|inner| PySeries { inner })
    }

    // ---------- 集合成员判断 (isin) ----------
    //
    // 每个方法接受目标 dtype 的 Vec，返回与 self 等长的布尔掩码。
    // 不匹配 dtype 时返回全 false 的 Vec，Python 层据此回退到通用实现。

    /// Int64 列 isin（零穿越版：返回 Bool Series；values 含非 int 元素返回 None 回退）。
    fn isin_i64(&self, py: Python<'_>, values: &Bound<'_, PyAny>) -> Option<Self> {
        let v: Vec<i64> = values.extract().ok()?;
        let mask = py.detach(|| self.inner.isin_i64(v));
        Some(Self::from_bool_mask(&self.inner, mask))
    }

    /// Float64 列 isin（零穿越版；values 含非 float 元素返回 None 回退）。
    fn isin_f64(&self, py: Python<'_>, values: &Bound<'_, PyAny>) -> Option<Self> {
        let v: Vec<f64> = values.extract().ok()?;
        let mask = py.detach(|| self.inner.isin_f64(v));
        Some(Self::from_bool_mask(&self.inner, mask))
    }

    /// Bool 列 isin（零穿越版；values 含非 bool 元素返回 None 回退）。
    fn isin_bool(&self, py: Python<'_>, values: &Bound<'_, PyAny>) -> Option<Self> {
        let v: Vec<bool> = values.extract().ok()?;
        let mask = py.detach(|| self.inner.isin_bool(v));
        Some(Self::from_bool_mask(&self.inner, mask))
    }

    /// String 列 isin（零穿越版；values 含非 str 元素返回 None 回退）。
    fn isin_string(&self, py: Python<'_>, values: &Bound<'_, PyAny>) -> Option<Self> {
        let v: Vec<String> = values.extract().ok()?;
        let mask = py.detach(|| self.inner.isin_string(v));
        Some(Self::from_bool_mask(&self.inner, mask))
    }

    // ---------- 位置索引（argmax / argmin） ----------

    /// 返回最大值首次出现的位置索引（None / NaN 视为缺失）。
    /// 全空或空列返回 None；Categorical 列返回 None（Python 层回退）。
    fn argmax<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.argmax().map(AggResult::Usize));
        match result {
            Some(AggResult::Usize(v)) => Ok(v.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    /// 返回最小值首次出现的位置索引（None / NaN 视为缺失）。
    fn argmin<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.argmin().map(AggResult::Usize));
        match result {
            Some(AggResult::Usize(v)) => Ok(v.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    // ---------- 高阶矩 ----------

    /// 样本偏度。bias=false 时进行无偏修正；n<3 或非数值列返回 None。
    fn skew<'py>(&self, py: Python<'py>, bias: bool) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.skew(bias).map(AggResult::Float));
        match result {
            Some(AggResult::Float(v)) => Ok(v.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    /// 样本峰度。bias=false 时无偏修正；fisher=false 时返回 Pearson 峰度。
    /// 与 other 的样本协方差 (ddof 修正)；非数值列或观测不足返回 None。
    fn cov(&self, py: Python<'_>, other: &Self, ddof: usize) -> Option<f64> {
        py.detach(|| self.inner.cov(&other.inner, ddof))
    }

    /// 与 other 的 Pearson 相关系数；非数值列或零方差返回 None。
    fn corr(&self, py: Python<'_>, other: &Self) -> Option<f64> {
        py.detach(|| self.inner.corr(&other.inner))
    }

    fn kurt<'py>(&self, py: Python<'py>, bias: bool, fisher: bool) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.kurt(bias, fisher).map(AggResult::Float));
        match result {
            Some(AggResult::Float(v)) => Ok(v.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    /// 平均绝对偏差：mean(|x - mean(x)|)。
    fn mad<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.mad().map(AggResult::Float));
        match result {
            Some(AggResult::Float(v)) => Ok(v.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    /// 自相关系数。lag >= n 或方差为 0 返回 None。
    fn autocorr<'py>(&self, py: Python<'py>, lag: usize) -> PyResult<Bound<'py, PyAny>> {
        let result = py.detach(|| self.inner.autocorr(lag).map(AggResult::Float));
        match result {
            Some(AggResult::Float(v)) => Ok(v.into_pyobject(py)?.into_any()),
            None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    // ---------- 乘积 ----------

    /// 元素乘积：Int64 列返回 int，Float64 列返回 float；其他列返回 None。
    /// 空列返回 1（与 主流库 min_count=0 一致）。
    fn prod<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let dtype = self.inner.dtype();
        let result = py.detach(|| match dtype {
            DType::Int64 => self
                .inner
                .prod_i64()
                .map(AggResult::Int)
                .unwrap_or(AggResult::None),
            DType::Float64 => self
                .inner
                .prod_f64()
                .map(AggResult::Float)
                .unwrap_or(AggResult::None),
            _ => AggResult::None,
        });
        match result {
            AggResult::Int(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::Float(v) => Ok(v.into_pyobject(py)?.into_any()),
            AggResult::None => Ok(py.None().into_bound(py)),
            _ => Ok(py.None().into_bound(py)),
        }
    }

    // ---------- 百分比变化 ----------

    /// ``periods`` 阶百分比变化 ``(x[i] - x[i-periods]) / x[i-periods]``。
    /// 仅 Int64/Float64 加速；其他列返回 None。
    fn pct_change(&self, py: Python<'_>, periods: i32) -> Option<Self> {
        let result = py.detach(|| self.inner.pct_change(periods));
        result.map(|inner| PySeries { inner })
    }

    /// 点积：``sum(self[i] * other[i])``，跳过任一侧为 None / NaN 的位置。
    /// 长度不匹配或 dtype 不支持返回 None（Python 层抛 ValueError 或回退）。
    fn dot_f64(&self, py: Python<'_>, other: Vec<Option<f64>>) -> Option<f64> {
        py.detach(|| self.inner.dot_f64(&other))
    }

    // ---------- argsort ----------

    /// 返回排序后的位置索引列表（与 rsarray.argsort 对齐）。
    /// 稳定排序；None/NaN 放在末尾。
    fn argsort<'py>(&self, py: Python<'py>, ascending: bool) -> PyResult<Bound<'py, PyList>> {
        let idx: Vec<usize> = py.detach(|| self.inner.argsort(ascending));
        PyList::new(py, idx.iter().copied())
    }
}
