"""LUI v1 source compatibility and ownership, independent of AppKit and WUI."""
from pathlib import Path
import tempfile
import unittest

from demos.lui.build import HERE, catalogs, compile_app
from liza.frontend import CompileError
from liza.ir import dump
from liza.modules import load_program


class LuiTests(unittest.TestCase):
    def test_api(self):
        module, ir = compile_app()
        self.assertIn('declare ptr @lui_open(ptr, i32, i32, i32)', ir)
        self.assertIn('lui.Window', dump(module))
        surface = {f.name: ([p['type'] for p in f.params], f.result_type,
                            [i for i, p in enumerate(f.params) if p['mode'] == 'borrow'])
                   for f in module if f.name.startswith('lui.')}
        control = (['lui.Window', 'lui.ControlId', 'View<u8>', 'lui.Rect'], 'lui.Status', [0])
        expected = {
            'lui.window': (['View<u8>', 'u32', 'u32'], 'Result<lui.Window,lui.Error>', []),
            'lui.set_theme': (['lui.Window', 'lui.Theme'], 'lui.Status', [0]),
            'lui.set_locale': (['lui.Window', 'lui.Locale'], 'lui.Status', [0]),
            'lui.bind_caption': (control[0][:-1], 'lui.Status', [0]),
            'lui.input': control,
            'lui.read_text': (control[0][:2], 'Result<lui.Value,lui.Error>', [0]),
            'lui.default_button': (control[0][:2], 'lui.Status', [0]),
            'lui.button': control, 'lui.label': control,
            'lui.set_text': (control[0][:-1], 'lui.Status', [0]),
            'lui.next_event': (['lui.Window'], 'lui.Event', [0]),
            'lui.destroy': (['lui.Window'], 'lui.Status', []),
        }
        for name, signature in expected.items():
            self.assertEqual(surface[name], signature)
        compile_app(HERE/'contract.liza')
        compile_app(HERE/'form.liza')

    def test_callback_boundary(self):
        module, ir = compile_app(HERE/'callback_form.liza')
        dispatch = next(i['symbol'] for i in module.specializations
                        if i['declaration'] == 'handlers.dispatch')
        fn = next(f for f in module if f.name == dispatch)
        self.assertEqual([p['mode'] for p in fn.params], ['borrow', 'readonly', 'mutable'])
        self.assertEqual(fn.effect_contract, 'io,alloc')
        self.assertEqual([f.effect_contract for f in module
                          if f.name in ('callback_form.edited', 'callback_form.show')], ['pure', 'pure'])
        body = ir.split('@liza_'+dispatch+'(')[-1].split('\n}', 1)[0]
        self.assertNotRegex(body, 'lui.Value|read_text|malloc|calloc|liza_rt_')
        self.assertIn('@liza_lui.next_action', body)
        self.assertIn('declare i32 @lui_wait_change(ptr)', ir)

    def test_callback_ownership(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'events').mkdir()
            for name in ('lui.liza', 'handlers.liza'):
                (root/name).write_bytes((HERE/name).read_bytes())
            (root/'events/callbacks.liza').write_bytes(
                (HERE.parents[1]/'examples/events/callbacks.liza').read_bytes())
            source = root/'demo.liza'
            original = (HERE/'callback_form.liza').read_text()
            for before, after, error in [
                ('match handlers.dispatch', 'gone=lui.destroy(move w);match handlers.dispatch', 'move|available'),
                ('dispatch(w,h,borrow mut state)', 'dispatch(w,h,state)', 'borrow mut'),
                ('kind:lui.Kind)->u32 {', 'kind:lui.Kind)->u32:io {', 'expected|conflicting'),
                ('kind:lui.Kind)->u32 {', 'kind:lui.Kind,w:lui.Window)->u32 {', 'expected|closed|transferred'),
            ]:
                with self.subTest(after=after):
                    source.write_text(original.replace(before, after, 1))
                    with self.assertRaisesRegex(CompileError, error):
                        compile_app(source)

    def test_catalogs(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'demo.liza'
            self.assertEqual(catalogs(src), ({}, {}))
            src.with_suffix('.en.json').write_text('{"title":"Title"}')
            for invalid in ['{}', '{"title":3}', '{"title":""}', r'{"title":"\u0000"}',
                            '{"title":"' + 'я'*2049 + '"}']:
                src.with_suffix('.ru.json').write_text(invalid, encoding='utf-8')
                with self.assertRaises(ValueError):
                    catalogs(src)
            src.with_suffix('.ru.json').write_text('{"title":"Заголовок"}', encoding='utf-8')
            self.assertEqual(catalogs(src)[1]['title'], 'Заголовок')

    def test_graphic_and_model(self):
        module, ir = compile_app()
        paint = next(f for f in module if f.name == 'lui.paint')
        self.assertEqual([(p['type'], p['mode']) for p in paint.params],
                         [('lui.Model', 'readonly'), ('lui.Graphic', 'borrow')])
        for name in ('hit', 'pointer'):
            body = ir.split('define i32 @liza_lui.' + name + '(', 1)[1].split('\n}', 1)[0]
            self.assertNotIn('memmove', body)
            self.assertNotIn('lui.Value', body)

    def test_driver_is_opt_in(self):
        with self.assertRaises(CompileError):
            load_program(HERE/'counter.liza', HERE)

    def test_reject(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'app.liza'
            api = Path(tmp)/'lui.liza'
            original = (HERE/'lui.liza').read_text()
            api.write_text(original)
            for body, error in [
                ('return 0', 'closed or transferred'),
                ('a=copy w;return 0', 'cop'),
                ('a=lui.destroy(move w);b=lui.destroy(move w);return 0', 'move'),
                ('a=lui.destroy(move w);b=lui.next_event(w);return 0', 'move|available'),
                ('a=lui.destroy(move w);b=lui.read_text(w,lui.ControlId(2));return 0', 'move|available'),
                ('a=lui.set_theme(w,lui.Locale.English);return 0', 'Theme'),
                ('a=lui.destroy(move w);b=lui.set_locale(w,lui.Locale.English);return 0', 'move|available'),
                ('a=luihost.wait(w);return 0', 'private native'),
                ('a=lui.set_text(w,1,b"x");return 0', 'ControlId'),
            ]:
                with self.subTest(body=body):
                    src.write_text('import lui\nfn sample(w:lui.Window)->u32:io,alloc {' +
                                   body + '}\nfn main()->u32 {return 0}\n')
                    with self.assertRaisesRegex(CompileError, error):
                        compile_app(src)
            src.write_text('import lui\nfn main()->u32 {return 0}\n')
            api.write_text(original.replace('code=luihost.wait(w)', 'code=luihost.destroy(move w)'))
            with self.assertRaisesRegex(CompileError, 'move a borrowed resource'):
                compile_app(src)
            api.write_text(original.replace('    // WUI reserves', '    escaped=move g\n    // WUI reserves'))
            with self.assertRaisesRegex(CompileError, 'move a borrowed resource'):
                compile_app(src)
            api.write_text(original.replace('fn initialize(borrow mut m:Model,',
                                            'fn initialize(borrow mut m:Model,extra:u32,'))
            with self.assertRaisesRegex(ValueError, 'Incompatible LUI callback lui.initialize'):
                compile_app(src)
            api.write_text(original + '\npub struct Window {pub address:u32}\n')
            with self.assertRaisesRegex(CompileError, 'native resource conflicts'):
                compile_app(src)
