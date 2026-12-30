//! SAW ufficiale e TOPSIS diagnostico con riferimenti fissi.
use crate::policy::{Criterion, Validated};
use crate::{InputError, TIE_TOLERANCE, VERSION};
use num_rational::BigRational;
use num_traits::ToPrimitive;
use serde::Serialize;
use serde_json::{json, Value};
use std::collections::BTreeSet;

#[derive(Debug, Serialize)]
struct Detail {
    criterion: String, utility: f64, weight: f64, contribution: f64,
}
#[derive(Debug, Serialize)]
struct Row {
    id: String, name: String, score: f64, topsis: f64, details: Vec<Detail>,
}

/// Somma compensata Neumaier in ordine canonico.
/// I suoi argomenti sono finiti e non negativi.
fn sum(xs: impl IntoIterator<Item=f64>) -> f64 {
    let (mut s, mut corr) = (0.0_f64, 0.0_f64);
    for x in xs {
        let t = s + x;
        corr += if s.abs() >= x.abs() {(s-t)+x} else {(x-t)+s};
        s = t;
    }
    s + corr
}

fn bounded(x: f64) -> Result<f64, InputError> {
    if !x.is_finite() || !(-1e-15..=1.0+1e-15).contains(&x) {
        return Err(InputError::new("invalid_internal_score", "$"));
    }
    Ok(x.clamp(0.0,1.0))
}

fn utility(x: f64, c: &Criterion) -> Result<f64, InputError> {
    // Gli estremi sono esatti: per scale enormi l'aritmetica razionale evita
    // overflow di H-L e cancellazione degli intermedi.
    if x == c.minimum { return Ok(if c.cost {1.0} else {0.0}); }
    if x == c.maximum { return Ok(if c.cost {0.0} else {1.0}); }
    let cv = |v| BigRational::from_float(v).ok_or_else(|| InputError::new("invalid_internal_score", "$"));
    let (lo, hi, v) = (cv(c.minimum)?, cv(c.maximum)?, cv(x)?);
    let span = &hi - &lo;
    let u = if c.cost {(&hi - &v) / &span} else {(&v - &lo) / &span};
    bounded(u.to_f64().ok_or_else(|| InputError::new("invalid_internal_score", "$"))?)
}

pub(crate) fn score(data: &Validated, admitted: Option<&[String]>) -> Result<Value, InputError> {
    let admitted_set = if let Some(ids) = admitted {
        let unique: BTreeSet<&str> = ids.iter().map(String::as_str).collect();
        if unique.len() != ids.len() { return Err(InputError::new("invalid_gate_result", "$")); }
        let known: BTreeSet<&str> = data.alternatives.iter().map(|a| a.id.as_str()).collect();
        if !unique.is_subset(&known) { return Err(InputError::new("unknown_gate_id", "$")); }
        Some(unique)
    } else {None};
    let alternatives: Vec<_> = data.alternatives.iter()
        .filter(|a| admitted_set.as_ref().map_or(true, |s| s.contains(a.id.as_str()))).collect();

    let mut result = json!({
        "version": VERSION, "policy_version": data.policy_version,
        "policy_sha256": data.policy_sha256, "minimum_score":data.threshold,
        "governance":"not_evaluated", "status":"abstention", "reason":"no_alternatives",
        "winner":null,"tied_ids":[],"ranking":[],"concordance":null,"topsis_top_ids":[]
    });
    if alternatives.is_empty() {
        if admitted.is_some() { result["reason"] = json!("no_admissible_alternatives"); }
        return Ok(result);
    }
    if alternatives.iter().any(|a| a.values.iter().any(Option::is_none)) {
        result["reason"] = json!("unknown_value");
        return Ok(result);
    }

    let largest = data.criteria.iter().map(|c| c.weight).fold(0.0_f64, f64::max);
    let scaled: Vec<_> = data.criteria.iter().map(|c| c.weight / largest).collect();
    let denom = sum(scaled.iter().copied());
    let weights: Vec<_> = scaled.iter().map(|w| w / denom).collect();
    let mut rows = Vec::with_capacity(alternatives.len());
    for a in alternatives {
        let utilities: Vec<f64> = a.values.iter().zip(&data.criteria)
            .map(|(x,c)| utility(x.ok_or_else(|| InputError::new("invalid_internal_score", "$"))?, c))
            .collect::<Result<_, _>>()?;

        // RC2: calcola SAW come rapporto tra due somme compensate delle
        // coordinate scalate, matematicamente equivalente a sum(p*u).
        // Se tutte le utilità con peso rappresentabile sono 1, numeratore
        // e denominatore sono identici bit per bit -> score = 1.0.
        // Nessuna tolleranza arbitraria viene aggiunta alla soglia.
        let numerator = sum(utilities.iter().zip(&scaled).map(|(u,w)| u*w));
        let saw = bounded(numerator/denom)?;
        // hypot iterativo evita underflow dei quadrati di pesi molto piccoli.
        let dm = utilities.iter().zip(&weights).fold(0.0_f64, |d,(u,w)| d.hypot(u*w));
        let dp = utilities.iter().zip(&weights).fold(0.0_f64, |d,(u,w)| d.hypot((1.0-u)*w));
        let topsis = bounded(dm/(dm+dp))?;
        let details = data.criteria.iter().zip(utilities.iter().zip(&weights))
            .map(|(c,(&u,&w))| Detail{criterion:c.key.clone(),utility:u,weight:w,contribution:u*w}).collect();
        rows.push(Row{id:a.id.clone(),name:a.name.clone(),score:saw,topsis,details});
    }
    rows.sort_by(|a,b| b.score.total_cmp(&a.score).then_with(|| a.id.cmp(&b.id)));
    let best = rows[0].score;
    let mut saw_ids: Vec<_> = rows.iter().filter(|r| best-r.score <= TIE_TOLERANCE).map(|r| r.id.clone()).collect();
    saw_ids.sort();
    let best_topsis = rows.iter().map(|r| r.topsis).fold(0.0_f64,f64::max);
    let mut topsis_ids: Vec<_> = rows.iter().filter(|r| best_topsis-r.topsis <= TIE_TOLERANCE).map(|r| r.id.clone()).collect();
    topsis_ids.sort();
    result["concordance"] = if rows.len() >= 2 { json!(saw_ids == topsis_ids) } else { Value::Null };
    result["topsis_top_ids"] = json!(topsis_ids);
    result["tied_ids"] = if saw_ids.len() > 1 {json!(saw_ids)} else {json!([])};
    if best < data.threshold {
        result["reason"] = json!("below_minimum_score");
    } else if saw_ids.len() > 1 {
        result["status"] = json!("tie");
        result["reason"] = json!("no_unique_candidate");
    } else {
        result["status"] = json!("candidate");
        result["reason"] = json!("saw_candidate");
        result["winner"] = json!(saw_ids[0]);
    }
    result["ranking"] = serde_json::to_value(rows).map_err(|_| InputError::new("invalid_internal_score", "$"))?;
    Ok(result)
}

pub(crate) fn audit_summary(result: &Value) -> Value {
    // Solo proiezione strutturata di un risultato interno, non audit certificato.
    json!({
        "version":VERSION,
        "policy_version":result["policy_version"],
        "policy_sha256":result["policy_sha256"],
        "status":result["status"],"reason":result["reason"],
        "ranked_count":result["ranking"].as_array().map_or(0, |a| a.len()),
        "tie_count":result["tied_ids"].as_array().map_or(0, |a| a.len()),
        "concordance":result["concordance"]
    })
}
