"""One command for the offline acceptance run. Never opens Anomaly or MO2."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT/'tools'
NODE = ('orders','wardrobe','ballistics','campaign','front','strategy','people')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('game', type=Path, help='Unpacked Anomaly data/')
    parser.add_argument('mt', type=Path, help='Unpacked MT overlay')
    parser.add_argument('--meshes', type=Path)
    parser.add_argument('--skip-views', action='store_true', help='Skip Node report UI checks and PowerShell map generation')
    parser.add_argument('--source', type=Path, help='Pinned xray-monolith ZIP for the optional MSVC relay benchmark')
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
    run(*python, '-m', 'unittest', 'discover', '-s', 'tests', '-q')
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
    tool('special27', game)
    for name in ('cargo28','exposure29','clinic30'):
        tool(name)
    tool('compat31', game, mt)
    for name in ('family32','lending33','pursuit34','burden35','tender35','addons35'):
        tool(name)
    if not args.skip_views:
        tool('map','--audit', ROOT/'build/audit.md')
        for name in NODE:
            run('node', ROOT/'tests'/(name+'_ui.cjs'))
    tool('release35')


if __name__ == '__main__':
    main()
