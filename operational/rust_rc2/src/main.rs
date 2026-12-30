//! CLI e interfaccia locale: nessuna autorizzazione, nessun accesso di rete pubblico.
#![forbid(unsafe_code)]
mod http;

use pensai_mcda::{real_decision, MAX_BYTES};
use std::io::{self, Read};
use std::path::Path;
use std::process::ExitCode;

fn main() -> ExitCode {
    if let Err(code) = run() { return ExitCode::from(code); }
    ExitCode::SUCCESS
}
fn usage() {
    eprintln!("Uso: pensai-mcda FILE.json | - | --serve [--port PORT]");
}
fn run() -> Result<(), u8> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.first().map(String::as_str) == Some("--help") || args.first().map(String::as_str) == Some("-h") {
        usage(); return Ok(());
    }
    if args.first().map(String::as_str) == Some("--serve") {
        let port = match args.as_slice() {
            [_] => 8765,
            [_, flag, p] if flag == "--port" => p.parse::<u16>().map_err(|_| {usage(); 2})?,
            _ => { usage(); return Err(2); }
        };
        if port == 0 {usage(); return Err(2);}
        return http::serve(port).map_err(|e| {eprintln!("Server locale non avviato: {e}"); 1});
    }
    let [path] = args.as_slice() else { usage(); return Err(2); };
    let mut raw = Vec::new();
    let limit = (MAX_BYTES + 1) as u64;
    let read = if path == "-" {
        io::stdin().lock().take(limit).read_to_end(&mut raw)
    } else {
        std::fs::File::open(Path::new(path)).and_then(|f| f.take(limit).read_to_end(&mut raw))
    };
    if read.is_err() {eprintln!(r#"{{"status":"input_error","code":"file_unreadable"}}"#); return Err(2);}
    match real_decision(&raw) {
        Ok(result) => {
            println!("{}", serde_json::to_string_pretty(&result).map_err(|_| 1)?);
            Ok(())
        },
        Err(e) => { eprintln!("{}", serde_json::to_string(&e).map_err(|_| 1)?); Err(2) }
    }
}
