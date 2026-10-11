# Промпт агента (RemoteLab + clear1 / rust TRX)

Срез: **2026-08-20**. Token **9437**. URL `https://emission-nsw-investigators-thumb.trycloudflare.com`. Policy **vec**. G1 Exact = вето.

vec ~127. CLS cubin **не** из PTX. 300 не из «есть PTX».

## PTX + QuantFeed (сделано)

`emit_ptx.rs`: dialect nest -> PTX.

- Q4K pack nibble `0x0f0f0f0f` + f16 scales (`cvt.f32.f16`)
- Q6K pack byte-path (ql0/ql1/qh, q-32)
- PipelineK prefetch, MMA s8
- `trx_ir --emit-ptx` -> `ir_dialect.ptx`
- **ptxas sm_120 OK**

Нет: полный row addressing / xsum / host load / G1. Не `.cu`. Не Graph.

Промпт: `C:\\RemoteLab_work\\NEXT_AGENT_PROMPT.md`
