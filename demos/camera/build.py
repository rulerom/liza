"""Build the fanout demo with a fixed, application-local native ABI."""
from pathlib import Path
import argparse
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from liza.frontend import Function, Token
from liza.modules import load_program
from liza.ir import lower
from liza.backend import llvm
from liza.stdlib import link_flags

ABI = {'offer': ('u32',), 'octet': ('u32',), 'answer': ('View<u8>',),
       'send': ('u32', 'View<u8>'), 'state': (), 'close': (), 'count': (),
       'reserve': (), 'shed': ('u32',), 'drop': ('u32',), 'repair': ('u32',)}


def binding(fn, lines):
    name = fn.name.text
    if not name.startswith('rtc.'):
        return False
    op = name[4:]
    params, types, args, unpack = [], [], [], []
    for arg in ABI[op]:
        if arg == 'u32':
            params.append('i32 %i')
            types.append('i32')
            args.append('i32 %i')
        else:
            params.append('{ ptr, i32 } %v')
            types.extend(['ptr', 'i32'])
            args.extend(['ptr %p', 'i32 %n'])
            unpack = ['  %p = extractvalue { ptr, i32 } %v, 0',
                      '  %n = extractvalue { ptr, i32 } %v, 1']
    ctype, params, args = (', '.join(a) for a in (types, params, args))
    lines.extend([f'declare i32 @camera_{op}({ctype})',
                  f'define internal i32 @liza_{name}({params}) {{', *unpack,
                  f'  %result = call i32 @camera_{op}({args})', '  ret i32 %result', '}'])
    return True


def compile_demo():
    examples = ROOT / 'examples'
    signatures = [Function(Token('rtc.'+op, 1, 1), [(Token(f'p{i}', 1, 1), t) for i,t in enumerate(arg)],
                           [], 'u32', 'io,alloc') for op, arg in ABI.items()]
    program = load_program(examples / 'apps/camera_webrtc.liza', examples, native_namespaces=('rtc',))
    module = lower(program, native_signatures=signatures)
    return module, llvm(module, native_binding=binding)


def build(prefix, output, opt):
    module, code = compile_demo()
    with tempfile.TemporaryDirectory() as tmp:
        ir = Path(tmp) / 'camera.ll'
        ir.write_text(code)
        subprocess.run(['clang', '-Wno-override-module', '-O'+opt, ir,
                        Path(__file__).with_name('peer.c'), '-I'+str(prefix/'include'),
                        '-L'+str(prefix/'lib'), '-Wl,-rpath,'+str(prefix/'lib'),
                        '-ldatachannel', *link_flags(module), '-o', output], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--prefix', type=Path, required=True)
    parser.add_argument('-o', type=Path, required=True)
    parser.add_argument('-O', choices=['0', '2'], default='2')
    args = parser.parse_args()
    build(args.prefix.resolve(), args.o, args.O)
