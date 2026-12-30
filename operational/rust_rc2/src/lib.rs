//! PensAI MCDA 0.2 — nucleo diagnostico. Nessuna autorizzazione.
#![forbid(unsafe_code)]
mod parser;
mod policy;
mod scoring;

use serde::Serialize;
use serde_json::{json, Value};
use std::fmt;

pub const VERSION: &str = "pensai-mcda-0.2";
pub const MAX_BYTES: usize = 1_000_000;
pub const MAX_CRITERIA: usize = 100;
pub const MAX_ALTERNATIVES: usize = 500;
pub const TIE_TOLERANCE: f64 = 1e-9;

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct InputError {
    pub status: &'static str,
    pub code: &'static str,
    pub path: String,
}
impl InputError {
    pub(crate) fn new(code: &'static str, path: impl AsRef<str>) -> Self {
        Self { status: "input_error", code, path: path.as_ref().to_owned() }
    }
}
impl fmt::Display for InputError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}: {}", self.code, self.path)
    }
}
impl std::error::Error for InputError {}

/// Tutti gli ingressi pubblici sono byte JSON UTF-8 e subiscono la stessa validazione.
pub fn evaluate(request: &[u8]) -> Result<Value, InputError> {
    let data = policy::validate(parser::decode(request)?)?;
    scoring::score(&data, None)
}

/// Facciate di compatibilità 0.2: un unico nucleo, non due algoritmi decisionali.
pub fn rank(request: &[u8]) -> Result<Value, InputError> {
    evaluate(request)
}
pub fn robust_rank(request: &[u8]) -> Result<Value, InputError> {
    evaluate(request)
}

/// Facciata fail-closed. Non restituisce mai un'autorizzazione.
pub fn real_decision(request: &[u8]) -> Result<Value, InputError> {
    Ok(json!({
        "decision_status": "abstention",
        "decision_reason": "original_governance_not_integrated",
        "recommendation": null,
        "authorization": false,
        "diagnostic": evaluate(request)?
    }))
}

/// Solo chiamanti interni fidati, mai esposta da CLI/HTTP.
/// Non esegue né attesta gate originali; NON autorizza alcuna azione.
/// Le regole di governance e la provenienza della policy devono essere
/// verificate dall'orchestratore autentico prima di invocare questa funzione.
pub fn evaluate_after_gates(
    request: &[u8],
    admitted_ids: &[String],
) -> Result<(Value, Value), InputError> {
    let data = policy::validate(parser::decode(request)?)?;
    let result = scoring::score(&data, Some(admitted_ids))?;
    let summary = scoring::audit_summary(&result);
    Ok((result, summary))
}
