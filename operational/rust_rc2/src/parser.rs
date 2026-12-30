//! Parsing rigoroso: conserva il lessico numerico fino alla validazione,
//! rifiuta chiavi duplicate prima della conversione a BTreeMap.
use crate::{InputError, MAX_BYTES};
use serde::de::{self, MapAccess, Visitor};
use serde::{Deserialize, Deserializer};
use serde_json::value::RawValue;
use std::collections::BTreeMap;
use std::fmt;

#[derive(Debug)]
pub(crate) enum Node {
    Null,
    Bool,
    Number(String),
    Text(String),
    Array(Vec<Node>),
    Object(BTreeMap<String, Node>),
}

const MAX_DEPTH: usize = 64;
const DUPLICATE: &str = "pensai_duplicate_json_key";

struct UniqueRaw(BTreeMap<String, Box<RawValue>>);
impl<'de> Deserialize<'de> for UniqueRaw {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        struct Unique;
        impl<'de> Visitor<'de> for Unique {
            type Value = UniqueRaw;
            fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str("object without duplicate keys")
            }
            fn visit_map<M: MapAccess<'de>>(self, mut map: M) -> Result<UniqueRaw, M::Error> {
                let mut out = BTreeMap::new();
                while let Some((key, val)) = map.next_entry::<String, Box<RawValue>>()? {
                    if out.insert(key, val).is_some() {
                        return Err(de::Error::custom(DUPLICATE));
                    }
                }
                Ok(UniqueRaw(out))
            }
        }
        d.deserialize_map(Unique)
    }
}

fn err(e: serde_json::Error) -> InputError {
    InputError::new(
        if e.to_string().contains(DUPLICATE) { "duplicate_json_key" } else { "invalid_json" },
        "$",
    )
}

/// JSON non consente NaN/Infinity. Riconosci i token fuori dalle stringhe
/// per restituire il codice diagnostico del contratto Python.
fn nonfinite_token(s: &str) -> bool {
    let bytes = s.as_bytes();
    let mut quoted = false;
    let mut escaped = false;
    for (i, &b) in bytes.iter().enumerate() {
        if quoted {
            if escaped { escaped = false; }
            else if b == b'\\' { escaped = true; }
            else if b == b'"' { quoted = false; }
            continue;
        }
        if b == b'"' { quoted = true; continue; }
        let left = i == 0 || matches!(bytes[i-1], b' ' | b'\n' | b'\r' | b'\t' | b':' | b',' | b'[');
        if !left { continue; }
        for word in [b"NaN".as_slice(), b"Infinity".as_slice(), b"-Infinity".as_slice()] {
            if bytes[i..].starts_with(word) {
                let end = i + word.len();
                if end == bytes.len() || matches!(bytes[end], b' ' | b'\n' | b'\r' | b'\t' | b',' | b']' | b'}') {
                    return true;
                }
            }
        }
    }
    false
}

pub(crate) fn decode(raw: &[u8]) -> Result<Node, InputError> {
    if raw.len() > MAX_BYTES { return Err(InputError::new("payload_too_large", "$")); }
    let s = std::str::from_utf8(raw).map_err(|_| InputError::new("invalid_json", "$"))?;
    if nonfinite_token(s) { return Err(InputError::new("non_finite_number", "$")); }
    // RawValue effettua il parsing sintattico dei token; i numeri restano testo.
    let val: Box<RawValue> = serde_json::from_str(s).map_err(err)?;
    let v = expand(val.get(), 0)?;
    if !matches!(&v, Node::Object(_)) { return Err(InputError::new("expected_object", "$")); }
    Ok(v)
}

fn expand(s: &str, depth: usize) -> Result<Node, InputError> {
    if depth > MAX_DEPTH { return Err(InputError::new("invalid_json", "$")); }
    let s = s.trim();
    match s.as_bytes().first().copied() {
        Some(b'{') => {
            let UniqueRaw(raw) = serde_json::from_str(s).map_err(err)?;
            let mut out = BTreeMap::new();
            for (key, val) in raw {
                out.insert(key, expand(val.get(), depth + 1)?);
            }
            Ok(Node::Object(out))
        }
        Some(b'[') => {
            let raw: Vec<Box<RawValue>> = serde_json::from_str(s).map_err(err)?;
            let values = raw.iter().map(|v| expand(v.get(), depth + 1)).collect::<Result<Vec<_>, _>>()?;
            Ok(Node::Array(values))
        }
        Some(b'"') => serde_json::from_str::<String>(s).map(Node::Text).map_err(err),
        Some(b'n') => Ok(Node::Null),
        Some(b't') | Some(b'f') => Ok(Node::Bool),
        Some(b'-') | Some(b'0'..=b'9') => Ok(Node::Number(s.to_owned())),
        _ => Err(InputError::new("invalid_json", "$")),
    }
}
