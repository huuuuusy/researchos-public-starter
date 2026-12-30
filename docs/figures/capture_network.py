"""Run the example of Figure 5 (two learning methods) on the public starter and check the five sessions in V25.

    python3 capture_network.py <public starter checkout> [log file]

Works in a temporary folder with fictional records. Answers at the terminal are simulated, as in capture_learning.py.
The V18 script with the learning example: the network and its five states are the same, only the wording differs.
"""
import re, shutil, sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

E=[('p1','a'),('p1','b'),('p3','b'),('p2','c'),('p4','d'),('p2','m'),('p5','m'),('p6','r'),('a','e'),('c','e'),('b','f'),('r','f'),('a','h'),('d','h'),('e','g'),('f','g'),('e','k'),('m','k')]
STATES=dict(open=[set(),set('ab'),set('efh'),set('gk'),set()],wait=[set(),set('efhgk'),set('gk'),set(),set()],new=[set(),set(),set('ab'),set('efh'),set('gk')])

BASE = Path(sys.argv[1]).resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(BASE / 'scripts'))
import ros, ros_demo as demo
from researchos_kernel import rules

SOURCES = dict(p1='## 第一组材料\n即时测验平均分：A 78，B 72。\n\n## 第二组材料\n即时测验平均分：A 74，B 68。', p2='每份材料，A 和 B 都学 20 分钟。', p3='每份材料标了难度。',
               p4='去掉自测环节，A 的平均分降 5 分。', p5='A 不需要专用设备。', p6='两类学习方法的综述。')
JUDGMENTS = dict(a='两组材料上都是 A 高', b='第二组材料更难', c='A 不多花时间', d='A 的优势来自自测环节', m='A 能在课堂上用',
                 r='只比较两种方法就够', e='先用 A 做实验', f='按材料分组报告', h='改进从自测环节入手', g='实验先做较难的材料', k='课堂试用 A')
PORTFOLIO = '''---
title: 选学习方法
sensitivity: internal
---
# 选学习方法

## Responsibility Items

### 选学习方法

- id: learning
- responsibility: lead
- accountable_owner: 本人
- role_summary: 作者
- lifecycle_phase: experiment_preparation
- state: mainline
- priority: P0
- question: 用 A 还是 B？
- next_step: 设计一周后测验的比较
- last_verified: 2026-09-20
- stale_after_days: 90
- target_date: 2026-12-01
- source_path: 01_knowledge/projects/learning.md
- judgments: ''' + ', '.join(f'j-{j}' for j in [*JUDGMENTS, 'a1']) + '\n'


def doc(name, body):
    return f'---\ntitle: {name}\nid: {name}\nsensitivity: internal\n---\n# {name}\n\n{body}\n'


def main():
    log = []
    with TemporaryDirectory(prefix='network-') as tmp:
        root = Path(tmp)
        port = root / '06_active_context/research-portfolio.md'
        paper = root / '01_knowledge/papers/p1.md'
        for folder in ('config', '06_active_context', '01_knowledge/papers', '01_knowledge/projects'):
            (root / folder).mkdir(parents=True)
        shutil.copyfile(BASE / 'examples/scheduler-demo-zh/config/ros.json', root / 'config/ros.json')
        for name, body in SOURCES.items():
            (root / f'01_knowledge/papers/{name}.md').write_text(doc(name, body))
        (root / '01_knowledge/projects/learning.md').write_text(doc('learning', '选学习方法'))
        port.write_text(PORTFOLIO)

        def run(*args, answer=''):
            shown = demo.run(root, *args, lang='zh-CN', answer=answer)
            log.append(f'{demo.TODAY} $ ros ' + ' '.join(args) + '\n' + shown)
            return shown

        def ref(name):
            return f'01_knowledge/papers/{name}.md' if name[0] == 'p' else f'judgment:j-{name}'

        def block(name, conclusion, basis):
            snapshot = ros.Context(root, date.fromisoformat(demo.TODAY)).boundary().snapshot
            pins = ' · '.join(f'{ref(b)}@{snapshot.resolve(ref(b))[1][:8]}' for b in basis)
            return f'> [!judgment] j-{name}\n> 结论：{conclusion}\n> 适用条件：即时测验\n> 依据：{pins}\n'

        def add(name, conclusion, basis):
            port.write_text(port.read_text() + '\n' + block(name, conclusion, basis))

        def replace(name, new):
            text = port.read_text()
            start = text.index(f'> [!judgment] j-{name}\n')
            end = text.find('\n\n', start)
            port.write_text(text[:start] + new.rstrip('\n') + (text[end:] if end > 0 else '\n'))

        def confirm(name):
            run('today')
            run('admit', '--confirm', f'j-{name}', answer='y')

        def paste(name, action):  # the public starter shows the block; the user puts it in the file and confirms
            shown = run('admit', action, f'j-{name}', answer='y')
            replace(name, re.search(rf'\n\n(> \[!judgment\] j-{name}\n(?:> .*\n)+)', shown).group(1))
            confirm(name)

        def check(layer):
            run('today')
            context, seen, original = ros.Context(root, date.fromisoformat(demo.TODAY)), {}, rules._check_basis

            def spy(snapshot, config, rule, subject, *rest):
                seen[subject[11:]] = result = original(snapshot, config, rule, subject, *rest)
                return result
            rules._check_basis = spy
            try:
                context.boundary()
            finally:
                rules._check_basis = original
            status = context.ledger.derive_states()['issues']
            got = {'open': {str(item['binding'])[11:] for i, item in context.ledger.requirements().items()
                            if item['rule_id'] == 'basis_recheck' and status[i]['status'] == 'open'},
                   'wait': {name for name, result in seen.items() if result[2].startswith('premise_pending:')}}
            drawn = {state: STATES[state][layer] for state in got}
            print(f'session {layer + 1} ({demo.TODAY}):', 'matches' if got == drawn else f'DIFFERS, ran {got}, drawn {drawn}')
            run('close')
            return got == drawn

        demo.TODAY = '2026-09-20'
        for name, conclusion in JUDGMENTS.items():
            add(name, conclusion, [u for u, v in E if v == name])
        demo.record_demo_fields(root)
        for name in JUDGMENTS:
            confirm(name)
        ok = [check(0)]
        demo.TODAY = '2026-10-14'
        paper.write_text(paper.read_text().replace('A 74，B 68', 'A 67，B 69'))
        ok.append(check(1))
        demo.TODAY = '2026-10-21'
        paste('b', '--reconfirm')
        add('a1', '只在第一组材料上 A 高', ['p1'])
        confirm('a1')
        paste('a', '--history')
        ok.append(check(2))
        demo.TODAY = '2026-10-28'
        paste('f', '--reconfirm')
        for name, conclusion, other in (('e', '先在第一组材料上用 A 做实验', 'c'), ('h', '只就第一组材料改进自测环节', 'd')):
            replace(name, block(name, conclusion, ['a1', other]))
            confirm(name)
        ok.append(check(3))
        demo.TODAY = '2026-11-04'
        paste('g', '--reconfirm')
        paste('k', '--reconfirm')
        ok.append(check(4))
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text('\n'.join(log))
    sys.exit(not all(ok))


if __name__ == '__main__':
    main()
