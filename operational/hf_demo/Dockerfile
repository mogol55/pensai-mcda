FROM rust:1.85-bookworm AS build
WORKDIR /src
COPY rust_rc2/ ./
RUN cargo build --locked --release

FROM python:3.12-slim-bookworm
RUN useradd --create-home --uid 1000 pensai
WORKDIR /app
COPY --from=build /src/target/release/pensai-mcda /usr/local/bin/pensai-mcda
COPY pensai/ pensai/
COPY pensai_app/ pensai_app/
COPY examples/acquisto.json examples/acquisto.json
COPY hf_demo/ hf_demo/
RUN pip install --no-cache-dir 'gradio==5.49.1'
ENV PENSAI_RUST_BIN=/usr/local/bin/pensai-mcda PENSAI_REQUIRE_RUST=1 GRADIO_ANALYTICS_ENABLED=False HOME=/home/pensai
USER 1000
EXPOSE 7860
CMD ["python", "-m", "hf_demo.app"]
