use pensai_mcda::{evaluate, evaluate_after_gates, rank, real_decision, robust_rank, MAX_BYTES};
use serde_json::{json, Value};
use std::io::Write;
use std::process::{Command, Stdio};

fn example() -> Value { serde_json::from_str(include_str!("../examples/acquisto.json")).unwrap() }
fn bytes(v: &Value) -> Vec<u8> { serde_json::to_vec(v).unwrap() }
fn run(v: &Value) -> Value { evaluate(&bytes(v)).unwrap() }
fn approx(a:f64,b:f64) { assert!((a-b).abs() <= 5e-14, "{a:?} differs from {b:?}"); }
fn first(out: &Value) -> f64 {out["ranking"][0]["score"].as_f64().unwrap()}

#[test]
fn original_18_vectors_both_facades() {
    let cases: Vec<Value> = serde_json::from_str(include_str!("cases.json")).unwrap();
    assert_eq!(cases.len(),18);
    for case in cases {
        let request = bytes(&case["request"]);
        for facade in [rank as fn(&[u8])->Result<Value,pensai_mcda::InputError>, robust_rank] {
            if let Some(expected_error) = case.get("error") {
                assert_eq!(json!(facade(&request).unwrap_err().code), *expected_error, "{}",case["id"]);
                continue;
            }
            let out = facade(&request).unwrap();
            for (key,expected) in case["expected"].as_object().unwrap() {
                if key == "scores" {
                    let actual = out["ranking"].as_array().unwrap();
                    let expected = expected.as_object().unwrap();
                    assert_eq!(actual.len(),expected.len());
                    for row in actual {
                        let id=row["id"].as_str().unwrap();
                        approx(row["score"].as_f64().unwrap(),expected[id].as_f64().unwrap());
                    }
                } else {
                    assert_eq!(out[key],*expected,"case {} field {key}",case["id"]);
                }
            }
        }
    }
}

#[test]
fn python_reference_scores_and_digest() {
    let cases: Vec<Value> = serde_json::from_str(include_str!("python_reference.json")).unwrap();
    assert!(cases.len()>=30);
    for case in cases {
        let actual = run(&case["request"]);
        let expected = &case["expected"];
        for key in ["status","reason","winner","concordance","tied_ids","topsis_top_ids","policy_sha256"] {
            assert_eq!(actual[key],expected[key],"fixture {} field {key}",case["id"]);
        }
        let er=expected["ranking"].as_array().unwrap();
        let ar=actual["ranking"].as_array().unwrap();
        assert_eq!(ar.len(), er.len());
        // Compare by ID: exact ordering of near ties may vary at binary64.
        for r in er {
            let a=ar.iter().find(|a| a["id"]==r["id"]).unwrap();
            for key in ["score","topsis"] { approx(a[key].as_f64().unwrap(),r[key].as_f64().unwrap()); }
        }
    }
}

#[test]
fn demo_fail_closed_and_hash() {
    let b=bytes(&example());
    let out=real_decision(&b).unwrap();
    assert_eq!(out["decision_status"],json!("abstention"));
    assert_eq!(out["decision_reason"],json!("original_governance_not_integrated"));
    assert_eq!(out["authorization"],json!(false));
    assert!(out["recommendation"].is_null());
    let d=&out["diagnostic"];
    assert_eq!(d["winner"],json!("B"));
    assert_eq!(d["concordance"],json!(true));
    approx(first(d),0.86);
    assert_eq!(d["policy_sha256"],"2c127b704410cefc9fa0e3c4ab0ea36687263ac4808e53bbd67805381d48d93f");
    assert_eq!(*d,rank(&b).unwrap());
}

#[test]
fn exact_perfect_endpoint_regression() {
    let mut r=example();
    r["policy"]["minimum_score"]=json!(1.0);
    r["policy"]["criteria"][0]["weight"]=json!(1);
    r["policy"]["criteria"][1]["weight"]=json!(9);
    r["alternatives"]=json!([{"id":"A","name":"A","values":{"quality":1,"price":0}}]);
    let d=run(&r);
    assert_eq!(first(&d),1.0);
    assert_eq!(d["ranking"][0]["topsis"],json!(1.0));
    assert_eq!(d["status"],json!("candidate"));
    assert_eq!(d["winner"],json!("A"));
    // Non allentare la soglia per un'alternativa chiaramente imperfetta.
    r["alternatives"][0]["values"]["quality"]=json!(0.99999);
    assert_eq!(run(&r)["reason"],"below_minimum_score");
}

#[test]
fn integer_precision_loss_is_rejected() {
    let mut r=example();
    r["policy"]["criteria"][1]["scale"]["max"]=json!(9007199254740992_u64);
    r["alternatives"][0]["values"]["price"]=json!(9007199254740993_u64);
    assert_eq!(evaluate(&bytes(&r)).unwrap_err().code,"unsafe_integer");
}

#[test]
fn stable_order_and_policy_digest() {
    let mut r=example();
    let original=run(&r);
    r["policy"]["criteria"].as_array_mut().unwrap().reverse();
    r["alternatives"].as_array_mut().unwrap().reverse();
    assert_eq!(run(&r),original);
    r["policy"]["minimum_score"]=json!(0.7);
    assert_ne!(run(&r)["policy_sha256"],original["policy_sha256"]);
}

#[test]
fn dominated_insertion_does_not_change_rows() {
    let mut r=example();
    let original=run(&r);
    r["alternatives"].as_array_mut().unwrap().push(json!({"id":"C","name":"C","values":{"quality":0,"price":50}}));
    let out=run(&r);
    let surviving:Vec<_>=out["ranking"].as_array().unwrap().iter().filter(|x| x["id"]!="C").cloned().collect();
    assert_eq!(surviving,original["ranking"].as_array().unwrap().clone());
    assert_eq!(out["winner"],original["winner"]);
}

#[test]
fn unknown_zero_weight_and_eligible_subset() {
    let mut r=example();
    r["policy"]["criteria"][0]["weight"]=json!(0);
    r["policy"]["minimum_score"]=json!(0);
    r["alternatives"][1]["values"]["quality"]=Value::Null;
    let out=run(&r);
    assert_eq!(out["reason"],"unknown_value");
    assert_eq!(out["ranking"],json!([]));
    let (a,summary)=evaluate_after_gates(&bytes(&r), &["A".to_owned()]).unwrap();
    assert_eq!(a["winner"],"A");
    assert_eq!(a["governance"],"not_evaluated");
    assert!(a["concordance"].is_null());
    assert_eq!(summary["ranked_count"],json!(1));
    assert!(summary.get("winner").is_none());
    assert!(summary.get("ranking").is_none());
}

#[test]
fn invalid_or_empty_gate_ids() {
    let b=bytes(&example());
    assert_eq!(evaluate_after_gates(&b, &[]).unwrap().0["reason"],"no_admissible_alternatives");
    assert_eq!(evaluate_after_gates(&b, &["X".to_owned()]).unwrap_err().code,"unknown_gate_id");
    assert_eq!(evaluate_after_gates(&b, &["A".to_owned(),"A".to_owned()]).unwrap_err().code,"invalid_gate_result");
    let mut r=example();
    r["alternatives"][1]["values"]["price"]=json!(51);
    // Tutti gli input sono validati prima del filtro.
    assert_eq!(evaluate_after_gates(&bytes(&r),&["A".to_owned()]).unwrap_err().code,"out_of_range");
}

#[test]
fn tie_and_threshold_precedence() {
    let mut r=example();
    r["alternatives"][1]["values"]=r["alternatives"][0]["values"].clone();
    assert_eq!(run(&r)["status"],"tie");
    r["policy"]["minimum_score"]=json!(1);
    let d=run(&r);
    assert_eq!(d["reason"],"below_minimum_score");
    assert_eq!(d["tied_ids"],json!(["A","B"]));
    assert!(d["winner"].is_null());
}

#[test]
fn near_tie() {
    let mut r=example();
    r["alternatives"][1]["values"]=json!({"quality":1.0-1e-10,"price":20});
    assert_eq!(run(&r)["status"],"tie");
}

#[test]
fn extreme_finite_scale_and_weights() {
    let mut r=example();
    for c in r["policy"]["criteria"].as_array_mut().unwrap() {c["weight"]=json!(1e308);}
    r["policy"]["criteria"][1]["scale"]["min"]=json!(-1e308);
    r["policy"]["criteria"][1]["scale"]["max"]=json!(1e308);
    r["alternatives"][0]["values"]["price"]=json!(0);
    r["alternatives"][1]["values"]["price"]=json!(0);
    approx(first(&run(&r)),0.75);
}

#[test]
fn duplicate_invalid_input_and_payload_limit() {
    for s in [r#"{"version":"a","version":"b"}"#,r#"{"x":{"a":1,"a":2}}"#] {
        assert_eq!(evaluate(s.as_bytes()).unwrap_err().code,"duplicate_json_key");
    }
    for s in [r#"{"x":NaN}"#,r#"{"x":Infinity}"#,r#"{"x":-Infinity}"#] {
        assert_eq!(evaluate(s.as_bytes()).unwrap_err().code,"non_finite_number");
    }
    assert_eq!(evaluate(&[0xff]).unwrap_err().code,"invalid_json");
    assert_eq!(evaluate(&vec![b' ';MAX_BYTES+1]).unwrap_err().code,"payload_too_large");
    let mut r=example();
    r["alternatives"][0]["values"]["quality"]=json!(true);
    assert_eq!(evaluate(&bytes(&r)).unwrap_err().code,"expected_number");
    r=example();r["admitted_ids"]=json!(["A"]);
    assert_eq!(evaluate(&bytes(&r)).unwrap_err().code,"unexpected_field");
}

#[test]
fn literal_string_is_not_nonfinite_token() {
    let mut r=example();
    r["alternatives"][0]["source"]=json!("NaN e Infinity sono parole");
    assert!(evaluate(&bytes(&r)).is_ok());
}

#[test]
fn cli_contract_and_exit_codes() {
    let exe=env!("CARGO_BIN_EXE_pensai-mcda");
    let output=Command::new(exe).arg(concat!(env!("CARGO_MANIFEST_DIR"),"/examples/acquisto.json")).output().unwrap();
    assert!(output.status.success());
    let actual:Value=serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(actual,real_decision(&bytes(&example())).unwrap());
    let mut child=Command::new(exe).arg("-").stdin(Stdio::piped()).stderr(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    child.stdin.take().unwrap().write_all(br#"{"x":NaN}"#).unwrap();
    let out=child.wait_with_output().unwrap();
    assert_eq!(out.status.code(),Some(2));
    assert_eq!(serde_json::from_slice::<Value>(&out.stderr).unwrap()["code"],"non_finite_number");
}
