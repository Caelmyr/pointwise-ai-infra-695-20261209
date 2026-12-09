# ApertureRatio engineering design

AI Infra 与底层算法，统计不变量。

### 功能模块

| 模块 | 输入与输出 | 职责 | 代码 | 测试 |
|---|---|---|---|---|
| M1 成对光电计量 | 成对读数、同轴比例和参考范围 | 严格检查域，保存同时实测和合适的线性不变量 | `aperture_ratio/meter/contract.py` `aperture_ratio/meter/moments.py` `aperture_ratio/meter/projection.py` | `tests/test_input.py` `tests/test_moments.py` |
| M2 实件台账 | 登记测片、夹具和原刊 | 原体修订、实物唯一采用、保护实际原始证据 | `aperture_ratio/archive/schema.py` `aperture_ratio/archive/warehouse.py` `aperture_ratio/archive/changes.py` | `tests/test_warehouse.py` |
| M3 台架终端 | 当前可领夹具、订单和查询 | 预检、真实封签、复查、终端读入与可复现压力工作 | `aperture_ratio/dispatch/bench.py` `aperture_ratio/dispatch/terminal.py` `aperture_ratio/dispatch/workload.py` | `tests/test_bench.py` `tests/test_terminal.py` `tests/test_workload.py` |

| ID | 输入 | 期望结果 | 处理位置 | 测试 |
|---|---|---|---|---|
| TRAP-31 | 单点有理数比值恰好贴上限 | 边界采用原确切值 | `aperture_ratio/meter/moments.py` | `tests/test_moments.py::TestMoments::test_exact_ratio_bound` |
| TRAP-60 | 同时实测对串调整存放顺序 | 边际与同时协方差精确不变 | `aperture_ratio/meter/moments.py` | `tests/test_moments.py::TestMoments::test_permuted_pair_order` |
| TRAP-57 | 封签后原测修订与重复封签 | 实件和原刊不变 | `aperture_ratio/dispatch/bench.py` | `tests/test_bench.py::TestBench::test_seal_repeat_after_revision` |
| TRAP-58 | 最大合法 4 MiB 帧后有超长 | 拒绝单帧并继续 | `aperture_ratio/dispatch/terminal.py` | `tests/test_terminal.py::TestTerminal::test_maximum_frame_and_recovery` |
| TRAP-56 | 破损 UTF-8 然后真实输入 | 后一合法输入有效 | `aperture_ratio/dispatch/terminal.py` | `tests/test_terminal.py::TestTerminal::test_unicode_error_is_local` |
