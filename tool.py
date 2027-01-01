#!/usr/bin/env python3
"""Share your OpenCore folder without your serial numbers, passwords and Wi-Fi names."""
import argparse
import sys
import share as S


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('source', help='the EFI folder or a config.plist')
    a.add_argument('-o', '--output', help='where to write the clean copy; without it, the tool only tells what it found')
    o = a.parse_args(argv)
    try:
        if not o.output:
            found = S.inspect(o.source)
            print('\n'.join(['Private values found:'] + ['  ' + x for x in found] + ['\nDo not share this folder. Make a clean copy with -o.']) if found else 'No private values found in the config or in the Wi-Fi settings of itlwm.')
            return 1 if found else 0
        changed, skipped = S.clean(o.source, o.output)
    except S.Problem as e:
        sys.exit(f'Error: {e}')
    print('\n'.join((['Made neutral:'] + ['  ' + x for x in changed] if changed else ['Nothing private was in the config.']) + (['Left out:'] + ['  ' + x for x in skipped] if skipped else [])))
    print(f'\nClean copy: {o.output}\nIt was searched for every old value, and none is left. Your own folder was not changed.\nPeople who use it must add their own serial numbers.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
