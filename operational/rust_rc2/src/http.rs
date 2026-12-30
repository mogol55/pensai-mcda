//! Server di sviluppo, solo 127.0.0.1. Non è un servizio di produzione.
use pensai_mcda::{real_decision, MAX_BYTES};
use serde_json::{json, Value};
use std::error::Error;
use std::io::Read;
use tiny_http::{Header, Method, Request, Response, Server, StatusCode};
const UI: &str = include_str!("ui.html");

fn reply(req: Request, status: u16, body: Vec<u8>, mime: &str) {
    let mut response = Response::from_data(body).with_status_code(StatusCode(status));
    for (name,value) in [
        ("Content-Type",mime),("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),
        ("Referrer-Policy","no-referrer"),("X-Frame-Options","DENY"),
        ("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
    ] {
        if let Ok(header) = Header::from_bytes(name.as_bytes(),value.as_bytes()) {
            response = response.with_header(header);
        }
    }
    // Non registrare input, token, nomi o fonti.
    let _ = req.respond(response);
}
fn json_reply(req: Request, status: u16, v: Value) {
    reply(req,status,v.to_string().into_bytes(),"application/json; charset=utf-8");
}
fn reject(req: Request, status: u16, code: &str) {
    json_reply(req,status,json!({"status":"error","code":code}));
}

fn headers<'a>(req: &'a Request, name: &'static str) -> Vec<&'a str> {
    req.headers().iter().filter(|h| h.field.equiv(name)).map(|h| h.value.as_str()).collect()
}
fn handle(mut req: Request, port: u16) {
    let host = format!("127.0.0.1:{port}");
    if headers(&req,"Host").as_slice() != &[host.as_str()] {
        reject(req,403,"invalid_host"); return;
    }
    if req.method() == &Method::Get {
        if req.url() == "/" { reply(req,200,UI.as_bytes().to_vec(),"text/html; charset=utf-8"); }
        else {reject(req,404,"not_found");}
        return;
    }
    if req.method() != &Method::Post { reject(req,405,"method_not_allowed"); return; }
    let origin = format!("http://{host}");
    if headers(&req,"Origin").as_slice() != &[origin.as_str()] {reject(req,403,"invalid_origin"); return;}
    if req.url() != "/api/evaluate" {reject(req,404,"not_found"); return;}
    let cts = headers(&req,"Content-Type");
    if cts.len()!=1 || !cts[0].split(';').next().unwrap_or("").trim().eq_ignore_ascii_case("application/json") ||
        !headers(&req,"Transfer-Encoding").is_empty() {
        reject(req,415,"expected_json"); return;
    }
    let lengths = headers(&req,"Content-Length");
    let size = if lengths.len()==1 && !lengths[0].is_empty() && lengths[0].bytes().all(|b| b.is_ascii_digit()) {
        lengths[0].parse::<usize>().ok()
    } else {None};
    let Some(size) = size else {reject(req,400,"invalid_request"); return;};
    if size > MAX_BYTES {reject(req,413,"payload_too_large"); return;}
    if req.body_length() != Some(size) {reject(req,400,"invalid_request"); return;}
    let mut raw = Vec::with_capacity(size);
    let reading = req.as_reader().take((MAX_BYTES+1) as u64).read_to_end(&mut raw);
    if reading.is_err() || raw.len()!=size {reject(req,400,"invalid_request"); return;}
    match real_decision(&raw) {
        Ok(v) => json_reply(req,200,v),
        Err(e) => json_reply(req,400,json!(e)),
    }
}
pub fn serve(port: u16) -> Result<(), Box<dyn Error+Send+Sync>> {
    let server = Server::http(("127.0.0.1", port))?;
    println!("PensAI MCDA 0.2 RUST RC2: http://127.0.0.1:{port}");
    println!("Governance originale non integrata: nessuna raccomandazione.");
    for req in server.incoming_requests() { handle(req,port); }
    Ok(())
}
