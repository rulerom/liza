"""Build the one-viewer demo with a fixed, application-local native ABI."""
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

ABI = {'offer': None, 'octet': 'u32', 'answer': 'View<u8>', 'send': 'View<u8>',
       'state': None, 'close': None}


def binding(fn, lines):
    name = fn.name.text
    if not name.startswith('rtc.'):
        return False
    op = name[4:]
    arg = ABI[op]
    ctype, params, args = ('i32', 'i32 %i', 'i32 %i') if arg else ('', '', '')
    unpack = []
    if arg == 'View<u8>':
        ctype, params, args = 'ptr, i32', '{ ptr, i32 } %v', 'ptr %p, i32 %n'
        unpack = ['  %p = extractvalue { ptr, i32 } %v, 0',
                  '  %n = extractvalue { ptr, i32 } %v, 1']
    lines.extend([f'declare i32 @camera_{op}({ctype})',
                  f'define internal i32 @liza_{name}({params}) {{', *unpack,
                  f'  %result = call i32 @camera_{op}({args})', '  ret i32 %result', '}'])
    return True


def compile_demo():
    examples = ROOT / 'examples'
    signatures = [Function(Token('rtc.'+op, 1, 1), [(Token('value', 1, 1), arg)] if arg else [],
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
