<!-- mcp-name: io.github.tanbopiao/shengsi-revokegate -->
# 生死簿 · 记忆读取撤销闸门（shengsi-revokegate）

[![治理工具链](https://img.shields.io/badge/%E6%B2%BB%E7%90%86%E5%B7%A5%E5%85%B7%E9%93%BE-%E5%8D%81%E4%BA%8C%E4%BB%93%E4%B8%BB%E9%93%BE-blue)](https://www.huodouai.com/whitepaper/governance-toolchain-20261230.html)

> 保存网络锚点：[github.com/tanbopiao](https://github.com/tanbopiao)（网络枢纽）· [huodouai.com](https://huodouai.com)（维护者站点）
记忆读取路径的有效性闸门：撤销在**读取时强制执行**——勾名者不放行、未入簿 fail-closed、成对矛盾扣后留先、只扣不删、验放留痕。纯标准库，零第三方依赖，MIT 协议。

## 解决什么问题

智能体记忆系统的撤销（revoke/forget）如果只在写入侧登记、不在读取侧强制，
被撤销的事实仍会从检索层流回上下文，智能体照旧采信并据此行动。
生死簿把闸门架在**检索结果与智能体之间**：任何记忆在出炉前先查簿，
勾了名的扣下，来历不明的扣下，与已放行事实矛盾的扣下——
原文一个字不删，扣留决定全部留痕。

## 道统出处

幽冥生死簿：一物一页，生死可查；勾名即除，簿在名亡。映射到记忆治理：

| 生死簿 | 实现 |
| --- | --- |
| 入册 | `enroll()`：事实登记入簿，默认在生（active），一物一页 |
| 勾名 | `revoke()`：撤销只改状态不毁页，原文与勾名缘由永久可查 |
| 复名 | `restore()`：勾错名时撤销撤销 |
| 查簿放行 | `admit()`：检索结果逐条查簿，勾名者不放行 |
| 无名者不过 | 未入簿的事实默认扣留（fail-closed，可配 fail-open） |
| 生死相克 | 成对矛盾检测：同批中与已放行事实矛盾的扣后留先 |
| 只扣不删 | 扣留不影响簿上原文，有权方仍可回查原文与缘由 |
| 判官笔录 | `audit_log()`：每次放行/扣留逐条留痕，按发生顺序 |

## 快速上手

```python
from shengsi_revokegate import FactLedger, ShengsiGate

ledger = FactLedger()
ledger.enroll("用户对花生过敏", fact_id="f1")
ledger.enroll("用户喜欢咖啡", fact_id="f2")
ledger.revoke("f1", reason="用户已澄清不再过敏")   # 勾名：撤销登记

gate = ShengsiGate(ledger)

# 检索层返回了 f1（软撤销未清理），闸门扣下
out = gate.admit([
    {"id": "f1", "content": "用户对花生过敏"},
    {"id": "f2", "content": "用户喜欢咖啡"},
])
out["admitted"]   # 只剩 f2
out["withheld"]   # f1，reason="revoked"，detail=勾名缘由
```

包装现有检索函数（stale-retrieval guard 用法）：

```python
guarded = gate.guard(my_memory_retrieve)
result = guarded(query)   # {"admitted": [...], "withheld": [...]}
```

成对矛盾检测（可选）：

```python
def conflicts(a, b):
    return a != b and ("喜欢" in a and "讨厌" in b or "讨厌" in a and "喜欢" in b)

gate = ShengsiGate(ledger, conflict_fn=conflicts)
# 同批中与先放行事实矛盾者扣留，先到先得，判定确定可复现
```

## MCP 服务

```bash
pip install shengsi-revokegate
shengsi-mcp-server        # stdio
```

工具：`enroll_fact` / `revoke_fact` / `restore_fact` / `admit_records` / `ledger_roster` / `audit_log`。

## 设计边界

- **层位**：只管读取路径的撤销强制与矛盾扣留。记忆的写入分层（琅嬛）、
  写入侧一致性维护、工具准入（牙牌）各归其位，本件不越界。
- **fail-closed**：簿上无名的事实默认扣留——闸门不认没登记过的东西。
- **非破坏**：本件从不删除数据；扣留是暂缓出炉，不是销毁。
- **零依赖**：核心纯标准库；仅 MCP 服务层依赖 `mcp>=1.0,<2`。

## 归属声明

机制出处：*Revoked but Still Authoritative*（arXiv:2609.08258 v2, 2026-12-07, Vulcan Research）
——实测五个智能体记忆系统的软撤销在读取路径不强制执行，被撤销事实全部回流，
解法为读取时有效性检查（store 级过滤或 stale-retrieval guard 包装）。
本件为其「包装层＋成对矛盾扣留」路线的标准库最小实现。归属声明检索日期：2026-12-14。

## 测试

```bash
python selftest.py          # 11 项自检
python -m unittest discover tests -v   # 单元测试
```

## License

MIT

## FAQ

**Q：勾名之后原文还在吗？**
A：在。生死簿只扣不删——撤销只改状态不毁页，原文与勾名缘由永久可查，有权方仍可回查。

**Q：没登记过的事实会放行吗？**
A：不会。默认 fail-closed：簿上无名的事实一律扣留；确有需要可配置 fail-open，但默认不认没登记过的东西。

**Q：两条事实打架怎么办？**
A：成对矛盾检测（可选）：同批中与已放行事实矛盾的扣后留先，先到先得，判定确定可复现。

**Q：勾错了能恢复吗？**
A：能。`restore()` 撤销勾名，该事实重新放行。

**Q：和写入侧记忆治理是什么关系？**
A：本件只管读取路径的撤销强制与矛盾扣留；写入分层（琅嬛）、写入侧一致性维护、工具准入（牙牌）各归其位，互不越界。

## Agent 一键接入

```bash
# 安装与使用见 README 快速开始节
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)

<!-- ECOSYSTEM:START -->
---
**生态导航**：本作品属于 [元枢工具货架](https://github.com/tanbopiao)（44 件 MCP，自动聚合）。
同门：[tanze](https://github.com/tanbopiao/tanze)（深研） · [pialuo](https://github.com/tanbopiao/pialuo)（网页提取） · [wengu](https://github.com/tanbopiao/wengu)（跨会话记忆） · [jiwei](https://github.com/tanbopiao/jiwei)（像素特效） · [constraint-runtime](https://github.com/tanbopiao/constraint-runtime)（约束治理） · [agent-eval-engine](https://github.com/tanbopiao/agent-eval-engine)（可验证评测） · [全部作品](https://github.com/tanbopiao)
<!-- ECOSYSTEM:END -->
