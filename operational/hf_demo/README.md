# Demo pubblica CPU — RC3
**Candidato non ancora distribuito su Hugging Face.** Demo esclusivamente sintetica, separata dal
servizio operativo loopback: non riceve casi reali, testo libero o dati personali, non conserva
l'audit oltre la richiesta e non autorizza l'esecuzione di azioni. Ogni esito richiede il binario
Rust e la verifica della catena audit temporanea. Nessuna GPU necessaria.

Dalla directory `operational/` verificare prima la suite CI e costruire un'immagine locale:

```bash
docker build -f hf_demo/Dockerfile -t pensai-demo-rc3 .
docker run --rm -p 127.0.0.1:7860:7860 pensai-demo-rc3
```

Per una futura distribuzione su uno Space Docker HF:
1. Salvare la versione attuale dello Space e mantenere il rollback.
2. Predisporre una revisione separata usando il contenuto necessario di `operational/`,
   copiando `hf_demo/Dockerfile` come `Dockerfile` nella radice; impostare SDK Docker e porta 7860.
3. Verificare immagine, dipendenze, limiti di servizio, disclaimer e scenari con esito atteso.
4. Approvare e pubblicare soltanto a fronte di CI verde e approvazione umana.
Non inserire segreti nell'immagine, non pubblicare l'API di loopback e non usare la demo per casi reali.
