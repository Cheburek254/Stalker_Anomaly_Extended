"""One command for the offline acceptance run. Never opens Anomaly or MO2."""
import argparse
import re
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT/'tools'
NODE = ('orders','wardrobe','ballistics','campaign','front','strategy','people','field')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('game', type=Path, help='Unpacked Anomaly data/')
    parser.add_argument('mt', type=Path, help='Unpacked MT overlay')
    parser.add_argument('--meshes', type=Path)
    parser.add_argument('--skip-views', action='store_true', help='Skip Node report UI checks and PowerShell map generation')
    parser.add_argument('--source', type=Path, help='Pinned xray-monolith ZIP for the optional MSVC relay benchmark')
    parser.add_argument('--mo2',type=Path,help='Optional portable instance to inspect read-only')
    args = parser.parse_args()
    game, mt = args.game.resolve(), args.mt.resolve()
    os.environ['LZ_GAME'] = str(game)
    if args.meshes:
        os.environ['LZ_MESHES'] = str(args.meshes.resolve())
    python = [sys.executable, '-X', 'utf8']
    def run(*cmd):
        subprocess.run(cmd, check=True, cwd=ROOT)
    def tool(name, *values):
        run(*python, TOOLS/(name+'.py'), *values)
    tool('check', '--game', game, '--mt', mt, '--package')
    suite=subprocess.run([*python, '-m', 'unittest', 'discover', '-s', 'tests', '-q'],
                         cwd=ROOT,stderr=subprocess.PIPE,encoding='utf8')
    print(suite.stderr,file=sys.stderr)
    suite.check_returncode()
    tested=int(re.search(r'Ran (\d+) tests',suite.stderr)[1])
    skipped=re.search(r'skipped=(\d+)',suite.stderr)
    if skipped:
        tested-=int(skipped[1])
    if args.mo2:
        tool('profile35',args.mo2.resolve())
    if not args.skip_views:
        import ballistics
        import clothes
        out = ROOT/'build'
        _, report = ballistics.protections(game)
        ballistics.ammo(game,report)
        (out/'ballistics.html').write_text(ballistics.render(report),'utf8')
        (out/'wardrobe.html').write_text(clothes.wardrobe(game),'utf8')
        for name in ('campaign','front','strategy','orders'):
            tool(name, game)
    for name in ('overview23','health24','people25','network26'):
        tool(name)
    tool('stock35')
    tool('debtfx35')
    tool('parcel35')
    tool('routes35', *(['--source',args.source.resolve()] if args.source else []))
    tool('letters35')
    tool('supplier35')
    tool('wiring35')
    tool('startup35',mt)
    tool('special27', game)
    for name in ('cargo28','exposure29','clinic30'):
        tool(name)
    tool('compat31', game, mt)
    for name in ('family32','lending33','pursuit34','burden35','tender35','addons35'):
        tool(name)
    if not args.skip_views:
        audit=ROOT/'build/audit.md'
        tool('map', *(['--audit',audit] if audit.is_file() else []))
        for name in NODE:
            run('node', ROOT/'tests'/(name+'_ui.cjs'))
    tool('release35')
    if not args.skip_views:
        tool('gallery35')
        run('node',ROOT/'tests/gallery_ui.cjs')
        tool('hub35',str(tested),*(['--profile'] if args.mo2 else []))
        run('node',ROOT/'tests/hub_ui.cjs')


if __name__ == '__main__':
    main()
