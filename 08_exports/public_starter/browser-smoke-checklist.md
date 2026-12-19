<p align="right">
  <strong>English</strong> | <a href="browser-smoke-checklist.zh.md">中文</a>
</p>

# Smoke Checklist

Before a release, run these commands in a clean copy of this repository to confirm that it shows demo data rather than non-public content. There is no Dashboard; `ros` and the agent client are the only way in.

| Area | Action | Pass Criteria |
| --- | --- | --- |
| Demo | Run `python3 scripts/ros_demo.py` and `python3 scripts/ros_demo.py --lang zh-CN`. | Both finish with "What next"; the output matches the README animation and the first-run guide. Step 5 shows the planned change and says nothing was written; nothing in the repository changes. |
| Today | Run `python3 scripts/ros.py --root examples/scheduler-demo today`. | Today, To decide and the closing line list only fictional commitments. |
| Start | Run `python3 scripts/start_researchos.py`. | It reports `runtime: copy_only` and `cancel: unsupported`; no provider, server or command is started. |
| Extensions | Run `python3 scripts/manage_extensions.py list`. | The bundled examples show as not installed and state that they use no network and write no long-term memory. |
| Boundary | Read the output of the commands above. | No private path, secret, real person or non-public project state appears. |

If real sensitive content, local paths, API keys, or non-public project state appear, stop the release and return to safe export review.
