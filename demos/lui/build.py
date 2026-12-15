"""Opt-in LUI v1 build. The public module and native ABI are fixed here."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from liza.frontend import Function, Token
from liza.modules import load_program
from liza.ir import lower
from liza.backend import llvm
from liza.stdlib import link_flags

W, U, V = 'lui.Window', 'u32', 'View<u8>'
G = 'lui.Graphic'
ABI = {
    'fill': (U, [G, U, U, U, U, U, U]),
    'text': (U, [G, U, U, U, U, U, U, U, U, V]),
    'measure': (U, [V]),
    'clipboard': (U, [V]),
    'read': (U, [W, U, 'lui.Value']),
    'open': (W, [V, U, U]),
    'ready': (U, [W]),
    'add': (U, [W, U, U, V, U, U, U, U]),
    'update': (U, [W, U, V]),
    'wait': (U, [W]),
    'destroy': (U, [W]),
}
BORROW = {'lui.input', 'lui.read_text', 'lui.default_button', 'lui.draw_input',
          'lui.button', 'lui.label', 'lui.set_text', 'lui.next_event'}


def binding(fn, lines):
    name = fn.name.text
    if not name.startswith('luihost.'):
        return False
    op = name.split('.')[1]
    result, args = ABI[op]
    types = {'lui.Value': 'ptr', W: 'ptr', G: 'ptr', U: 'i32', V: '{ ptr, i32 }'}
    params, native, call, unpack = [], [], [], []
    for i, t in enumerate(args):
        arg = f'{types[t]} %a{i}'
        params.append(arg)
        if t == V:
            unpack = [f'  %p = extractvalue {arg}, 0', f'  %n = extractvalue {arg}, 1']
            native.extend(['ptr', 'i32'])
            call.extend(['ptr %p', 'i32 %n'])
        else:
            native.append(types[t])
            call.append(arg)
    ret = types[result]
    lines.extend([f'declare {ret} @lui_{op}({", ".join(native)})',
                  f'define internal {ret} @liza_{name}({", ".join(params)}) {{',
                  *unpack, f'  %r = call {ret} @lui_{op}({", ".join(call)})',
                  f'  ret {ret} %r', '}'])
    return True


def check_callbacks(module):
    # callbacks.ll calls into Liza directly. Check types and borrow modes before
    # crossing the opaque pointer boundary, even when LLVM types would match.
    model = ('lui.Model', 'mutable')
    scalar = (U, 'value')
    expected = {
        'lui.initialize': [model, scalar, scalar],
        'lui.store': [model] + [scalar]*6 + [(V, 'value')],
        'lui.read': [('lui.Model', 'readonly'), scalar, ('lui.Value', 'mutable')],
        'lui.key': [model, scalar, scalar, (V, 'value')],
        'lui.pointer': [model, scalar, scalar, scalar],
        'lui.paint': [('lui.Model', 'readonly'), (G, 'borrow')],
    }
    functions = {f.name: f for f in module}
    for name, signature in expected.items():
        fn = functions.get(name)
        if not fn or fn.result_type != U or [(p['type'], p['mode']) for p in fn.params] != signature:
            raise ValueError(f'Incompatible LUI callback {name}')


def compile_app(source=HERE/'counter.liza'):
    program = load_program(source, source.parent, native_namespaces=('luihost',),
                           native_resources=(W, G), native_owners={'luihost': 'lui'})
    for fn in program:
        if fn.name.text == 'lui.paint':
            fn.borrowed_params = [1]
        if fn.name.text in BORROW:
            fn.borrowed_params = [0]
    signatures = [
        Function(Token('luihost.'+op, 1, 1),
                 [(Token(f'p{i}', 1, 1), t) for i, t in enumerate(args)],
                 [], ret, 'io,alloc', borrowed_params=[0] if args[0] in (W, G) and op != 'destroy' else [],
                 mutable_params=[2] if op == 'read' else [])
        for op, (ret, args) in ABI.items()]
    module = lower(program, native_signatures=signatures)
    check_callbacks(module)
    return module, llvm(module, native_binding=binding) + '\n' + (HERE/'callbacks.ll').read_text()


def build(wui, library, output, opt, source, smoke=False):
    module, code = compile_app(source)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        assets = []
        for name, filename in [('theme', 'light.json'), ('locale', 'en_locale.json')]:
            data = (wui/'examples/simple/res'/filename).read_text(encoding='utf-8')
            assets.append(f'static constexpr char {name}_json[] = R"LUI({data})LUI";')
        (tmp/'assets.h').write_text('\n'.join(assets), encoding='utf-8')
        ir = tmp/'app.ll'
        ir.write_text(code)
        host = HERE/'wui.mm'
        if smoke:
            host = HERE/('input_smoke.mm' if source.name == 'form.liza' else 'smoke.mm')
        subprocess.run(['clang++', '-std=c++17', '-fobjc-arc', '-O'+opt,
                        '-I'+str(wui/'include'), '-I'+str(tmp), '-c', host,
                        '-o', tmp/'host.o'], check=True)
        subprocess.run(['clang', '-Wno-override-module', '-O'+opt, ir,
                        *link_flags(module), tmp/'host.o', library, '-lc++',
                        '-framework', 'Cocoa', '-framework', 'CoreGraphics',
                        '-framework', 'CoreText', '-framework', 'ImageIO',
                        '-o', output], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--wui', required=True, type=Path)
    parser.add_argument('--library', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--smoke', action='store_true')
    mode.add_argument('--app', type=Path, default=HERE/'counter.liza')
    parser.add_argument('-O', choices=['0', '2'], default='2')
    parser.add_argument('-o', type=Path, required=True)
    args = parser.parse_args()
    build(args.wui, args.library or args.wui/'build-macos/src/libwui.a',
          args.o, args.O, args.app.resolve(), args.smoke)
