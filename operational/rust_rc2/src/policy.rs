//! Validazione strutturale e semantica, policy normalizzata e digest.
use crate::parser::Node;
use crate::{InputError, MAX_ALTERNATIVES, MAX_CRITERIA, VERSION};
use num_bigint::BigInt;
use num_rational::BigRational;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Debug, Clone)]
pub(crate) struct Criterion {
    pub key: String,
    pub weight: f64,
    pub cost: bool,
    pub minimum: f64,
    pub maximum: f64,
    canonical: Value,
}
#[derive(Debug)]
pub(crate) struct Alternative {
    pub id: String,
    pub name: String,
    pub values: Vec<Option<f64>>,
}
#[derive(Debug)]
pub(crate) struct Validated {
    pub policy_version: String,
    pub threshold: f64,
    pub policy_sha256: String,
    pub criteria: Vec<Criterion>,
    pub alternatives: Vec<Alternative>,
}

type Obj = BTreeMap<String, Node>;
fn object<'a>(n: &'a Node, required: &[&str], optional: &[&str], path: &str) -> Result<&'a Obj, InputError> {
    let Node::Object(o) = n else { return Err(InputError::new("expected_object", path)); };
    if required.iter().any(|k| !o.contains_key(*k)) { return Err(InputError::new("missing_field", path)); }
    if o.keys().any(|k| !required.contains(&k.as_str()) && !optional.contains(&k.as_str())) {
        return Err(InputError::new("unexpected_field", path));
    }
    Ok(o)
}
fn array<'a>(n: &'a Node, maximum: usize, path: &str) -> Result<&'a [Node], InputError> {
    let Node::Array(a) = n else { return Err(InputError::new("expected_array", path)); };
    if a.len() > maximum { return Err(InputError::new("too_many_items", path)); }
    Ok(a)
}
fn text(n: &Node, max_len: usize, path: &str) -> Result<String, InputError> {
    let Node::Text(s) = n else { return Err(InputError::new("invalid_text", path)); };
    if s.trim().is_empty() || s.chars().count() > max_len {
        return Err(InputError::new("invalid_text", path));
    }
    Ok(s.clone())
}
fn literal(n: &Node, value: &str) -> bool { matches!(n, Node::Text(s) if s == value) }

fn number(n: &Node, path: &str) -> Result<f64, InputError> {
    let Node::Number(raw) = n else { return Err(InputError::new("expected_number", path)); };
    let x = raw.parse::<f64>().map_err(|_| InputError::new("non_finite_number", path))?;
    if !x.is_finite() { return Err(InputError::new("non_finite_number", path)); }
    let x = if x == 0.0 { 0.0 } else { x };
    // RC2: rigetta interi letterali la cui conversione perderebbe informazione.
    // Es: 9007199254740993 non deve essere scambiato per 9007199254740992.
    if !raw.bytes().any(|b| matches!(b, b'.' | b'e' | b'E')) {
        let exact = raw.parse::<BigInt>().map_err(|_| InputError::new("expected_number", path))?;
        let represented = BigRational::from_float(x).ok_or_else(|| InputError::new("non_finite_number", path))?;
        if represented != BigRational::from_integer(exact) {
            return Err(InputError::new("unsafe_integer", path));
        }
    }
    Ok(x)
}
fn version_ok(v: &str) -> bool {
    let parts: Vec<_> = v.split('.').collect();
    (2..=4).contains(&parts.len()) && parts.iter().all(|p| !p.is_empty() && p.bytes().all(|b| b.is_ascii_digit()))
}

pub(crate) fn validate(root: Node) -> Result<Validated, InputError> {
    let obj = object(&root, &["version", "policy", "alternatives"], &[], "$")?;
    if !literal(&obj["version"], VERSION) { return Err(InputError::new("unsupported_version", "$.version")); }
    let policy = object(&obj["policy"], &["version", "minimum_score", "criteria"], &[], "$.policy")?;
    let pv = text(&policy["version"], 32, "$.policy.version")?;
    if !version_ok(&pv) { return Err(InputError::new("invalid_policy_version", "$.policy.version")); }
    let threshold = number(&policy["minimum_score"], "$.policy.minimum_score")?;
    if !(0.0..=1.0).contains(&threshold) { return Err(InputError::new("out_of_range", "$.policy.minimum_score")); }

    let mut keys = BTreeSet::new();
    let mut criteria = Vec::new();
    for (i, item) in array(&policy["criteria"], MAX_CRITERIA, "$.policy.criteria")?.iter().enumerate() {
        let path = format!("$.policy.criteria[{i}]");
        let o = object(item, &["key", "label", "weight", "direction", "scale"], &[], &path)?;
        let key = text(&o["key"], 80, &format!("{path}.key"))?;
        if !keys.insert(key.clone()) { return Err(InputError::new("duplicate_criterion", &path)); }
        let label = text(&o["label"], 200, &format!("{path}.label"))?;
        let weight = number(&o["weight"], &format!("{path}.weight"))?;
        if weight < 0.0 { return Err(InputError::new("negative_weight", format!("{path}.weight"))); }
        let direction = if literal(&o["direction"], "benefit") { "benefit" }
            else if literal(&o["direction"], "cost") { "cost" }
            else { return Err(InputError::new("invalid_direction", format!("{path}.direction"))); };
        let sp = format!("{path}.scale");
        let scale = object(&o["scale"], &["type"], &["min", "max", "unit", "meaning_min", "meaning_max"], &sp)?;
        let (minimum, maximum, scale_doc) = if literal(&scale["type"], "unit") {
            object(&o["scale"], &["type", "meaning_min", "meaning_max"], &[], &sp)?;
            let lo = text(&scale["meaning_min"], 200, &format!("{sp}.meaning_min"))?;
            let hi = text(&scale["meaning_max"], 200, &format!("{sp}.meaning_max"))?;
            if lo == hi { return Err(InputError::new("indistinct_scale_endpoints", &sp)); }
            (0.0, 1.0, json!({"type":"unit","meaning_min":lo,"meaning_max":hi}))
        } else if literal(&scale["type"], "measured") {
            object(&o["scale"], &["type", "min", "max", "unit"], &[], &sp)?;
            let lo = number(&scale["min"], &format!("{sp}.min"))?;
            let hi = number(&scale["max"], &format!("{sp}.max"))?;
            if lo >= hi { return Err(InputError::new("invalid_scale_bounds", &sp)); }
            let unit = text(&scale["unit"], 40, &format!("{sp}.unit"))?;
            (lo, hi, json!({"type":"measured","min":lo,"max":hi,"unit":unit}))
        } else {
            return Err(InputError::new("invalid_scale_type", &sp));
        };
        let canonical = json!({"key": key, "label": label, "weight": weight,
            "direction": direction, "scale": scale_doc});
        criteria.push(Criterion {key, weight, cost: direction == "cost", minimum, maximum, canonical});
    }
    if criteria.is_empty() { return Err(InputError::new("empty_criteria", "$.policy.criteria")); }
    if !criteria.iter().any(|c| c.weight > 0.0) { return Err(InputError::new("zero_total_weight", "$.policy.criteria")); }
    criteria.sort_by(|a,b| a.key.cmp(&b.key));
    let required: Vec<&str> = criteria.iter().map(|c| c.key.as_str()).collect();
    let mut alternatives = Vec::new();
    let (mut ids, mut names) = (BTreeSet::new(), BTreeSet::new());
    for (i, item) in array(&obj["alternatives"], MAX_ALTERNATIVES, "$.alternatives")?.iter().enumerate() {
        let path = format!("$.alternatives[{i}]");
        let a = object(item, &["id","name","values"], &["source"], &path)?;
        let id = text(&a["id"], 80, &format!("{path}.id"))?;
        let name = text(&a["name"], 200, &format!("{path}.name"))?;
        if !ids.insert(id.clone()) { return Err(InputError::new("duplicate_alternative_id", &path)); }
        if !names.insert(name.clone()) { return Err(InputError::new("duplicate_alternative_name", &path)); }
        let vp = format!("{path}.values");
        let values = object(&a["values"], &required, &[], &vp)?;
        let mut row = Vec::with_capacity(criteria.len());
        for c in &criteria {
            let n = &values[&c.key];
            if matches!(n, Node::Null) { row.push(None); continue; }
            let x = number(n, &vp)?;
            if x < c.minimum || x > c.maximum { return Err(InputError::new("out_of_range", &vp)); }
            row.push(Some(x));
        }
        if let Some(source) = a.get("source") { text(source, 1000, &format!("{path}.source"))?; }
        alternatives.push(Alternative {id, name, values: row});
    }
    alternatives.sort_by(|a,b| a.id.cmp(&b.id));
    let doc = json!({"version":pv,"minimum_score":threshold,
        "criteria":criteria.iter().map(|c| c.canonical.clone()).collect::<Vec<_>>()});
    let canonical = canonical_json(&doc);
    let digest = format!("{:x}", Sha256::digest(canonical.as_bytes()));
    Ok(Validated {policy_version: pv, threshold, policy_sha256:digest, criteria, alternatives})
}

/// Python-style shortest binary64 rendering: fixed for exponents -4..15,
/// otherwise scientific with explicit sign and at least two exponent digits.
/// Cross-language byte equality must be verified by the supplied fixtures.
fn float_repr(x: f64) -> String {
    if x == 0.0 { return "0.0".to_owned(); }
    let original = format!("{:?}", x.abs());
    let (mantissa, exp) = original.split_once('e').map_or((original.as_str(), 0_i32),
        |(m,e)| (m,e.parse::<i32>().expect("finite exponent")));
    let dot = mantissa.find('.').unwrap_or(mantissa.len()) as i32;
    let all: String = mantissa.chars().filter(|&c| c != '.').collect();
    let significant = all.trim_start_matches('0');
    let position = dot + exp - (all.len() - significant.len()) as i32;
    let digits = significant.trim_end_matches('0');
    let exponent = position - 1;
    let sign = if x < 0.0 {"-"} else {""};
    if (-4..16).contains(&exponent) {
        if position <= 0 {
            format!("{sign}0.{}{digits}", "0".repeat((-position) as usize))
        } else if position as usize >= digits.len() {
            format!("{sign}{digits}{}.0", "0".repeat(position as usize - digits.len()))
        } else {
            let (a,b) = digits.split_at(position as usize);
            format!("{sign}{a}.{b}")
        }
    } else {
        let mant = if digits.len() > 1 { format!("{}.{}", &digits[..1], &digits[1..]) } else { digits.to_owned() };
        let es = if exponent < 0 {"-"} else {"+"};
        format!("{sign}{mant}e{es}{:02}", exponent.abs())
    }
}
fn canonical_json(v: &Value) -> String {
    match v {
        Value::Number(n) => float_repr(n.as_f64().expect("finite")),
        Value::Array(a) => format!("[{}]", a.iter().map(canonical_json).collect::<Vec<_>>().join(",")),
        Value::Object(o) => {
            let mut keys: Vec<_> = o.keys().collect();
            keys.sort();
            let parts: Vec<_> = keys.into_iter().map(|k| format!("{}:{}", json!(k), canonical_json(&o[k]))).collect();
            format!("{{{}}}", parts.join(","))
        }
        _ => v.to_string(),
    }
}
