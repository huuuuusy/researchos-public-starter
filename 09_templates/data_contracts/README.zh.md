<p align="right">
  <a href="README.md">English</a> | <strong>中文</strong>
</p>

# 数据契约

定义 `ros`、导出、候选记录、关系解释和验证脚本之间的公开安全字段约定。

- `researchos-primitive-contract-v1.md/json`：source、card、relation、candidate、confirmation、action、validation、export 等基础对象。
- `researchos-capability-registry-v1.md/json`：可暴露给 `ros` 或 Agent 的能力注册格式。
- `researchos-relation-semantics-contract-v1.md/json`：关系类型、关系状态和人物关系安全规则。
- `researchos-extension-contract-v1.md`：新增资产类别、资源对象、工作流对象和导出目标前的扩展契约。
- `researchos-task-extension-v1.schema.json`：`scripts/plan_context.py` 读取的声明式任务扩展 schema。
- `researchos-task-intent-v1.schema.json`：不可信客户端请求合同；它不能授予权限、runtime scope、幂等性或长期权威。
- `researchos-task-envelope-v1.schema.json`：服务端拥有的 pre-policy 执行 envelope；它分开保存请求值与实际运行事实，授权保持未解析，公开投影必须剥离整份 envelope。
- `researchos-projection-envelope-v1.schema.json`：版本化投影边界，显式携带敏感度、新鲜度、状态、错误与 payload；为已退役的 Dashboard 而写，作为记录保留到 v1.8。
- `researchos-client-shell-v1.json`：已退役 Dashboard 外壳的边界（界面、路由、端口、禁止所有权、无界面闭环）；没有脚本读取它，作为记录保留到 v1.8。
- `researchos-metadata-profile-v1.schema.json`：新 Markdown metadata 使用的严格 lifecycle、authority、sensitivity、export 与 owner 词汇；legacy 读取保持独立兼容投影。
