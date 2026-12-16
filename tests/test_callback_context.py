"""CB2 dispatch uses only ordinary Liza values and call-scoped loans."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from liza.backend import llvm
from liza.frontend import CompileError
from liza.ir import lower
from liza.modules import load_program

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'
DEMO = EXAMPLES / 'callback_context.liza'
PRELUDE = '''import events.callbacks
struct State {count:u32}
struct Other {count:u32}
fn fallback(borrow mut s:State,id:u32,x:u32)->u32 {
    s.count=s.count+1
    return id
}
fn add(borrow mut s:State,id:u32,x:u32)->u32 {
    s.count=s.count+x
    return s.count
}
'''


def program(body, extra=''):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / 'events').mkdir()
        shutil.copy(EXAMPLES / 'events/callbacks.liza', root / 'events')
        src = root / 'main.liza'
        src.write_text(PRELUDE + extra + '''
fn main()->u32 {
    var r=events.callbacks.create<State,u32,2>(fallback)
    var s=State(0)
''' + body + '\n}')
        return lower(load_program(src))


class CallbackContext(unittest.TestCase):
    def test_explicit_context(self):
        module = lower(load_program(DEMO))
        code = llvm(module)
        self.assertIn('= type { ptr, [4 x ptr] }', code)
        dispatch = next(i['symbol'] for i in module.specializations
                        if i['declaration'] == 'events.callbacks.dispatch')
        fn = next(f for f in module if f.name == dispatch)
        self.assertEqual([p['mode'] for p in fn.params[:2]], ['readonly', 'mutable'])
        calls = [o for b in fn.blocks for o in b.operations if o.op == 'call.indirect']
        self.assertTrue(calls)
        for op in calls:
            self.assertEqual(op.parameter_modes, ['value', 'mutable', 'value', 'value'])
        body = code.split('define i32 @liza_'+dispatch+'(')[1].split('\n}', 1)[0]
        self.assertNotRegex(body, 'alloca|memmove|memcpy|liza_rt_')
        self.assertRegex(body, r'call i32 %\w+\(ptr %p1,')

    def test_invalid_context_or_handler(self):
        for body in [
            'other=Other(0);return events.callbacks.dispatch(r,borrow mut other,0,1)',
            'return events.callbacks.dispatch(r,s,0,1)',
            'return events.callbacks.dispatch(r,borrow mut s,0,s.count)',
            'return events.callbacks.dispatch(r,borrow mut s,0,true)',
            'ok=events.callbacks.on(borrow mut r,0,read);return 0',
            'ok=events.callbacks.on(borrow mut r,0,output);return 0',
            'r.handlers[0]=add;return 0',
        ]:
            with self.subTest(body=body), self.assertRaises(CompileError):
                program(body, '''
fn read(borrow s:State,id:u32,x:u32)->u32 {return s.count}
fn output(borrow mut s:State,id:u32,x:u32)->u32:io {return x}
''')

    @unittest.skipUnless(shutil.which('clang'), 'requires clang')
    def test_native_dispatch(self):
        cases = [lower(load_program(DEMO)), program('''
    if events.callbacks.on(borrow mut r,2,add) {return 1}
    if events.callbacks.off(borrow mut r,4294967295) {return 2}
    if events.callbacks.dispatch(r,borrow mut s,2,0)!=2 {return 3}
    if events.callbacks.dispatch(r,borrow mut s,0,0)!=0 {return 4}
    if s.count!=2 {return 5}
    if !events.callbacks.on(borrow mut r,1,add) {return 6}
    if events.callbacks.dispatch(r,borrow mut s,1,5)!=7 {return 7}
    if !events.callbacks.on(borrow mut r,1,fallback) {return 8}
    if events.callbacks.dispatch(r,borrow mut s,1,5)!=1 {return 9}
    if s.count!=8 {return 10}
    var empty=events.callbacks.create<State,u32,0>(fallback)
    if events.callbacks.on(borrow mut empty,0,add) {return 11}
    if events.callbacks.dispatch(empty,borrow mut s,42,1)!=42 {return 12}
    if s.count!=9 {return 13}
    return 0
''')]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'context.ll'
            exe = src.with_suffix('.exe')
            for module in cases:
                src.write_text(llvm(module))
                for opt in ('-O0', '-O2'):
                    subprocess.run(['clang', '-Wno-override-module', opt, str(src), '-o', str(exe)], check=True)
                    subprocess.run([str(exe)], check=True, timeout=10)
