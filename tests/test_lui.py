"""LUI v1 source compatibility and ownership, independent of AppKit and WUI."""
from pathlib import Path
import tempfile
import unittest

from demos.lui.build import HERE, compile_app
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
            'lui.button': control, 'lui.label': control,
            'lui.set_text': (control[0][:-1], 'lui.Status', [0]),
            'lui.next_event': (['lui.Window'], 'lui.Event', [0]),
            'lui.destroy': (['lui.Window'], 'lui.Status', []),
        }
        for name, signature in expected.items():
            self.assertEqual(surface[name], signature)
        compile_app(HERE/'contract.liza')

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
            api.write_text(original + '\npub struct Window {pub address:u32}\n')
            with self.assertRaisesRegex(CompileError, 'native resource conflicts'):
                compile_app(src)
