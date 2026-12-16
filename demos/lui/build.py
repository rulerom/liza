"""Opt-in LUI v1 build. The public module and native ABI are fixed here."""
import argparse
import json
from pathlib import Path
import shutil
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
    'image': (U, [W, U, V]),
    'frame': (U, [W, U, U, U, U, V]),
    'image_size': (U, [G, U]),
    'blit': (U, [G, U, U, U, U, U]),
    'list': (U, [W] + [U]*8),
    'list_wait': (U, [W, 'lui.Rows']),
    'list_op': (U, [W, U, U, U, V]),
    'choice': (U, [W] + [U]*8 + [V]),
    'state': (U, [W, U, U]),
    'theme': (U, [W, U]),
    'locale': (U, [W, U]),
    'caption': (U, [W, U, V]),
    'dark': (U, [G]),
    'fill': (U, [G, U, U, U, U, U, U]),
    'text': (U, [G, U, U, U, U, U, U, U, U, V]),
    'measure': (U, [V]),
    'clipboard': (U, [V]),
    'read': (U, [W, U, 'lui.Value']),
    'open': (W, [V, U, U, U]),
    'place': (U, [W] + [U]*8 + [V]),
    'ready': (U, [W]),
    'add': (U, [W, U, U, V, U, U, U, U]),
    'update': (U, [W, U, V]),
    'wait': (U, [W]),
    'wait_change': (U, [W]),
    'destroy': (U, [W]),
}
BORROW = {'lui.picture', 'lui.picture_in', 'lui.set_image', 'lui.set_frame',
          'lui.menu', 'lui.submenu', 'lui.menu_item', 'lui.draw_menu',
          'lui.combo_box', 'lui.draw_combo', 'lui.list', 'lui.list_in', 'lui.next_list_event', 'lui.draw_list',
          'lui.list_row', 'lui.set_list_count', 'lui.select_item', 'lui.selected_item',
          'lui.checkbox', 'lui.radio_button', 'lui.checkbox_in', 'lui.radio_button_in',
          'lui.checked', 'lui.enabled', 'lui.set_checked', 'lui.set_enabled', 'lui.draw_choice',
          'lui.row', 'lui.column', 'lui.input_in', 'lui.button_in', 'lui.label_in',
          'lui.set_theme', 'lui.set_locale', 'lui.bind_caption',
          'lui.input', 'lui.read_text', 'lui.default_button', 'lui.draw_input',
          'lui.button', 'lui.label', 'lui.set_text', 'lui.next_event', 'lui.next_action', 'handlers.dispatch'}


def binding(fn, lines):
    name = fn.name.text
    if not name.startswith('luihost.'):
        return False
    op = name.split('.')[1]
    result, args = ABI[op]
    types = {'lui.Rows': 'ptr', 'lui.Value': 'ptr', W: 'ptr', G: 'ptr', U: 'i32', V: '{ ptr, i32 }'}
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
        'lui.add_list': [model] + [scalar]*8,
        'lui.list_op': [model] + [scalar]*3 + [(V, 'value')],
        'lui.request': [model, ('lui.Rows', 'mutable')],
        'lui.wheel': [model] + [scalar]*4,
        'lui.initialize': [model, scalar, scalar],
        'lui.resize': [model, scalar, scalar],
        'lui.choice': [model] + [scalar]*8 + [(V, 'value')],
        'lui.state': [model, scalar, scalar],
        'lui.place': [model] + [scalar]*8 + [(V, 'value')],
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
    # Stage the repository demo with the shared CB2 module under one source root.
    # Standalone projects provide their own events/callbacks.liza.
    with tempfile.TemporaryDirectory() as tmp:
        if source.parent.resolve() == HERE:
            root = Path(tmp)
            for path in HERE.rglob('*.liza'):
                if path.is_symlink():
                    raise ValueError('symlink module paths are not supported')
                target = root / path.relative_to(HERE)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
            (root/'events').mkdir(exist_ok=True)
            shutil.copyfile(HERE.parents[1]/'examples/events/callbacks.liza', root/'events/callbacks.liza')
            source = root/source.name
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
                 mutable_params={'read': [2], 'list_wait': [1]}.get(op, []))
        for op, (ret, args) in ABI.items()]
    module = lower(program, native_signatures=signatures)
    check_callbacks(module)
    return module, llvm(module, native_binding=binding) + '\n' + (HERE/'callbacks.ll').read_text()


def catalogs(source):
    paths = [source.with_suffix(f'.{lang}.json') for lang in ('en', 'ru')]
    if not any(path.exists() for path in paths):
        return {}, {}
    result = []
    for path in paths:
        entries = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(entries, dict):
            raise ValueError(f'Expected caption dictionary in {path}')
        for key, text in entries.items():
            if (not key or key == 'type' or len(key.encode()) > 128 or '\0' in key
                    or not isinstance(text, str) or not text or '\0' in text or len(text.encode()) > 4096):
                raise ValueError(f'Invalid caption in {path}: {key!r}')
        result.append(entries)
    if result[0].keys() != result[1].keys():
        raise ValueError('LUI caption keys must match across locales')
    return result


def build(wui, library, output, opt, source, smoke=False):
    module, code = compile_app(source)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        assets = []
        en, ru = catalogs(source)
        for name, filename, captions in [('light', 'light.json', {}), ('dark', 'dark.json', {}),
                                         ('en', 'en_locale.json', en), ('ru', 'ru_locale.json', ru)]:
            data = (wui/'examples/simple/res'/filename).read_text(encoding='utf-8')
            if captions:
                obj = json.loads(data)
                obj['sections'].append({'type': 'lui', **captions})
                data = json.dumps(obj, ensure_ascii=False)
            assets.append(f'static constexpr char {name}_json[] = {json.dumps(data, ensure_ascii=False)};')
        (tmp/'assets.h').write_text('\n'.join(assets), encoding='utf-8')
        ir = tmp/'app.ll'
        ir.write_text(code)
        host = HERE/'wui.mm'
        if smoke:
            host = HERE/{'image_demo': 'image_smoke.mm',
                         'menu_demo': 'menu_smoke.mm',
                         'form': 'input_smoke.mm', 'settings': 'choice_smoke.mm',
                         'combo_demo': 'combo_smoke.mm',
                         'callback_form': 'callback_smoke.mm', 'list_demo': 'list_smoke.mm'}.get(source.stem, 'smoke.mm')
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
