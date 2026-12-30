"""Run the example of Figure 9 (two learning methods) on the public starter and check its review and waiting sets.

    python3 capture_interaction.py <public starter checkout> [log file]

Works in a temporary folder with fictional records; answers at the terminal are simulated. The program does not record
which assistant made a proposal, so the change of assistant in the figure is not checked here.
"""
import re, shutil, sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from capture_network import BASE, PORTFOLIO, demo, doc, ros


def main():
    log = []
    with TemporaryDirectory(prefix='interaction-') as tmp:
        root = Path(tmp)
        port = root / '06_active_context/research-portfolio.md'
        paper = root / '01_knowledge/papers/p1.md'
        for folder in ('config', '06_active_context', '01_knowledge/papers', '01_knowledge/projects'):
            (root / folder).mkdir(parents=True)
        shutil.copyfile(BASE / 'examples/scheduler-demo-zh/config/ros.json', root / 'config/ros.json')
        for name, body in dict(p1='第一组材料：A 78，B 72。\n\n第二组材料：A 74，B 68。', p2='每份材料，A 和 B 都学 20 分钟。', p3='两类学习方法的综述。', p4='第二组材料的难度评分更高。').items():
            (root / f'01_knowledge/papers/{name}.md').write_text(doc(name, body))
        (root / '01_knowledge/projects/learning.md').write_text(doc('learning', '选学习方法'))
        port.write_text(PORTFOLIO.replace('j-a1', 'j-a1, j-x, j-n'))
        demo.TODAY = '2026-09-20'
        demo.record_demo_fields(root)

        def run(*args, answer=''):
            shown = demo.run(root, *args, lang='zh-CN', answer=answer)
            log.append(f'{demo.TODAY} $ ros ' + ' '.join(args) + '\n' + shown)
            return shown

        def ref(name):
            return f'01_knowledge/papers/{name}.md' if name[0] == 'p' else f'judgment:j-{name}'

        def propose(name, conclusion, basis):
            draft = root / 'draft.md'
            draft.write_text(f'> [!judgment] j-{name}\n> 结论：{conclusion}\n> 适用条件：即时测验\n> 依据：' + ' · '.join(map(ref, basis)) + '\n')
            return re.search(r'ros admit (c-\w+)', run('propose', 'judgment', '--file', str(draft), '--target', 'commitment:learning')).group(1)

        def shown(name, *args):
            return re.search(rf'\n\n(> \[!judgment\] j-{name}\n(?:> .*\n)+)', run('admit', *args, answer='y')).group(1)

        def confirm(name):
            run('today')
            run('admit', '--confirm', f'j-{name}', answer='y')

        def accept(name, conclusion, basis):  # the public starter shows the block; the user puts it in the file and confirms
            port.write_text(port.read_text() + '\n' + shown(name, propose(name, conclusion, basis)))
            confirm(name)

        def replace(name, change):
            text = port.read_text()
            start = text.index(f'> [!judgment] j-{name}\n')
            end = text.find('\n\n', start)
            end = len(text) if end < 0 else end
            port.write_text(text[:start] + change(text[start:end]).rstrip('\n') + '\n' + text[end:].removeprefix('\n'))
            confirm(name)

        def check(step, back, waiting=()):
            out = run('today')
            got = set(re.findall(r'判断「(.+?)」的依据变了', out)), set(re.findall(r'j-(\w+) 以这条判断为前提', out))
            assert got == (set(back), set(waiting)), (step, got)
            print(f'{demo.TODAY} {step}: matches')

        accept('a', '两组材料上都是 A 高', ['p1'])
        accept('c', 'A 不多花时间', ['p2'])
        propose('x', '不必再比 B', ['p3'])
        accept('e', '先用 A 做实验', ['a', 'c'])
        check('three decided, one not taken', [])
        assert '[!judgment] j-x' not in port.read_text()
        run('close')
        demo.TODAY = '2026-10-14'
        paper.write_text(paper.read_text().replace('A 74，B 68', 'A 67，B 69'))
        check('the paper is corrected', ['两组材料上都是 A 高'], ['e'])
        accept('a1', '只在第一组材料上 A 高', ['p1'])
        replace('a', lambda _: shown('a', '--history', 'j-a'))
        check('a narrowed, now e', ['先用 A 做实验'])
        run('close')
        demo.TODAY = '2026-10-28'
        pin = ros.Context(root, date.fromisoformat(demo.TODAY)).boundary().snapshot.resolve(ref('a1'))[1][:8]
        replace('e', lambda block: re.sub(r'judgment:j-a@\w+', f'judgment:j-a1@{pin}', block))
        propose('n', '两组差别来自材料难度', ['p4'])
        check('e confirmed again, n not settled', [])
        assert '[!judgment] j-n' not in port.read_text() and '尚未准入也未拒绝' in run('close')
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text('\n'.join(log))


if __name__ == '__main__':
    main()
