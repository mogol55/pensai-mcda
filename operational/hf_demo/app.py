"""Separate CPU-only Hugging Face demonstration, not the operational API."""
import gradio as gr
from hf_demo.scenarios import SCENARIOS, evaluate_synthetic

def run(label):
    try:
        return evaluate_synthetic(label)
    except Exception:
        # Never disclose paths, traces, environment secrets or internal errors.
        return {"status":"ABSTENTION","reason":"DEMO_UNAVAILABLE",
                "execution_authorized":False}

with gr.Blocks(title="PENSAI MCDA RC3 — demo sintetica") as demo:
    gr.Markdown("# PENSAI MCDA RC3\nDemo sperimentale CPU · governance Python e verifica diagnostica Rust. "
                "Scegli esclusivamente uno scenario fittizio. Non inserire dati reali: "
                "il risultato non autorizza azioni. L'audit demo è temporaneo.")
    scenario=gr.Dropdown(choices=list(SCENARIOS),value="Esempio base",label="Scenario fittizio",allow_custom_value=False)
    button=gr.Button("Valuta scenario")
    output=gr.JSON(label="Esito governato")
    button.click(run,inputs=scenario,outputs=output,api_name=False)

if __name__=="__main__":
    demo.queue(max_size=16,default_concurrency_limit=2).launch(server_name="0.0.0.0",server_port=7860,show_error=False)
